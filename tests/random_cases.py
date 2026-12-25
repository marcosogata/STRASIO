"""Random members and loads that reach every check, shared by the tests."""

import random

from strasio.codes.nbr7190 import clear_wood_class, structural_class
from strasio.codes.nbr7190.deflection import DeflectionLimits
from strasio.codes.nbr8681 import PermanentAction, PermanentType, VariableAction, VariableType
from strasio.core import CircularSection, LoadDuration, Member, RectangularSection, Supports
from strasio.core.beam import max_deflection
from strasio.quick_check import Forces, check_actions, check_beam, check_forces

DEAD = PermanentAction("dead", PermanentType.GENERAL_CONSTRUCTION)
LIVE = VariableAction("live load, floor", VariableType.RESIDENTIAL, LoadDuration.LONG)
WIND = VariableAction("wind", VariableType.WIND, LoadDuration.INSTANTANEOUS)


def _member(rng):
    size = rng.uniform(60, 300), rng.uniform(60, 500)
    section = RectangularSection(*size) if rng.random() < 0.75 else CircularSection(size[0])
    names = ["C14", "C24", "C40", "D30", "D70"]
    timber = structural_class(rng.choice(names)) if rng.random() < 0.7 else clear_wood_class("D40")
    length = rng.uniform(500, 7000)
    lengths = {}
    if rng.random() < 0.5:
        lengths = {"effective_length_x": 0.8 * length, "effective_length_y": 0.5 * length}
    return Member(section=section, material=timber, length=length, **lengths)


def _forces(rng):
    def pick(size):
        return rng.choice([0, 1, 1]) * rng.uniform(-size, size)

    return Forces(N=pick(8e4), Mx=pick(8e6), My=pick(3e6), Vx=pick(9e3), Vy=pick(9e3), T=pick(1e5))


def forces_report(seed):
    rng = random.Random(seed)
    member, forces = _member(rng), _forces(rng)
    if forces == Forces():
        forces = Forces(N=1000)
    options = {}
    if rng.random() < 0.3:
        options = {"net_area": 0.8 * member.section.area, "secondary": True}
    if rng.random() < 0.3:
        options["unbraced_length"] = member.length / 3
    duration = rng.choice(list(LoadDuration))
    return check_forces(member, forces, duration, rng.randint(1, 4), **options)


def actions_report(seed):
    rng = random.Random(seed)
    actions = {action: _forces(rng) for action in (DEAD, LIVE, WIND)}
    actions[DEAD] = Forces(N=rng.uniform(-3e4, 3e4), Mx=1e5)
    options = {"grouped_permanent": rng.random() < 0.5}
    member = _member(rng)
    if rng.random() < 0.3:
        options["unbraced_length"] = member.length / 3
    return check_actions(member, actions, rng.randint(1, 4), **options)


def beam_report(supports, seed):
    rng = random.Random(seed)
    member = _member(rng)
    loads = {DEAD: rng.uniform(0, 4), LIVE: rng.uniform(0, 4), WIND: rng.uniform(-6, 3)}
    if rng.random() < 0.3:
        del loads[rng.choice([DEAD, LIVE, WIND])]
    options = {"supports": supports, "brittle_finishes": rng.random() < 0.5}
    rectangular = isinstance(member.section, RectangularSection)
    if supports.has_simple_support and rectangular and rng.random() < 0.8:
        options["bearing_length"] = 100
    if supports is Supports.CANTILEVER:
        options["free_end_braced"] = rng.random() < 0.7
    if rng.random() < 0.3:
        options["limits"] = DeflectionLimits(instantaneous=300, final=200, net_final=250)
    if rng.random() < 0.3:
        options["include_self_weight"] = False
    elif DEAD in loads:
        options["camber"] = max_deflection(loads[DEAD], member, supports) / 2
    if rng.random() < 0.3:
        options["unbraced_length"] = options["unbraced_length_uplift"] = member.length / 4
    return check_beam(member, loads, rng.randint(1, 4), **options)
