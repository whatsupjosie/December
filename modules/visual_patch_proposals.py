"""Connect the recovered proposal planners to PubWorld's approval workflow."""
from dataclasses import replace
from types import SimpleNamespace
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, model_validator

from modules.visual_patch_voxel_adapter import (AdaptiveClearanceError, adaptive_extension_to_pubworld_prop, visual_patch_to_pubworld_prop)
from runtime.spine.event_bus import EventBus
from runtime.spine.performers.contact import ContactObject
from runtime.spine.performers.interaction_fit import InteractionFitCoordinator
from runtime.spine.visual import VisualPatchWorkflow, parse_styling_request, workflow_request_from_payload
from runtime.spine.visual.styling_aide import STYLE_DOMAIN_REPAIR

Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
SceneID = Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=48)]
Measurement = Annotated[float, Field(gt=0, le=8)]
SurfaceColor = Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")]


class ScreenRegion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)


    @model_validator(mode="after")
    def inside_screen(self):
        if self.x + self.width > 1.0 or self.y + self.height > 1.0:
            raise ValueError("Region must fit inside the stage view")
        return self


class CostumePatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patch_kind: Literal["visual_patch"]
    scene_id: SceneID
    performer_id: Identifier
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    region: ScreenRegion


class PropFitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patch_kind: Literal["adaptive_extension"]
    scene_id: SceneID
    performer_id: Identifier
    object_id: Identifier
    object_type: Literal["chair", "desk"]
    performer_height: Measurement
    prop_height: Measurement
    prop_width: Measurement
    prop_depth: Measurement
    tail_clearance: StrictBool = False
    wing_clearance: StrictBool = False
    surface_color: SurfaceColor | None = None
    repair_effort: Literal["live", "balanced", "meticulous"] = "live"

    @model_validator(mode="after")
    def seat_clearance_only(self):
        if (self.tail_clearance or self.wing_clearance) and self.object_type != "chair":
            raise ValueError("Tail and wing clearance are only supported for chair seat extensions")
        return self


VisualProposalRequest = Annotated[CostumePatchRequest | PropFitRequest, Field(discriminator="patch_kind")]


def propose_visual_patch(request: CostumePatchRequest | PropFitRequest, actor: str) -> dict:
    """Plan a patch without emitting stage events or writing assets."""
    if isinstance(request, CostumePatchRequest):
        workflow = VisualPatchWorkflow(EventBus())
        inspection = workflow.handle_request(workflow_request_from_payload({
            "requester": {"requester_id": actor, "role": "director"},
            "performer_id": request.performer_id,
            "room_id": request.scene_id,
            "description": request.description,
            "selection": {"bounds": request.region.model_dump(), "target_ids": [request.performer_id]},
        }), emit=False)
        proposal = None
        message = "The description suggests a material adjustment. No geometry patch was proposed."
        if inspection.patch_needed:
            style = parse_styling_request(request.description, performer_id=request.performer_id, palette="match_outfit")
            plan = workflow.patch_kit.plan(replace(style, domain=STYLE_DOMAIN_REPAIR), emit=False)
            patch = workflow.patch_kit.patch_coordinator.build_patch(plan.actions[0]["payload"])
            if patch:
                proposal = {**patch.to_dict(), "description": request.description,
                            "screen_region": request.region.model_dump()}
                message = f"Suggested {patch.kind} patch at {patch.anchor_joint.replace('_', ' ')}."
        return _receipt(request, proposal, message, inspection.to_dict())

    # With entered height only, the recovered solver estimates the remaining body proportions.
    skeleton = SimpleNamespace(bind_pose={
        "root": {"position": [0, 0, 0]},
        "head": {"position": [0, request.performer_height, 0]},
    })
    performer = SimpleNamespace(performer_id=request.performer_id, avatar_skeleton=skeleton)
    if request.object_type == "chair":
        measurements = {"seat_height": request.prop_height, "seat_width": request.prop_width,
                        "seat_depth": request.prop_depth, "tail_clearance": request.tail_clearance}
        if request.wing_clearance:
            # The retained donor reads seated traits and derives folded-wing relief dimensions.
            measurements["avatar_profile"] = {"pose_profiles": {"seated": {"traits": ["wing"]}}}
    else:
        measurements = {"desk_height": request.prop_height, "surface_width": request.prop_width,
                        "surface_depth": request.prop_depth}
    # Reuse the donor’s actual resolution policy, not a separate preview solver.
    measurements["adaptive_prop_effort"] = request.repair_effort
    prop = ContactObject(request.object_id, request.object_type, [0, 0, 0], metadata=measurements)
    fit = InteractionFitCoordinator().evaluate(performer, prop, emit=False)
    proposal = next(iter(fit.adaptive_extensions), None)
    message = "The entered measurements did not yield an extension."
    if proposal:
        proposal = {**proposal, "approval": {"state": "pending", "requires_user_ok": True}}
        voxel_patch = dict(proposal["voxel_patch"])
        if request.surface_color is not None:
            voxel_patch["surface_color"] = request.surface_color.lower()
        if proposal["kind"] in ("seat_build_up", "surface_lift"):
            voxel_patch["contact_surface_height_m"] = request.prop_height
        proposal["voxel_patch"] = voxel_patch
        message = f"Suggested {proposal['kind'].replace('_', ' ')} based on the entered measurements."
        if proposal["quality_assurance"]["requires_remeasure_before_bake"]:
            message += " Finer preview only; remeasurement is required before mesh export or production placement."
        if proposal["voxel_budget"]["dimensions_capped"]:
            message += " Voxel budget capped the geometry; do not treat this as an exact fit."
    if request.tail_clearance:
        if proposal and any(zone.get("kind") == "tail_clearance" for zone in proposal.get("clearance_zones", [])):
            message += " Includes a rear tail-slot preview; verify fit before approval."
        else:
            message += " No tail-slot seat build-up was proposed for these measurements."
    if request.wing_clearance:
        if proposal and any(zone.get("kind") == "wing_clearance_l" for zone in proposal.get("clearance_zones", [])):
            message += " Includes estimated rear wing relief; verify fit before approval."
        else:
            message += " No wing-relief seat build-up was proposed for these measurements."
    try:
        return _receipt(request, proposal, message, fit.to_dict())
    except AdaptiveClearanceError as exc:
        return _receipt(request, None, str(exc), fit.to_dict())


def _receipt(request: CostumePatchRequest | PropFitRequest, proposal: dict | None, message: str, report: dict) -> dict:
    label = (
        f"Costume patch · {request.performer_id}" if isinstance(request, CostumePatchRequest)
        else f"{request.object_type.title()} fit · {request.object_id}"
    )[:64]
    preview = None
    if proposal:
        adapter = visual_patch_to_pubworld_prop if isinstance(request, CostumePatchRequest) else adaptive_extension_to_pubworld_prop
        preview = adapter(proposal, scene_id=request.scene_id, label=label)
    return {
        "ok": True,
        "scene_id": request.scene_id,
        "patch_kind": request.patch_kind,
        "proposal": proposal,
        "label": label,
        "preview": preview,
        "message": message,
        "report": report,
    }
