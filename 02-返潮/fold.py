#!/usr/bin/env python3
"""Join the north and south edges of the gas with a reflection.

The axial grid uses Cartesian x = q + r/2. At a vertical seam, x and
the horizontal component of velocity both change sign. Routes then
permute (cell, port) pairs. The inverse is computed on the same pairs,
so passing through the seam does not discard a bit of the state.
"""

from array import array
from collections import deque

from gas import Lattice, VELOCITIES, conserved


PORT_COUNT = len(VELOCITIES)
REFLECTED_PORT = tuple(VELOCITIES.index((-dq - dr, dr)) for dq, dr in VELOCITIES)


def route_state(state, destinations):
    transported = bytearray(len(state))
    for site, mask in enumerate(state):
        while mask:
            bit = mask & -mask
            port = bit.bit_length() - 1
            cell, target_port = divmod(destinations[PORT_COUNT * site + port], PORT_COUNT)
            transported[cell] |= 1 << target_port
            mask ^= bit
    return bytes(transported)


class KleinLattice(Lattice):
    def __init__(self, size):
        if size % 2:
            raise ValueError('the reflected join needs an even side length')
        super().__init__(size)

    def reduced(self, q, r):
        turns, row = divmod(r, self.size)
        x_twice = 2 * q + r
        reflected = turns % 2
        if reflected:
            x_twice = -x_twice
        return (x_twice - row) // 2 % self.size, row, reflected

    def index(self, q, r):
        column, row, _ = self.reduced(q, r)
        return row * self.size + column

    def configure_transport(self):
        self.links = array('I')
        for q, r in self.positions:
            for port, (dq, dr) in enumerate(VELOCITIES):
                column, row, reflected = self.reduced(q + dq, r + dr)
                target = row * self.size + column
                target_port = REFLECTED_PORT[port] if reflected else port
                self.links.append(PORT_COUNT * target + target_port)
        self.inverse_links = array('I', [0]) * len(self.links)
        for source, destination in enumerate(self.links):
            self.inverse_links[destination] = source

    def forward(self, state, moment):
        return route_state(self.scatter(state, moment), self.links)

    def undo_transport(self, state):
        return route_state(state, self.inverse_links)

    def port_sources(self, site):
        for address in range(PORT_COUNT * site, PORT_COUNT * (site + 1)):
            yield divmod(self.links[address], PORT_COUNT)

    def distances_from(self, origin):
        distances = [-1] * len(self.positions)
        distances[origin] = 0
        queue = deque([origin])
        while queue:
            site = queue.popleft()
            for neighbor, _ in self.port_sources(site):
                if distances[neighbor] == -1:
                    distances[neighbor] = distances[site] + 1
                    queue.append(neighbor)
        return distances

    def invariants(self, state):
        mass, _, vertical = conserved(state)
        return mass, vertical

    def route_periods(self):
        seen = bytearray(len(self.links))
        for address, visited in enumerate(seen):
            if visited:
                continue
            start = address
            length = 0
            while not seen[address]:
                seen[address] = 1
                length += 1
                address = self.links[address]
            yield start, length
