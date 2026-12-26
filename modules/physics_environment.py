"""Shared physical assumptions for the existing voxel consequence calculations.

The default is an ordinary Earth environment, as requested for Los Angeles.
9.80665 m/s² is conventional standard gravity, not a surveyed local value.
``air_drag`` is a linear velocity damping coefficient in 1/s inherited from
the existing sandbox, not an atmospheric density or a calibrated material law.
This module does not own scene objects, advance a room clock, or drive a renderer.
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields, replace
import math
from numbers import Real
from typing import Any, ClassVar, Mapping, Sequence


STANDARD_EARTH_GRAVITY_M_S2 = 9.80665


def _finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite number")
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    return number


def _vector(value: Sequence[float], name: str) -> tuple[float, float, float]:
    if isinstance(value, (str, bytes)):
        raise ValueError(f"{name} must contain three finite numbers")
    try:
        if len(value) != 3:
            raise ValueError(f"{name} must contain three finite numbers")
        return tuple(_finite_number(v, name) for v in value)
    except TypeError as exc:
        raise ValueError(f"{name} must contain three finite numbers") from exc


@dataclass(frozen=True, slots=True)
class EnvironmentConfig:
    """Immutable environment and explicit theatrical controls, in SI units.

    Positive ``gravity_m_s2`` accelerates down the Y axis; zero and negative
    values deliberately allow weightlessness and reversed gravity. The first
    four positional fields preserve the original sandbox constructor. Floor
    and table heights remain scene geometry; they are not universal constants.

    ``realistic`` preserves the existing deformation estimator's material
    bounds. ``freeplay`` enables its theatrical mode and the chain's energy
    multiplier. Neither mode makes the approximate estimator a calibrated
    engineering model. Bone/joint limits remain separate, per-rig constraints.
    """

    gravity_m_s2: float = STANDARD_EARTH_GRAVITY_M_S2
    air_drag: float = 0.02
    table_surface_y: float = 1.10
    floor_y: float = 0.0
    physics_mode: str = field(default="realistic", kw_only=True)
    exaggeration_multiplier: float = field(default=1.0, kw_only=True)

    SCHEMA_VERSION: ClassVar[int] = 1
    MODEL_VERSION: ClassVar[str] = "linear_drag_v1"
    BASELINE: ClassVar[str] = "earth_los_angeles"

    def __post_init__(self) -> None:
        for name in ("gravity_m_s2", "air_drag", "table_surface_y", "floor_y", "exaggeration_multiplier"):
            object.__setattr__(self, name, _finite_number(getattr(self, name), name))
        if self.air_drag < 0:
            raise ValueError("air_drag must be nonnegative")
        if self.exaggeration_multiplier <= 0:
            raise ValueError("exaggeration_multiplier must be positive")
        if self.physics_mode not in ("realistic", "freeplay"):
            raise ValueError("physics_mode must be realistic or freeplay")
        if self.physics_mode == "realistic" and self.exaggeration_multiplier != 1.0:
            raise ValueError("an exaggeration multiplier requires freeplay mode")

    def with_overrides(self, **changes: Any) -> "EnvironmentConfig":
        unknown = set(changes) - {f.name for f in fields(self)}
        if unknown:
            raise ValueError(f"unknown environment fields: {', '.join(sorted(unknown))}")
        return replace(self, **changes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.SCHEMA_VERSION,
            "model_version": self.MODEL_VERSION,
            "baseline": self.BASELINE,
            "units": {"length": "m", "mass": "kg", "time": "s", "up_axis": "y"},
            **{f.name: getattr(self, f.name) for f in fields(self)},
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "EnvironmentConfig":
        if not isinstance(payload, Mapping):
            raise ValueError("environment must be an object")
        expected = set(cls().to_dict())
        if set(payload) != expected:
            raise ValueError("environment snapshot has missing or unknown fields")
        version = payload["schema_version"]
        if type(version) is not int or version != cls.SCHEMA_VERSION:
            raise ValueError("unsupported environment schema_version")
        if payload["model_version"] != cls.MODEL_VERSION:
            raise ValueError("unsupported environment model_version")
        if payload["baseline"] != cls.BASELINE:
            raise ValueError("unsupported environment baseline")
        if payload["units"] != cls().to_dict()["units"]:
            raise ValueError("unsupported environment units")
        return cls(**{f.name: payload[f.name] for f in fields(cls)})

    def trajectory_state(
        self, position: Sequence[float], velocity: Sequence[float], elapsed_seconds: float,
    ) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        """Position and velocity under constant gravity and linear damping.

        Exact solution of dv/dt = (0, -g, 0) - k*v, without contact response.
        This is independent of frame partitioning; collision detection and a
        shared fixed-step world scheduler remain callers' responsibilities.
        """
        start = _vector(position, "position")
        initial = _vector(velocity, "velocity")
        elapsed = _finite_number(elapsed_seconds, "elapsed_seconds")
        if elapsed < 0:
            raise ValueError("elapsed_seconds must be nonnegative")
        if elapsed == 0:
            return start, initial
        drag = self.air_drag
        if drag == 0:
            decay, travel, acceleration_travel = 1.0, elapsed, 0.5 * elapsed * elapsed
        else:
            x = drag * elapsed
            decay = math.exp(-x)
            if x < 1e-4:
                # Avoid cancellation as k tends to zero, including subnormals.
                travel = elapsed * (1 - x / 2 + x*x / 6 - x*x*x / 24)
                acceleration_travel = elapsed * elapsed * (0.5 - x / 6 + x*x / 24 - x*x*x / 120)
            else:
                travel = -math.expm1(-x) / drag
                acceleration_travel = (elapsed - travel) / drag
        acceleration = (0.0, -self.gravity_m_s2, 0.0)
        final_position = tuple(p + v * travel + a * acceleration_travel
                               for p, v, a in zip(start, initial, acceleration))
        final_velocity = tuple(v * decay + a * travel for v, a in zip(initial, acceleration))
        if not all(math.isfinite(v) for v in (*final_position, *final_velocity)):
            raise ValueError("trajectory exceeds finite numeric range")
        return final_position, final_velocity
