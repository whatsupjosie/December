"""The sandbox must reject an unusable request before moving the live props."""
from dataclasses import asdict

import pytest

from modules.physics_environment import EnvironmentConfig
from modules.bubble_stack_pikpc.core import Vec3
from modules.bubble_stack_pikpc.sandbox import PubBlockSandbox, SandboxAction


def state(sandbox):
    return {
        "cup": asdict(sandbox.cup), "vase": asdict(sandbox.vase),
        "table": asdict(sandbox.table), "chair": asdict(sandbox.chair),
        "states": (sandbox.cup_state, sandbox.vase_state, sandbox.table_state, sandbox.chair_state),
        "last_resolution": sandbox.last_resolution,
    }


@pytest.mark.parametrize("action", [SandboxAction.SET_CUP_DOWN, SandboxAction.SLAM_CUP_DOWN,
                                   SandboxAction.PUSH_CUP_AWAY, SandboxAction.THROW_CUP])
def test_overflowing_theatrical_request_does_not_publish_nonfinite_state(action):
    sandbox = PubBlockSandbox(environment=EnvironmentConfig(
        physics_mode="freeplay", exaggeration_multiplier=1e308,
    ))
    before = state(sandbox)
    with pytest.raises(ValueError, match="finite numeric range"):
        sandbox.perform_cup_interaction(action, Vec3(1, 1, 1))
    assert state(sandbox) == before


@pytest.mark.parametrize("value", [float("nan"), float("inf"), 10**1000], ids=["nan", "inf", "oversized_integer"])
@pytest.mark.parametrize("mode", ["realistic", "freeplay"])
def test_invalid_force_is_rejected_before_mutation(value, mode):
    sandbox = PubBlockSandbox(environment=EnvironmentConfig(physics_mode=mode))
    before = state(sandbox)
    with pytest.raises(ValueError, match="finite"):
        sandbox.perform_cup_interaction(SandboxAction.THROW_CUP, Vec3(value, 1, 1))
    assert state(sandbox) == before


def test_trajectory_failure_keeps_last_successful_prop_state(monkeypatch):
    sandbox = PubBlockSandbox()
    sandbox.perform_cup_interaction(SandboxAction.SET_CUP_DOWN, Vec3(.01, 0, 0))
    before = state(sandbox)

    def failed_trajectory(*args, **kwargs):
        raise ValueError("trajectory exceeds finite numeric range")

    monkeypatch.setattr(sandbox, "_projectile_samples", failed_trajectory)
    with pytest.raises(ValueError, match="trajectory exceeds"):
        sandbox.perform_cup_interaction(SandboxAction.THROW_CUP, Vec3(1, 1, 1))
    assert state(sandbox) == before
