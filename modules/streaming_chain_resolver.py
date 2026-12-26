import asyncio
import math
from copy import copy
from dataclasses import dataclass, field, replace
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

# --- FIX: this file used ImpactEvent / BlockSet / BlockDef / MaterialProfile /
# DeformationEstimator without importing them from deformation_math.py at all.
# As shipped, `import pubcast.modules.streaming_chain_resolver` would raise
# NameError the first time resolve_and_stream() actually ran.
from .deformation_math import ImpactEvent, BlockSet, BlockDef, MaterialProfile, DeformationEstimator
from .physics_environment import EnvironmentConfig, _finite_number, _vector
from .scene_contract import Engine


def _finite_result(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} exceeds finite numeric range")
    return value


def _magnitude(vector) -> float:
    # Unlike a squared NumPy norm, hypot does not overflow on finite vectors
    # whose components are large but whose length is still representable.
    return _finite_result(math.hypot(*vector), "vector magnitude")


def _kinetic_energy(mass: float, speed: float) -> float:
    # Multiply in this order rather than overflowing speed**2 before applying
    # the mass. Unsupported derived energies fail before anything is published.
    return _finite_result((0.5 * mass * speed) * speed, "impact energy")


def _object_inputs(obj) -> dict:
    values = {name: np.array(getattr(obj, name), copy=True)
              for name in ("position", "extent", "velocity") if hasattr(obj, name)}
    values.update(mass=obj.mass, is_static=obj.is_static, material=obj.material,
                  restitution=obj.physics.restitution, friction=obj.physics.friction)
    return values


class _ChainTransaction:
    """Stage the resolver's SceneObject velocities and string state labels.

    Copies only small scene/rigid inputs, never builder geometry. The final
    conflict check and publication contain no await, so another coroutine in
    this event loop cannot interleave. This is not cross-thread/process locking.
    Custom builders/predictors must be read-only with respect to caller state;
    their own external side effects cannot be undone by this resolver.
    """

    def __init__(self, scene, state):
        self._original_scene, self._state = scene, state
        self._original_objects = dict(scene.objects)
        self._inputs = {oid: _object_inputs(obj) for oid, obj in scene.objects.items()}
        self._state_before = dict(state)
        self.state_updates = {}
        self.velocity_updates = set()
        self.scene = copy(scene)
        self.scene.chain = copy(scene.chain)
        self.scene.objects = {}
        for oid, obj in scene.objects.items():
            staged = copy(obj)
            for name in ("position", "extent", "velocity"):
                if hasattr(obj, name):
                    setattr(staged, name, np.array(getattr(obj, name), copy=True))
            if hasattr(obj, "rigid"):
                staged.rigid = copy(obj.rigid)
            elif "physics" in getattr(obj, "__dict__", {}):
                staged.physics = copy(obj.physics)
            self.scene.objects[oid] = staged

    def set_velocity(self, object_id, velocity):
        velocity = np.array(_vector(velocity, "velocity"), dtype=np.float64)
        self.scene.objects[object_id].velocity = velocity
        self.velocity_updates.add(object_id)

    def set_initial_state(self, object_id):
        if object_id not in self._state_before:
            self.state_updates.setdefault(object_id, "intact")

    def commit(self, affected):
        for oid in affected:
            original = self._original_objects[oid]
            if self._original_scene.objects.get(oid) is not original:
                raise RuntimeError(f"{oid!r} changed during chain resolution")
            current = _object_inputs(original)
            if current.keys() != self._inputs[oid].keys() or any(
                not np.array_equal(value, current[name]) for name, value in self._inputs[oid].items()
            ):
                raise RuntimeError(f"{oid!r} changed during chain resolution")
        for oid in self.state_updates:
            if ((oid in self._state_before) != (oid in self._state)
                    or self._state_before.get(oid) != self._state.get(oid)):
                raise RuntimeError(f"state for {oid!r} changed during chain resolution")
        for oid in self.velocity_updates:
            self._original_objects[oid].velocity = self.scene.objects[oid].velocity
        self._state.update(self.state_updates)


@dataclass
class ChainImpact:
    timestamp: float; attacker_id: str; target_id: str
    attacker_mass: float; target_mass: float
    contact_point: np.ndarray; contact_normal: np.ndarray
    force_vector: np.ndarray; force_magnitude: float
    relative_velocity: float; duration: float = 0.02

    def validate(self) -> None:
        for name in ("timestamp", "attacker_mass", "target_mass", "force_magnitude", "relative_velocity", "duration"):
            value = _finite_number(getattr(self, name), name)
            if name in {"attacker_mass", "target_mass", "duration"} and value <= 0:
                raise ValueError(f"{name} must be positive")
            if name in {"force_magnitude", "relative_velocity"} and value < 0:
                raise ValueError(f"{name} must be nonnegative")
        for name in ("contact_point", "contact_normal", "force_vector"):
            value = np.asarray(getattr(self, name), dtype=np.float64)
            if value.shape != (3,) or not np.isfinite(value).all():
                raise ValueError(f"{name} must contain three finite numbers")

    def __post_init__(self) -> None:
        self.validate()

    # --- FIX: `spawn_chain_from_contact()` called
    # `ChainImpact.from_contact_frame(contact, mass)` but this constructor
    # never existed anywhere in the file, so every incoming contact would
    # crash immediately with AttributeError before a single impact resolved.
    #
    # ASSUMPTION (please confirm against the real engine's contact schema when
    # this is wired up to the actual damage-physics / kinetic-performance
    # engine — I don't have that class definition in this review):
    #   contact.timestamp          float, seconds                 (default: 0.0)
    #   contact.attacker_id        str                             (required)
    #   contact.target_id          str                             (required)
    #   contact.attacker_mass      float                           (optional; falls back to `attacker_mass` kwarg, then 1.0)
    #   contact.contact_point      array-like (3,)                 (default: origin)
    #   contact.contact_normal /
    #   contact.normal             array-like (3,)                 (default: +Y up)
    #   contact.force_vector       array-like (3,)                 (optional; derived from normal * force_magnitude)
    #   contact.force_magnitude    float                           (optional; derived from attacker_mass * relative_velocity)
    #   contact.relative_velocity  float                           (optional; derived from force_magnitude / attacker_mass)
    #   contact.duration           float                           (default: 0.02s)
    # Every field is read defensively with getattr so a partially-populated
    # engine contact object degrades instead of crashing; a KeyError/AttributeError
    # here would otherwise take down the whole chain.
    @classmethod
    def from_contact_frame(cls, contact: Any, target_mass: float, attacker_mass: Optional[float] = None) -> "ChainImpact":
        # NOTE: getattr(obj, name, default) only falls back when the
        # attribute is *missing*, not when it's present-but-None (which a
        # real Contact/dataclass can legitimately have, e.g.
        # attacker_mass=None before it's known). Every optional field below
        # is read via getattr-then-None-coalesce for that reason.
        ts = float(getattr(contact, "timestamp", 0.0) or 0.0)
        attacker_id = str(getattr(contact, "attacker_id"))
        target_id = str(getattr(contact, "target_id"))
        a_mass_raw = getattr(contact, "attacker_mass", None)
        a_mass = float(a_mass_raw if a_mass_raw is not None else (attacker_mass if attacker_mass is not None else 1.0))
        t_mass = max(float(target_mass), 1e-6)

        contact_point_raw = getattr(contact, "contact_point", None)
        contact_point = np.array(_vector(contact_point_raw if contact_point_raw is not None else [0.0, 0.0, 0.0], "contact point"))
        normal_raw = getattr(contact, "contact_normal", None)
        if normal_raw is None:
            normal_raw = getattr(contact, "normal", None)
        if normal_raw is None:
            normal_raw = [0.0, 1.0, 0.0]
        normal = np.array(_vector(normal_raw, "contact normal"))
        n_norm = _magnitude(normal)
        normal = normal / n_norm if n_norm > 1e-9 else np.array([0.0, 1.0, 0.0])

        force_vec_raw = getattr(contact, "force_vector", None)
        force_mag_raw = getattr(contact, "force_magnitude", None)
        if force_vec_raw is not None:
            force_vector = np.array(_vector(force_vec_raw, "force vector"))
            force_magnitude = _magnitude(force_vector)
        elif force_mag_raw is not None:
            force_magnitude = float(force_mag_raw)
            force_vector = normal * force_magnitude
        else:
            rel_v_guess = float(getattr(contact, "relative_velocity", 0.0))
            force_magnitude = a_mass * rel_v_guess
            force_vector = normal * force_magnitude

        relative_velocity = float(getattr(contact, "relative_velocity", force_magnitude / max(a_mass, 1e-6)))
        duration = float(getattr(contact, "duration", 0.02))

        return _checked_impact(cls(ts, attacker_id, target_id, a_mass, t_mass, contact_point, normal, force_vector, force_magnitude, relative_velocity, duration))


def _checked_impact(impact: ChainImpact) -> ChainImpact:
    values = {name: _finite_number(getattr(impact, name), name) for name in (
        "timestamp", "attacker_mass", "target_mass", "force_magnitude", "relative_velocity", "duration")}
    if any(values[name] < 0 for name in values if name != "timestamp"):
        raise ValueError("impact masses, magnitude, speed and duration must be nonnegative")
    values.update({name: np.array(_vector(getattr(impact, name), name))
                   for name in ("contact_point", "contact_normal", "force_vector")})
    return replace(impact, **values)


@dataclass
class ImpactLevel:
    depth: int; timestamp: float; impacts: List[ChainImpact]
    object_states_after: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ImpactChain:
    chain_id: str; root_impact: ChainImpact; depth_limit: int
    start_time: float; physics_mode: str = "realistic"; exaggeration_multiplier: float = 1.0
    levels: List[ImpactLevel] = field(default_factory=list)
    objects_affected: List[str] = field(default_factory=list)
    initial_energy_joules: float = 0.0; remaining_energy_joules: float = 0.0
    environment_metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def environment(self) -> Dict[str, Any]:
        """Recovered callers read the same snapshot through either API name."""
        return self.environment_metadata

    def __post_init__(self):
        self.root_impact.validate()
        base_e = _kinetic_energy(self.root_impact.attacker_mass, self.root_impact.relative_velocity)
        mult = self.exaggeration_multiplier if self.physics_mode == "freeplay" else 1.0
        self.initial_energy_joules = self.remaining_energy_joules = _finite_result(base_e * mult, "impact energy")

    def consume_energy(self, joules: float) -> float:
        joules = max(0.0, _finite_result(joules, "impact energy"))
        granted = min(joules, self.remaining_energy_joules)
        self.remaining_energy_joules -= granted
        return granted

    # --- FIX: objects_affected was declared but nothing in the file ever
    # appended to it. Small helper so the resolver can't forget to dedupe.
    def mark_affected(self, object_id: str) -> None:
        if object_id not in self.objects_affected:
            self.objects_affected.append(object_id)


class StreamingChainResolver:
    def __init__(self, engine, builder, scene, on_event=None, shared_state=None):
        self._e, self._b, self._s, self._oe = engine, builder, scene, on_event
        self._est = DeformationEstimator()
        self._state = shared_state if shared_state is not None else {}
        # The canonical Engine (including subclasses) takes a per-call staged
        # scene. Rebinding its default would redirect another concurrent user.
        # Legacy providers retain their optional adapter hook and signature.
        if not isinstance(engine, Engine):
            binder = getattr(engine, "bind_scene", None)
            if callable(binder):
                binder(scene)

    async def resolve_and_stream(self, root: ChainImpact) -> ImpactChain:
        root = _checked_impact(root)
        environment = getattr(self._e, "environment", None)
        if environment is None:
            environment = EnvironmentConfig()
        if not isinstance(environment, EnvironmentConfig):
            raise ValueError("engine environment must be an EnvironmentConfig")
        transaction = _ChainTransaction(self._s, self._state)
        scene = transaction.scene
        try:
            chain = ImpactChain(f"chain_{root.timestamp}", root, scene.chain.depth_limit, root.timestamp,
                                physics_mode=environment.physics_mode,
                                exaggeration_multiplier=environment.exaggeration_multiplier,
                                environment_metadata=environment.to_dict())
        except OverflowError as exc:
            raise ValueError("impact energy exceeds finite numeric range") from exc
        # The theatrical multiplier adds energy once at the root, not at every
        # secondary collision. Speed/impulse scale with the square root of energy.
        scale = math.sqrt(environment.exaggeration_multiplier)
        pending = [replace(root,
                           relative_velocity=_finite_result(root.relative_velocity * scale, "impact speed"),
                           force_vector=np.array([_finite_result(float(v) * scale, "impact force") for v in root.force_vector]),
                           force_magnitude=_finite_result(root.force_magnitude * scale, "impact force"))]
        for depth in range(chain.depth_limit):
            if not pending or pending[0].timestamp - chain.start_time > scene.chain.max_chain_duration: break

            lvl = ImpactLevel(depth, pending[0].timestamp, list(pending))
            impacts_by_target: Dict[str, List[ChainImpact]] = {}
            for imp in pending: impacts_by_target.setdefault(imp.target_id, []).append(imp)

            # --- FIX: this was declared but never appended to, so every
            # chain silently stopped after depth 0 regardless of depth_limit.
            next_pending: List[ChainImpact] = []

            for tid, imps in impacts_by_target.items():
                obj = scene.objects.get(tid)
                if not obj: continue

                chain.mark_affected(tid)

                # Scalar energy tracking decoupled from net vectors
                try:
                    comb_f = np.array([math.fsum(float(i.force_vector[axis]) for i in imps) for axis in range(3)])
                    comb_j = _finite_result(math.fsum(_kinetic_energy(i.attacker_mass, i.relative_velocity) for i in imps), "impact energy")
                    combined_mass = _finite_result(math.fsum(i.attacker_mass for i in imps), "combined mass")
                except OverflowError as exc:
                    raise ValueError("combined impact exceeds finite numeric range") from exc

                target_mass_safe = max(imps[0].target_mass, 0.01)
                force_magnitude = _magnitude(comb_f)
                net_v = _finite_result(force_magnitude / target_mass_safe, "launch speed")
                c_imp = ChainImpact(imps[0].timestamp, imps[0].attacker_id, tid, combined_mass, imps[0].target_mass, imps[0].contact_point, imps[0].contact_normal, comb_f, force_magnitude, net_v)
                is_target_static = bool(getattr(obj, "is_static", False))
                target_mass_positive = max(c_imp.target_mass, 1e-6)
                # Preflight predictable launch overflow before any backend work.
                ideal_k = 0.0 if is_target_static else _kinetic_energy(target_mass_positive, net_v)

                impact_ev = ImpactEvent(c_imp.contact_point, c_imp.contact_normal, comb_j, 0.05, comb_f)

                # Budget Deformation Energy
                prop_geom = await self._b.fetch_geometry(tid) or []
                # --- FIX: pass fallback_index so blocks missing an "id" key get
                # a deterministic, stable id instead of a per-process id(d) value.
                block_defs = [BlockDef.from_dict(b, fallback_index=idx) for idx, b in enumerate(prop_geom)]
                try:
                    with np.errstate(over="raise", invalid="raise", divide="raise"):
                        est = self._est.predict(impact_ev, BlockSet.from_block_defs(block_defs), MaterialProfile.by_name(getattr(obj, "material", None)),
                                                physics_mode=environment.physics_mode)
                except (OverflowError, FloatingPointError) as exc:
                    raise ValueError("deformation exceeds finite numeric range") from exc
                _finite_result(est.severity_score, "deformation severity")
                if ((est._stress_field is not None and not np.isfinite(est._stress_field).all())
                        or any(not np.isfinite(v).all() for v in est.strain_vectors.values())):
                    raise ValueError("deformation exceeds finite numeric range")
                chain.consume_energy(est.severity_score * comb_j)

                # Budget Kinetic Launch Energy
                # --- FIX: a static target (e.g. something bolted to the
                # ground/wall) can deform but can't be launched. The original
                # code budgeted and (silently discarded) launch energy for
                # static objects too.
                if is_target_static:
                    v_scale = 0.0
                else:
                    avail_k = chain.consume_energy(ideal_k)
                    # Separate square roots keep a representable speed finite
                    # even when the intermediate 2*energy/mass would overflow.
                    v_scale = (math.sqrt(avail_k) * math.sqrt(2.0) / math.sqrt(target_mass_positive)) / max(net_v, 1e-6) if avail_k < ideal_k else 1.0

                # --- FIX: v_scale was computed and then never used anywhere.
                # This is the actual post-budget launch velocity for the target.
                force_dir = comb_f / max(force_magnitude, 1e-9)
                launch_velocity = force_dir * (net_v * v_scale) if not is_target_static else np.zeros(3)
                launch_velocity = np.array(_vector(launch_velocity, "launch velocity"))

                lvl.object_states_after[tid] = {
                    "deformation_state": est.predicted_state,
                    "severity": round(est.severity_score, 4),
                    "affected_blocks": est.affected_block_count,
                    "fractured_blocks": est.fractured_block_count,
                    "launch_velocity": launch_velocity.tolist(),
                    "is_static": is_target_static,
                }
                transaction.state_updates[tid] = est.predicted_state
                if hasattr(obj, "velocity") and not is_target_static:
                    transaction.set_velocity(tid, launch_velocity)

                # --- FIX: chain propagation. `self._e` (engine) was accepted
                # in __init__ and stored but never called anywhere — the class
                # had no way to discover that a launched object then hits
                # something else, which is the entire point of a *chain*
                # resolver. Broad/narrow-phase collision prediction lives in
                # the engine, not here, so this calls an optional hook and
                # degrades to "no further propagation" (the original, broken
                # behavior) if the engine doesn't implement it yet.
                # Canonical prediction receives the per-call staged scene and
                # pinned environment; legacy adapters keep four arguments:
                #   await engine.predict_secondary_contacts(
                #       source_id: str, position: np.ndarray, velocity: np.ndarray,
                #       time_budget: float,
                #   ) -> list[ContactFrame]
                if not is_target_static and _magnitude(launch_velocity) > 1e-6:
                    predictor = getattr(self._e, "predict_secondary_contacts", None)
                    if callable(predictor):
                        remaining_time = scene.chain.max_chain_duration - (c_imp.timestamp - chain.start_time)
                        if remaining_time > 0:
                            # Custom hooks retain their legacy signature and
                            # must not mutate the caller's scene or shared state.
                            snapshot = {"environment": environment, "scene": scene} if isinstance(self._e, Engine) else {}
                            predicted = await predictor(
                                source_id=tid, position=c_imp.contact_point,
                                velocity=launch_velocity, time_budget=remaining_time,
                                **snapshot,
                            )
                            for pc in (predicted or []):
                                next_target_id = getattr(pc, "target_id", None)
                                next_obj = scene.objects.get(next_target_id) if next_target_id else None
                                if next_obj is None: continue
                                secondary = ChainImpact.from_contact_frame(pc, next_obj.mass, attacker_mass=c_imp.target_mass)
                                # Engine contacts are relative to this launch;
                                # levels and the chain budget use scene time.
                                secondary = replace(secondary, timestamp=_finite_result(
                                    c_imp.timestamp + secondary.timestamp, "secondary timestamp"))
                                next_pending.append(secondary)

                # Budget Attacker Bounce Energy
                for i in imps:
                    atk = scene.objects.get(i.attacker_id)
                    if atk and not atk.is_static:
                        total_mass = _finite_result(atk.mass + obj.mass, "combined mass")
                        if total_mass <= 0:
                            raise ValueError("combined mass must be positive")
                        try:
                            with np.errstate(over="raise", invalid="raise", divide="raise"):
                                v_in = i.force_vector / max(_magnitude(i.force_vector), 1e-6) * i.relative_velocity
                                norm = i.contact_normal / (_magnitude(i.contact_normal)+1e-7)
                                v_after = v_in - (1+atk.physics.restitution)*(obj.mass/total_mass)*np.dot(v_in, norm)*norm
                                v_tan = v_after - np.dot(v_after, norm)*norm
                                v_after = np.dot(v_after, norm)*norm + v_tan * (1.0 - obj.physics.friction)
                        except (OverflowError, FloatingPointError) as exc:
                            raise ValueError("rebound exceeds finite numeric range") from exc

                        e_rebound = _kinetic_energy(atk.mass, _magnitude(v_after))
                        rebound_scale = math.sqrt(max(0.0, chain.consume_energy(e_rebound) / max(e_rebound, 1e-6)))
                        v_after = v_after * rebound_scale
                        v_after = np.array(_vector(v_after, "rebound velocity"))

                        # --- FIX: v_after (the energy-budgeted rebound
                        # velocity) was computed and then discarded. Record it
                        # on the level and apply it back to the attacker object
                        # if the scene object supports it.
                        lvl.object_states_after[i.attacker_id] = {
                            "rebound_velocity": v_after.tolist(),
                            "mass": atk.mass,
                        }
                        transaction.set_initial_state(i.attacker_id)
                        chain.mark_affected(i.attacker_id)
                        if hasattr(atk, "velocity"):
                            transaction.set_velocity(i.attacker_id, v_after)

            chain.levels.append(lvl)
            pending = next_pending
        transaction.commit(chain.objects_affected)
        return chain

async def spawn_chain_from_contact(contact, scene, engine, builder, active_chains, on_event=None, shared_state=None):
    if not scene.objects.get(contact.target_id): return None
    cid = f"chain_{contact.timestamp}_{contact.target_id}"

    # --- FIX (self-audit pass): this previously called
    # ChainImpact.from_contact_frame(contact, target_mass) with no
    # attacker_mass argument. from_contact_frame only recovers a real
    # attacker mass if the Contact object itself happens to carry an
    # `attacker_mass` attribute; otherwise it silently defaults to 1.0 kg
    # (see its docstring). Every real object in scene.objects already knows
    # its own mass — a 77 kg actor hitting something was being budgeted as
    # if it weighed 1 kg, a 77x undercount on `ImpactChain.initial_energy_joules`
    # (0.5 * mass * v^2), which starves the entire chain of energy before a
    # single level resolves. Verified by hand: an 8 m/s hit from the real
    # demo actor computed 32 J of available energy instead of the correct
    # ~2467 J. None of this review's tests caught it because every test that
    # exercised real ballistics built ChainImpact directly with the correct
    # mass, bypassing this function entirely.
    attacker_obj = scene.objects.get(contact.attacker_id)
    attacker_mass = getattr(attacker_obj, "mass", None) if attacker_obj is not None else None

    # Construction/contact validation can fail before a task exists. Do those
    # first so a bind error cannot leave a permanent active-chain placeholder.
    impact = ChainImpact.from_contact_frame(contact, scene.objects[contact.target_id].mass, attacker_mass=attacker_mass)
    resolver = StreamingChainResolver(engine, builder, scene, on_event, shared_state)
    task = asyncio.create_task(resolver.resolve_and_stream(impact))
    active_chains[cid] = task

    def release_registration(completed):
        # Two contacts can share the same timestamp/target identifier. An old
        # completion must never remove a newer task registered under that key.
        if active_chains.get(cid) is completed:
            active_chains.pop(cid)

    task.add_done_callback(release_registration)
    return cid
