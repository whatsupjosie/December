/* Local, one-use render host. Only accept the two typed renderer operations. */
window.addEventListener("load", async () => {
  const endpoint = "/worker/" + location.hash.slice(1);
  const engine = window.PubCastReconstruct;
  let reply = {value: engine.packages(), version: navigator.userAgent};
  while (true) {
    const response = await fetch(endpoint, {
      method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(reply)
    });
    if (!response.ok) return;
    const job = await response.json();
    try {
      if (job.op === "prepare") reply = {value: await engine.prepare(job.spec)};
      else if (job.op === "render") reply = {value: engine.renderFrames(job.frames, job.options)};
      else return;
    } catch (error) {
      reply = {error: String(error.message || error)};
    }
  }
});
