#!/usr/bin/env python3
"""An etching of where the changed collision arrived first.

Each site's tint records its delay after the geometric speed limit.
Its brightness cycles every eight elapsed steps. Pale marks indicate
the channels that brought in a difference at the first arrival.
"""

import argparse
import csv
from pathlib import Path

from film import write_still
from gas import experiment


PITCH_X = 8
PITCH_Y = 7
PORTS = ((3, 0), (2, 3), (-2, 3), (-3, 0), (-2, -3), (2, -3))


def palette():
    colors = [(4, 7, 10), (17, 21, 22)]
    for delay in range(24):
        for phase in range(8):
            warmth = delay / 23
            pulse = 0.69 + 0.055 * min(phase, 8 - phase)
            colors.append(tuple(round(pulse * channel) for channel in
                                (30 + 177 * warmth, 124 - 23 * warmth, 163 - 123 * warmth)))
    colors.extend([(0, 0, 0)] * (254 - len(colors)))
    colors.extend([(223, 213, 161), (255, 249, 230)])
    return bytes(channel for color in colors for channel in color)


def plate(run, distances, reflected_cover=False):
    width = run.lattice.size * PITCH_X
    sheet_height = run.lattice.size * PITCH_Y
    sheets = 2 if reflected_cover else 1
    height = sheets * sheet_height
    image = bytearray(width * height)
    largest_delay = max(arrival - distance for arrival, distance in zip(run.arrivals, distances))
    for site, (q, r) in enumerate(run.lattice.positions):
        arrival = run.arrivals[site]
        color = 1
        if arrival >= 0:
            delay = arrival - distances[site]
            band = 24 * delay // (largest_delay + 1)
            color = 2 + band * 8 + arrival % 8

        for sheet in range(sheets):
            mirror = 1 - 2 * sheet
            x = mirror * (PITCH_X * q + PITCH_X // 2 * r)
            y = PITCH_Y * r + sheet * sheet_height
            for dy in range(-3, 4):
                reach = 3 if abs(dy) <= 2 else 2
                row = ((y + dy) % height) * width
                for dx in range(-reach, reach + 1):
                    image[row + (x + dx) % width] = color

            for direction, (dx, dy) in enumerate(PORTS):
                if run.arrival_ports[site] & (1 << direction):
                    image[((y + dy) % height) * width + (x + mirror * dx) % width] = 254
                    image[((y + int(dy / 2)) % height) * width + (x + mirror * int(dx / 2)) % width] = 254
            if arrival == 0:
                image[(y % height) * width + x % width] = 255
    return width, height, image


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    run = experiment()
    distances = run.lattice.distances_from(run.lattice.index(*run.fault))

    args.output.mkdir(parents=True, exist_ok=True)
    write_still(args.output / 'front.png', *plate(run, distances), palette=palette())
    with (args.output / 'arrival.tsv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file, delimiter='\t', lineterminator='\n')
        writer.writerow(('q', 'r', 'arrival', 'speed_limit', 'delay', 'ports'))
        for (q, r), arrival, distance, ports in zip(run.lattice.positions, run.arrivals, distances, run.arrival_ports):
            writer.writerow((q, r, arrival, distance, arrival - distance if arrival >= 0 else '', f'{ports:06b}'))


if __name__ == '__main__':
    main()
