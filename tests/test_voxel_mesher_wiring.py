"""The voxel mesher behind the distributed engine's voxel_render step (wired 2026-12-11).

modules/wired/voxel_renderer.render_voxel_work replaced a placeholder that returned
b"rendered". These tests run the real mesher and the real engine handler.
"""
import asyncio
import struct

from modules.evo.distributed_engine import DistributedEngineNode, EngineConfig, EngineMode, WorkUnit
import modules.wired.voxel_renderer as vr


def _grid(size, fill, colour=5):
    vox = bytearray(size ** 3)
    for x in range(size):
        for y in range(size):
            for z in range(size):
                if fill(x, y, z):
                    vox[x * size * size + y * size + z] = colour
    return struct.pack("<iiII", 0, 0, 0, size) + bytes(vox)


def _mesh(data, **metadata):
    return vr.decode_mesh_bytes(vr.render_voxel_work(data, metadata))


def _tris(mesh):
    return len(mesh["indices"]) // 3


def test_solid_block_keeps_only_its_outer_faces():
    mesh = _mesh(_grid(3, lambda *a: True), lod=0)
    assert _tris(mesh) == 54 * 2          # 6 sides x 9 faces, interior hidden
    assert len(mesh["vertices"]) == 54 * 4
    assert mesh["colors"].any()


def test_face_shared_by_two_voxels_is_dropped(tmp_path):
    def chunk(cid, content, children=b""):
        return cid + struct.pack("<ii", len(content), len(children)) + content + children
    size = chunk(b"SIZE", struct.pack("<iii", 2, 1, 1))
    xyzi = chunk(b"XYZI", struct.pack("<i", 2) + bytes([0, 0, 0, 10, 1, 0, 0, 20]))
    path = tmp_path / "two.vox"
    path.write_bytes(b"VOX " + struct.pack("<i", 150) + chunk(b"MAIN", b"", size + xyzi))
    mesh = _mesh(b"", vox_path=str(path), lod=0)
    assert _tris(mesh) == 10 * 2          # 12 faces, the 2 touching ones culled


def test_far_billboard_is_one_quad_with_four_vertices():
    mesh = _mesh(_grid(3, lambda *a: True), lod=3)
    assert len(mesh["vertices"]) == 4      # was reported as 1 before the fix
    assert _tris(mesh) == 2


def test_triangle_budget_is_respected(monkeypatch):
    monkeypatch.setattr(vr, "LOD_TRIANGLE_BUDGET", [10, 2_000, 500, 2])
    mesh = _mesh(_grid(8, lambda *a: True), lod=0)
    assert _tris(mesh) == 10               # was 24 before the fix


def test_empty_and_bad_input_give_an_empty_mesh_not_an_error():
    assert _tris(_mesh(_grid(2, lambda *a: False), lod=0)) == 0
    assert _tris(_mesh(b"first source")) == 0


def test_engine_voxel_step_returns_a_real_mesh():
    async def run():
        node = DistributedEngineNode(EngineConfig(engine_id="mesh-check", mode=EngineMode.STANDBY))
        good = WorkUnit("w1", "voxel_render", data=_grid(3, lambda *a: True), metadata={"lod": 0})
        bad = WorkUnit("w2", "voxel_render", data=b"first source")
        await node._process_work(good)
        await node._process_work(bad)
        return good, bad
    good, bad = asyncio.run(run())
    assert good.completed and good.error is None
    assert good.result != b"rendered"
    assert _tris(vr.decode_mesh_bytes(good.result)) == 108
    assert bad.completed and _tris(vr.decode_mesh_bytes(bad.result)) == 0
