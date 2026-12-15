/* Jouel dialogue uses the existing production audio bus and actual WAV analyser.
   This controller owns only the current actor's line; no synthetic speech timer. */
(function(global){
  function create({speech,avatar,raf=global.requestAnimationFrame.bind(global),cancelRaf=global.cancelAnimationFrame.bind(global)}){
    let current=null;
    function reset(run){
      if(run.frame!=null)cancelRaf(run.frame);
      run.frame=null;
      if(run.sameAvatar())avatar.setJaw(run.actor,0);
    }
    function stop(){
      if(!current)return;
      const run=current;current=null;reset(run);speech.stop();
    }
    async function speak(actor,text,voice,valid,onStatus,sameAvatar=valid){
      stop();
      const run={actor,valid,sameAvatar,frame:null};current=run;
      try{
        const result=await speech.speak(text,{character_id:"alpha",speed:Number.isFinite(voice?.rate)?Math.max(.7,Math.min(1.4,voice.rate)):1,
          onPlayback(handle){
            if(current!==run||!valid())return;
            if(run.frame!=null)cancelRaf(run.frame);
            if(!handle.analyser)throw Error("Speech analyser unavailable");
            const samples=new Float32Array(handle.analyser.fftSize);
            onStatus("Speaking");
            function sample(){
              if(current!==run||!valid()){if(current===run)stop();return;}
              if(handle.audio.paused||handle.audio.ended){avatar.setJaw(actor,0);return;}
              handle.analyser.getFloatTimeDomainData(samples);
              let sum=0;for(const v of samples)sum+=v*v;
              avatar.setJaw(actor,Math.max(0,Math.min(1,(Math.sqrt(sum/samples.length)-.012)*8)));
              run.frame=raf(sample);
            }
            sample();
          }});
        return result;
      }finally{
        if(current===run){current=null;reset(run);}
      }
    }
    return {speak,stop};
  }
  global.PubcastJouelSpeech={create};
})(window);
