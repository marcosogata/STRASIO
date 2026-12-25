"""Quick check of a sawn or round timber member. NBR 7190-1:2022.

- ``check_forces``: any member, from the design forces of one combination.
- ``check_actions``: any member, from the characteristic forces of each action.
- ``check_beam``: a single-span beam or cantilever, from its characteristic loads.

Units: N, mm and MPa. A load of 1 kN/m equals 1 N/mm.
"""

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, fields, replace
from math import isfinite

from strasio.codes.nbr7190 import deflection, detailing, normal_stress, shear, stability
from strasio.codes.nbr7190.design_values import DesignValues, design_values
from strasio.codes.nbr7190.grain import compression_perpendicular
from strasio.codes.nbr7190.moisture import MoistureClass
from strasio.codes.nbr7190.timber import Timber
from strasio.codes.nbr8681 import (
    Combination,
    PermanentAction,
    PermanentType,
    VariableAction,
    service_quasi_permanent,
    service_rare,
    ultimate_normal,
)
from strasio.core import beam as beam_theory
from strasio.core._validation import require_positive
from strasio.core.beam import Supports
from strasio.core.duration import LoadDuration
from strasio.core.member import Member
from strasio.core.report import Check, Report
from strasio.core.section import RectangularSection
from strasio.quick_check._steps import BeamContext, Context, steps_of

SELF_WEIGHT = PermanentAction("self-weight", PermanentType.TIMBER_PRECAST_OR_INDUSTRIALISED)

_ALWAYS_OUT = (
    "connections",
    "holes, except the net area given for axial forces",
    "grain inclined more than 6 degrees",
    "notches",
    "fire",
)
_COMPRESSION_OUT = (
    "moments from known eccentricity, design curvature and imposed deformations "
    "(6.5.5), unless included in the given moments",
    "accidental bow above L/300 (6.5.2)",
)
_BEARING = "bearing on the supports"
_SUPPORT_ROTATION = "rotation of the beam prevented at the supports (6.5.6)"
_FREE_END = "lateral stability, because the free end may rotate about the beam axis (6.5.6)"
_FIXED_END = "connection at the fixed end, which must resist the moment without rotating"
_PROPPED_BEARING = "larger reaction at the simple support if the fixed end rotates"

_MOMENTS = ("Mx", "My")

type _Worst = dict[str, tuple[Check, Context]]
"""Worst result of each check, with what led to it."""


@dataclass(frozen=True, kw_only=True)
class Forces:
    """Forces in a section, N and N mm.

    ``check_forces`` takes design forces, and only the sign of N matters there.
    ``check_actions`` takes the characteristic forces of each action, and every
    sign matters, because the forces add up.
    """

    N: float = 0
    """Axial force, tension positive."""
    Mx: float = 0
    """Moment about x, which bends the member along its height."""
    My: float = 0
    """Moment about y, which bends the member along its width."""
    Vx: float = 0
    Vy: float = 0
    """Shear force along the height."""
    T: float = 0
    """Torque."""

    def __post_init__(self) -> None:
        values = {field.name: getattr(self, field.name) for field in fields(self)}
        for name, value in values.items():
            if not isfinite(value):
                raise ValueError(f"{name} must be a finite number, got {value}")


def check_forces(
    member: Member,
    forces: Forces,
    duration: LoadDuration,
    moisture: MoistureClass | int,
    *,
    net_area: float | None = None,
    unbraced_length: float | None = None,
    secondary: bool = False,
) -> Report:
    """Check a member under design forces from one combination.

    ``duration`` is the class of the leading variable action. ``net_area``
    deducts holes from the area that resists the axial force. In compression,
    the moments given must include those from a known eccentricity, curvature that
    is part of the design and imposed deformations. An accidental bow up to L/300 needs no
    moment (INT-17). ``unbraced_length`` is the distance between lateral supports
    of the compressed edge in bending, by default the member length.
    ``secondary`` relaxes the minimum dimensions.
    """
    if forces == Forces():
        raise ValueError("at least one force is required")
    net_area, unbraced_length = _member_options(member, net_area, unbraced_length)
    checks, left_out = _ultimate_checks(
        member, forces, duration, moisture, net_area, unbraced_length, secondary
    )
    if forces.N < 0:
        left_out += _COMPRESSION_OUT
    left_out += [_BEARING, "deflections and vibration"]
    context = Context(
        member=member,
        moisture=moisture,
        duration=duration,
        forces=asdict(forces),
        net_area=net_area,
        unbraced_length=unbraced_length,
        secondary=secondary,
    )
    return Report(_with_steps((check, context) for check in checks), (*left_out, *_ALWAYS_OUT))


def check_actions(
    member: Member,
    forces: Mapping[PermanentAction | VariableAction, Forces],
    moisture: MoistureClass | int,
    *,
    grouped_permanent: bool = False,
    net_area: float | None = None,
    unbraced_length: float | None = None,
    secondary: bool = False,
) -> Report:
    """Check one section of a member from the characteristic forces of each action.

    All forces must come from the same section. Do not mix the largest moment of
    each action when they occur in different sections: moments with opposite
    signs would cancel, and the result would be unsafe. If the critical section
    is not obvious, check each candidate.

    Serves columns, truss bars, purlins and any other member. The function
    builds the normal ultimate combinations and applies ``check_forces`` to
    each one. Each check in the report belongs to the combination that is worst
    for it.

    Use the same sign convention for all actions. The self-weight is not added,
    because its effect depends on the structure: give it as one more action.

    If the moment changes sign between combinations, the compressed edge
    changes too: ``unbraced_length`` must then hold for both edges. The other
    options are those of ``check_forces``.
    """
    _timber_of(member)
    forces = dict(forces)
    for action, value in forces.items():
        if not isinstance(value, Forces):
            raise TypeError(f"the forces of {action!r} must be Forces, got {value!r}")
    permanent, variable = _split_actions(forces)
    braced = unbraced_length is not None
    net_area, unbraced_length = _member_options(member, net_area, unbraced_length)

    effects = {action.name: asdict(value) for action, value in forces.items()}
    worst: _Worst = {}
    left_out: dict[str, None] = {}
    signs: set[tuple[str, bool]] = set()
    for combination in ultimate_normal(permanent, variable, grouped_permanent=grouped_permanent):
        combined = _combine(combination, forces)
        if combined is None:
            continue
        checks, omissions = _ultimate_checks(
            member,
            combined,
            combination.duration,
            moisture,
            net_area,
            unbraced_length,
            secondary,
        )
        if combined.N < 0:
            omissions += _COMPRESSION_OUT
        signs |= {
            (axis, getattr(combined, axis) > 0) for axis in _MOMENTS if getattr(combined, axis)
        }
        context = Context(
            member=member,
            moisture=moisture,
            duration=combination.duration,
            forces=asdict(combined),
            net_area=net_area,
            unbraced_length=unbraced_length,
            secondary=secondary,
            combination=combination,
            effects=effects,
        )
        _keep_worst(worst, checks, context)
        left_out.update(dict.fromkeys(omissions))
    if not worst:
        raise ValueError("the forces are zero or cancel out in every ultimate combination")

    reversed_moment = any({(axis, True), (axis, False)} <= signs for axis in _MOMENTS)
    if braced and reversed_moment and "lateral stability" in worst:
        left_out["lateral supports of both edges, needed because the moment changes sign"] = None
    left_out["other sections: the forces of all actions must come from the same section"] = None
    left_out["self-weight, unless included in the given forces"] = None
    left_out.update(dict.fromkeys([_BEARING, "deflections and vibration"]))
    return Report(_with_steps(worst.values()), (*left_out, *_ALWAYS_OUT))


def check_beam(
    beam: Member,
    loads: Mapping[PermanentAction | VariableAction, float],
    moisture: MoistureClass | int,
    *,
    supports: Supports = Supports.PINNED_PINNED,
    free_end_braced: bool = False,
    include_self_weight: bool = True,
    grouped_permanent: bool = False,
    unbraced_length: float | None = None,
    unbraced_length_uplift: float | None = None,
    bearing_length: float | None = None,
    camber: float = 0,
    limits: deflection.DeflectionLimits | None = None,
    brittle_finishes: bool = False,
    secondary: bool = False,
) -> Report:
    """Check a beam of one span under uniform loads that bend it about x.

    ``loads`` holds the characteristic value of each action, N/mm, positive
    downwards. The length of the member is the design span (6.3.4).

    ``supports`` gives the end conditions. A fixed end is taken as perfectly
    rigid, which timber connections seldom are. If it rotates, the deflection
    grows, and in beams with two supports the moment in the span and the reaction
    of the simple support grow too.

    ``unbraced_length`` is the distance between lateral supports of the edge
    that downward loads compress: the top edge of a simply supported beam and
    the bottom edge of a cantilever. ``unbraced_length_uplift`` is the same for
    the opposite edge, which uplift compresses. Both are the whole span by
    default. Any load compresses part of both edges of the other beams with a
    fixed end, so the longer of the two distances is used there.

    6.5.6 requires that the ends cannot rotate about the beam axis. In a
    cantilever, ``free_end_braced`` tells that this holds for the free end too.
    Otherwise lateral stability is reported as not checked (INT-19).

    ``bearing_length`` is the length of the simple supports along the grain, and
    adds the check of compression perpendicular to the grain. ``limits`` are by
    default the strictest of Table 21 for the type of beam; beams with one or
    two fixed ends use those of continuous beams (INT-18). ``brittle_finishes``
    adds the limit for beams connected to brittle materials.

    Each check in the report belongs to the combination that is worst for it.
    """
    _timber_of(beam)
    if not isinstance(supports, Supports):
        raise TypeError(f"supports must be a member of Supports, got {supports!r}")
    loads = dict(loads)
    permanent, variable = _split_actions(loads)
    for action, value in loads.items():
        if not isfinite(value):
            raise ValueError(f"the load of {action.name} must be a finite number, got {value}")
    if include_self_weight:
        if any(action.name == SELF_WEIGHT.name for action in loads):
            raise ValueError(
                f"{SELF_WEIGHT.name!r} is added automatically; rename the action or use "
                "include_self_weight=False"
            )
        loads[SELF_WEIGHT] = beam_theory.self_weight(beam)
        permanent.append(SELF_WEIGHT)
    cantilever = supports is Supports.CANTILEVER
    if free_end_braced and not cantilever:
        raise ValueError("free_end_braced only applies to cantilevers")
    if limits is None:
        limits = deflection.CANTILEVER_LIMITS if cantilever else deflection.SPAN_LIMITS
    if bearing_length is not None:
        if not supports.has_simple_support:
            raise ValueError(f"bearing_length does not apply to a beam {supports.value}")
        require_positive(bearing_length=bearing_length)
        if bearing_length > beam.length / 2:
            raise ValueError(f"bearing_length ({bearing_length}) is greater than half the span")
    if unbraced_length is None:
        unbraced_length = beam.length
    if unbraced_length_uplift is None:
        unbraced_length_uplift = beam.length
    require_positive(unbraced_length=unbraced_length, unbraced_length_uplift=unbraced_length_uplift)
    if supports in (Supports.FIXED_FIXED, Supports.FIXED_PINNED):
        unbraced_length = unbraced_length_uplift = max(unbraced_length, unbraced_length_uplift)
    if not any(loads.values()):
        raise ValueError("at least one load different from zero is required")

    by_name = {action.name: value for action, value in loads.items()}

    beam_context = BeamContext(
        supports=supports,
        loads=by_name,
        variable=frozenset(action.name for action in variable),
        self_weight=SELF_WEIGHT.name if include_self_weight else None,
        limits=limits,
        camber=camber,
        bearing_length=bearing_length,
    )
    worst: _Worst = {}
    left_out: dict[str, None] = {}
    for combination in ultimate_normal(permanent, variable, grouped_permanent=grouped_permanent):
        load = combination.effect(by_name)
        if load == 0:
            continue
        forces = Forces(
            Mx=beam_theory.max_moment(load, beam.length, supports),
            Vy=beam_theory.max_shear(load, beam.length, supports),
        )
        context = Context(
            member=beam,
            moisture=moisture,
            duration=combination.duration,
            forces=asdict(forces),
            net_area=beam.section.area,
            unbraced_length=unbraced_length if load > 0 else unbraced_length_uplift,
            secondary=secondary,
            combination=combination,
            beam=beam_context,
        )
        checks, omissions = _ultimate_checks(
            beam,
            forces,
            combination.duration,
            moisture,
            context.net_area,
            context.unbraced_length,
            secondary,
        )
        if cantilever and not free_end_braced and "lateral stability" in {c.name for c in checks}:
            checks = [check for check in checks if check.name != "lateral stability"]
            omissions = [_FREE_END if item == _SUPPORT_ROTATION else item for item in omissions]
        if load < 0 and supports.has_simple_support:
            omissions.append("anchorage of the supports against uplift")
        if bearing_length is not None and load > 0:
            reaction = beam_theory.simple_support_reaction(load, beam, supports)
            checks.append(_bearing_check(beam, reaction, bearing_length, combination, moisture))
        _keep_worst(worst, checks, context)
        left_out.update(dict.fromkeys(omissions))
    if not worst:
        raise ValueError("the loads cancel out in every ultimate combination")

    _keep_deflections(worst, context, permanent, variable, brittle_finishes)
    if supports.has_fixed_end:
        left_out[_FIXED_END] = None
        if "bearing" in worst:
            left_out[_PROPPED_BEARING] = None
    if supports.has_simple_support and "bearing" not in worst:
        left_out[_BEARING] = None
    if variable and not brittle_finishes:
        left_out["deflection limit for beams connected to brittle finishes (8.2)"] = None
    left_out["vibration of floors"] = None
    return Report(_with_steps(worst.values()), (*left_out, *_ALWAYS_OUT))


def _split_actions(
    actions: Iterable[PermanentAction | VariableAction],
) -> tuple[list[PermanentAction], list[VariableAction]]:
    actions = list(actions)
    for action in actions:
        if not isinstance(action, PermanentAction | VariableAction):
            raise TypeError(f"only permanent or variable actions are accepted, got {action!r}")
    return (
        [action for action in actions if isinstance(action, PermanentAction)],
        [action for action in actions if isinstance(action, VariableAction)],
    )


def _member_options(
    member: Member, net_area: float | None, unbraced_length: float | None
) -> tuple[float, float]:
    area = member.section.area
    if net_area is None:
        net_area = area
    require_positive(net_area=net_area)
    if net_area > area:
        raise ValueError(f"net_area ({net_area}) is greater than the area ({area})")
    if unbraced_length is None:
        unbraced_length = member.length
    require_positive(unbraced_length=unbraced_length)
    return net_area, unbraced_length


def _combine(
    combination: Combination, forces: Mapping[PermanentAction | VariableAction, Forces]
) -> Forces | None:
    """Design forces of a combination, or None when they all cancel out."""
    combined = {}
    for field in fields(Forces):
        effects = {action.name: getattr(value, field.name) for action, value in forces.items()}
        total = combination.effect(effects)
        # Forces that cancel leave a rounding residue, whose sign means nothing.
        size = combination.effect({name: abs(effect) for name, effect in effects.items()})
        combined[field.name] = total if abs(total) > 1e-9 * size else 0
    return Forces(**combined) if any(combined.values()) else None


def _ultimate_checks(
    member: Member,
    forces: Forces,
    duration: LoadDuration,
    moisture: MoistureClass | int,
    net_area: float,
    unbraced_length: float,
    secondary: bool,
) -> tuple[list[Check], list[str]]:
    """Checks of one combination, and what the standard or the program leaves out."""
    values = design_values(_timber_of(member), duration, moisture)
    lateral, left_out = _lateral_checks(member, forces, values, net_area, unbraced_length)
    checks = [
        *_dimension_checks(member, forces, secondary),
        *_normal_stress_checks(member, forces, values, net_area),
        *_shear_checks(member, forces, values),
        *lateral,
    ]
    together = sum(bool(force) for force in (forces.Vx, forces.Vy, forces.T))
    if together > 1:
        left_out.append("shear in two directions or torsion acting together")
    return checks, left_out


def _timber_of(member: Member) -> Timber:
    if not isinstance(member.material, Timber):
        raise TypeError(f"the material must be Timber, got {type(member.material).__name__}")
    return member.material


def _clause(number: str) -> str:
    return f"NBR 7190-1:2022, {number}"


def _comparison(name: str, clause: str, demand: float, capacity: float, unit: str) -> Check:
    return Check(
        name=name,
        clause=_clause(clause),
        ratio=demand / capacity,
        demand=demand,
        capacity=capacity,
        unit=unit,
    )


def _dimension_checks(member: Member, forces: Forces, secondary: bool) -> list[Check]:
    section = member.section
    minimum = detailing.minimum_dimensions(secondary=secondary)
    thickness = min(section.width, section.height)
    checks = [
        _comparison("minimum area", "9.2.1", minimum.area, section.area, "mm2"),
        _comparison("minimum thickness", "9.2.1", minimum.thickness, thickness, "mm"),
    ]
    if forces.N == 0:
        return checks
    longest = max(
        detailing.length_ratio(member.buckling_length_x, section.height),
        detailing.length_ratio(member.buckling_length_y, section.width),
    )
    # 9.3 limits rectangular members in compression, and every member in tension.
    if forces.N > 0:
        limit = detailing.MAX_LENGTH_TENSION
        checks.append(_comparison("maximum length", "9.3", longest, limit, ""))
        return checks
    slenderness = max(member.slenderness_x, member.slenderness_y)
    checks.append(_comparison("slenderness", "6.5.3", slenderness, stability.MAX_SLENDERNESS, ""))
    if isinstance(section, RectangularSection):
        limit = detailing.MAX_LENGTH_COMPRESSION
        checks.append(_comparison("maximum length", "9.3", longest, limit, ""))
    return checks


def _normal_stress_checks(
    member: Member, forces: Forces, values: DesignValues, net_area: float
) -> list[Check]:
    section = member.section
    sigma_x = abs(forces.Mx) / section.modulus_x
    sigma_y = abs(forces.My) / section.modulus_y
    k_m = normal_stress.bending_reduction(section)
    bent = bool(forces.Mx or forces.My)
    checks: list[Check] = []

    if forces.N > 0:
        sigma = forces.N / net_area
        if not bent:
            return [_comparison("tension", "6.3.2", sigma, values.ft0_d, "MPa")]
        ratios = normal_stress.bending_and_tension(
            sigma, sigma_x, sigma_y, values.ft0_d, values.fm_d, k_m
        )
        return [Check(name="bending and tension", clause=_clause("6.3.6"), ratio=max(ratios))]

    if forces.N < 0:
        sigma = -forces.N / net_area
        if bent:
            ratios = normal_stress.bending_and_compression(
                sigma, sigma_x, sigma_y, values.fc0_d, values.fm_d, k_m
            )
            checks.append(
                Check(name="bending and compression", clause=_clause("6.3.7"), ratio=max(ratios))
            )
        else:
            checks.append(_comparison("compression", "6.3.3", sigma, values.fc0_d, "MPa"))
        ratios = stability.column_stability(
            sigma, sigma_x, sigma_y, values, member.slenderness_x, member.slenderness_y, k_m
        )
        if ratios is not None:
            checks.append(Check(name="buckling", clause=_clause("6.5.5"), ratio=max(ratios)))
        return checks

    if forces.Mx and forces.My:
        ratios = normal_stress.bending(sigma_x, sigma_y, values.fm_d, k_m)
        checks.append(Check(name="bending", clause=_clause("6.3.5"), ratio=max(ratios)))
    elif bent:
        checks.append(_comparison("bending", "6.3.4", sigma_x + sigma_y, values.fm_d, "MPa"))
    return checks


def _lateral_checks(
    member: Member,
    forces: Forces,
    values: DesignValues,
    net_area: float,
    unbraced_length: float,
) -> tuple[list[Check], list[str]]:
    """Lateral stability, also when bending acts with other effects.

    6.5.6 addresses bending alone in one plane. Applying it to combined effects
    adds a safeguard that 6.5.5 does not have. When the stress condition
    decides, the stress includes the axial compression. When L1/b alone meets
    the clause, the ratio does not depend on the axial force, which 6.5.5 covers.
    """
    section = member.section
    sigma_c = max(-forces.N, 0) / net_area
    checks: list[Check] = []
    left_out: list[str] = []
    for moment, modulus, depth, breadth in (
        (forces.Mx, section.modulus_x, section.height, section.width),
        (forces.My, section.modulus_y, section.width, section.height),
    ):
        if moment == 0:
            continue
        if not isinstance(section, RectangularSection):
            left_out.append("lateral stability of a section that is not rectangular (6.5.7)")
            continue
        if depth < breadth:
            continue  # INT-15: bent about the weak axis, the beam does not tip over
        ratio = stability.lateral_stability(
            abs(moment) / modulus + sigma_c, unbraced_length, breadth, depth, values
        )
        checks.append(Check(name="lateral stability", clause=_clause("6.5.6"), ratio=ratio))
    if checks:
        checks = [max(checks, key=lambda check: check.ratio)]
        left_out.append(_SUPPORT_ROTATION)
    return checks, list(dict.fromkeys(left_out))


def _shear_checks(member: Member, forces: Forces, values: DesignValues) -> list[Check]:
    checks = []
    V_d = max(abs(forces.Vx), abs(forces.Vy))
    if V_d:
        tau = shear.beam_shear_stress(V_d, member.section)
        checks.append(_comparison("shear", "6.4.2", tau, values.fv_d, "MPa"))
    if forces.T:
        tau = shear.torsion_stress(abs(forces.T), member.section)
        checks.append(_comparison("torsion", "6.4.5", tau, values.fv_d, "MPa"))
    return checks


def _bearing_check(
    beam: Member,
    reaction: float,
    bearing_length: float,
    combination: Combination,
    moisture: MoistureClass | int,
) -> Check:
    if not isinstance(beam.section, RectangularSection):
        raise ValueError("bearing_length needs a rectangular section")
    values = design_values(_timber_of(beam), combination.duration, moisture)
    # The support is at the end of the beam, where alpha_n = 1 (6.2.4).
    strength = compression_perpendicular(values)
    sigma = reaction / (beam.section.width * bearing_length)
    return _comparison("bearing", "6.3.3", sigma, strength, "MPa")


def _keep_worst(worst: _Worst, checks: list[Check], context: Context) -> None:
    for check in checks:
        if check.name not in worst or check.ratio > worst[check.name][0].ratio:
            worst[check.name] = (_with_combination(check, context.combination), context)


def _with_combination(check: Check, combination: Combination) -> Check:
    if check.clause.endswith("9.2.1"):
        return check  # does not depend on the loads
    return replace(check, combination=str(combination), factors=combination.factors)


def _with_steps(checks: Iterable[tuple[Check, Context]]) -> tuple[Check, ...]:
    return tuple(replace(check, steps=steps_of(check.name, context)) for check, context in checks)


def _keep_deflections(
    worst: _Worst,
    ultimate: Context,
    permanent: list[PermanentAction],
    variable: list[VariableAction],
    brittle_finishes: bool,
) -> None:
    beam, context = ultimate.member, ultimate.beam
    span, supports, loads = beam.length, context.supports, context.loads
    limits, camber = context.limits, context.camber
    permanent_load = sum(loads[action.name] for action in permanent)
    if not (isfinite(camber) and camber >= 0):
        raise ValueError(f"camber must be zero or a positive number, got {camber}")
    if camber > 0:
        permanent_deflection = beam_theory.max_deflection(permanent_load, beam, supports)
        largest = deflection.max_camber(permanent_deflection) if permanent_deflection > 0 else 0
        if camber > largest:
            raise ValueError(f"camber ({camber}) must not be greater than {largest:.2f} mm (8.2)")

    def compare(name: str, value: float, limit: float, combination: Combination) -> None:
        check = _comparison(name, "8.2", abs(value), limit, "mm")
        _keep_worst(worst, [check], replace(ultimate, combination=combination))

    for combination in service_rare(permanent, variable):
        instantaneous = beam_theory.max_deflection(combination.effect(loads), beam, supports)
        compare("instantaneous deflection", instantaneous, span / limits.instantaneous, combination)
        if brittle_finishes and variable:
            only_variable = {**loads, **{action.name: 0 for action in permanent}}
            partial = beam_theory.max_deflection(combination.effect(only_variable), beam, supports)
            limit = deflection.brittle_finishes_limit(
                span, cantilever=supports is Supports.CANTILEVER
            )
            compare("deflection from variable actions", partial, limit, combination)

    for combination in service_quasi_permanent(permanent, variable):
        elastic = beam_theory.max_deflection(combination.effect(loads), beam, supports)
        final = deflection.final_deflection(elastic, ultimate.moisture)
        compare("final deflection", final, span / limits.final, combination)
        compare("net final deflection", final - camber, span / limits.net_final, combination)
