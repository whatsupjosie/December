"""One open device, separate PCM gates for each confirmed recording interval."""
from modules import production_clock
import asyncio
import secrets
import time

from . import child_lifetime


class ArmedMicrophone:
    def __init__(self, source, proc):
        self.source = source
        self.proc = proc
        self.ready = asyncio.Event()
        self.last = 0
        self.writer = None
        self.pending = None
        self.started = None
        self.first_sample = None
        self.failed = False
        self.closing = False
        self.reader = asyncio.create_task(self._pump())

    async def _pump(self):
        try:
            while True:
                # 10 ms of signed 16-bit 48 kHz stereo. Never queue while
                # waiting for confirmation or between recording intervals.
                block = await asyncio.wait_for(self.proc.stdout.readexactly(1920), 8)
                self.last = time.monotonic()
                self.ready.set()
                if self.started is not None and self.first_sample is None:
                    self.first_sample = max(self.started, production_clock.media_time() - 0.010)
                if self.writer is not None:
                    self.writer.write(block)
                    await asyncio.wait_for(self.writer.drain(), 3)
                elif self.pending is not None:
                    if len(self.pending) >= 192000 * 10:
                        raise BufferError("Microphone encoder did not start")
                    self.pending.extend(block)
        except (OSError, asyncio.IncompleteReadError, asyncio.TimeoutError, BufferError):
            self.failed = not self.closing
        finally:
            self.ready.set()
            self.detach()
            if self.proc.returncode is None:
                try:
                    self.proc.kill()
                except ProcessLookupError:
                    pass
            # A full stdout transport can hold Process.wait open even after kill.
            while await self.proc.stdout.read(65536):
                pass
            await self.proc.wait()

    def fresh(self):
        return not self.failed and not self.reader.done() and time.monotonic() - self.last < 0.5

    def begin(self):
        self.first_sample = None
        self.pending = bytearray()
        self.started = production_clock.media_time()

    def attach(self, cp):
        cp.feed = self
        cp.piece_started_at = self.started or cp.piece_started_at
        self.writer = cp.proc.stdin
        if self.failed or self.pending is None:
            self.detach()
            return
        self.writer.write(self.pending)
        self.pending = None

    def detach(self):
        self.started = None
        self.pending = None
        if self.writer is not None:
            self.writer.close()
            self.writer = None

    async def close(self):
        self.closing = True
        self.detach()
        if self.proc.returncode is None:
            try:
                self.proc.kill()
            except ProcessLookupError:
                pass
        await asyncio.shield(self.reader)

    def describe(self):
        return self.source.describe()

    def ffmpeg_args(self):
        return ["-nostdin", "-thread_queue_size", "512", "-f", "s16le", "-ar", "48000", "-ac", "2",
                "-probesize", "32", "-i", "pipe:0"]


class MicrophoneArms:
    def __init__(self):
        self.arms = {}
        self.generation = 0

    async def arm(self, actor, source, binary):
        generation = self.generation
        await self.release(actor)
        proc = await asyncio.create_subprocess_exec(
            binary, "-nostdin", "-v", "error",
            *(["-fragment_size", "1920"] if source.kind == "pulse" else []), *source.ffmpeg_args(),
            "-vn", "-ar", "48000", "-ac", "2", "-f", "s16le", "-flush_packets", "1", "pipe:1",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            **child_lifetime.spawn_kwargs())
        child_lifetime.adopt(proc.pid)
        feed = ArmedMicrophone(source, proc)
        token = secrets.token_urlsafe(24)
        expiry = asyncio.get_running_loop().call_later(60, lambda: asyncio.create_task(self.release(actor, token)))
        if actor in self.arms or generation != self.generation:
            expiry.cancel()
            await feed.close()
            raise ValueError("Microphone already being armed")
        self.arms[actor] = token, feed, expiry
        try:
            await asyncio.wait_for(feed.ready.wait(), 10)
            self.check(actor, token, source)
            return token
        except BaseException:
            await self.release(actor, token)
            raise

    def check(self, actor, token, source):
        row = self.arms.get(actor)
        if not row or row[0] != token or row[1].source != source or not row[1].fresh():
            raise ValueError("Microphone unavailable or expired. Check the device and start again.")
        return row[1]

    def claim(self, actor):
        _, feed, expiry = self.arms.pop(actor)
        expiry.cancel()
        feed.begin()
        return feed

    async def release(self, actor, token=None):
        row = self.arms.get(actor)
        if row and (token is None or token == row[0]):
            self.arms.pop(actor)
            row[2].cancel()
            await row[1].close()

    async def shutdown(self):
        self.generation += 1
        await asyncio.gather(*(self.release(actor) for actor in list(self.arms)))
