"""Drive the real 2i desktop app (tools/desktop-2i) end to end and report each step.

What it proves, in the app's own window (Electron's Chromium, driven over the DevTools port):
  1. With PubCast closed, the app starts 2i on its own with PubCast's sign-in, the account is made in the
     editor's account box, a manuscript is typed and saved.
  2. Closing the app closes 2i's host cleanly: the port stops answering and the data folder is free.
  3. Opened again, the same account signs in and the manuscript is there.
  4. With PubCast running on the same data folder, the app opens 2i inside PubCast; the same account and
     password sign in there and the manuscript is there; an edit saved inside PubCast is kept.
  5. With PubCast closed again, 2i on its own shows the edit made inside PubCast.
  6. With 2i's Python packages missing, the app opens its own offline editor, says why, and refuses the
     network.
  2i Chat and its Chat Archive open from the editor on its own, and inside PubCast the same room shows the
  line sent on its own. In every window, a request to anywhere but 2i's own place is refused.

Run from the repository folder, after "npm install" in tools/desktop-2i:
    python tools/twoi_checks/desktop_app_probe.py
On Linux without a screen it runs the app under xvfb-run. Needs the repository's Python packages and the
playwright package (its own browsers are not used).
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DESKTOP = ROOT / "tools" / "desktop-2i"
ELECTRON = DESKTOP / "node_modules" / ".bin" / ("electron.cmd" if os.name == "nt" else "electron")
USER, PASSWORD = "deskwriter", "Desktop-2i-Writer-91"
FIRST = "The first line, typed in 2i on its own."
SECOND = " A second line, added inside PubCast."

results: list[tuple[str, bool, str]] = []


def step(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail else ""), flush=True)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def answers(port: int, path: str = "/api/auth/status") -> dict | None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}{path}", timeout=2) as r:
            return {"status": r.status, "headers": {k.lower(): v for k, v in r.headers.items()}}
    except OSError:
        return None


def wait(test, seconds: float, every: float = 0.25) -> bool:
    stop = time.monotonic() + seconds
    while time.monotonic() < stop:
        if test():
            return True
        time.sleep(every)
    return False


class App:
    def __init__(self, ports: dict, data: Path, log: Path, env: dict | None = None):
        self.cdp = free_port()
        environment = {k: v for k, v in os.environ.items() if not k.startswith(("PUBCAST_", "TWOI_"))}
        environment.update({"PUBCAST_PORT": str(ports["pubcast"]), "TWOI_PORT": str(ports["twoi"]),
                            "PUBCAST_DATA_DIR": str(data), "PUBCAST_HOME": str(ROOT)})
        environment.update(env or {})
        command = [str(ELECTRON), str(DESKTOP), f"--remote-debugging-port={self.cdp}"]
        if sys.platform.startswith("linux"):
            command.append("--no-sandbox")       # running as root in a container
            if not os.environ.get("DISPLAY") and shutil.which("xvfb-run"):
                command = ["xvfb-run", "-a", *command]
        self.log = log.open("ab")
        # Its own process group, so everything it starts (xvfb, Electron's helpers) can be stopped together.
        extra = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                 else {"start_new_session": True})
        self.process = subprocess.Popen(command, cwd=DESKTOP, env=environment, stdout=self.log,
                                        stderr=subprocess.STDOUT, **extra)
        if not wait(lambda: answers(self.cdp, "/json/version") is not None, 60):
            raise RuntimeError("the app's window did not start; see " + str(log))

    def windows(self) -> list[str]:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(f"http://127.0.0.1:{self.cdp}/json/list", timeout=2) as r:
                return [t["url"] for t in json.loads(r.read()) if t.get("type") == "page"]
        except (OSError, ValueError):
            return []

    def page(self, pw, starts_with: str, seconds: float = 150):
        # Wait for the window first (the app may be starting 2i's host), then connect to it.
        if not wait(lambda: any(u.startswith(starts_with) for u in self.windows()), seconds, 0.5):
            raise RuntimeError(f"no window at {starts_with}; windows: {self.windows()}")
        browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{self.cdp}")
        stop = time.monotonic() + 30
        while time.monotonic() < stop:
            for context in browser.contexts:
                for page in context.pages:
                    if page.url.startswith(starts_with):
                        return browser, page
            time.sleep(0.25)
        urls = [p.url for c in browser.contexts for p in c.pages]
        raise RuntimeError(f"no window at {starts_with}; windows: {urls}")

    def close_window(self, browser, page, seconds: float = 30) -> bool:
        # Closing the window is what a person does; the app then closes 2i's host itself.
        try:
            page.close()
        except Exception:
            pass
        try:
            browser.close()
        except Exception:
            pass
        try:
            self.process.wait(seconds)
        except subprocess.TimeoutExpired:
            self.kill()
            return False
        finally:
            self.log.close()
        return True

    def kill(self) -> None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/pid", str(self.process.pid), "/T", "/F"], capture_output=True)
        else:
            import signal
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        self.process.wait(20)


def network_refused(page, address: str) -> bool:
    return page.evaluate("""async (address) => {
        try { await fetch(address, {mode: 'no-cors', cache: 'no-store'}); return false; }
        catch (error) { return true; }
    }""", address)


def sign_in(page, setup: bool) -> None:
    page.wait_for_selector("#reachAccount.open, #reachAccount[open], #reachAccount:not([hidden])", timeout=60000)
    page.wait_for_function("() => { const f = document.getElementById('reachAccountForm');"
                           " return f && f.getBoundingClientRect().height > 0; }", timeout=60000)
    title = page.text_content("#accountTitle")
    assert title == ("Make Reach your own" if setup else "Welcome back"), title
    page.fill("#accountName", USER)
    page.fill("#accountPassword", PASSWORD)
    if setup:
        page.fill("#accountConfirm", PASSWORD)
    with page.expect_navigation(timeout=60000):
        page.click("#accountSubmit")


def editor_ready(page) -> None:
    page.wait_for_function("() => !!sessionStorage.getItem('pubcast_token')", timeout=60000)
    page.wait_for_selector("#soloTextarea", state="attached", timeout=60000)
    page.wait_for_function("() => { const t = document.getElementById('soloTextarea');"
                           " return t && t.getBoundingClientRect().height > 0; }", timeout=60000)


def saved_text(page) -> str:
    """What the host itself holds for this account: the manuscripts read back through its own API."""
    return page.evaluate("""async () => {
        const token = sessionStorage.getItem('pubcast_token');
        const headers = {Authorization: 'Bearer ' + token};
        const list = await (await fetch('/api/writers-room/documents', {headers})).json();
        const texts = [];
        for (const doc of list.documents || []) {
            const full = await (await fetch('/api/writers-room/documents/' + encodeURIComponent(doc.id), {headers})).json();
            texts.push(JSON.stringify(full));
        }
        return texts.join('\\n');
    }""")


def type_and_save(page, text: str) -> str:
    area = page.locator("#soloTextarea")
    area.click()
    page.keyboard.press("End" if os.name == "nt" else "Control+End")
    page.keyboard.type(text)
    page.click("#saveBtn")
    page.wait_for_function("() => /Saved to Reach/.test(document.body.innerText)", timeout=60000)
    return area.input_value()


CHAT_LINE = "Hello from 2i on its own."


def chat_round_trip(page, send: str | None, expect: str) -> bool:
    """Open 2i Chat from the editor's own Chat link, send a line if asked, and find the expected line."""
    page.click("a.chat-mode-link")
    page.wait_for_url("**/2i/chat", timeout=60000)
    page.wait_for_selector("[data-world-input]", timeout=60000)
    if send:
        page.fill("[data-world-input]", send)
        page.click("[data-world-send]")
    page.wait_for_function("(line) => document.querySelector('[data-world-messages]').innerText.includes(line)",
                           arg=expect, timeout=60000)
    return True


def archive_opens(page) -> bool:
    page.click("a[href='/2i/chat/archive']")
    page.wait_for_url("**/2i/chat/archive", timeout=60000)
    page.wait_for_function("() => document.title.includes('Chat Archive')", timeout=60000)
    return page.evaluate("() => document.body.innerText.includes('Chat Archive')")


def data_folder_free(data: Path) -> bool:
    sys.path.insert(0, str(ROOT))
    from modules import data_folder_lock
    try:
        data_folder_lock.acquire(data, program="desktop probe").release()
        return True
    except data_folder_lock.DataFolderBusyError:
        return False


def main() -> int:
    if not ELECTRON.exists():
        print("Run npm install in tools/desktop-2i first.")
        return 2
    subprocess.run(["node", "stage.mjs"], cwd=DESKTOP, check=True, capture_output=True)
    work = Path(tempfile.mkdtemp(prefix="twoi_desktop_probe_"))
    data = work / "reach_userdata"
    log = work / "app.log"
    ports = {"pubcast": free_port(), "twoi": free_port()}
    twoi = f"http://127.0.0.1:{ports['twoi']}/2i"
    inside = f"http://127.0.0.1:{ports['pubcast']}/2i"
    pubcast = None
    apps: list[App] = []
    try:
        with sync_playwright() as pw:
            # 1. On its own, first start: make the account, write, save.
            app = App(ports, data, log)
            apps.append(app)
            browser, page = app.page(pw, twoi)
            step("app opens 2i on its own when PubCast is closed", True, page.url)
            host = answers(ports["twoi"])
            step("the host it started is 2i on its own", bool(host and host["headers"].get("x-2i-host")))
            sign_in(page, setup=True)
            editor_ready(page)
            step("a new account is made in the editor's account box", True)
            typed = type_and_save(page, FIRST)
            step("typed text is on the page", FIRST in typed, typed[:80])
            step("the save reached 2i's host", FIRST in saved_text(page))
            step("2i's window refuses the internet", network_refused(page, "https://example.com/"))
            step("2i's window refuses other local ports",
                 network_refused(page, f"http://127.0.0.1:{ports['pubcast']}/api/auth/status"))
            step("2i Chat opens from the editor on its own and a sent line arrives",
                 chat_round_trip(page, CHAT_LINE, CHAT_LINE))
            step("the Chat Archive opens on its own", archive_opens(page))
            # 2. Closing the window closes the host cleanly.
            step("closing the window closes the app", app.close_window(browser, page))
            step("2i's host stops with the app", wait(lambda: answers(ports["twoi"]) is None, 15))
            step("the data folder is free for PubCast afterwards", data_folder_free(data))

            # 3. On its own again: the same account, the same manuscript.
            app = App(ports, data, log)
            apps.append(app)
            browser, page = app.page(pw, twoi)
            sign_in(page, setup=False)
            editor_ready(page)
            step("the same account signs in after a restart", True)
            step("the manuscript is there after a restart", FIRST in saved_text(page))
            step("the editor shows it", FIRST in page.locator("#soloTextarea").input_value())
            app.close_window(browser, page)
            wait(lambda: answers(ports["twoi"]) is None, 15)

            # 4. PubCast running on the same data folder: the app opens 2i inside it.
            pubcast = subprocess.Popen(
                [sys.executable, "run_reach.py", "--no-browser", "--port", str(ports["pubcast"]),
                 "--data-dir", str(data), "--no-legacy-2i"],
                cwd=ROOT, stdout=(work / "pubcast.log").open("wb"), stderr=subprocess.STDOUT,
                env={k: v for k, v in os.environ.items() if not k.startswith("PUBCAST_")})
            if not wait(lambda: answers(ports["pubcast"]) is not None, 240, 1):
                raise RuntimeError("PubCast did not start; see " + str(work / "pubcast.log"))
            step("PubCast starts on the same data folder", True)
            app = App(ports, data, log)
            apps.append(app)
            browser, page = app.page(pw, f"http://127.0.0.1:{ports['pubcast']}/")
            step("the app opens 2i inside PubCast", page.url.startswith(inside), page.url)
            step("no 2i host of its own is started beside PubCast", answers(ports["twoi"]) is None)
            # Inside PubCast, 2i sends a visitor who is not signed in to PubCast's own sign-in page.
            page.wait_for_url(f"http://127.0.0.1:{ports['pubcast']}/login*", timeout=60000)
            step("inside PubCast, 2i asks for PubCast's own sign-in", True, page.url)
            page.fill("#loginUser", USER)
            page.fill("#loginPass", PASSWORD)
            page.press("#loginPass", "Enter")
            page.wait_for_url(inside + "*", timeout=60000)
            step("PubCast's sign-in returns to 2i", True, page.url)
            editor_ready(page)
            step("the same account and password sign in inside PubCast", True)
            step("the manuscript made on its own is there inside PubCast", FIRST in saved_text(page))
            step("inside PubCast the editor shows it", FIRST in page.locator("#soloTextarea").input_value())
            typed = type_and_save(page, SECOND)
            step("an edit saved inside PubCast is kept", SECOND.strip() in saved_text(page))
            step("inside PubCast, 2i Chat shows the line sent on its own (the same rooms)",
                 chat_round_trip(page, None, CHAT_LINE))
            app.close_window(browser, page)
            pubcast.terminate()
            pubcast.wait(60)
            pubcast = None
            wait(lambda: answers(ports["pubcast"]) is None, 30)

            # 5. On its own again: the edit made inside PubCast is there.
            app = App(ports, data, log)
            apps.append(app)
            browser, page = app.page(pw, twoi)
            sign_in(page, setup=False)
            editor_ready(page)
            both = saved_text(page)
            step("on its own again, the edit made inside PubCast is there", FIRST in both and SECOND.strip() in both)
            app.close_window(browser, page)
            wait(lambda: answers(ports["twoi"]) is None, 15)

            # 6. Packages missing: the offline editor, with the reason, and no network.
            blocker = work / "python_without_packages.py"
            blocker.write_text("import runpy, sys\nsys.modules['uvicorn'] = None\nsys.argv = sys.argv[1:]\n"
                               "runpy.run_path(sys.argv[0], run_name='__main__')\n", encoding="utf-8")
            wrapper = work / ("python-no-packages.cmd" if os.name == "nt" else "python-no-packages")
            if os.name == "nt":
                wrapper.write_text(f'@"{sys.executable}" "{blocker}" %*\n', encoding="utf-8")
            else:
                wrapper.write_text(f'#!/bin/sh\nif [ "$1" = "-c" ]; then exec "{sys.executable}" "$@"; fi\n'
                                   f'exec "{sys.executable}" "{blocker}" "$@"\n', encoding="utf-8")
                wrapper.chmod(0o755)
            app = App(ports, data, log, env={"PUBCAST_PYTHON": str(wrapper)})
            apps.append(app)
            browser, page = app.page(pw, "file:")
            step("without 2i's packages the app opens its own offline editor", page.url.startswith("file:"), page.url)
            step("the offline window refuses the internet", network_refused(page, "https://example.com/"))
            step("no host is left running", answers(ports["twoi"]) is None)
            app.close_window(browser, page)
            text = log.read_text(encoding="utf-8", errors="replace")
            step("the app says why it opened offline", "2i could not open with sign-in" in text
                 and "requirements-2i.txt" in text)
    except Exception as error:  # report and stop; the steps above say how far it got
        step("probe finished", False, f"{type(error).__name__}: {error}")
    finally:
        # Nothing is left running: a window left open holds the app's one-window lock for the next run.
        for app in apps:
            app.kill()
        if pubcast and pubcast.poll() is None:
            pubcast.terminate()
    failed = [name for name, ok, _ in results if not ok]
    print(json.dumps({"passed": len(results) - len(failed), "failed": failed, "work_folder": str(work)}, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
