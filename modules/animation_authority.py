from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import math
from typing import Any, Dict, List


@dataclass(order=True)
class AnimationCommand:
    priority: int
    layer: str = field(compare=False)
    weight: float = field(compare=False, default=1.0)
    pose: Dict[str, Any] = field(compare=False, default_factory=dict)


class AnimationAuthority:
    """Single arbitration contract; does not own performer position.

    Bone transforms preserve the established highest-priority-wins contract.
    Non-bone expressive channels are independently resolved. A zero-weight
    layer never owns a channel. Weights are carried with the winning values,
    not falsely reported as having been blended into the geometry.
    """
    CHANNELS = ("morphs", "weights", "energy", "motion", "gesture", "voice",
                "affect_state", "dramatic_intensity")

    def __init__(self) -> None:
        self._commands: Dict[str, List[AnimationCommand]] = {}

    def submit(self, performer_id: str, layer: str, pose: Dict[str, Any], priority: int = 50, weight: float = 1.0) -> None:
        weight = float(weight)
        if not math.isfinite(weight):
            raise ValueError("animation weight must be finite")
        command = AnimationCommand(priority=int(priority), layer=str(layer),
                                   weight=max(0.0, min(1.0, weight)), pose=deepcopy(pose or {}))
        commands = [item for item in self._commands.get(performer_id, []) if item.layer != command.layer]
        commands.append(command)
        self._commands[performer_id] = sorted(commands, reverse=True)

    def clear_layer(self, performer_id: str, layer: str) -> None:
        remaining = [item for item in self._commands.get(performer_id, []) if item.layer != layer]
        if remaining:
            self._commands[performer_id] = remaining
        else:
            self._commands.pop(performer_id, None)

    def resolve(self, performer_id: str) -> Dict[str, Any]:
        bones: Dict[str, Any] = {}
        channels: Dict[str, Any] = {}
        owners: Dict[str, Any] = {}
        layers = []
        for command in self._commands.get(performer_id, []):
            meta = {"layer": command.layer, "priority": command.priority, "weight": command.weight}
            layers.append(meta)
            if command.weight == 0:
                continue
            for bone, transform in (command.pose.get("bones") or {}).items():
                if bone not in bones:
                    bones[bone] = deepcopy(transform)
                    owners["bones." + bone] = dict(meta)
            for name in self.CHANNELS:
                if name not in command.pose:
                    continue
                value = command.pose[name]
                if isinstance(value, dict):
                    target = channels.setdefault(name, {})
                    if not isinstance(target, dict):
                        continue
                    for key, part in value.items():
                        if key not in target:
                            target[key] = deepcopy(part)
                            owners[name + "." + key] = dict(meta)
                elif name not in channels:
                    channels[name] = deepcopy(value)
                    owners[name] = dict(meta)
        return {"animation": "resolved", "layers": layers, "bones": bones,
                "channels": channels, "owners": owners}
