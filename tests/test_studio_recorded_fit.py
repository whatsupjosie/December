"""Run a measured prop through the mounted take recorder and scene inspector."""
from tests.host_lifespan_helpers import run_isolated_host


def test_recorded_fit(tmp_path):
    run_isolated_host(r'''
import json
import os
from pathlib import Path
from fastapi.testclient import TestClient
from modules.auth import create_access_token
from modules.reconstruction import ShowTimeline
import main
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
with TestClient(main.app) as c:
    c.headers['Authorization'] = 'Bearer ' + create_access_token({'sub': 'director', 'role': 'mod'})

    def req(method, url, body=None):
        res = c.request(method, url, json=body)
        assert res.status_code == 200, (url, res.status_code, res.text[:400])
        return res.json()
    actor = 'p25d-late_night-performer-1'
    source = req('POST', '/api/visual-patch/propose', dict(patch_kind='adaptive_extension', scene_id='pubworld_stage', performer_id=actor, object_id='seat', object_type='chair', prop_height=0.25, prop_width=0.5, prop_depth=0.5, performer_height=1.86, repair_effort='balanced', tail_clearance=True, surface_color='#aa4422'))
    source = req('POST', '/api/visual-patch/approve', dict(source, approval={'state': 'approved'}))['prop']
    api = '/api/studio25d/voxel-props/'
    patch = req('POST', '/api/visual-patch/propose', dict(patch_kind='visual_patch', scene_id='pubworld_stage', performer_id=actor, description='Left shoulder clips through jacket', region=dict(x=.1,y=.2,width=.3,height=.4)))
    overlay = req('POST', '/api/visual-patch/approve', dict(patch, approval={'state':'approved'}))['prop']
    grip = dict(prop_id=overlay['prop_id'], attach_on_contact=True, grip='left_hand', x=.5,y=.8,size=.08,angle=0)
    assert c.put(api+'late_night',json={'placement':dict(grip,prop_id=source['prop_id'])}).status_code == 422
    req('PUT',api+'late_night',{'placement':grip})
    placed=req('GET',api+'late_night')['placement']
    assert placed['attachment_pose']=='left_hand' and placed['attachment_performer_id']==actor
    req('PUT','/api/performance/frame',dict(package='late_night',performers=[dict(id=actor,avatar='female',position=[.5,.8])],voxelProp={k:v for k,v in placed.items() if k not in ('grip','label','geometry_sha256','block_count','attach_on_contact')}))
    url = api + 'assets/' + source['prop_id'] + '/refit'
    measure = dict(expected_updated_at=source['updated_at'], performer_height=1.87, prop_height=0.28, prop_width=0.51, prop_depth=0.49, resolution='source')
    explicit=req('POST',url,dict(measure,resolution='balanced'))
    review = req('POST', url, measure)
    assert explicit['digest']==review['digest']
    prop = req('POST', url, dict(measure, approve_digest=review['digest']))['prop']
    saved = req('PUT', api + 'late_night', {'placement': dict(prop_id=prop['prop_id'], attach_on_contact=True, x=0.5, y=0.8, size=0.15, angle=0)})['placement']
    req('PUT',api+'news',{'placement':grip})
    req('PUT',api+'debate',{'placement':grip})
    shared=req('PUT',api+'news',{'placement':None,'retire_previous':overlay['prop_id']})
    assert not shared.get('retired') and req('GET',api+'debate')['placement']['prop_id']==overlay['prop_id']
    retired=req('PUT',api+'debate',{'placement':None,'retire_previous':overlay['prop_id']})
    assert retired['retired'] and c.put(api+'news',json={'placement':grip}).status_code==409
    frame_prop = {k: v for k, v in saved.items() if k not in ('label', 'geometry_sha256', 'block_count', 'attach_on_contact')}

    def frame(x):
        return req('PUT', '/api/performance/frame', dict(package='late_night', performers=[dict(id=actor, avatar='female', position=[x, 0.8])], voxelProp=frame_prop))
    frame(0.1)
    room='/api/bubble-stack/studio_scene_fit'
    req('POST',room+'/configure',dict(room_id='studio_scene_fit',dimensions=[2,2,2]))
    from modules import bubble_routes
    directory=main.app.state.bubble_grid_dir
    req('POST',room+'/ai-presence',dict(actor_ids=['observer']))
    (directory/'bad.json').write_text('{')
    assert bubble_routes.get_stack('studio_scene_fit').state.name=='ACTIVE'
with TestClient(main.app) as c:
    c.headers['Authorization'] = 'Bearer ' + create_access_token({'sub': 'director', 'role': 'mod'})
    assert main.app.state.bubble_recovery=={'restored':1,'failed':1}
    frame(0.1)
    assert bubble_routes.get_stack('studio_scene_fit').state.name=='SLEEPING'
    assert c.post(room+'/production-marker').status_code==409
    live=req('GET',room+'/production')
    assert live['jeremy']==main.app.state.bubble_jeremy_adapter.shoulder_prompt('studio_scene_fit')
    assert live['studio']['performers']==[actor] and live['studio']['package']=='late_night'
    assert live['room']['id']=='studio_scene_fit' and not live['audio']['fresh'] and live['audio']['rms_dbfs']=={}
    assert live['audio']['mix_sequence']==main.program_audio_state.status()['mix_sequence']
    program=main.app.state.studio_cameras.get_program_source()
    assert live['program']==(program.source_id if program else None)
    sid = 'studio_scene_fit'
    req('POST', '/api/recording/start', dict(mode='data_only', sources=[], profile_id='web_stream', countdown_seconds=0, session_id=sid))
    verify_video=os.environ.get('PUBCAST_RENDER_BROWSER')=='webkitgtk'
    import time
    if verify_video: time.sleep(.4)
    assert frame(0.5)['takes_recording'] == 1
    main.program_audio_state.take_meters({'program':{'rms_dbfs':-18,'peak_dbfs':-6}},measured_by='studio')
    assert main.app.state.production_router.recording_modes.record_event('camera.switch',dict(destination='program',
        source_id='p25d_late_night_guest',previous_source_id='p25d_late_night_host',
        transition=dict(type='dissolve',duration_ms=400)))==1
    marker=req('POST',room+'/production-marker')
    assert marker['takes']==1 and marker['snapshot']['audio']['rms_dbfs']=={'program':-18}
    if verify_video: time.sleep(.5)
    assert frame(0.9)['takes_recording'] == 1
    if verify_video: time.sleep(.4)
    req('POST', '/api/recording/' + sid + '/stop')
    data = next(Path(os.environ['PUBCAST_DATA_DIR']).rglob('show_data.jsonl.gz'))
    timeline = ShowTimeline.read(data)
    assert [s['performers'][0]['position'][0] for s in timeline.stages] == [0.1, 0.5, 0.9]
    assert all((s['voxelProp'] == frame_prop for s in timeline.stages))
    print('PASS ACTUAL HOST TAKE', len(timeline.stages), len(frame_prop['blocks']), timeline.complete)
    summary = req('GET', '/api/recording/' + sid + '/scene-summary')
    from modules.reconstruction_routes import ReconstructionService
    service=main.app.state.reconstruction_service
    service.jobs['interrupted1']=dict(job_id='interrupted1',session_id=sid,state='rendering',
        queued_utc=1,request={'camera':'program','fps':30,'audio':'take','quality':'standard','size':'720p'})
    service._save_jobs()
    restored=ReconstructionService(service.recording)
    assert restored.jobs['interrupted1']['state']=='interrupted' and not restored._tasks
    assert restored.jobs['interrupted1']['request']['camera']=='program'
    bad={'job_id':'missing_time','session_id':sid,'state':'failed','request':{}}
    damaged=json.dumps({'jobs':[bad,service.jobs['interrupted1'],None]}).encode()
    service.history.write_bytes(damaged)
    recovered=ReconstructionService(service.recording)
    assert recovered.history_notice and list(recovered.jobs)==['interrupted1']
    assert next(service.history.parent.glob('reconstruction_jobs.*.damaged')).read_bytes()==damaged
    assert ReconstructionService(service.recording).jobs['interrupted1']['state']=='interrupted'
    service.history.write_bytes(b'{"jobs":[')
    repaired=ReconstructionService(service.recording)
    assert repaired.history_notice and repaired.history and not repaired.jobs
    assert json.loads(service.history.read_text())=={'jobs':[]}
    playback='/api/recording/'+sid+'/scene-playback'
    sound_url='/api/recording/'+sid+'/scene-audio'
    assert c.get(sound_url).status_code==204
    import shutil, subprocess
    if shutil.which('ffmpeg'):
        from modules.recording_modes import MODE_RECORD_FILE
        mode=data.parent/MODE_RECORD_FILE
        original=mode.read_bytes()
        sample=data.parent/'meter-fixture.wav'
        subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','sine=frequency=440:duration=1',str(sample)],check=True)
        try:
            mode.write_text(json.dumps({'sound':[{'file':sample.name,'source_id':'fixture'}]}))
            mixed=c.get(sound_url)
            assert mixed.status_code==200 and mixed.content[4:8]==b'ftyp'
            decoded=subprocess.run(['ffmpeg','-loglevel','error','-i','pipe:0','-f','s16le','pipe:1'],
                input=mixed.content,capture_output=True,check=True)
            assert any(decoded.stdout)
            if verify_video:
                job=req('POST','/api/recording/'+sid+'/reconstruct',dict(camera='p25d_late_night_wide',fps=24,audio='take'))
                url='/api/reconstruction/jobs/'+job['job_id']
                deadline=time.monotonic()+65
                while job['state'] in ('queued','rendering') and time.monotonic()<deadline:
                    time.sleep(.25)
                    job=req('GET',url)
                assert job['state']=='complete',job
                video=c.get(url+'/video')
                assert video.status_code==200 and video.content==(data.parent/job['result']['file']).read_bytes()
                streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(data.parent/job['result']['file'])]))['streams']
                assert {s['codec_name'] for s in streams}=={'h264','aac'}
                assert all(abs(float(t['duration'])-timeline.duration)<.08 for t in streams)
                pixels=subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(data.parent/job['result']['file']),'-vf','scale=160:90','-pix_fmt','gray','-f','rawvideo','pipe:1'])
                assert len(pixels)==160*90*job['result']['frames']
                assert sum(abs(a-b) for a,b in zip(pixels[:14400],pixels[-14400:]))>10000
        finally:
            mode.write_bytes(original)
            sample.unlink()
    response=c.get(playback)
    assert response.status_code==200 and response.headers['cache-control']=='no-store'
    rows=[json.loads(line) for line in response.iter_lines()]
    cuts=[row['switch'] for row in rows if 'switch' in row]
    assert cuts[0]['source']==timeline.header.get('program') and cuts[-1]['duration']==.4
    assert cuts[-1]['source']=='p25d_late_night_guest'
    rows=[row for row in rows if 'switch' not in row]
    assert summary['production_markers']==1 and rows[2]['marker']==marker['snapshot']
    rows=[row for row in rows if 'marker' not in row]
    assert [row['scene'] for row in rows[:-1]]==timeline.stages
    assert [row['seconds'] for row in rows[:-1]]==timeline.stage_t
    assert abs(rows[-1]['end']-timeline.duration)<.001
    assert req('GET', '/api/recording/' + sid + '/scene-update?index=1')['scene'] == timeline.stages[1]
    assert c.get('/studio-replay-renderer.js').status_code == 200
    assert c.get('/static/studio_scene_viewer.html').status_code == 200
    assert summary['performance_frames'] == 3 and summary['prop_count'] == 1 and summary['closed_cleanly']
    assert c.get('/api/recording/' + sid + '/scene-update?index=3').status_code == 404
    # Use the mounted switcher. A change while paused is only present in the resume baseline.
    for cam in ('host','guest'):
        key='p25d_late_night_'+cam
        req('POST','/api/cameras/register',dict(source_id=key,name=cam,location='studio25d',
            transport='virtual',endpoint='virtual://'+key,tags=['virtual','studio25d','late_night']))
    req('POST','/api/switcher/select',dict(program='p25d_late_night_host',preview='p25d_late_night_guest'))
    selected=dict(sources=['p25d_late_night_host'],profile_id='web_stream',countdown_seconds=0)
    assert c.post('/api/recording/start',json=dict(selected,mode='camcorder')).status_code==400
    report=req('POST','/api/recording/preflight',dict(selected,mode='data_only'))
    assert any(w['code']=='scene_only' for w in report['warnings'])
    sid2='studio_resume_camera'
    path='/api/recording/'+sid2
    req('POST','/api/recording/start',dict(mode='data_only',sources=[],profile_id='web_stream',countdown_seconds=0,session_id=sid2))
    req('POST',path+'/pause',dict(paused=True))
    req('POST','/api/switcher/cut/p25d_late_night_guest')
    assert frame(.35)['takes_recording']==0
    privacy=service.recording.privacy_matrix()
    service.recording.configure_room_privacy({**privacy,'studio25d':{'recording':'never'}})
    try:
        denied=c.post(path+'/pause',json={'paused':False})
        assert denied.status_code==409 and 'forbidden' in denied.text
        assert c.post(room+'/production-marker').status_code==409
    finally:
        service.recording.configure_room_privacy(privacy)
    req('POST',path+'/pause',dict(paused=False))
    req('POST',path+'/stop')
    timeline2=ShowTimeline.read(service._scene_path(sid2))
    assert timeline2.program_at(timeline2.pauses[0][1])[0]=='p25d_late_night_guest'
    assert timeline2.stages[-1]['performers'][0]['position'][0]==.35
    events=[json.loads(x) for x in c.get(path+'/scene-playback').iter_lines()]
    switches=[x for x in events if 'switch' in x]
    assert switches[0]['switch']['source']=='p25d_late_night_host'
    assert switches[-1]['switch']=={'source':'p25d_late_night_guest'}
    assert abs(switches[-1]['seconds']-timeline2.pauses[0][0])<.00001
    c.headers['Authorization'] = 'Bearer ' + create_access_token({'sub': 'guest', 'role': 'viewer'})
    if verify_video: assert c.get(url+'/video').status_code==403
    assert c.get(room+'/production').status_code==403
    assert c.post(room+'/production-marker').status_code==403
    assert c.get(sound_url).status_code==403
    assert c.get(playback).status_code==403
    assert c.get('/api/recording/' + sid + '/scene-update?index=0').status_code == 403
''', tmp_path, timeout=140)
