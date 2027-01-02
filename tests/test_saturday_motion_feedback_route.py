"""Real mounted frame endpoint; its renderer-facing packet must still be sent."""
from tests.host_lifespan_helpers import run_isolated_host


def test_jeremy_reads_live_renderer_receipt_from_mounted_performance_route(tmp_path):
    run_isolated_host(r'''
import os
import socket
import time
from fastapi.testclient import TestClient

with socket.socket() as listener:
    listener.bind(('127.0.0.1', 0))
    port = listener.getsockname()[1]
os.environ['PUBCAST_RUST_CAMERA_CONTROL_URL'] = f'ws://127.0.0.1:{port}'
os.environ['PUBCAST_ENABLE_RUST_CAMERA_CONTROL'] = '1'
os.environ['PUBCAST_AUTO_START_RUST_RENDERER'] = '1'
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
os.environ['PUBCAST_MAX_AVATARS'] = '2'
import main
from modules.auth import create_access_token

owner = {'Authorization': 'Bearer ' + create_access_token({'sub': 'owner', 'role': 'owner'})}
crew = {'Authorization': 'Bearer ' + create_access_token({'sub': 'crew', 'role': 'mod'})}
context = '/api/jeremy/operating-context'
with TestClient(main.app) as client:
    runtime = main.app.state.rust_camera_runtime
    assert runtime.status()['renderer_process_owned'] is True
    pete = main.app.state.pete_enhanced
    assert pete.webrtc_bridge.get_status()['renderer_websocket_url'] == runtime.url
    assert pete.get_twin_engine_status()['rust_engine']['motion_probe']['acknowledged'] is True
    def motion():
        reply = client.get(context, headers=owner)
        assert reply.status_code == 200, reply.text
        return next(row for row in reply.json()['context']['systems'] if row['system'] == 'motion')

    def wait_for_receipt(state):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            row = motion()
            if row['facts'].get('renderer_receipt') == state:
                return row
            time.sleep(.02)
        raise AssertionError(row)

    def send_motion(timestamp, face=None, actor='receipt_actor'):
        result = client.post(f'/api/performance/avatar/{actor}/frame', headers=crew,
                             json={'joints': {'Pelvis': [0, 1.2, 0]}, 'timestamp': timestamp,
                                   'blendshapes': face or {}})
        assert result.status_code == 200, result.text

    assert client.get(context, headers=crew).status_code == 403
    manager = main.app.state.avatar_performer_manager
    deadline = time.monotonic() + 8
    while not manager._running and time.monotonic() < deadline:
        time.sleep(.05)
    assert manager._running
    assert motion()['facts'].get('renderer_receipt') == 'awaiting'
    send_motion(1.0, {'jawOpen': .5})
    row = wait_for_receipt('accepted')
    assert row['output_verified'] is None
    assert 'receipt_actor' not in str(row)

    selected = client.post('/api/switcher/select', headers=owner,
                           json={'program': 'rust_cam_1', 'preview': 'rust_cam_2'})
    assert selected.status_code == 200, selected.text
    rendered = client.get('/api/camera/rust-control/snapshot', headers=owner)
    assert rendered.status_code == 200, rendered.text
    frame = rendered.json()
    assert frame['frame_path_proven'] is True
    assert frame['frame']['instance_count'] > 0
    actor = next(a for a in frame['render']['avatars'] if a['avatar_id'] == 'receipt_actor')
    assert actor['blendshapes']['jawOpen'] == .5

    send_motion(1.5, actor='over_capacity')
    rejected = wait_for_receipt('rejected')
    assert 'over_capacity' not in str(rejected)
    assert 'Avatar capacity reached' not in str(rejected)
    wait_for_receipt('awaiting')
    client.portal.call(runtime.stop)
    wait_for_receipt('disconnected')
    client.portal.call(runtime.start)
    wait_for_receipt('awaiting')
    send_motion(2.0)
    wait_for_receipt('accepted')
with TestClient(main.app) as client:
    assert main.app.state.rust_camera_runtime.status()['renderer_process_owned'] is True
    assert main.app.state.pete_enhanced.get_twin_engine_status()['rust_engine']['motion_probe']['acknowledged'] is True
''', tmp_path, timeout=60)


def test_motion_feedback_tracks_real_retargeted_segments_and_not_idle(tmp_path):
    run_isolated_host(r'''
import asyncio
import json
import os
import socket
import time
from fastapi.testclient import TestClient
from websockets.asyncio.server import serve

# Use an actual local WebSocket receiver, not a mocked sender. This tests the
# wire boundary, not native renderer pixels.
with socket.socket() as listener:
    listener.bind(('127.0.0.1', 0))
    port = listener.getsockname()[1]
os.environ['PUBCAST_RUST_CAMERA_CONTROL_URL'] = f'ws://127.0.0.1:{port}'
os.environ['PUBCAST_ENABLE_RUST_CAMERA_CONTROL'] = '0'
os.environ['PUBCAST_AUTO_START_RUST_RENDERER'] = '0'
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
import main
from modules.auth import create_access_token
headers = {'Authorization': 'Bearer ' + create_access_token({'sub':'director','role':'mod'})}
viewer = {'Authorization': 'Bearer ' + create_access_token({'sub':'viewer','role':'viewer'})}
owner = {'Authorization': 'Bearer ' + create_access_token({'sub':'owner','role':'owner'})}
context = '/api/jeremy/operating-context'
received = []
async def receiver():
    async def receive(ws):
        async for text in ws:
            received.append(json.loads(text))
    return await serve(receive, '127.0.0.1', port)

route = '/api/performance/avatar/feedback_actor/frame'
full = {'joints': {'Pelvis':[0,.95,0], 'Spine_01':[0,1.03,0], 'Spine_02':[0,1.13,0], 'Spine_03':[0,1.23,0],
    'Neck_01':[0,1.35,0], 'Head':[0,1.49,0], 'Clavicle_L':[.15,1.23,0], 'Clavicle_R':[-.15,1.23,0],
    'UpperArm_L':[.4,1.23,0], 'LowerArm_L':[.4,1.48,0], 'Hand_L':[.4,1.57,0],
    'UpperArm_R':[-.4,1.23,0], 'LowerArm_R':[-.4,.98,0], 'Hand_R':[-.4,.89,0],
    'Thigh_L':[.1,.94,0], 'Calf_L':[.1,.5,0], 'Foot_L':[.1,.08,0], 'Toe_L':[.1,.08,.12],
    'Thigh_R':[-.1,.94,0], 'Calf_R':[-.1,.5,0], 'Foot_R':[-.1,.08,0], 'Toe_R':[-.1,.08,.12]},
    'timestamp':1000.0}
with TestClient(main.app) as client:
    server = client.portal.call(receiver)
    try:
        manager = main.app.state.avatar_performer_manager
        deadline = time.monotonic() + 8
        while not manager._running and time.monotonic() < deadline:
            time.sleep(.05)
        assert manager._running
        assert client.post(route, json=full).status_code == 401
        assert client.post(route, json=full, headers=viewer).status_code == 403
        invalid_time = client.post(route, json={**full, 'timestamp': 'NaN'}, headers=headers)
        assert invalid_time.status_code == 409
        assert 'timestamp must be finite' in invalid_time.text
        result = client.post(route, json=full, headers=headers)
        assert result.status_code == 200, result.text
        feedback = result.json()['motion_feedback']
        assert feedback['status'] == 'complete'
        assert feedback['coverage'] == 1.0 and feedback['dropped_joints'] == []
        assert len(feedback['applied_joints']) == 19
        assert feedback['compensation_hints'] == []

        partial = {'joints': dict(full['joints']), 'timestamp':1001.0}
        partial['joints'].pop('LowerArm_L')
        partial['joints'].pop('Calf_R')
        partial['joints']['Hand_R'] = partial['joints']['LowerArm_R'] # zero-length segment
        partial['joints']['Head'] = [0,1.49,0,.01] # too little confidence
        response = client.post(route, json=partial, headers=headers)
        assert response.status_code == 200, response.text
        feedback = response.json()['motion_feedback']
        assert feedback['status'] == 'partial'
        assert feedback['coverage'] == 13 / 19
        assert feedback['dropped_joints'] == ['Calf_R','Hand_L','Hand_R','Head','LowerArm_L','Thigh_R']
        assert feedback['reasons']['Hand_R'] == 'degenerate_segment'
        assert feedback['reasons']['Head'] == 'low_confidence'
        assert feedback['reasons']['LowerArm_L'] == 'missing_landmark'
        assert feedback['compensation_hints'] == ['use_primary_body_intent_only']
        assert 'compatibility_score' not in feedback # no anatomical/rig assessment was made

        face = client.post(route, json={'joints':{},'blendshapes':{'jawOpen':.5},'timestamp':1002.0}, headers=headers)
        assert face.status_code == 200, face.text
        assert face.json()['motion_feedback']['status'] == 'no_body_measurement'
        assert face.json()['motion_feedback']['coverage'] is None
        assert face.json()['motion_feedback']['compensation_hints'] == []
        deadline = time.monotonic()+4
        while len(received)<3 and time.monotonic()<deadline: time.sleep(.03)
        frames = {p['timestamp']:p for p in received if p.get('avatar_id')=='feedback_actor'}
        assert set(frames)=={1000.0,1001.0,1002.0}, frames.keys()
        assert abs(frames[1000.0]['motion_data']['LowerArm_L']['rotation'][2]) > 0
        assert frames[1002.0]['motion_data']['bs_jawOpen']['position']==[.5,0.0,0.0]
        # The advisor cannot create a competing pose or change the renderer contract.
        assert all(set(p)=={'avatar_id','timestamp','motion_data','layer_info'} for p in frames.values())
        again = client.post(route, json={**full,'timestamp':1003.0}, headers=headers).json()['motion_feedback']
        assert again['status']=='complete' and again['compensation_hints']==[]
        invalid = {'joints':dict(full['joints']), 'timestamp':1004.0}
        invalid['joints']['Calf_R'] = [0,'NaN',0]
        invalid['joints']['Head'] = [0,1.49,0,'NaN']
        bad = client.post(route, json=invalid, headers=headers)
        assert bad.status_code == 200, bad.text
        report = bad.json()['motion_feedback']
        assert report['invalid_channels'] == ['Calf_R','Head']
        assert report['coverage'] == 16/19
        assert report['compensation_hints'] == ['use_primary_body_intent_only','sanitize_or_reacquire_motion_frame']
        observed = client.get(context, headers=owner).json()
        facts = next(row['facts'] for row in observed['context']['systems'] if row['system'] == 'motion')
        assert set(facts['tracking_guidance']) == set(report['compensation_hints'])
        assert 'capture the frame again' in observed['summary']
        assert 'feedback_actor' not in str(observed) and 'Calf_R' not in str(observed)
        assert client.get(context, headers=headers).status_code == 403
        subject = 'Motion guidance visibility fixture'
        client.portal.call(main._e_pete_to_jeremy, subject, 'critical', 'Fixture observation')
        hostline = client.get('/api/chat/rooms/hostline?limit=200', headers=headers)
        assert hostline.status_code == 200, hostline.text
        message = next(item['text'] for item in hostline.json()['recent_messages'] if subject in item['text'])
        assert 'Avatar tracking applied' in message
        assert 'capture the frame again' not in message and 'main body movement' not in message
        deadline = time.monotonic()+4
        while not any(p['timestamp']==1004.0 for p in received) and time.monotonic()<deadline: time.sleep(.03)
        wire = next(p for p in received if p['timestamp']==1004.0)
        json.dumps(wire, allow_nan=False) # no invalid numbers reached the actual socket
        time.sleep(1.05)
        observed = client.get(context, headers=owner).json()
        facts = next(row['facts'] for row in observed['context']['systems'] if row['system'] == 'motion')
        assert facts['recent_frames'] == 0 and facts['tracking_guidance'] == []
    finally:
        client.portal.call(server.close)
        client.portal.call(server.wait_closed)
''', tmp_path)


def test_invalid_face_weights_do_not_become_full_expression():
    from modules.performance.avatar_adapter import AvatarPerformanceAdapter

    packet = AvatarPerformanceAdapter().normalize({
        'blendshapes': {'jawOpen': 'NaN', 'eyeBlinkLeft': 'Infinity',
                        'eyeBlinkRight': {'score': .4}, 'mouthSmileRight': 1.1},
    })
    assert packet.blendshapes == {'eyeBlinkRight': .4, 'mouthSmileRight': 1.0}


def test_partial_body_does_not_confuse_unobserved_with_dropped_or_idle():
    import numpy as np
    from modules.avatar_performer import (AvatarBinding, JointPose, MocapRetargeter,
                                          PrecisionMocapFrame, Quaternion)
    retargeter = MocapRetargeter(AvatarBinding.create('MANNY'))
    def frame(joints):
        return PrecisionMocapFrame('actor', 0, 0, {
            name: JointPose(np.asarray(point, dtype=float), Quaternion.identity())
            for name, point in joints.items()
        })
    pose, report = retargeter.retarget_with_feedback(frame({
        'Thigh_L': [0, 1, 0], 'Calf_L': [0, .5, 0], 'Foot_L': [0, 0, 0],
        'Toe_L': [0, 0, .12],
    }))
    assert set(pose) == {'Thigh_L', 'Calf_L', 'Foot_L'}
    assert report['coverage'] == 3/19 and report['status'] == 'partial'
    assert len(report['unobserved_joints']) == 16 and report['dropped_joints'] == []
    assert report['compensation_hints'] == []
    pose, report = retargeter.retarget_with_feedback(frame({'Unrelated': [0, 0, 0]}))
    assert pose == {} and report['coverage'] is None
    assert report['status'] == 'no_body_measurement' and len(report['unobserved_joints']) == 19


def test_nonfinite_capture_is_not_counted_or_sent_as_measured_motion():
    import numpy as np
    from modules.avatar_performer import (AvatarBinding, JointPose, MocapRetargeter,
                                          PrecisionMocapFrame, Quaternion)
    retargeter = MocapRetargeter(AvatarBinding.create('MANNY'))
    points = {
        'Thigh_L': [0, 1, 0], 'Calf_L': [0, .5, 0], 'Foot_L': [0, 0, 0], 'Toe_L': [0, 0, .12],
        'Thigh_R': [0, 1, 0], 'Calf_R': [0, float('nan'), 0], 'Foot_R': [0, 0, 0], 'Toe_R': [0, 0, .12],
    }
    frame = PrecisionMocapFrame('actor', 0, 0, {
        name: JointPose(np.asarray(point, dtype=float), Quaternion.identity())
        for name, point in points.items()
    })
    pose, report = retargeter.retarget_with_feedback(frame)
    assert set(pose) == {'Thigh_L', 'Calf_L', 'Foot_L', 'Foot_R'}
    assert report['invalid_channels'] == ['Calf_R']
    assert report['reasons'] == {'Calf_R':'invalid_landmark','Thigh_R':'invalid_landmark'}
    assert report['coverage'] == 4/19
    assert report['compensation_hints'] == ['sanitize_or_reacquire_motion_frame']
    assert all(np.isfinite(p.position).all() and np.isfinite(p.rotation.to_numpy()).all()
               for p in pose.values())
