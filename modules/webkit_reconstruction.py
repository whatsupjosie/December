"""Optional Linux WebKitGTK backend for the existing offline Studio renderer."""
import asyncio
import secrets
import subprocess
import sys
from pathlib import Path

WINDOW = Path(__file__).parent / "render_host" / "webkit_window.py"


def capabilities():
    try:
        from aiohttp import web
        subprocess.run([sys.executable, str(WINDOW)], timeout=6, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (ImportError, OSError, subprocess.SubprocessError):
        return {"available": False, "reason": "WebKitGTK requires GTK3, WebKit2GTK 4.1, aiohttp and a running display."}
    return {"available": True, "source": "WebKitGTK", "backend": "webkitgtk"}


class WebKitRenderer:
    def __init__(self):
        self.runner = self.process = None
        self.commands = asyncio.Queue(1)
        self.results = asyncio.Queue(1)

    async def start(self):
        from aiohttp import web
        from .reconstruction import HOST_DIR, _serve_path, _content_type
        token = secrets.token_urlsafe(32)

        async def exchange(request):
            if request.host != address or request.headers.get("Origin") != origin:
                raise web.HTTPForbidden()
            await self.results.put(await request.json())
            return web.json_response(await self.commands.get())

        async def assets(request):
            if request.host != address:
                raise web.HTTPForbidden()
            path = _serve_path(request.path)
            if not path:
                raise web.HTTPNotFound()
            if path == HOST_DIR / "reconstruct.html":
                page = path.read_text(encoding="utf8").replace(
                    "</body>", '<script src="/__render__/webkit_worker.js"></script></body>')
                return web.Response(text=page, content_type="text/html", headers={
                    "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                    "style-src 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self' blob: data:; frame-ancestors 'none'",
                    "Cache-Control": "no-store"})
            if path.suffix.lower() not in {".js", ".mjs", ".glb", ".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif"}:
                raise web.HTTPNotFound()
            return web.FileResponse(path, headers={"Content-Type": _content_type(path)})

        app = web.Application(client_max_size=128*1024*1024)
        app.router.add_post("/worker/" + token, exchange)
        app.router.add_get("/{asset:.*}", assets)
        self.runner = web.AppRunner(app, access_log=None, shutdown_timeout=1)
        await self.runner.setup()
        await web.TCPSite(self.runner, "127.0.0.1", 0).start()
        address = "127.0.0.1:" + str(self.runner.addresses[0][1])
        origin = "http://" + address
        self.process = await asyncio.create_subprocess_exec(
            sys.executable, str(WINDOW), "--worker", stdin=asyncio.subprocess.PIPE)
        self.process.stdin.write((origin + "/__render__/reconstruct.html#" + token + "\n").encode())
        await self.process.stdin.drain()
        self.process.stdin.close()
        return await self.receive()

    async def receive(self):
        from .reconstruction import ReconstructionError
        for _ in range(120):
            if self.process.returncode is not None:
                raise ReconstructionError("WebKitGTK exited during rendering.")
            try:
                reply = await asyncio.wait_for(self.results.get(), 1)
            except asyncio.TimeoutError:
                continue
            if "error" in reply:
                raise ReconstructionError(reply["error"])
            return reply
        raise ReconstructionError("WebKitGTK did not return a frame batch within 120 seconds.")

    async def send(self, **command):
        await self.commands.put(command)
        return (await self.receive())["value"]

    async def close(self):
        if self.process and self.process.returncode is None:
            self.process.kill()
            await self.process.wait()
        if self.runner:
            await self.runner.cleanup()
