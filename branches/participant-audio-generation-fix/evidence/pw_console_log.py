"""pytest plugin (outside the repo): log every browser console message, page error and crash.

Load with: PYTHONPATH=/home/claude/scripts pytest -p pw_console_log ...
Writes to $PW_CONSOLE_LOG. Observes only; changes nothing the tests do.
"""
import os
import time

from playwright.sync_api._generated import BrowserContext

LOG = os.environ.get("PW_CONSOLE_LOG", "/tmp/pw_console.log")
_START = time.monotonic()
_original_new_page = BrowserContext.new_page


def _write(line):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{time.monotonic() - _START:8.2f} {line}\n")


def _new_page(self, *args, **kwargs):
    page = _original_new_page(self, *args, **kwargs)
    tag = "page" + str(id(page))[-4:]

    def where():
        try:
            return page.url.split("/static/")[-1][:40]
        except Exception:
            return "?"

    page.on("console", lambda m: _write(f"{tag} {where()} console.{m.type}: {m.text}"))
    page.on("pageerror", lambda e: _write(f"{tag} {where()} PAGEERROR: {e}"))
    page.on("crash", lambda *_: _write(f"{tag} {where()} CRASH"))
    return page


BrowserContext.new_page = _new_page


def pytest_runtest_setup(item):
    _write("=== START " + item.nodeid)


def pytest_runtest_logreport(report):
    if report.when == "call":
        _write(f"=== END {report.nodeid}: {report.outcome}")


# Watch-only: log each capture chunk handed to the save queue, the queue after it,
# and the time between completed saves. Wraps PubCast25DCapture.create and calls the
# original unchanged. Enabled only when PW_CAPTURE_WATCH=1.
CAPTURE_WATCH = r"""(()=>{let api;Object.defineProperty(window,'PubCast25DCapture',{configurable:true,
 get(){return api;},
 set(v){const create=v.create;v.create=function(opts){
   const tag=String(opts&&opts.id||'?').slice(0,6),t0=performance.now();let last=t0;const prog=opts.onProgress||(()=>{});
   opts=Object.assign({},opts,{onProgress:p=>{const now=performance.now();
     console.log('[capture '+tag+'] saved chunk '+p.chunks+' pendingBytes='+p.pendingBytes+' gapSinceLastSave='+(now-last).toFixed(0)+'ms');last=now;prog(p);}});
   const w=create.call(this,opts),push=w.push;
   w.push=(blob,ms)=>{push(blob,ms);const s=w.status();
     console.log('[capture '+tag+'] push '+(blob&&blob.size||0)+'B at '+(performance.now()-t0).toFixed(0)+'ms pendingChunks='+s.pendingChunks+' pendingBytes='+s.pendingBytes+(s.error?' STOPPED: '+s.error.message:''));};
   return w;};api=v;}});})();"""

if os.environ.get("PW_CAPTURE_WATCH") == "1":
    _plain_new_page = BrowserContext.new_page

    def _watched_new_page(self, *args, **kwargs):
        if not getattr(self, "_capture_watch", False):
            self.add_init_script(CAPTURE_WATCH)
            self._capture_watch = True
        return _plain_new_page(self, *args, **kwargs)

    BrowserContext.new_page = _watched_new_page
