#!/usr/bin/env python3
"""A reversible six-velocity gas, rewound with one collision changed."""

import math
import random
from array import array
from dataclasses import dataclass


VELOCITIES = ((1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1))
FULL = 0b111111
HEAD_ON = (0b001001, 0b010010, 0b100100)
POPULATION = tuple(bin(mask).count('1') for mask in range(FULL + 1))
MOMENTUM = tuple(tuple(sum(velocity[axis] for i, velocity in enumerate(VELOCITIES) if mask & (1 << i))
                       for axis in (0, 1)) for mask in range(FULL + 1))
SIZE = 144
DURATION = 144
FRAME_STRIDE = 4


def collision_table(rotation):
    rules = bytearray(range(FULL + 1))
    for i, incident in enumerate(HEAD_ON):
        departing = HEAD_ON[(i + rotation) % len(HEAD_ON)]
        rules[incident] = departing
        rules[FULL ^ incident] = FULL ^ departing
    rules[0b010101], rules[0b101010] = 0b101010, 0b010101
    return bytes(rules)


COLLISIONS = collision_table(1), collision_table(-1)


class Lattice:
    def __init__(self, size):
        if size < 2:
            raise ValueError('the torus needs at least two cells along each axis')
        self.size = size
        self.positions = tuple((q, r) for r in range(size) for q in range(size))
        hands = random.Random(1299709)
        self.handedness = bytes(hands.getrandbits(1) for _ in self.positions)
        self.configure_transport()

    def configure_transport(self):
        self.routes = tuple(array('I', (self.index(q + dq, r + dr) for q, r in self.positions))
                            for dq, dr in VELOCITIES)
        self.reverse_routes = self.routes[3:] + self.routes[:3]

    def index(self, q, r):
        return (r % self.size) * self.size + (q % self.size)

    def display_x(self, q, r):
        return (q + r // 2) % self.size

    def distances_from(self, origin):
        q0, r0 = self.positions[origin]
        shifts = (-self.size, 0, self.size)
        distances = []
        for q, r in self.positions:
            dq, dr = q - q0, r - r0
            distances.append(min(max(abs(dq + x), abs(dr + y), abs(dq + dr + x + y))
                                 for x in shifts for y in shifts))
        return distances

    def scatter(self, state, moment, reverse=False, fault=None):
        phase = ((moment ^ (moment >> 1)) & 1) ^ reverse
        first, second = COLLISIONS[phase], COLLISIONS[1 - phase]
        scattered = bytearray((second if hand else first)[mask] for hand, mask in zip(self.handedness, state))
        if fault is not None:
            scattered[fault] = (first if self.handedness[fault] else second)[state[fault]]
        return scattered

    def undo_transport(self, state):
        return transport(state, self.reverse_routes)

    def forward(self, state, moment):
        return transport(self.scatter(state, moment), self.routes)

    def backward(self, state, moment, fault=None):
        return bytes(self.scatter(self.undo_transport(state), moment, reverse=True, fault=fault))

    def port_sources(self, site):
        for direction, route in enumerate(self.routes):
            yield route[site], direction

    def invariants(self, state):
        return conserved(state)


def transport(state, routes):
    moved = bytearray(len(state))
    for site, mask in enumerate(state):
        while mask:
            bit = mask & -mask
            moved[routes[bit.bit_length() - 1][site]] |= bit
            mask ^= bit
    return bytes(moved)


def seed(lattice):
    rng = random.Random(5197)
    center = (lattice.size - 1) / 2
    state = bytearray()
    for q, r in lattice.positions:
        x = (lattice.display_x(q, r) - center) / lattice.size
        y = (r - center) * math.sqrt(3) / (2 * lattice.size)
        angle = math.atan2(y, x)
        radius = math.hypot(x, y)
        rim = 0.265 + 0.057 * math.cos(5 * angle)
        seam = rim * 0.64 + 0.019 * math.sin(9 * angle)
        inner = 0.069 - 0.017 * math.cos(5 * angle)
        if min(abs(radius - rim), abs(radius - seam), abs(radius - inner)) < 0.008:
            state.append(FULL ^ (1 << rng.randrange(6)))
        else:
            state.append(sum(1 << direction for direction in range(6) if rng.randrange(256) < 53))
    return bytes(state)


def conserved(state):
    return (sum(POPULATION[mask] for mask in state),
            sum(MOMENTUM[mask][0] for mask in state),
            sum(MOMENTUM[mask][1] for mask in state))


@dataclass(frozen=True)
class Frame:
    moment: int
    intact: bytes
    altered: bytes


@dataclass(frozen=True)
class Experiment:
    lattice: Lattice
    turn: int
    fault: tuple[int, int]
    invariants: tuple[int, ...]
    frames: list[Frame]
    trace: list[tuple[int, int, int]]
    arrivals: tuple[int, ...]
    arrival_ports: bytes


def experiment(size=SIZE, duration=DURATION, stride=FRAME_STRIDE, *, lattice_type=Lattice, fault_anchor=None):
    if duration < 1 or stride < 1:
        raise ValueError('duration and frame stride must both be positive')
    lattice = lattice_type(size)
    initial = seed(lattice)
    intact = initial
    frames = [Frame(0, intact, intact)]
    for moment in range(1, duration + 1):
        intact = lattice.forward(intact, moment - 1)
        if moment % stride == 0 or moment == duration:
            frames.append(Frame(moment, intact, intact))

    altered = intact
    arrival = lattice.undo_transport(intact)
    anchor = fault_anchor if fault_anchor is not None else (size // 2, size // 2)
    center_distances = lattice.distances_from(lattice.index(*anchor))
    candidates = [site for site, mask in enumerate(arrival) if mask in HEAD_ON]
    if not candidates:
        raise ValueError('the final layer has no two-particle collision to change')
    fault = min(candidates, key=center_distances.__getitem__)
    distances = lattice.distances_from(fault)

    trace = [(duration, 0, 0)]
    arrivals = [-1] * len(lattice.positions)
    arrival_ports = bytearray(len(lattice.positions))
    for moment in range(duration - 1, -1, -1):
        before_intact, before_altered = intact, altered
        intact = lattice.backward(intact, moment)
        altered = lattice.backward(altered, moment, fault if moment == duration - 1 else None)
        changed = [site for site, (left, right) in enumerate(zip(intact, altered)) if left != right]
        trace.append((moment, len(changed), max((distances[site] for site in changed), default=0)))
        for site in changed:
            if arrivals[site] < 0:
                arrivals[site] = duration - 1 - moment
                for direction, (upstream, upstream_port) in enumerate(lattice.port_sources(site)):
                    difference = before_intact[upstream] ^ before_altered[upstream]
                    if difference & (1 << upstream_port):
                        arrival_ports[site] |= 1 << direction
        if moment % stride == 0 or moment == duration - 1:
            frames.append(Frame(moment, intact, altered))

    totals = lattice.invariants(initial)
    if intact != initial or lattice.invariants(altered) != totals:
        raise ValueError('rewinding failed to preserve an invariant')
    return Experiment(lattice, duration, lattice.positions[fault], totals, frames, trace,
                      tuple(arrivals), bytes(arrival_ports))


if __name__ == '__main__':
    run = experiment()
    print(f'fault={run.fault} mass/momentum={run.invariants} final_disagreement={run.trace[-1][1]}')
