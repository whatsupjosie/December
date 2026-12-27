/** Blend a retained seat pose from the loaded rig. Other body controls take priority. */
export function advanceStudioSeat(instance, seated, poseOwnsBody, dt) {
  if (seated && !poseOwnsBody && instance.studioSeat === undefined) {
    const clip = instance.clipAssets.find(candidate =>
      /^sit[ _-]?idle$/i.test(candidate.name.split("|").at(-1)));
    // Use a distinct action so the normal gesture and held-act layers retain their own state.
    instance.studioSeat = clip && instance.mixer
      ? {action: instance.mixer.clipAction(clip.clone()), weight: 0, playing: false}
      : null;
  }
  const seat = instance.studioSeat;
  if (!seat) return 0;
  const desired = seated && !poseOwnsBody;
  if (desired && !seat.playing) {
    seat.action.reset().setEffectiveWeight(0).play();
    seat.playing = true;
  }
  seat.weight = poseOwnsBody ? 0 : desired
    ? Math.min(1, seat.weight + dt * 6)
    : Math.max(0, seat.weight - dt * 6);
  if (seat.playing) {
    seat.action.setEffectiveWeight(seat.weight);
    if (!desired && seat.weight === 0) {
      seat.action.stop();
      seat.playing = false;
    }
  }
  return seat.weight;
}
