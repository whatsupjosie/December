const take = decodeURIComponent(location.hash.slice(1));
const base = "/api/recording/" + encodeURIComponent(take);
const index = document.getElementById("index");
const angle = document.getElementById("angle");
const status = document.getElementById("status");
const renderer = window.PubCastReconstruct;
const packages = renderer.packages();
let current;

async function read(path) {
  const response = await fetch(base + path, {cache: "no-store"});
  const data = await response.json();
  if (!response.ok) throw Error(data.detail || "Could not read the recording.");
  return data;
}

function draw(dt = 0) {
  const cameras = packages[current.scene.package].cameras;
  const shot = cameras.find(camera => camera.id === angle.value);
  const frame = {scene: current.scene, shot, stamp: Number(index.value), dt};
  renderer.inspectFrame(frame);
  status.textContent = "Update " + index.value + " of " + index.max +
    " · " + current.seconds.toFixed(2) + " s · " + current.scene.package + " · still preview";
}

async function load() {
  index.disabled = angle.disabled = true;
  status.textContent = "Loading stage…";
  try {
    current = await read("/scene-update?index=" + (Number(index.value) - 1));
    const pkg = packages[current.scene.package];
    if (!pkg?.cameras?.length) throw Error("The recorded set is unavailable on this host.");
    const selected = angle.value;
    angle.replaceChildren(...pkg.cameras.map(c => new Option(c.label || c.id, c.id)));
    if (pkg.cameras.some(c => c.id === selected)) angle.value = selected;
    await renderer.prepare(current.scene);
    draw(0.1);
    angle.disabled = false;
  } catch (error) {
    status.textContent = error.message;
  } finally {
    index.disabled = false;
  }
}

index.onchange = load;
angle.onchange = () => {
  try { draw(); } catch (error) { status.textContent = error.message; }
};
try {
  const summary = await read("/scene-summary");
  if (!summary.performance_frames) throw Error("No Studio updates recorded.");
  index.max = summary.performance_frames;
  await load();
} catch (error) {
  status.textContent = error.message;
}
