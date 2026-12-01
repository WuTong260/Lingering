#!/usr/bin/env python3
"""Print a reflected arrival atlas and the closed routes of its ports.

The atlas unfolds the surface twice so neighboring parts of a seam
are drawn together. The route score reads left to right, one row per
cycle, with hue from the transported port and value from its latitude.
"""

import argparse
import csv
from pathlib import Path

from film import write_still
from fold import KleinLattice, PORT_COUNT
from front import palette, plate
from gas import experiment


SIZE = 96
INKS = ((205, 122, 42), (188, 74, 96), (100, 129, 211),
        (91, 162, 111), (193, 132, 205), (76, 191, 185))


def score_palette():
    colors = [(4, 7, 11)]
    for ink in INKS:
        for i in range(32):
            shade = 0.25 + 0.75 * i / 31
            colors.append(tuple(round(shade * channel) for channel in ink))
    return bytes(channel for color in colors for channel in color)


def route_score(surface, cycles):
    width = max(length for _, length in cycles) * 3
    image = bytearray()
    for number, (address, length) in enumerate(cycles):
        if number and length != cycles[number - 1][1]:
            image.extend(bytes(width * 10))
        line = bytearray(width)
        for offset in range(0, length * 3, 3):
            site, port = divmod(address, PORT_COUNT)
            _, latitude = surface.positions[site]
            color = 1 + port * 32 + latitude * 32 // surface.size
            line[offset:offset + 3] = bytes([color]) * 3
            address = surface.links[address]
        image.extend(line * 2)
    return width, len(image) // width, image


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    run = experiment(SIZE, 88, lattice_type=KleinLattice, fault_anchor=(40, 0))
    surface = run.lattice
    distances = surface.distances_from(surface.index(*run.fault))
    write_still(args.output / 'folded-front.png', *plate(run, distances, reflected_cover=True), palette=palette())

    cycles = sorted(surface.route_periods(), key=lambda cycle: (cycle[1], cycle[0] % PORT_COUNT, cycle[0]))
    write_still(args.output / 'closed-routes.png', *route_score(surface, cycles), palette=score_palette())
    with (args.output / 'closed-routes.tsv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file, delimiter='\t', lineterminator='\n')
        writer.writerow(('q', 'r', 'port', 'steps'))
        for address, length in cycles:
            site, port = divmod(address, PORT_COUNT)
            writer.writerow((*surface.positions[site], port, length))


if __name__ == '__main__':
    main()
