"""Sample a real set or GLB performer at an audio boundary and decode the saved pixels."""
import json
import subprocess

import numpy as np

from tools.acceptance.measure_recorded_clacker import starts


def install_scene_probe(page, *, delay_ms=0, actor=False):
    page.evaluate("""async ({delay,actor})=>{
      const image=new Image(), field=document.createElement('canvas');
      field.width=16;field.height=9;
      const c=field.getContext('2d');c.fillStyle='#00ff00';c.fillRect(0,0,16,9);
      image.src=field.toDataURL();await image.decode();
      const renderer=PubCast25DRenderer, render=renderer.renderCamera;
      const probe=window.sceneProbe={samples:[],targets:[],frames:[],rate:0,actor};
      renderer.renderCamera=function(ctx,pkg,shot,state,...args){
        if(ctx.canvas.id!=='program')return render.call(this,ctx,pkg,shot,state,...args);
        const sampled=state.sceneSampleFrame;
        if(probe.rate&&sampled!=null)probe.frames.push(sampled);
        const target=probe.targets.find(t=>t<=sampled&&sampled<t+probe.rate*.8);
        if(!target&&!actor)return render.call(this,ctx,pkg,shot,state,...args);
        const first=target&&probe.samples.at(-1)?.target!==target;
        const previous=state.assets, cast=state.performers;
        state.assets={...previous,back:image};
        // In the actor trial the background is constant. Only the loaded
        // 3D anchor enters the region sampled in the saved picture.
        if(actor&&target)state.performers=[{...cast[0],position:[.25,.42]},...cast.slice(1)];
        try{
          if(first){
            const until=performance.now()+delay;
            while(performance.now()<until){}
          }
          const result=render.call(this,ctx,pkg,shot,state,...args);
          if(first)probe.samples.push({target,sampled,
            rendered:Math.round(PubcastProgramAudio.context.currentTime*probe.rate)});
          return result;
        }finally{state.assets=previous;state.performers=cast;}
      };
    }""", dict(delay=delay_ms,actor=actor))


def schedule_scene_events(page, count, spacing, initial=2):
    """A real burst at the exact target sample on Program and a corresponding set change."""
    page.evaluate("""({count,spacing,initial})=>{
      const mix=PubcastProgramAudio, ctx=mix.context, rate=ctx.sampleRate;
      const first=Math.ceil(ctx.currentTime*rate)+Math.round(rate*initial);
      sceneProbe.rate=rate;
      for(let i=0;i<count;i++){
        const frame=first+Math.round(i*spacing*rate),at=frame/rate;
        const tone=ctx.createOscillator(),g=ctx.createGain();
        tone.frequency.value=2000;g.gain.value=.16;
        tone.connect(g);g.connect(mix.master);
        tone.onended=()=>{tone.disconnect();g.disconnect();};
        tone.start(at);tone.stop(at+.08);
        sceneProbe.targets.push(frame);
      }
    }""", {"count":count,"spacing":spacing,"initial":initial})


def measure_scene(program, window, probe):
    pts = subprocess.check_output(['ffprobe','-v','error','-select_streams','v',
        '-show_entries','frame=best_effort_timestamp_time','-of','json',str(program)],timeout=240)
    times = np.array([float(f['best_effort_timestamp_time']) for f in json.loads(pts)['frames']])
    crop = '20:24:310:186' if probe.get('actor') else '40:32:320:78'
    raw = subprocess.check_output(['ffmpeg','-v','error','-i',str(program),'-an','-vf',
        f'crop={crop},scale=1:1,setpts=N','-fps_mode','passthrough','-pix_fmt','rgb24',
        '-f','rawvideo','pipe:1'],timeout=240)
    rgb=np.frombuffer(raw,dtype=np.uint8).reshape(-1,3)
    assert len(times)==len(rgb)
    if window['encoder']=='webcodecs':
        expected=np.asarray([f for f in probe['frames'] if window['startFrame']<=f<window['stopFrame']])
        assert len(expected)>0 and np.all(np.diff(expected)>0)
        expected=(expected-window['startFrame'])/probe['rate']
        index=np.searchsorted(times,expected-.000501)
        assert np.all(index<len(times)) and np.all(np.diff(index)>0)
        error=np.abs(times[index]-expected)*1000
        probe['frame_comparison']=dict(checked=len(index),encoded=len(times),
                                       max_error_ms=round(float(error.max()),4))
        assert error.max()<=.501, probe['frame_comparison']
    green=(rgb[:,1]>190)&(rgb[:,0]<65)&(rgb[:,2]<65)
    changed=times[starts(~green if probe.get('actor') else green)]
    samples=subprocess.check_output(['ffmpeg','-v','error','-i',str(program),'-vn','-ac','1',
        '-af','aresample=8000:async=1:first_pts=0','-f','f32le','pipe:1'],timeout=180)
    pcm=np.frombuffer(samples,dtype='<f4')
    blocks=pcm[:len(pcm)//80*80].reshape(-1,80)
    power=np.abs(blocks@np.exp(-.5j*np.pi*np.arange(80))/80)
    tones=np.asarray(starts(power>.025),dtype=float)/100
    assert len(changed)==len(tones)==len(probe['targets'])==len(probe['samples']), (
        len(changed),len(tones),len(probe['targets']),len(probe['samples']))
    rows=[]
    for target_frame,mark,scene,tone in zip(probe['targets'],probe['samples'],changed,tones):
        assert mark['target']==target_frame
        target,sampled,rendered=[(mark[k]-window['startFrame'])/probe['rate']
                                 for k in ('target','sampled','rendered')]
        rows.append(dict(target_frame=target_frame, sampled_frame=mark['sampled'],
                         target_ms=round(target*1000,3),scene_ms=round(float(scene)*1000,3),
                         tone_ms=round(float(tone)*1000,3),
                         scene_minus_tone_ms=round(float(scene-tone)*1000,3),
                         scene_minus_sampled_ms=round(float(scene-sampled)*1000,3),
                         tone_minus_target_ms=round(float(tone-target)*1000,3),
                         sampled_minus_target_ms=round((sampled-target)*1000,3),
                         render_elapsed_ms=round((rendered-sampled)*1000,3)))
    return rows


def audio_packet_timing(path):
    pts=subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries',
        'stream=time_base:packet=pts,duration','-of','json',str(path)],timeout=90)
    result=json.loads(pts)
    assert result['streams'][0]['time_base']=='1/1000'
    packets=result['packets']
    times=np.array([int(p['pts']) for p in packets])
    durations=np.array([int(p['duration']) for p in packets])
    assert len(times)>1
    gaps=np.diff(times)-durations[:-1]
    return dict(packets=len(times),first_ms=int(times[0]),last_ms=int(times[-1]),
                durations_ms=np.unique(durations).tolist(),
                discontinuities=int(np.count_nonzero(gaps)),
                worst_packet_error_ms=int(np.max(np.abs(gaps))))


def guest_tone_coverage(program):
    """Scan every complete 50 ms of the encoded two-guest test, including rejoin."""
    data=subprocess.check_output([
        'ffmpeg','-v','error','-copyts','-i',str(program),'-vn','-ac','1',
        '-af','aresample=8000:async=1:first_pts=0','-f','f32le','pipe:1'],timeout=180)
    samples=np.frombuffer(data,dtype='<f4')
    blocks=samples[:len(samples)//400*400].reshape(-1,400)
    assert len(blocks)
    result={'window_ms':50,'windows':len(blocks),'threshold':.01,'tones':{}}
    for hz in (440,880):
        basis=np.exp((-2j*np.pi*hz/8000)*np.arange(400))/400
        level=np.hypot(blocks@basis.real.astype('f'),blocks@basis.imag.astype('f'))
        missing=level<=result['threshold']
        assert np.all(np.isfinite(level))
        changes=np.flatnonzero(np.diff(np.r_[False,missing,False]))
        result['tones'][str(hz)]=dict(below_threshold=int(missing.sum()),
            below_threshold_ms=(changes.reshape(-1,2)*50).tolist(),
            minimum=float(level.min()),median=float(np.median(level)))
    return result
