/* A Studio tab owns one host webcam session and supplies the selected GLB actor. */
(function (global) {
  "use strict";

  const endpoint = "/api/performance/studio-webcam";
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const timeout = ms => global.AbortSignal?.timeout?.(ms);

  async function request(path, options) {
    const response = await fetch(endpoint + path, {cache: "no-store", ...options});
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || "Webcam request failed (HTTP " + response.status + ")");
    return body;
  }

  function create({button, camera, status, selectedActor, bridge}) {
    let current = null;
    let closing = false;

    function update(text) {
      if (status.textContent !== text) status.textContent = text;
      button.textContent = current ? "Stop webcam performance" : "Drive selected performer from webcam";
      button.disabled = closing;
      camera.disabled = !!current || closing;
    }

    function release(run) {
      if (!run.session) return Promise.resolve();
      return request("/" + encodeURIComponent(run.session), {method: "DELETE", keepalive: true});
    }

    async function stop(message = "Webcam performance stopped.") {
      if (!current) return;
      const run = current;
      current = null;
      bridge()?.setLiveFrame(run.actor, null);
      closing = true;
      update("Stopping webcam…");
      try {
        if (run.opening && !run.session) {
          const result = await run.opening.catch(() => null);
          run.session = result?.session;
        }
        await release(run);
      } catch (_) {
        message += " The camera closes automatically if the connection is lost.";
      } finally {
        closing = false;
        update(message);
      }
    }

    async function start() {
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
        if (current !== run) return;
        while (current === run) {
          const {frame} = await request("/" + encodeURIComponent(run.session), {
            signal: timeout(3000),
          });
          if (current !== run) break;
          const tracked = frame && (Object.keys(frame.joints).length || Object.keys(frame.face).length);
          bridge()?.setLiveFrame(actor, tracked ? frame : null);
          run.fresh = !!tracked;
          if (!tracked) update("Waiting for webcam tracking…");
          await wait(45);
        }
      } catch (error) {
        if (current === run) await stop(error.message);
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
        if (!current?.fresh) return;
        const {body, face} = bridge()?.liveApplied(current.actor) || {};
        if (body || face) {
          const facial = current.target.face ? face ? "face live" : "waiting for face" : "avatar has no facial rig";
          update("Webcam " + (body ? "body live" : "waiting for body") + " · " + facial + ".");
        } else {
          update("Tracking received. Waiting for motion the selected rig can apply…");
        }
      },
    };
  }

  global.PubCastStudioWebcam = {create};
})(window);
