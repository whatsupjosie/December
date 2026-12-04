from __future__ import annotations

import pytest

from modules.voxel_studio_integration import VoxelStudioIntegration


class AssetManager:
    def get_active_scene(self):
        return None


class StudioControl:
    pass


@pytest.mark.asyncio
async def test_unconnected_native_hooks_never_report_registered():
    integration = VoxelStudioIntegration(AssetManager(), StudioControl())

    assert await integration.register_preflight_hooks() is False
    status = integration.get_integration_status()
    assert status["native_preflight_hooks_active"] is False
    assert status["native_scene_sync_on_roll"] is False
    assert status["voxel_manager_connected"] is True
    assert status["studio_control_connected"] is True
    assert status["active_scene"] is None
