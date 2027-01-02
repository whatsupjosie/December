'use strict';

(() => {
  const form = document.getElementById('patch-form');
  const inputs = form.querySelector('fieldset');
  const panel = form.closest('details');
  const library = document.getElementById('patch-library');
  const sceneId = 'pubworld_stage';
  const kind = form.elements.patch_kind;
  const save = document.getElementById('patch-save');
  const status = document.getElementById('patch-status');
  const picker = document.getElementById('patch-picker');
  const pick = document.getElementById('patch-pick');
  const outline = document.getElementById('patch-region');
  let selectedRegion = null;
  let dragStart = null;
  let pending = null;
  let requestGeneration = 0;

  function forgetProposal(message) {
    pending = null;
    clearVisualPatchPreview();
    requestGeneration++;
    save.disabled = true;
    status.textContent = message;
  }

  function finishPicking() {
    picker.style.pointerEvents = 'none';
    pick.setAttribute('aria-pressed', 'false');
    pick.textContent = 'Select region';
    dragStart = null;
  }

  function showRegion(region) {
    outline.hidden = !region;
    picker.hidden = false;
    if (region) {
      outline.style.left = `${region.x * 100}%`;
      outline.style.top = `${region.y * 100}%`;
      outline.style.width = `${region.width * 100}%`;
      outline.style.height = `${region.height * 100}%`;
    }
  }

  function setRegion(region) {
    finishPicking();
    selectedRegion = region;
    showRegion(region);
    forgetProposal(region ? 'Stage area selected.' : 'Select the area that needs repair.');
  }

  function point(event) {
    const bounds = picker.getBoundingClientRect();
    return {
      x: Math.min(1, Math.max(0, (event.clientX - bounds.left) / bounds.width)),
      y: Math.min(1, Math.max(0, (event.clientY - bounds.top) / bounds.height)),
    };
  }

  function rectangle(end) {
    return {x: Math.min(dragStart.x, end.x), y: Math.min(dragStart.y, end.y),
      width: Math.abs(dragStart.x - end.x), height: Math.abs(dragStart.y - end.y)};
  }

  pick.addEventListener('click', () => {
    if (pick.getAttribute('aria-pressed') === 'true') {
      setRegion(null);
      return;
    }
    selectedRegion = null;
    showRegion(null);
    picker.style.pointerEvents = 'auto';
    pick.setAttribute('aria-pressed', 'true');
    pick.textContent = 'Cancel selection';
    forgetProposal('Drag a rectangle over the stage.');
  });
  document.getElementById('patch-full-frame').addEventListener('click', () => {
    setRegion({x: 0, y: 0, width: 1, height: 1});
  });
  picker.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    dragStart = point(event);
    picker.setPointerCapture(event.pointerId);
  });
  picker.addEventListener('pointermove', event => {
    if (dragStart && event.isPrimary) showRegion(rectangle(point(event)));
  });
  picker.addEventListener('pointerup', event => {
    if (!dragStart || !event.isPrimary) return;
    const region = rectangle(point(event));
    setRegion(region.width > 0.005 && region.height > 0.005 ? region : null);
  });
  picker.addEventListener('pointercancel', () => setRegion(null));
  function addRefit(prop) {
    const details = document.createElement('details');
    const title = document.createElement('summary');
    title.textContent = 'Remeasure for production · ' + prop.label;
    const editor = document.createElement('form');
    const fields = document.createElement('fieldset');
    const legend = document.createElement('legend');
    const source = prop.variants.find(v => v.variant_id === 'adaptive_overlay');
    legend.textContent = `${source.performer_id} · ${source.object_type} ${source.object_id}. Enter fresh measurements. The original asset stays unchanged.`;
    fields.append(legend);
    for (const name of ['performer_height', 'prop_height', 'prop_width', 'prop_depth']) {
      const label = form.elements[name].closest('label').cloneNode(true);
      label.querySelector('input').value = '';
      fields.append(label);
    }
    const resolution = document.createElement('label');
    resolution.textContent = 'Resolution ';
    const mode = document.createElement('select');
    mode.name = 'resolution';
    const fine=['balanced','meticulous'].includes(source.repair_effort?.effort);
    if(fine)mode.add(new Option('Keep original fine detail', 'source'));
    mode.add(new Option('Fine', 'balanced'));
    mode.add(new Option('Extra-fine', 'meticulous'));
    if(fine)mode.add(new Option('Standard detail', 'live'));
    resolution.append(mode);
    fields.append(resolution);
    const color = form.elements.surface_color.closest('label').cloneNode(true);
    color.querySelector('input').value = source.surface_color || prop.blocks[0]?.color || '#8a7f72';
    fields.append(color);
    const preview = document.createElement('button');
    preview.className = 'mini-btn';
    preview.type = 'submit';
    preview.textContent = 'Preview measured fit';
    const message = document.createElement('p');
    message.setAttribute('role', 'status');
    fields.append(preview, message);
    editor.append(fields);
    details.append(title, editor);
    library.append(details);
    editor.addEventListener('input', () => {
      forgetProposal('Preview again after changing measurements.');
      message.textContent = '';
    });
    editor.addEventListener('submit', async event => {
      event.preventDefault();
      if (inputs.disabled) return;
      forgetProposal('Calculating the measured fit…');
      const generation = requestGeneration;
      const body = {...Object.fromEntries(new FormData(editor)), expected_updated_at: prop.updated_at};
      const url = `/api/studio25d/voxel-props/assets/${encodeURIComponent(prop.prop_id)}/refit`;
      inputs.disabled = fields.disabled = true;
      try {
        const result = await sendJSON(url, body);
        if (generation !== requestGeneration) return;
        showVisualPatchPreview(result.preview);
        pending = {refitURL: url, body: {...body, approve_digest: result.digest}};
        status.textContent = message.textContent = result.message + ' Review the measured fit, then use Approve and save above.';
        save.disabled = false;
      } catch (error) {
        if (generation === requestGeneration) status.textContent = message.textContent = error.message;
      } finally {
        inputs.disabled = fields.disabled = false;
      }
    });
  }

  const channelId = new URLSearchParams(location.search).get('fit_channel');
  const fitChannel = window.BroadcastChannel && /^[a-f0-9-]{36}$/.test(channelId)
    ? new BroadcastChannel('pubcast-fit-' + channelId) : null;
  if (fitChannel) fitChannel.onmessage = ({data}) => {
    if (data?.selected === selectedFit) status.textContent = 'Selected in Studio. Return there to review and save placement.';
  };
  let selectedFit = null;
  function showSavedProp(prop, production) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'mini-btn';
    button.textContent = `Preview ${prop.label}`;
    button.addEventListener('click', async () => {
      try {
        forgetProposal(`Previewing saved patch ${prop.label}.`);
        showVisualPatchPreview(prop);
      } catch (error) {
        status.textContent = error.message;
      }
    });
    library.append(button);
    if (prop.visual_patch_approved) {
      const toggle = document.createElement('button');
      toggle.type = 'button';
      toggle.className = 'mini-btn';
      const retired = prop.retired_at != null;
      toggle.textContent = (retired ? 'Restore ' : 'Retire ') + prop.label;
      toggle.addEventListener('click', async () => {
        if (inputs.disabled) return;
        toggle.disabled = true;
        try {
          const response = await fetch(`/api/studio25d/voxel-props/assets/${encodeURIComponent(prop.prop_id)}/retirement`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({retired: !retired, expected_updated_at: prop.updated_at}),
          });
          const result = await response.json();
          if (!response.ok) throw new Error(result.detail || 'Patch status could not be changed.');
          forgetProposal((retired ? 'Restored ' : 'Retired ') + prop.label + '.');
          await loadSavedPatches();
        } catch (error) {
          status.textContent = error.message;
        } finally {
          toggle.disabled = false;
        }
      });
      library.append(toggle);
      if (retired) return;
    }
    const requiresRemeasure = !prop.measured_mesh_approved && prop.variants.some(variant =>
      variant.variant_id === "adaptive_overlay" &&
      (variant.quality_assurance?.requires_remeasure_before_bake === true ||
       variant.repair_effort?.requires_remeasure_before_bake === true ||
       ['balanced', 'meticulous'].includes(variant.repair_effort?.effort)));
    if (requiresRemeasure) {
      const note = document.createElement("p");
      note.textContent = "Finer preview saved; remeasurement required before mesh export or production placement.";
      library.append(note);
    }
    if (prop.visual_patch_approved && prop.variants.some(v=>v.variant_id==='adaptive_overlay')) addRefit(prop);
    if (prop.visual_patch_approved && !requiresRemeasure && production && !production.has(prop.prop_id)) {
      const note = document.createElement('p');
      note.textContent = 'This saved patch is outside the Studio production catalog.';
      library.append(note);
    }
    if (production?.has(prop.prop_id)) {
      if (fitChannel && prop.variants.some(v => v.variant_id === 'adaptive_overlay' &&
          v.temporary && v.performer_id === studioPerformer)) {
        const send = document.createElement('button');
        send.type = 'button';
        send.className = 'mini-btn';
        send.textContent = 'Select in Studio · ' + prop.label;
        send.addEventListener('click', () => {
          selectedFit = prop.prop_id;
          status.textContent = 'Waiting for the original Studio set. You can also refresh approved props there.';
          fitChannel.postMessage({prop_id: selectedFit});
        });
        library.append(send);
      }
      const download = document.createElement('button');
      download.type = 'button';
      download.className = 'mini-btn';
      download.textContent = `Download GLB for ${prop.label}`;
      download.addEventListener('click', async () => {
        download.disabled = true;
        try {
          const response = await fetch(`/api/studio25d/voxel-props/assets/${encodeURIComponent(prop.prop_id)}/glb`);
          if (!response.ok) {
            const result = await response.json().catch(() => ({}));
            throw new Error(result.detail || 'The GLB could not be prepared.');
          }
          const url = URL.createObjectURL(await response.blob());
          const link = document.createElement('a');
          link.href = url;
          link.download = `${prop.prop_id}.glb`;
          document.body.append(link);
          link.click();
          link.remove();
          setTimeout(() => URL.revokeObjectURL(url), 30000);
        } catch (error) {
          status.textContent = error.message;
        } finally {
          download.disabled = false;
        }
      });
      library.append(download);
    }
  }

  async function productionCatalog() {
    if (window.ReachAuth && !window.ReachAuth.getToken() && (await window.ReachAuth.status()).auth_enforced) return null;
    const response = await fetch('/api/studio25d/voxel-props/assets');
    if (response.status === 403) return null;
    if (!response.ok) throw new Error('Studio production eligibility is unavailable.');
    const {props} = await response.json();
    return new Set(props.map(prop => prop.prop_id));
  }

  async function loadSavedPatches() {
    const [response, production] = await Promise.all([
      fetch(`/api/pubworld/props?scene_id=${sceneId}`),
      productionCatalog().catch(error => { status.textContent = error.message; return null; }),
    ]);
    if (!response.ok) throw new Error('Saved patches could not be loaded.');
    const {props} = await response.json();
    library.replaceChildren();
    for (const prop of props) {
      if (prop.variants.some(variant => ['live_overlay', 'adaptive_overlay'].includes(variant.variant_id))) {
        showSavedProp(prop, production);
      }
    }
  }

  panel.addEventListener('toggle', () => {
    if (!panel.open) {
      setRegion(null);
      return;
    }
    loadSavedPatches().catch(error => { status.textContent = error.message; });
  });
  if (location.hash === '#visual-patch') {
    panel.open = true;
    panel.scrollIntoView({block: 'nearest'});
  }
  const tailOption = document.getElementById('patch-tail-option');
  const wingOption = document.getElementById('patch-wing-option');
  const propType = form.elements.object_type;
  const tailClearance = form.elements.tail_clearance;
  const wingClearance = form.elements.wing_clearance;
  function updateTailOption() {
    const chair = propType.value === 'chair';
    tailOption.hidden = tailClearance.disabled = !chair;
    wingOption.hidden = wingClearance.disabled = !chair;
    if (!chair) tailClearance.checked = wingClearance.checked = false;
  }
  propType.addEventListener('change', updateTailOption);
  updateTailOption();
  form.addEventListener('input', () => {
    forgetProposal('Ready for a new proposal.');
  });
  kind.addEventListener('change', () => {
    const fitting = kind.value === 'adaptive_extension';
    const costume = document.getElementById('patch-costume');
    const fit = document.getElementById('patch-fit');
    costume.hidden = costume.disabled = fitting;
    fit.hidden = fit.disabled = !fitting;
    setRegion(null);
    if (fitting) status.textContent = 'Enter the performer and prop measurements.';
  });

  const studioPerformer = new URLSearchParams(location.search).get('fit_performer');
  if (location.hash === '#visual-patch' && studioPerformer?.length && studioPerformer.length <= 80) {
    kind.value = 'adaptive_extension';
    form.elements.performer_id.value = studioPerformer;
    kind.dispatchEvent(new Event('change'));
  }

  async function sendJSON(url, body) {
    const response = await fetch(url, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body),
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail) ? result.detail[0]?.msg : result.detail;
      throw new Error(detail || `Request failed (${response.status})`);
    }
    return result;
  }

  form.addEventListener('submit', async event => {
    event.preventDefault();
    forgetProposal('Preparing a proposal…');
    const body = Object.fromEntries(new FormData(form));
    body.scene_id = sceneId;
    if (body.patch_kind === 'visual_patch') {
      if (!selectedRegion) {
        status.textContent = 'Select a stage region or use the full view.';
        return;
      }
      body.region = selectedRegion;
    } else {
      body.tail_clearance = body.object_type === 'chair' && tailClearance.checked;
      body.wing_clearance = body.object_type === 'chair' && wingClearance.checked;
    }
    const generation = requestGeneration;
    inputs.disabled = true;
    try {
      const result = await sendJSON('/api/visual-patch/propose', body);
      if (requestGeneration !== generation) return;
      status.textContent = result.message;
      if (result.proposal) {
        showVisualPatchPreview(result.preview);
        pending = result;
        const dimensions = result.proposal.dimensions || result.proposal.voxel_patch?.dimensions;
        if (dimensions) status.textContent += ` Size ${dimensions.join(' × ')} voxels.`;
        save.disabled = false;
      }
    } catch (error) {
      if (requestGeneration === generation) status.textContent = error.message;
    } finally {
      inputs.disabled = false;
    }
  });

  save.addEventListener('click', async () => {
    if (!pending || inputs.disabled) return;
    const generation = requestGeneration;
    inputs.disabled = true;
    status.textContent = 'Saving the approved patch…';
    try {
      const result = pending.refitURL ? await sendJSON(pending.refitURL, pending.body) : await sendJSON('/api/visual-patch/approve', {
        scene_id: pending.scene_id,
        patch_kind: pending.patch_kind,
        proposal: pending.proposal,
        label: pending.label,
        approval: {state: 'approved'},
      });
      if (requestGeneration !== generation) {
        await loadSavedPatches();
        return;
      }
      finishPicking();
      showRegion(null);
      selectedRegion = null;
      forgetProposal(`Saved to this scene as ${result.prop.label}.`);
      await loadSavedPatches();
    } catch (error) {
      status.textContent = error.message;
    } finally {
      inputs.disabled = false;
    }
  });
})();
