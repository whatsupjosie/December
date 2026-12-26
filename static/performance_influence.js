/* PubCast selective wind response.
 *
 * This is a bounded horizontal wind model, not a general soft-body/contact solver.
 * Body translation uses drag and a level supporting floor. Face/hair deformation
 * is an explicitly authored compliance response with separate director limits.
 * The scene owner calls advance once. Renderers only apply the recorded response.
 * No source GLB, animation track, bone length or expression weight is changed.
 */
(function (global) {
  "use strict";

  const VERSION = 1;
  const PHYSICAL_HEIGHT_M = 1.75;
  const MAX_DEFORMATION_M = 0.5;
  const STEP = 1 / 120;
  const VECTOR_FIELDS = ["hair_offset_m", "hair_velocity_mps", "face_offset_m",
    "body_offset_m", "body_velocity_mps", "body_force_n"];
  const ENV = Object.freeze({version: 1, enabled: false, paused: false, wind_mps: Object.freeze([0, 0, 0]),
    air_density_kg_m3: 1.225, gravity_mps2: 9.80665, scene_time_s: 0});
  const PROFILE = Object.freeze({enabled: true, face_gain: 0, hair_gain: 1,
    face_limit_m: 0.003, hair_limit_m: 0.12, body_enabled: true, mass_kg: 70,
    drag_area_m2: 0.7, drag_coefficient: 1, ground_friction: 0.6, body_limit_m: 5});
  const PROFILE_RANGES = Object.freeze({face_gain: [0, 5], hair_gain: [0, 5],
    face_limit_m: [0, 0.03], hair_limit_m: [0, 0.5], mass_kg: [1, 500],
    drag_area_m2: [0, 5], drag_coefficient: [0, 3], ground_friction: [0, 2], body_limit_m: [0, 20]});

  function number(value, name, min, max) {
    if (typeof value !== "number" || !Number.isFinite(value) || value < min || value > max)
      throw new RangeError(`${name} must be a finite number from ${min} to ${max}`);
    return value;
  }
  function object(value, name) {
    if (!value || typeof value !== "object" || Array.isArray(value)) throw new TypeError(`${name} must be an object`);
    return value;
  }
  function flag(value, name) {
    if (typeof value !== "boolean") throw new TypeError(`${name} must be boolean`);
    return value;
  }
  function version(value) {
    if (value !== VERSION) throw new RangeError("Unsupported Influence version");
    return VERSION;
  }
  function fields(value, template, name) {
    object(value, name);
    for (const key of Object.keys(value)) if (!Object.prototype.hasOwnProperty.call(template, key)) throw new TypeError(`Unknown ${name} field: ${key}`);
  }
  function vector(value, name, limit) {
    if (!Array.isArray(value) || value.length !== 3) throw new TypeError(`${name} must have three components`);
    // Array#map skips holes, which would otherwise escape validation as NaN
    // vector lengths and reach the next published scene.
    const result = Array.from(value, x => number(x, name, -limit, limit));
    if (result[1] !== 0) throw new RangeError(`${name} must be horizontal in this response model`);
    return result;
  }
  function magnitude(v) { return Math.hypot(v[0], v[1], v[2]); }
  function bound(v, max) {
    const length = magnitude(v);
    return length > max && length > 0 ? v.map(x => x * max / length) : v.slice();
  }
  function zero() { return [0, 0, 0]; }
  function defaults() { return {...ENV, wind_mps: zero()}; }
  function environment(value = {}) {
    fields(value, ENV, "environment");
    const e = {...defaults(), ...value};
    version(e.version); flag(e.enabled, "enabled"); flag(e.paused, "paused");
    e.wind_mps = vector(e.wind_mps, "wind_mps", 100);
    if (magnitude(e.wind_mps) > 100 + 1e-9) throw new RangeError("wind_mps speed exceeds 100 m/s");
    number(e.air_density_kg_m3, "air_density_kg_m3", 0, 10);
    number(e.gravity_mps2, "gravity_mps2", 0, 100);
    number(e.scene_time_s, "scene_time_s", 0, 1e9);
    return e;
  }
  function profile(value = {}) {
    fields(value, PROFILE, "profile");
    const p = {...PROFILE, ...value};
    flag(p.enabled, "enabled"); flag(p.body_enabled, "body_enabled");
    for (const [key, [min, max]] of Object.entries(PROFILE_RANGES)) number(p[key], key, min, max);
    return p;
  }
  function emptyResponse(time = 0, support = 0) {
    return {version: 1, scene_time_s: time, hair_offset_m: zero(), hair_velocity_mps: zero(),
      face_offset_m: zero(), body_offset_m: zero(), body_velocity_mps: zero(),
      body_force_n: zero(), support_force_n: support, body_limited: false};
  }
  function response(value = {}) {
    const base = emptyResponse(); fields(value, base, "response");
    const r = {...base, ...value};
    version(r.version); number(r.scene_time_s, "scene_time_s", 0, 1e9);
    number(r.support_force_n, "support_force_n", 0, 50000); flag(r.body_limited, "body_limited");
    // Accepted speeds reach 2,000 m/s. At maximum density/area/Cd plus floor
    // friction, their drag is at most 330,850,000 N. Keep
    // the force range closed over those accepted states without clipping it.
    for (const name of VECTOR_FIELDS) {
      const limit = name === "body_force_n" ? 1e9 : 2000;
      r[name] = vector(r[name], name, limit);
      if (magnitude(r[name]) > limit + 1e-9) throw new RangeError(`${name} magnitude exceeds ${limit}`);
    }
    for (const [name, limit] of [["hair_offset_m", 0.5], ["face_offset_m", 0.03], ["body_offset_m", 20]])
      if (magnitude(r[name]) > limit + 1e-9) throw new RangeError(`${name} exceeds its supported displacement`);
    return r;
  }
  function damped(x, v, target, h) {
    // Exact critically damped spring for a constant target over this substep.
    const omega = 12, decay = Math.exp(-omega * h), y = x - target, c = v + omega * y;
    return [target + (y + c * h) * decay, (v - omega * c * h) * decay];
  }
  function bodyStep(r, p, e, h) {
    const relative = e.wind_mps.map((v, i) => v - r.body_velocity_mps[i]);
    const speed = magnitude(relative);
    const support = p.mass_kg * e.gravity_mps2, friction = p.ground_friction * support;
    const oldVelocity = r.body_velocity_mps;
    // Exact quadratic-drag velocity update for constant wind. A light body or
    // strong wind cannot numerically overshoot the air speed. Then apply the
    // floor's opposing impulse; friction cannot reverse the motion by itself.
    const dragRate = 0.5 * e.air_density_kg_m3 * p.drag_coefficient * p.drag_area_m2 / p.mass_kg;
    const denominator = 1 + dragRate * speed * h;
    // Use the drag impulse directly. Subtracting two almost equal air speeds,
    // then dividing that rounding error by a tiny dt, invents large forces.
    const dragChange = relative.map(v => v * dragRate * speed / denominator * h);
    const free = oldVelocity.map((v, i) => v + dragChange[i]);
    const freeSpeed = magnitude(free), loss = friction * h / p.mass_kg;
    const floorChange = freeSpeed <= loss ? free : free.map(v => v * loss / freeSpeed);
    const velocity = freeSpeed <= loss ? zero() : free.map((v, i) => v - floorChange[i]);
    const offset = r.body_offset_m.map((v, i) => v + velocity[i] * h);
    const limited = magnitude(offset) > p.body_limit_m + 1e-12;
    r.body_offset_m = bound(offset, p.body_limit_m);
    r.body_velocity_mps = limited ? zero() : velocity;
    // A director limit is a kinematic stop, not an impact simulation. Once the
    // stop holds the body, its constraint balances the load; do not report the
    // unconstrained acceleration as a force on the resolved, stationary body.
    r.body_force_n = !limited && h > 0 ? dragChange.map((v, i) => (v - floorChange[i]) / h * p.mass_kg) : zero();
    r.support_force_n = support;
    r.body_limited = r.body_limited || limited;
  }
  function resolve(p, e, previous, dt, targetTime) {
    const r = response(previous || {});
    r.scene_time_s = targetTime;
    r.support_force_n = p.mass_kg * e.gravity_mps2;
    const windActive = e.enabled && p.enabled;
    r.body_limited = magnitude(r.body_offset_m) > p.body_limit_m + 1e-12;
    r.body_offset_m = bound(r.body_offset_m, p.body_limit_m);
    if (r.body_limited) { r.body_velocity_mps = zero(); r.body_force_n = zero(); }
    r.hair_offset_m = bound(r.hair_offset_m, p.hair_limit_m);
    // Authored effective compliances: hair 0.003 m² / 3 N/m; face
    // 0.002 m² / 400 N/m. These are transparent response parameters,
    // not measured material properties or whole-body masses.
    const wind = windActive ? e.wind_mps : zero();
    const speed = magnitude(wind);
    const pressure = wind.map(v => 0.5 * e.air_density_kg_m3 * speed * v);
    const hairTarget = bound(pressure.map(v => v * 0.001 * p.hair_gain), p.hair_limit_m);
    r.face_offset_m = bound(pressure.map(v => v * 0.000005 * p.face_gain), p.face_limit_m);
    if (!windActive || !p.hair_gain || !p.hair_limit_m) { r.hair_offset_m = zero(); r.hair_velocity_mps = zero(); }
    if (!p.body_limit_m) {
      r.body_offset_m = zero(); r.body_velocity_mps = zero(); r.body_force_n = zero();
    }
    // Turning the wind (or this actor's wind response) off removes loading. It
    // does not undo a slide. Existing velocity settles against the same floor;
    // only an explicit reset restores the earlier body position.
    const bodyEnvironment = windActive && p.body_enabled ? e : {...e, wind_mps: zero()};
    const count = dt > 0 ? Math.max(1, Math.ceil(dt / STEP - 1e-10)) : 0;
    const h = count ? dt / count : 0;
    for (let step = 0; step < count; step++) {
      if (windActive && p.hair_gain && p.hair_limit_m) {
        for (const i of [0, 2]) [r.hair_offset_m[i], r.hair_velocity_mps[i]] = damped(r.hair_offset_m[i], r.hair_velocity_mps[i], hairTarget[i], h);
        const hair = bound(r.hair_offset_m, p.hair_limit_m);
        if (magnitude(r.hair_offset_m) > p.hair_limit_m) r.hair_velocity_mps = zero();
        r.hair_offset_m = hair;
      }
      if (p.body_limit_m) bodyStep(r, p, bodyEnvironment, h);
    }
    return response(r);
  }
  function actors(stage) {
    object(stage, "stage");
    if (!Array.isArray(stage.performers)) throw new TypeError("stage.performers must be an array");
    const ids = new Set();
    for (const actor of stage.performers) {
      object(actor, "performer");
      if (typeof actor.id !== "string" || !actor.id || ids.has(actor.id)) throw new TypeError("performer IDs must be nonempty and unique");
      ids.add(actor.id);
    }
    return stage.performers;
  }
  function advance(stage, dt) {
    number(dt, "dt", 0, 1);
    const ps = actors(stage), e = environment(stage.influence || {});
    if (e.paused) return stage;
    const time = number(e.scene_time_s + dt, "scene_time_s", 0, 1e9);
    // Validate and calculate the whole scene before publishing any result.
    const next = ps.map(p => resolve(profile(p.influence || {}), e, p.response, dt, time));
    stage.influence = {...e, scene_time_s: time};
    ps.forEach((p, i) => { p.response = next[i]; });
    return stage;
  }
  function reset(stage, ids = null) {
    const ps = actors(stage), e = environment(stage.influence || {});
    if (ids !== null && (!Array.isArray(ids) || ids.some(id => typeof id !== "string"))) throw new TypeError("reset IDs must be an array or null");
    const selected = new Set(ids === null ? ps.map(p => p.id) : ids), known = new Set(ps.map(p => p.id));
    for (const id of selected) if (!known.has(id)) throw new RangeError(`Unknown performer: ${id}`);
    const changes = ps.filter(p => selected.has(p.id)).map(p => [p, emptyResponse(e.scene_time_s, profile(p.influence || {}).mass_kg * e.gravity_mps2)]);
    for (const [p, r] of changes) p.response = r;
    return changes.length;
  }

  function semanticLayer(mesh, root) {
    for (let node = mesh; node; node = node.parent) {
      if (node.userData?.layer === "hair" || node.userData?.layer === "face") return node.userData.layer;
      if (node === root) break;
    }
    return null;
  }
  function matrixElements(matrix, kind) {
    const m = matrix?.elements;
    if (!m || m.length !== 16 || !Array.from(m).every(Number.isFinite)) throw new Error(`Influence requires a finite ${kind} transform`);
    return m;
  }
  function localDelta(matrix, world, kind = "mesh") {
    const m = matrixElements(matrix, kind);
    const a=m[0], b=m[4], c=m[8], d=m[1], e=m[5], f=m[9], g=m[2], h=m[6], i=m[10];
    const det=a*(e*i-f*h)-b*(d*i-f*g)+c*(d*h-e*g);
    if (!Number.isFinite(det) || Math.abs(det)<1e-15) throw new Error(`Influence cannot deform a singular ${kind} transform`);
    const [x,y,z]=world;
    return [((e*i-f*h)*x+(c*h-b*i)*y+(b*f-c*e)*z)/det,
      ((f*g-d*i)*x+(a*i-c*g)*y+(c*d-a*f)*z)/det,
      ((d*h-e*g)*x+(b*g-a*h)*y+(a*e-b*d)*z)/det];
  }
  function skinBinding(mesh, count) {
    if (!mesh.isSkinnedMesh) return null;
    const skeleton = mesh.skeleton, indices = mesh.geometry.attributes.skinIndex, weights = mesh.geometry.attributes.skinWeight;
    if (!skeleton?.bones?.length || skeleton.bones.length !== skeleton.boneInverses?.length ||
        !indices || !weights || indices.itemSize !== 4 || weights.itemSize !== 4 ||
        indices.count !== count || weights.count !== count)
      throw new Error("complete four-joint skin indices and weights are required");
    matrixElements(mesh.bindMatrix, "bind"); matrixElements(mesh.bindMatrixInverse, "inverse bind");
    for (let index=0; index<skeleton.bones.length; index++) {
      matrixElements(skeleton.bones[index]?.matrixWorld, "joint");
      matrixElements(skeleton.boneInverses[index], "inverse bind");
    }
    const groups = [], known = new Map(), vertices = new Uint32Array(count);
    for (let k=0; k<count; k++) {
      const joints = [indices.getX(k), indices.getY(k), indices.getZ(k), indices.getW(k)];
      const amounts = [weights.getX(k), weights.getY(k), weights.getZ(k), weights.getW(k)];
      if (joints.some(j=>!Number.isInteger(j) || j<0 || j>=skeleton.bones.length) ||
          amounts.some(w=>!Number.isFinite(w) || w<0 || w>1) ||
          Math.abs(amounts.reduce((a,b)=>a+b,0)-1)>1e-3)
        throw new Error("skin indices and normalized weights must be valid");
      const key = joints.join(",") + ";" + amounts.join(",");
      if (!known.has(key)) { known.set(key, groups.length); groups.push({joints, amounts}); }
      vertices[k] = known.get(key);
    }
    return {groups, vertices};
  }
  function regionDeltas(region, world) {
    const {mesh, skin} = region;
    if (!skin) return [localDelta(mesh.matrixWorld, world)];
    // Match Three's complete vertex skin transform. Updating only matrixWorld
    // leaves attached meshes' bindMatrixInverse stale until the render call.
    mesh.updateMatrixWorld(true);
    const beforeSkin = mesh.matrixWorld.clone().multiply(mesh.bindMatrixInverse);
    const blended = mesh.bindMatrix.clone(), effective = mesh.bindMatrix.clone(), bones = new Map();
    return skin.groups.map(({joints, amounts}) => {
      blended.elements.fill(0);
      for (let slot=0; slot<4; slot++) {
        const weight=amounts[slot], index=joints[slot];
        if (!weight) continue;
        if (!bones.has(index)) {
          const bone=mesh.skeleton.bones[index], inverse=mesh.skeleton.boneInverses[index];
          bone?.updateWorldMatrix?.(true, false);
          matrixElements(bone?.matrixWorld, "joint"); matrixElements(inverse, "inverse bind");
          bones.set(index, bone.matrixWorld.clone().multiply(inverse));
        }
        const elements=bones.get(index).elements;
        for (let at=0; at<16; at++) blended.elements[at] += weight*elements[at];
      }
      effective.copy(beforeSkin).multiply(blended).multiply(mesh.bindMatrix);
      return localDelta(effective, world, "skin");
    });
  }
  function bind(root, options = {}) {
    if (!root?.traverse) throw new TypeError("Influence binding needs a loaded mesh root");
    const physicalHeight = number(options.physicalHeightM ?? PHYSICAL_HEIGHT_M, "physicalHeightM", 0.05, 50);
    const regions = [], reasons = [];
    root.traverse(mesh => {
      if (!mesh.isMesh) return;
      const layer = semanticLayer(mesh, root);
      if (!layer) return;
      // Eyes tagged as face are separate rigid surfaces. The deformable facial
      // surface is explicitly marked or carries its authored expression shapes.
      if (layer === "face" && mesh.userData?.part !== "face_mesh" && !mesh.morphTargetInfluences?.length) return;
      const source = mesh.geometry, position = source?.attributes?.position, normal = source?.attributes?.normal;
      if (!position || !normal || position.itemSize !== 3 || normal.itemSize !== 3 || position.count !== normal.count || position.isInterleavedBufferAttribute || normal.isInterleavedBufferAttribute) {
        reasons.push(`${mesh.name || layer}: independent position/normal data is required`); return;
      }
      if ([position, normal].some(attribute => attribute.normalized ||
          !(attribute.array instanceof Float32Array || attribute.array instanceof Float64Array))) {
        reasons.push(`${mesh.name || layer}: floating-point position/normal data is required`); return;
      }
      const saved = new position.array.constructor(position.array), normals = new normal.array.constructor(normal.array);
      if (!saved.every(Number.isFinite) || !normals.every(Number.isFinite)) { reasons.push(`${mesh.name || layer}: invalid geometry`); return; }
      let low = Infinity, high = -Infinity;
      for (let at=1; at<saved.length; at+=3) { low=Math.min(low,saved[at]); high=Math.max(high,saved[at]); }
      const height = high-low;
      if (!(height > 1e-8)) { reasons.push(`${mesh.name || layer}: region has no vertical extent`); return; }
      let skin;
      try { skin = skinBinding(mesh, position.count); }
      catch (error) { reasons.push(`${mesh.name || layer}: ${error.message}`); return; }
      const geometry = source.clone(); mesh.geometry = geometry;
      const weights = new Float32Array(position.count), slopes = new Float32Array(position.count);
      for (let k=0; k<position.count; k++) {
        const u = Math.max(0, Math.min(1, (saved[k*3+1]-low)/height));
        if (layer === "hair") { const s=1-u; weights[k]=s*s*(3-2*s); slopes[k]=-6*s*(1-s)/height; }
        else { weights[k]=16*u*u*(1-u)*(1-u); slopes[k]=32*u*(1-u)*(1-2*u)/height; }
      }
      // Bound the continuous weight field, including between sparse vertices
      // (a box fringe has only top/bottom vertices, whose endpoint slopes are 0).
      const slopeBound = layer === "hair" ? 1.5/height : 16/(3*Math.sqrt(3)*height);
      regions.push({mesh, source, geometry, saved, normals, weights, slopes, layer, skin,
        minSlope: -slopeBound, maxSlope: layer === "hair" ? 0 : slopeBound});
    });
    const capabilities = {hair: regions.some(r=>r.layer==="hair"), face: regions.some(r=>r.layer==="face"),
      hair_meshes: regions.filter(r=>r.layer==="hair").length, face_meshes: regions.filter(r=>r.layer==="face").length,
      physical_height_m: physicalHeight, model: "bounded_wind_v1"};
    if (!capabilities.hair) reasons.push("No authored deformable hair region");
    if (!capabilities.face) reasons.push("No authored deformable facial surface");
    capabilities.reason = reasons.join("; ");
    let applied = [], disposed = false, last = {hair: 0, face: 0, unsupported: [], limited: []};
    function restore() {
      for (const r of applied) {
        r.geometry.attributes.position.array.set(r.saved); r.geometry.attributes.normal.array.set(r.normals);
        r.geometry.attributes.position.needsUpdate = true; r.geometry.attributes.normal.needsUpdate = true;
      }
      applied = [];
    }
    return {
      capabilities,
      apply(value) {
        if (disposed) throw new Error("Influence binding is disposed");
        restore();
        if (value == null) return (last = {hair: 0, face: 0, unsupported: [], limited: []});
        const r = response(value), plans = [];
        const report = {hair: 0, face: 0, unsupported: [], limited: []};
        for (const layer of ["hair", "face"]) if (!capabilities[layer] && magnitude(r[`${layer}_offset_m`]) > 0) report.unsupported.push(layer);
        root.updateWorldMatrix?.(true, true);
        for (const region of regions) {
          const wanted = r[`${region.layer}_offset_m`];
          if (!magnitude(wanted)) continue;
          let deltas = regionDeltas(region, wanted.map(v=>v/physicalHeight));
          const compression = deltas.reduce((value, delta) =>
            Math.min(value, region.minSlope*delta[1], region.maxSlope*delta[1]), 0);
          // Walking can tilt a very thin fringe into the wind. Bound its local
          // response before it folds over; a valid director limit must not make
          // the whole actor disappear. This deterministic mesh guard is reported
          // separately from the recorded channel displacement and physics state.
          if (compression < -0.9) {
            const scale = -0.9 / compression;
            deltas = deltas.map(delta=>delta.map(v=>v*scale));
            report.limited.push({mesh: region.mesh.name || region.layer, channel: region.layer, scale});
          }
          plans.push([region, deltas]);
        }
        try {
          for (const [region, deltas] of plans) {
            const {geometry, saved, normals, weights, slopes, layer, skin} = region;
            const vertices=geometry.attributes.position.array, ns=geometry.attributes.normal.array;
            applied.push(region);
            for (let k=0; k<weights.length; k++) {
              const j=k*3, d=deltas[skin ? skin.vertices[k] : 0];
              for (let axis=0; axis<3; axis++) {
                const value=saved[j+axis]+d[axis]*weights[k];
                if (!Number.isFinite(vertices instanceof Float32Array ? Math.fround(value) : value))
                  throw new RangeError("Wind response overflowed a finite position buffer");
                vertices[j+axis]=value;
              }
              // Inverse transpose of I + displacement ⊗ grad(weight), preserving
              // authored normals and their creases instead of averaging seams.
              const dot=d[0]*normals[j]+d[1]*normals[j+1]+d[2]*normals[j+2];
              const ny=normals[j+1]-slopes[k]*dot/(1+slopes[k]*d[1]);
              const length=Math.hypot(normals[j],ny,normals[j+2]);
              if (!(length>1e-12) || !Number.isFinite(length)) throw new RangeError("Wind response produced an invalid normal");
              ns[j]=normals[j]/length; ns[j+1]=ny/length; ns[j+2]=normals[j+2]/length;
            }
            geometry.attributes.position.needsUpdate=true; geometry.attributes.normal.needsUpdate=true;
            report[layer]++;
          }
        } catch (error) { restore(); throw error; }
        return (last=report);
      },
      restore,
      status() { return {...last, unsupported: last.unsupported.slice(), limited: last.limited.map(x=>({...x}))}; },
      dispose() {
        if (disposed) return;
        restore();
        for (const r of regions) { if (r.mesh.geometry === r.geometry) r.mesh.geometry=r.source; r.geometry.dispose(); }
        disposed=true;
      },
    };
  }

  const api = Object.freeze({version: VERSION, physicalHeightM: PHYSICAL_HEIGHT_M, maxDeformationM: MAX_DEFORMATION_M, defaults, environment, profile, response,
    emptyResponse, advance, reset, bind});
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  global.PubCastInfluence = api;
})(typeof window !== "undefined" ? window : globalThis);
