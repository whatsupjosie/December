"""Regression checks for the performer's shared sender and shutdown boundary."""
import asyncio
import json
from types import SimpleNamespace

from modules.avatar_performer import PerformerStreamer


def frame(number):
    return SimpleNamespace(avatar_id="performer", timestamp=number,
                           motion_data={}, layer_info={})


def test_concurrent_frames_drain_the_reconnect_buffer_once_in_order():
    async def scenario():
        streamer = PerformerStreamer("ws://unused")
        await streamer.send_frame(frame(1))
        entered = asyncio.Event()
        release = asyncio.Event()
        sent = []

        class Socket:
            async def send(self, message):
                sent.append(json.loads(message)["timestamp"])
                entered.set()
                await release.wait()

        streamer._ws = Socket()
        streamer._connected = True
        first = asyncio.create_task(streamer.send_frame(frame(2)))
        await entered.wait()
        second = asyncio.create_task(streamer.send_frame(frame(3)))
        await asyncio.sleep(0)
        release.set()
        results = await asyncio.gather(first, second, return_exceptions=True)
        assert results == [None, None], results
        assert sent == [1, 2, 3], sent
        assert not streamer._buf

    asyncio.run(scenario())


def test_a_socket_connected_after_close_is_closed_instead_of_reviving_the_sender(monkeypatch):
    async def scenario():
        streamer = PerformerStreamer("ws://unused")
        entered = asyncio.Event()
        release = asyncio.Event()

        class Socket:
            closed = False

            async def close(self):
                self.closed = True

        socket = Socket()

        async def connect(_url):
            entered.set()
            await release.wait()
            return socket

        monkeypatch.setattr("modules.avatar_performer.websockets.connect", connect)
        connecting = asyncio.create_task(streamer.connect(max_attempts=1))
        await entered.wait()
        await streamer.close()
        release.set()
        result = await asyncio.gather(connecting, return_exceptions=True)
        assert isinstance(result[0], ConnectionError), result
        assert socket.closed
        assert not streamer._connected
        assert streamer._ws is None

    asyncio.run(scenario())


def test_a_late_send_failure_preserves_the_new_socket_and_the_buffered_frame():
    async def scenario():
        streamer = PerformerStreamer("ws://unused")
        started = asyncio.Event()
        fail = asyncio.Event()
        sent = []

        class OldSocket:
            async def send(self, message):
                started.set()
                await fail.wait()
                raise OSError("the old connection closed")

        class NewSocket:
            async def send(self, message):
                sent.append(json.loads(message)["timestamp"])

        streamer._ws = OldSocket()
        streamer._connected = True
        failed = asyncio.create_task(streamer.send_frame(frame(1)))
        await started.wait()
        streamer._ws = NewSocket()
        fail.set()
        await failed
        assert streamer.receipt_status() == "awaiting"
        assert streamer._reconnect_task is None
        await streamer.send_frame(frame(2))
        assert sent == [1, 2]

    asyncio.run(scenario())


def test_closed_sender_does_not_buffer_or_reconnect():
    async def scenario():
        streamer = PerformerStreamer("ws://unused")
        await streamer.close()
        await streamer.send_frame(frame(1))
        assert not streamer._buf
        assert streamer._reconnect_task is None

    asyncio.run(scenario())


def test_restarted_manager_rebinds_existing_performers_to_its_new_sender(monkeypatch):
    from modules.avatar_performer import AvatarPerformerManager

    class Socket:
        async def close(self):
            pass

    async def connect(_url):
        return Socket()

    monkeypatch.setattr("modules.avatar_performer.websockets.connect", connect)

    async def scenario():
        manager = AvatarPerformerManager("ws://fixture")
        assert await manager.start(max_attempts=1)
        old = manager._streamer
        performer = SimpleNamespace(streamer=old)
        manager._performers["fixture"] = performer
        await manager.stop()
        assert old._closed
        assert await manager.start(max_attempts=1)
        try:
            assert manager._streamer is not old
            assert performer.streamer is manager._streamer
            assert not performer.streamer._closed
        finally:
            await manager.stop()

    asyncio.run(scenario())
