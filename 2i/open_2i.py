"""Open 2i: inside PubCast when PubCast is running, on its own when it is not.

The same editor files serve both. At startup this checks for PubCast on this computer:
- PubCast is running: 2i opens inside it, at PubCast's own /2i, with PubCast's sign-in,
  manuscripts and settings. Nothing else starts.
- PubCast is not running: 2i runs its own small host (2i/standalone_host.py) with the
  same sign-in and the same manuscript store PubCast uses, so one account works in both.
- The host's Python packages are missing, or --offline was given: the offline editor,
  served from this file with the standard library only, with no sign-in.
"""
from __future__ import annotations

import argparse
import mimetypes
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

APP = Path(__file__).resolve().parent
STATIC = APP.parent / "static"
STATIC_FILES = frozenset({
    "2i_studio_bridge.js",
    "ai_choice_help.js",
    "foresight_files.js",
    "production_notes.js",
    "program_audio_runtime.js",
    "reach_auth.js",
    "speech_client.js",
    "world/rooms/dressing_typewriter_sitting.png",
    # The interactive typewriter the studio desk embeds (2i-assets/studio-desk.js)
    # and everything that page loads.
    "typewriter_console.html",
    "console_hotspot_renderer.css",
    "console_hotspot_renderer.js",
    "studio_console_hotspots.js",
    "typewriter_console_demo.js",
    "typewriter_console_hotspot_manifest.json",
    "typewriter_keys.webp",
    "typewriter_sound.js",
    # The "2i Hand" handwriting font (2i-assets/studio-desk.css) and production notes.
    "fonts/caveat-latin-700-normal.woff2",
})


class TwoiHandler(SimpleHTTPRequestHandler):
    # Fixed types, so a Windows registry entry for an extension cannot change what the browser is told.
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript", ".wasm": "application/wasm",
        ".css": "text/css", ".json": "application/json", ".webp": "image/webp", ".woff2": "font/woff2",
    }

    def send_head(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return None

        path = unquote(urlsplit(self.path).path)
        if path == "/standalone":
            root, name = APP, "writers-room-v22.html"
        elif path == "/typewriter-console":
            # The same address main.py serves, so the desk's iframe works offline too.
            root, name = STATIC, "typewriter_console.html"
        elif path.startswith("/2i-assets/"):
            root, name = APP / "2i-assets", path.removeprefix("/2i-assets/")
        elif path.startswith("/static/") and path.removeprefix("/static/") in STATIC_FILES:
            root, name = STATIC, path.removeprefix("/static/")
        else:
            self.send_error(404)
            return None

        try:
            asset = (root / name).resolve()
            if not asset.is_relative_to(root.resolve()) or not asset.is_file():
                self.send_error(404)
                return None
            data = asset.open("rb")
        except (OSError, ValueError):
            self.send_error(404)
            return None

        self.send_response(200)
        content_type = self.extensions_map.get(asset.suffix) or mimetypes.guess_type(asset.name)[0]
        self.send_header("Content-Type", content_type or "application/octet-stream")
        self.send_header("Content-Length", str(asset.stat().st_size))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        return data


# The check for a running PubCast is shared with PubPartner's launcher (modules/pubcast_presence.py), so the
# two agree on what counts as PubCast and never take each other's own host for it.
if str(APP.parent) not in sys.path:
    sys.path.insert(0, str(APP.parent))
from modules.pubcast_presence import PUBCAST_PORT, pubcast_running  # noqa: E402


def _open_when_ready(url: str, probe: str, deadline: float = 30.0) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    stop = time.monotonic() + deadline
    while time.monotonic() < stop:
        try:
            with opener.open(probe, timeout=1):
                break
        except OSError:
            time.sleep(0.2)
    webbrowser.open(url)


def _stop_when_stdin_closes(server) -> None:
    """The desktop app holds this process's standard input open; when the app goes, so does 2i, cleanly.

    A clean stop matters: the account database and manuscript store finish their writes, and the
    data folder lock is let go, before the process ends.
    """
    try:
        while sys.stdin.buffer.read(4096):
            pass
    except (OSError, ValueError):
        pass
    server.should_exit = True


def _bind(port: int) -> socket.socket:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if os.name == "nt":
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        listener.bind(("127.0.0.1", port))
    except OSError:
        listener.close()
        raise
    return listener


def _account_host(listener: socket.socket, data_dir: Path):
    """Build the standalone host, or return the reason it can't run here."""
    for folder in (str(APP), str(APP.parent)):  # 2i/ for standalone_host, the root for modules/
        if folder not in sys.path:
            sys.path.insert(0, folder)
    try:
        import uvicorn
        import standalone_host
        standalone_host.configure_environment(data_dir)
        app = standalone_host.create_app(data_dir, listener.getsockname()[1], STATIC_FILES,
                                         TwoiHandler.extensions_map)
    except ImportError as error:
        return None, f"the account host needs Python packages that are not installed ({error.name or error})"
    return (uvicorn, app), None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=28742, help="port for 2i on its own (default 28742)")
    parser.add_argument("--pubcast-port", type=int, default=PUBCAST_PORT,
                        help="where to look for a running PubCast (default 8000, run_reach.py's port)")
    parser.add_argument("--data-dir", type=Path, default=None,
                        help="the PubCast data folder whose accounts and manuscripts 2i uses on its own "
                             "(default: reach_userdata beside the 2i folder, the folder run_reach.py uses)")
    parser.add_argument("--offline", action="store_true",
                        help="open the offline editor with no sign-in, even if accounts are available")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--account-only", action="store_true",
                        help="used by the 2i desktop app (tools/desktop-2i): if 2i can't run with sign-in, "
                             "stop with exit code 3 and the reason instead of opening the offline editor "
                             "(the app carries its own offline copy)")
    parser.add_argument("--exit-with-stdin", action="store_true",
                        help="used by the 2i desktop app: close 2i cleanly when standard input closes, "
                             "which happens when the app's window closes or the app stops for any reason")
    options = parser.parse_args()
    if options.offline and options.account_only:
        parser.error("--offline and --account-only ask for opposite things")

    if not options.offline and pubcast_running(options.pubcast_port):
        url = f"http://127.0.0.1:{options.pubcast_port}/2i"
        print(f"PubCast is running, so 2i is opening inside it: {url}", flush=True)
        print("Your PubCast sign-in and manuscripts are used. This window can be closed.", flush=True)
        if not options.no_browser:
            webbrowser.open(url)
        return 0

    try:
        listener = _bind(options.port)
    except OSError as error:
        parser.exit(1, f"Could not start 2i on port {options.port}: {error}\n"
                       f"If 2i is already open, use that window. Otherwise start with --port 28743.\n")

    if not options.offline:
        data_dir = (options.data_dir or Path(os.environ.get("PUBCAST_DATA_DIR") or APP.parent / "reach_userdata"))
        data_dir = data_dir.expanduser().resolve()
        host, reason = _account_host(listener, data_dir)
        if host:
            uvicorn, app = host
            # One running program per data folder, as PubCast and PubPartner already do
            # (modules/data_folder_lock.py). PubCast started later on this folder stops with a
            # message naming 2i instead of writing the same accounts and manuscripts at once.
            from modules import data_folder_lock
            try:
                hold = data_folder_lock.acquire(data_dir, program="2i on its own (2i/open_2i.py)")
            except data_folder_lock.DataFolderBusyError as error:
                listener.close()
                parser.exit(1, f"{error}\nIf PubCast is open on another port, open 2i inside it at /2i, "
                               f"or start 2i with --pubcast-port and that port.\n")
            url = f"http://127.0.0.1:{options.port}/2i"
            print(f"2i is open at {url} (on its own; PubCast is not running).", flush=True)
            print(f"Accounts and manuscripts: {data_dir}", flush=True)
            print("Keep this window open while writing.", flush=True)
            if not options.no_browser:
                threading.Thread(target=_open_when_ready,
                                 args=(url, f"http://127.0.0.1:{options.port}/api/auth/status"),
                                 daemon=True).start()
            server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=options.port,
                                                   log_level="warning", reload=False))
            if options.exit_with_stdin:
                threading.Thread(target=_stop_when_stdin_closes, args=(server,), daemon=True).start()
            try:
                server.run(sockets=[listener])
            finally:
                hold.release()
            return 0 if server.started else 1
        if options.account_only:
            listener.close()
            print(f"2i could not open with sign-in: {reason}.", flush=True)
            print("To sign in on its own, install them with:  py -3 -m pip install -r 2i\\requirements-2i.txt",
                  flush=True)
            return 3
        print(f"2i is opening offline, with no sign-in: {reason}.", flush=True)
        print("To sign in on its own, install them with:  py -3 -m pip install -r 2i\\requirements-2i.txt", flush=True)

    listener.close()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", options.port), TwoiHandler)
    except OSError as error:
        parser.exit(1, f"Could not start 2i on port {options.port}: {error}\n")

    with server:
        url = f"http://127.0.0.1:{server.server_port}/standalone"
        print(f"2i is open at {url}. Keep this window open while writing.", flush=True)
        if not options.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
