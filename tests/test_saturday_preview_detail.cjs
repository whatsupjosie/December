// Exercise the actual mounted page's preview geometry code using its vendored
// Three.js. This is not a browser or pixel-render acceptance test.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const THREE = require('../static/vendor/three-0.128.0/build/three.min.js');
const page = fs.readFileSync('static/pubworld_stage.html', 'utf8');
const start = page.indexOf('let patchPreviewMesh = null;');
const end = page.indexOf('function _flyInVoxels', start);
assert(start > 0 && end > start);
const previews = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const declarations = page.match(/const VOX_SIZE\s*=.*;\nconst VOX_GAP\s*=.*;/)[0];
const scene = new THREE.Scene();
const context = vm.createContext({THREE, scene, previews});
vm.runInContext(declarations + '\n' + page.slice(start, end), context);
const widths = [];
for (const preview of previews) {
    context.preview = preview;
    vm.runInContext('showVisualPatchPreview(preview)', context);
    const mesh = scene.getObjectByName('Visual Patch Preview');
    assert(mesh instanceof THREE.InstancedMesh);
    assert.equal(mesh.count, preview.blocks.length);
    assert.equal(scene.children.length, 1);
    const size = preview.variants[0].voxel_size;
    const expected = 0.5 * size / 0.035;
    assert(Math.abs(mesh.geometry.parameters.width - expected) < 1e-9);
    const matrix = new THREE.Matrix4();
    const bounds = new THREE.Box3();
    mesh.geometry.computeBoundingBox();
    for(let i=0;i<mesh.count;i++) {
        mesh.getMatrixAt(i,matrix);
        bounds.union(mesh.geometry.boundingBox.clone().applyMatrix4(matrix));
    }
    widths.push(bounds.getSize(new THREE.Vector3()).x);
}
// Finer voxels represent the same physical envelope to within one coarse cell.
assert(Math.max(...widths) - Math.min(...widths) < 0.65, widths);
vm.runInContext('clearVisualPatchPreview()', context);
assert.equal(scene.children.length, 0);
console.log('Mounted preview Three.js geometry: widths =', widths);
