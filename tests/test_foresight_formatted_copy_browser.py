"""Use the mounted Counter to open and edit a formatted copy of an imported DOCX."""
import base64
import io
import json
import os
import re

import pytest

from docx import Document

from tests.test_production25d_browser import production_server, pw


@pytest.fixture
def counter_browser():
    with pw.sync_playwright() as p:
        browser = p.chromium.launch(args=['--disable-3d-apis'], executable_path=os.getenv('PLAYWRIGHT_CHROMIUM_EXECUTABLE'))
        try:
            yield browser
        finally:
            browser.close()


def test_counter_opens_formatted_copy_and_preserves_both_source_and_text(production_server, counter_browser):
    base, owner, _ = production_server
    document = Document()
    document.add_paragraph().add_run("Original manuscript.").bold = True
    source = io.BytesIO()
    document.save(source)
    original = source.getvalue()

    context = counter_browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
    context.add_init_script("sessionStorage.setItem('pubcast_token', " + json.dumps(owner["access_token"]) + ");")
    context.route(re.compile(r"^https?://(?!" + re.escape(base.split("://", 1)[1]) + r"/)"), lambda route: route.abort())
    try:
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(base + "/foresight-counter", wait_until='domcontentloaded')
        page.wait_for_function("document.documentElement.dataset.foresightCounter === 'ready'", timeout=30000)
        page.evaluate("""encoded => {
          const click = HTMLInputElement.prototype.click;
          HTMLInputElement.prototype.click = function () {
            if (this.type !== "file") return click.call(this);
            HTMLInputElement.prototype.click = click;
            const picked = new DataTransfer();
            const bytes = Uint8Array.from(atob(encoded), ch => ch.charCodeAt(0));
            picked.items.add(new File([bytes], "Manuscript.docx", {
              type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            }));
            this.files = picked.files;
            this.dispatchEvent(new Event("change"));
          };
        }""", base64.b64encode(original).decode())
        page.get_by_role("button", name="File", exact=True).click()
        page.get_by_role("menuitem", name="A file from this computer…", exact=False).click()
        tray = page.frame_locator("iframe[src*='/writers-room?file=']")
        text = tray.locator("#soloTextarea")
        try:
            text.fill("Separate plain text notes.", timeout=15000)
        except Exception as error:
            raise AssertionError((page.frames, errors)) from error
        original_id = page.evaluate("new URL(document.querySelector('iframe[src*=writers-room]').src).searchParams.get('file')")
        with page.expect_response(lambda response: "/native-rich/create" in response.url and response.status == 200):
            tray.get_by_role("button", name="Edit formatted copy of original DOCX").click()

        editable = tray.locator(".docx-editor [contenteditable]").first
        editable.wait_for(timeout=45000)
        frame = next(frame for frame in page.frames if "editFormatted=1" in frame.url)
        assert frame.evaluate("id => ForesightFiles.record(id).then(record => record.draft)", original_id) == "Separate plain text notes."
        with page.expect_download() as source_download:
            tray.get_by_role("button", name="Download preserved source", exact=True).click()
        assert source_download.value.path().read_bytes() == original

        editable.click()
        page.keyboard.press("Control+End")
        page.keyboard.type(" Added in formatted editor.", delay=10)
        tray.get_by_role("button", name="Save working copy", exact=True).click()
        tray.get_by_text("Formatted working copy saved in this browser", exact=False).wait_for()
        with page.expect_download() as export:
            tray.get_by_role("button", name="Download working DOCX", exact=True).click()
        result = Document(export.value.path())
        assert "Added in formatted editor." in result.paragraphs[0].text
        assert result.paragraphs[0].runs[0].bold is True
    finally:
        context.close()
