/* The live Program frame stays on screen until its successor. The clacker
 * changes on the sample clock even if drawing the successor takes too long.
 * Only composite the dash. No scene, Preview or audio is reconstructed here. */
'use strict';
let writer, rate, canvas, ctx, held, lit = false, failed = false;
function fail(error) {
  if (failed) return;
  failed = true;
  held?.close();
  self.postMessage({error: error.message || 'Program video output failed'});
}

function publish(at,ack) {
  if (failed) return;
  try {
    if (!Number.isSafeInteger(at) || !Number.isFinite(rate) || rate <= 0)
      throw Error('Missing Program sample clock');
    const timestamp = Math.round(at * 1e6 / rate);
    let output;
    if (held && !lit) {
      output = new VideoFrame(held, {timestamp});
    } else {
      if (held) {
        ctx.drawImage(held, 0, 0);
        ctx.fillStyle = '#ff2020';
        ctx.fillRect(34, 28, 42, 8);
      } else {
        ctx.fillStyle = '#000';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
      }
      output = new VideoFrame(canvas, {timestamp, alpha: 'discard'});
    }
    writer.write(output).then(() => {
      if (ack) self.postMessage({written: true});
    }, fail).finally(() => output.close());
  } catch (error) { fail(error); }
}

self.onmessage = ({data}) => {
  if (data.output) {
    try {
      rate = data.rate;
      writer = data.output.getWriter();
      canvas = new OffscreenCanvas(data.width, data.height);
      ctx = canvas.getContext('2d', {alpha: false});
      if (!ctx) throw Error('No recording compositor');
      data.pulses.onmessage = event => {
        lit = event.data.lit;
        if (held) publish(event.data.at,false);
      };
      self.postMessage({ready: true});
    } catch (error) { fail(error); }
    return;
  }
  held?.close();
  // A blackout discards the image. No clock event may bring it back.
  held = data.frame;
  publish(data.at,true);
};
