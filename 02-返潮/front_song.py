#!/usr/bin/env python3
"""Sound each altered cell once, through the ports of its first arrival."""

import argparse
import math
import sys
import wave
from array import array
from collections import Counter
from pathlib import Path

from gas import experiment


RATE = 32_000
STEP = RATE // 6
SWEEP = STEP * 3 // 5
LEAD = RATE // 2
TAIL = RATE * 2
BASE = 96


def port_events(run):
    q0, r0 = run.fault
    size = run.lattice.size
    offsets = (-size, 0, size)
    for (q, r), time, ports in zip(run.lattice.positions, run.arrivals, run.arrival_ports):
        if time < 0:
            continue
        if time == 0:
            yield time, LEAD, 0b111111
            continue
        dq, dr = q - q0, r - r0
        lifts = [(dq + horizontal, dr + vertical) for vertical in offsets for horizontal in offsets]
        x, y = min(lifts, key=lambda pair: pair[0] ** 2 + pair[0] * pair[1] + pair[1] ** 2)
        angle = math.atan2(math.sqrt(3) * y, 2 * x + y) % math.tau
        frame = LEAD + time * STEP + round(SWEEP * angle / math.tau)
        yield time, frame, ports


def sound(run):
    events = list(port_events(run))
    arrivals = Counter(time for time, _, _ in events)
    length = max(frame for _, frame, _ in events) + TAIL
    left, right = (array('d', [0]) * length for _ in range(2))

    for port in range(6):
        excitation = array('d', [0]) * length
        for time, frame, ports in events:
            if ports & (1 << port):
                excitation[frame] += 1 / math.sqrt(3 + arrivals[time])

        frequency = BASE * (3 / 2) ** port
        angle = math.tau * frequency / RATE
        decay = math.exp(-(16 + port * 3) / RATE)
        pole = 2 * decay * math.cos(angle)
        feedback = decay ** 2
        feed = math.sin(angle)
        balance = (3 + 2 * math.cos(math.tau * port / 6)) / 6
        left_gain, right_gain = math.sqrt(1 - balance), math.sqrt(balance)
        previous = earlier = 0.0
        for index, pulse in enumerate(excitation):
            signal = pulse * feed + pole * previous - feedback * earlier
            left[index] += signal * left_gain
            right[index] += signal * right_gain
            earlier, previous = previous, signal
    return left, right


def write_song(path, left, right):
    peak = max(max(left), -min(left), max(right), -min(right))
    gain = 0.86 * 32767 / peak
    stereo = array('h')
    for first, second in zip(left, right):
        stereo.extend((round(first * gain), round(second * gain)))
    if sys.byteorder == 'big':
        stereo.byteswap()
    with wave.open(str(path), 'wb') as file:
        file.setparams((2, 2, RATE, 0, 'NONE', 'not compressed'))
        file.writeframes(stereo.tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().with_name('front-song.wav'))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_song(args.output, *sound(experiment()))


if __name__ == '__main__':
    main()
