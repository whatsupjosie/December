/* Correct one identified export defect in memory, before avatar normalization.
 * Pete's v5.6 builder writes world-space mesh vertices and translated joints,
 * but emits identity inverse binds for every joint. Rest skinning then applies
 * those translations twice: the pelvis covers the head and the eyes float away.
 * Reconstructing the inverse rest transforms preserves the authored geometry.
 * Other exports, and Pete files with actual inverse binds, are left untouched.
 */
(function (global) {
  "use strict";
  const GENERATOR = "Rear View Foresight PubCast AI v5.6 — Pete Avatar Builder";
  function identity(matrix) {
    const a = matrix?.elements;
    return a?.length === 16 && Array.from(a).every((v, i) => Number.isFinite(v) &&
      Math.abs(v - (i % 5 === 0 ? 1 : 0)) < 1e-8);
  }
  function repair(root, document) {
    if (document?.asset?.generator !== GENERATOR || document.extras?.character !== "Pete" ||
        document.extras?.pubcast_version !== "5.6" || document.skins?.length !== 1 ||
        document.skins[0].name !== "pete_rig_56" || document.skins[0].joints?.length !== 56 ||
        document.animations?.length || !root?.traverse) return null;
    const meshes = [];
    root.updateMatrixWorld(true);
    root.traverse(node => { if (node.isSkinnedMesh) meshes.push(node); });
    if (meshes.length !== 28 || meshes.some(mesh => !identity(mesh.bindMatrix) || !identity(mesh.matrixWorld))) return null;
    const skeletons = new Set(meshes.map(mesh => mesh.skeleton));
    for (const skeleton of skeletons) {
      if (!skeleton || skeleton.bones.length !== 56 || skeleton.boneInverses.length !== 56 ||
          skeleton.bones[0]?.name !== "root" || skeleton.bones[1]?.name !== "pelvis" ||
          skeleton.bones[6]?.name !== "head" || skeleton.bones[40]?.name !== "hair_top" ||
          !skeleton.boneInverses.every(identity)) return null;
      if (!skeleton.bones.every(bone => bone && Array.from(bone.matrixWorld.elements).every(Number.isFinite) &&
          Math.abs(bone.matrixWorld.determinant()) > 1e-12)) return null;
      if (skeleton.bones.every(bone => identity(bone.matrixWorld))) return null;
    }
    // SkeletonUtils.clone shares the source inverse array. Allocate a new array
    // and new matrices instead of calculateInverses(), which mutates that array.
    const repaired = Array.from(skeletons, skeleton => [skeleton,
      skeleton.bones.map(bone => bone.matrixWorld.clone().invert())]);
    for (const [skeleton, inverses] of repaired) {
      skeleton.boneInverses = inverses;
      skeleton.update();
    }
    return {id: "pete_v56_identity_inverse_binds", meshes: meshes.length, joints: 56,
      source_unchanged: true};
  }
  const api = Object.freeze({repair});
  if (typeof module === "object" && module.exports) module.exports = api;
  global.PubCastGlbBindPoseRepair = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
