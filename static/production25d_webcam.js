/* A Studio tab owns one host webcam session and supplies the selected GLB actor. */
(function (global) {
  "use strict";

  const endpoint = "/api/performance/studio-webcam";
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const timeout = ms => global.AbortSignal?.timeout?.(ms);

  async function request(path, options) {
    const response = await fetch(endpoint + path, {cache: "no-store", ...options});
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(body.detail || "Webcam request failed (HTTP " + response.status + ")");
      error.status = response.status;
      throw error;
    }
    return body;
  }

  function create({button, camera, status, selectedActor, bridge, beforeStart}) {
    let current = null;
    let closing = false;

    function update(text) {
      if (status.textContent !== text) status.textContent = text;
      button.textContent = closing ? "Stopping webcam…" : current?.stopping ? "Retry stopping webcam" :
        current ? "Stop webcam performance" : "Drive selected performer from webcam";
      button.disabled = closing;
      camera.disabled = !!current || closing;
    }

    function release(run) {
      if (!run.session) return Promise.resolve();
      return request("/" + encodeURIComponent(run.session), {method: "DELETE", keepalive: true, signal: timeout(10000)});
    }

    async function stop(message = "Webcam performance stopped. Reconnect stage data before recording a replayable scene master.") {
      if (!current) return;
      const run = current;
      if (run.stoppingTask) return run.stoppingTask;
      run.stopping = true;
      run.fresh = false;
      bridge()?.setLiveFrame(run.actor, null);
      closing = true;
      update("Stopping webcam…");
      run.stoppingTask = (async () => {
        try {
          if (run.opening && !run.session) {
            const result = await run.opening.catch(() => null);
            run.session = result?.session;
          }
          await release(run);
          if (current === run) current = null;
        } catch (error) {
          if (error.status === 404) {
            if (current === run) current = null;
            message = "This webcam session is no longer available. Local performance has stopped; reconnect stage data before recording a scene master.";
          } else {
            // Keep the session identity until its closure is confirmed. The
            // native tracker may still own the camera, even though its local
            // pose is cleared and the polling loop has already stopped.
            message = "Webcam stop is unconfirmed. Retry stopping webcam. " + error.message;
          }
        } finally {
          run.stoppingTask = null;
          closing = false;
          update(message);
        }
      })();
      return run.stoppingTask;
    }

    async function start() {
      if (current || closing) return;
      try { beforeStart?.(); }
      catch (error) { update(error.message); return; }
      const actor = selectedActor();
      const target = bridge()?.liveCapabilities(actor);
      if (!target?.body) {
        update("Choose a loaded, rigged Studio performer first.");
        return;
      }
      if (!camera.reportValidity()) return;
      const run = {actor, target, session: null, fresh: false};
      current = run;
      update("Opening webcam on the PubCast computer…");
      try {
        run.opening = request("", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({camera_index: Number(camera.value)}),
          signal: timeout(12000),
        });
        run.session = (await run.opening).session;
        if (current !== run || run.stopping) return;
        while (current === run && !run.stopping) {
          const {frame} = await request("/" + encodeURIComponent(run.session), {
            signal: timeout(3000),
          });
          if (current !== run || run.stopping) break;
          const tracked = frame && (Object.keys(frame.joints).length || Object.keys(frame.face).length);
          bridge()?.setLiveFrame(actor, tracked ? frame : null);
          run.fresh = !!tracked;
          if (!tracked) update("Waiting for webcam tracking…");
          await wait(45);
        }
      } catch (error) {
        if (current === run && !run.stopping) await stop(error.message);
      }
    }

    button.addEventListener("click", () => {
      if (current) void stop();
      else void start();
    });
    return {
      stop,
      actor: () => current?.actor ?? null,
      renderStatus() {
        if (!current?.fresh || current.stopping) return;
        const {body, face, boundSegments} = bridge()?.liveApplied(current.actor) || {};
        const coverage = Number.isInteger(boundSegments) && boundSegments > 0 && Number.isInteger(body)
          ? " · " + body + "/" + boundSegments + " body segments driven"
          : "";
        if (body || face) {
          const facial = current.target.face ? face ? "face live" : "waiting for face" : "avatar has no facial rig";
          update("Webcam " + (body ? "body live" : "waiting for body") + " · " + facial + coverage + ".");
        } else {
          update("Tracking received" + coverage + ". Waiting for motion the selected rig can apply…");
        }
      },
    };
  }

  global.PubCastStudioWebcam = {create};
})(window);
