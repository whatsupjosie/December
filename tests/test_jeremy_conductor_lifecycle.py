"""Construction checks for one conductor owner, committed ingress and shutdown.

Real schedulers, FastAPI lifespans, hub receipts and SQLite are exercised here.
Adapters below are explicit local test doubles; no character-model quality is
being measured. Written by GPT-6 Astra Pro (AI, OpenAI), 2026-12-17.
"""
import asyncio
import sqlite3
import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from modules.hub import Hub
from modules.jeremy_cases import JeremyCases
from modules.room_conductor import (
    AIReflection, AIResponseState, ConversationContribution, ConversationPriority,
    RoomConductor, RoomConductorConfig,
)
from modules.universal_memory_system import UniversalMemorySystem
from thinking_context import CharacterProfile, attach_conductor, mount


class HostAdapter:
    """No model or cast: only the standalone integration's documented adapter."""

    async def get_recent_history(self, room, limit=12):
        return []

    async def nudge(self, room_id, hint):
        return False


def make_conductor(tmp_path, **config):
    adapter = HostAdapter()
    return RoomConductor(
        UniversalMemorySystem(data_dir=tmp_path), adapter, adapter,
        config=RoomConductorConfig(poll_interval=3600, **config),
    )


def test_attached_handle_uses_one_owner_from_first_start_through_reentry(tmp_path):
    async def run():
        conductor = make_conductor(tmp_path)

        @asynccontextmanager
        async def lifespan(app):
            tc = attach_conductor(app, conductor)
            await asyncio.gather(*(tc.watch_room("studio") for _ in range(8)))
            try:
                yield
            finally:
                await conductor.shutdown()

        app = FastAPI(lifespan=lifespan)
        original_lifespan = app.router.lifespan_context
        first_handle = None
        for _ in range(3):
            async with app.router.lifespan_context(app):
                tc = app.state.thinking_context
                first_handle = first_handle or tc
                assert tc is first_handle
                assert tc.conductor is conductor
                assert tc.memory is conductor.memory
                assert app.router.lifespan_context is original_lifespan
                watchers = [t for t in asyncio.all_tasks()
                            if t.get_name() == "jeremy:studio" and not t.done()]
                assert len(watchers) == 1
                assert watchers[0] is conductor._rooms["studio"].watcher_task
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                             base_url="http://test") as client:
                    response = await client.get("/thinking-context/status")
                assert response.status_code == 200
                status = response.json()
                assert status["lifecycle_owner"] == "host"
                assert status["jeremy"]["rooms_watched"] == 1
                assert "recent_decisions" not in status["jeremy"]
                assert "rules_by_room" not in status["jeremy"]
            assert all(t.done() for t in watchers)
            assert conductor.get_stats()["rooms_watched"] == 0
        assert sum(getattr(r, "path", "") == "/thinking-context/status"
                   for r in app.routes) == 1

    asyncio.run(run())


def test_standalone_mount_still_restores_memory_and_cleans_up_on_host_failure(tmp_path):
    async def run():
        @asynccontextmanager
        async def lifespan(app):
            yield

        app = FastAPI(lifespan=lifespan)
        snapshot = tmp_path / "standalone.json"
        mount(app, HostAdapter(), characters=[CharacterProfile("nova", "Nova")],
              snapshot_path=str(snapshot), startup_rooms=["studio"], poll_interval=3600)
        with pytest.raises(RuntimeError, match="host failed"):
            async with app.router.lifespan_context(app):
                tc = app.state.thinking_context
                task = tc.conductor._rooms["studio"].watcher_task
                assert tc.stats()["lifecycle_owner"] == "thinking_context"
                await tc.on_message("studio", "nova", "Keep these exact words.")
                raise RuntimeError("host failed")
        assert task.done()
        assert app.state.thinking_context is None
        assert snapshot.is_file()
        async with app.router.lifespan_context(app):
            restored = app.state.thinking_context
            assert restored is not tc
            assert [m.content for m in restored.memory._banks["nova"].recent()] == [
                "Keep these exact words."]
        assert app.state.thinking_context is None

    asyncio.run(run())


def test_standalone_startup_failure_releases_its_watcher(tmp_path):
    async def run():
        seen = []

        @asynccontextmanager
        async def failing_lifespan(app):
            seen.append(app.state.thinking_context.conductor._rooms["studio"].watcher_task)
            raise RuntimeError("startup failed")
            yield  # Makes this a lifespan context manager; startup never reaches yield.

        app = FastAPI(lifespan=failing_lifespan)
        mount(app, HostAdapter(), snapshot_path=str(tmp_path / "failed-startup.json"),
              startup_rooms=["studio"], poll_interval=3600)
        with pytest.raises(RuntimeError, match="startup failed"):
            async with app.router.lifespan_context(app):
                pytest.fail("the failing host must not yield")
        assert seen and seen[0].done()
        assert app.state.thinking_context is None

    asyncio.run(run())


def test_a_host_cannot_silently_install_two_lifecycle_owners(tmp_path):
    app = FastAPI()
    conductor = make_conductor(tmp_path)
    mount(app, HostAdapter(), snapshot_path=str(tmp_path / "standalone.json"))
    with pytest.raises(RuntimeError, match="standalone lifecycle"):
        attach_conductor(app, conductor)
    with pytest.raises(RuntimeError, match="one lifecycle owner"):
        mount(app, HostAdapter())

    app = FastAPI()
    handle = attach_conductor(app, conductor)
    assert attach_conductor(app, conductor) is handle
    with pytest.raises(RuntimeError, match="different ThinkingContext conductor"):
        attach_conductor(app, make_conductor(tmp_path))
    with pytest.raises(RuntimeError, match="one lifecycle owner"):
        mount(app, HostAdapter())


def test_committed_hub_ids_suppress_repeat_delivery_without_losing_equal_text(tmp_path):
    async def run():
        hub = Hub(tmp_path)
        conductor = make_conductor(tmp_path)
        bank = conductor.memory.get_or_create_bank("nova")
        await conductor.watch_room("studio")
        deliveries = []

        async def ingest(payload):
            deliveries.append(await conductor.on_message(
                payload["room"], payload["user_id"], payload["text"],
                message_id=payload["message_id"]))

        hub.on_chat_callback = ingest
        client_id = str(uuid.uuid4())
        first = await hub.post_chat_message("studio", "nova", "The same exact words.", client_id)
        retry = await hub.post_chat_message("studio", "nova", "The same exact words.", client_id)
        assert retry["duplicate"] and retry["message_id"] == first["message_id"]
        assert deliveries == [True]  # Real durable hub retry did not invoke callbacks again.
        await asyncio.gather(*(ingest(first) for _ in range(8)))
        assert deliveries == [True] + [False] * 8
        second = await hub.post_chat_message("studio", "nova", "The same exact words.",
                                             str(uuid.uuid4()))
        assert first["message_id"] != second["message_id"]
        assert conductor.get_scene_state("studio")["speaker_counts"] == {"nova": 2}
        assert [m.content for m in bank.recent()] == ["The same exact words."] * 2
        with sqlite3.connect(tmp_path / "memory" / "pubcast_memory.db") as db:
            assert db.execute("SELECT COUNT(*) FROM memory_events WHERE user_id = 'nova'").fetchone()[0] == 2
        assert conductor.get_stats()["ingress"]["duplicate_deliveries"] == 8
        await conductor.shutdown()

        # The app singleton retains its recent receipts across a lifespan re-entry.
        await conductor.watch_room("studio")
        assert not await conductor.on_message("studio", "nova", first["text"],
                                              message_id=first["message_id"])
        # Old standalone callers supply no IDs; legitimate repeated words still enter.
        assert await conductor.on_message("studio", "nova", "Unkeyed words.")
        assert await conductor.on_message("studio", "nova", "Unkeyed words.")
        assert conductor.get_scene_state("studio")["speaker_counts"] == {"nova": 2}
        await conductor.shutdown()

    asyncio.run(run())


def test_ingress_receipts_are_scoped_bounded_and_not_a_durable_guarantee(tmp_path):
    async def run():
        conductor = make_conductor(tmp_path, recent_message_id_limit=2)
        for room in ("studio", "green_room"):
            await conductor.watch_room(room)
            assert await conductor.on_message(room, "person", "same", message_id="a")
        assert not await conductor.on_message("studio", "person", "same", message_id="a")
        assert await conductor.on_message("studio", "person", "same", message_id="b")
        assert conductor.get_stats()["ingress"]["recent_message_ids"] == 2
        # An evicted ID is no longer covered. Durable retry rejection belongs to Hub.
        assert await conductor.on_message("studio", "person", "same", message_id="a")
        await conductor.shutdown()

    asyncio.run(run())


def test_shutdown_awaits_an_owned_character_turn_and_reentry_can_schedule_again(tmp_path):
    async def run():
        started, finalized = asyncio.Event(), asyncio.Event()

        class BlockingAdapter:
            async def complete(self, **kwargs):
                started.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    finalized.set()

        conductor = make_conductor(tmp_path)
        conductor.memory.get_or_create_bank("nova")
        conductor._adapters = {"nova": BlockingAdapter()}
        await conductor.watch_room("studio")
        watcher = conductor._rooms["studio"].watcher_task
        turn = conductor.schedule_conversation_turn(
            "I am wondering whether the new lighting equipment will be ready for the show tomorrow",
            {"room_id": "studio", "user_id": "person"})
        await asyncio.wait_for(started.wait(), timeout=1)
        await conductor.shutdown()
        assert watcher.done() and turn.done() and finalized.is_set()
        assert not conductor._tasks and not conductor._reflecting
        assert not conductor._pending_shares and not conductor.orchestrator._queue
        await conductor.watch_room("studio")
        assert not conductor._rooms["studio"].watcher_task.done()
        new_turn = conductor.schedule_conversation_turn("A short line.", {"room_id": "studio"})
        result = await new_turn
        assert result["reflections_facilitated"] == 0
        await conductor.shutdown()

    asyncio.run(run())


def test_watch_room_rearms_a_stopped_watcher_without_resetting_its_scene(tmp_path):
    async def run():
        conductor = make_conductor(tmp_path)
        await conductor.watch_room("studio")
        await conductor.on_message("studio", "person", "A real room line.", message_id="a")
        scene = conductor._rooms["studio"]
        stopped = scene.watcher_task
        stopped.cancel()
        await asyncio.gather(stopped, return_exceptions=True)
        await asyncio.gather(*(conductor.watch_room("studio") for _ in range(8)))
        assert conductor._rooms["studio"] is scene
        assert scene.watcher_task is not stopped and not scene.watcher_task.done()
        assert scene.speaker_counts == {"person": 1}
        assert len([t for t in asyncio.all_tasks()
                    if t.get_name() == "jeremy:studio" and not t.done()]) == 1
        await conductor.shutdown()

    asyncio.run(run())


def test_shutdown_interrupts_queued_invitations_without_scoring_failure_or_replaying(tmp_path):
    async def run():
        conductor = make_conductor(tmp_path)
        requests = []

        async def request_turn(*args, **kwargs):
            requests.append((args, kwargs))
            return {"state": "completed"}

        config = SimpleNamespace(rooms=["studio"], provider="ollama", settings={}, auto_reply=True)
        conductor._bm = SimpleNamespace(
            _sessions={"nova": SimpleNamespace(config=config, busy=False)},
            _background_bursts={}, request_turn=request_turn,
        )
        cases = JeremyCases(tmp_path / "cases.db")
        conductor.set_case_memory(cases)
        await conductor.watch_room("studio")
        busy = ConversationContribution("current", "other", "current speaker",
                                        ConversationPriority.USER_DIRECTED, 1.0, estimated_duration=30)
        assert (await conductor.orchestrator.request_speaking_slot(busy))[0]
        reflection = AIReflection("reflection", "nova", "fixture topic", "fixture invitation",
                                  "The character's private thought", room_id="studio")
        assert await conductor.offer_reflection_share(reflection)
        assert conductor._ai_states["nova"] is AIResponseState.WAITING_FOR_OPENING
        await conductor.shutdown()
        assert reflection.share_outcome == "interrupted"
        assert conductor._ai_states["nova"] is AIResponseState.THINKING
        assert not conductor._pending_shares and not conductor.orchestrator._queue
        assert cases.situations() == []  # An interrupted invitation is not a character's refusal.
        await conductor.watch_room("studio")
        await conductor._drain_queue()
        assert requests == []
        await conductor.shutdown()

    asyncio.run(run())
