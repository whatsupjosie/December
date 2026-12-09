"""Controlled mode error interleaving. No encoder, renderer or media is started."""
import asyncio
import json
from pathlib import Path
from unittest.mock import patch

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.production_routes import create_production_router
from modules.recording import create_recording_service

ROOT = Path('/workspace/scratch/7b1ba44565f8/day-audit-evidence/capture')


async def run():
    entered, release = asyncio.Event(), asyncio.Event()

    class Engine:
        available = True

        def __init__(self):
            self.live = set()
            self.stops = []

        async def start(self, key, sources, profile, folder):
            if key.endswith('~bad'):
                raise OSError('fixture: first sound source failed to open')
            entered.set()
            await release.wait()
            self.live.add(key)
            return [folder / 'sound_late.wav']

        def is_capturing(self, key):
            return key in self.live

        def startup_failures(self, key):
            return []

        def report(self, key):
            return []

        async def stop(self, key):
            self.stops.append(key)
            self.live.discard(key)
            return []

    engine = Engine()
    cameras = CameraManager()
    for name in ['bad', 'late']:
        cameras.register(CameraSource(
            source_id=name, name=name, location='pubworld', description='controlled process boundary',
            transport=CameraTransport.RTSP, endpoint='rtsp://unused/' + name, audio_enabled=True))
    service = create_recording_service(ROOT / 'review-mode-source-failure', cameras)
    session = service.start_session(
        'source_failure', ['bad', 'late'], profile_id='broadcast_mp4', operator='fixture',
        countdown_seconds=0, mode='data_only', record_data=True)
    with patch('modules.capture.FFmpegCaptureEngine', return_value=engine):
        router = create_production_router(cameras, service, None)
    await router.begin_take(session)
    await entered.wait()
    await router.end_take(session.session_id)
    before = {'session_state': session.state.value, 'active_keys': sorted(engine.live),
              'stop_calls': list(engine.stops)}
    release.set()
    for _ in range(6):
        await asyncio.sleep(0)
    after = {'session_state': session.state.value, 'active_keys': sorted(engine.live),
             'stop_calls': list(engine.stops)}
    await router.shutdown_captures()
    shutdown = {'active_keys': sorted(engine.live), 'stop_calls': list(engine.stops)}
    output = {'scope': 'controlled process boundary; no FFmpeg or media started',
              'before_late_start_returns': before, 'after_late_start_returns': after,
              'after_router_shutdown': shutdown}
    for key in list(engine.live):
        await engine.stop(key)
    (ROOT / 'review-mode-start-failure.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output, indent=2))


asyncio.run(run())
