#!/usr/bin/env python3
"""认错钟。Recurrence supplies the guess. A contradiction advances the clock."""

import argparse
import csv
import math
import struct
import sys
import time
import wave
import zlib
from array import array
from dataclasses import dataclass
from itertools import accumulate, count
from pathlib import Path


WRAP = 16
SAMPLE_RATE = 44_100
SIDE = 1792
FIRST_RADIUS = 90
BAND_PITCH = 47
TRACK_PITCH = 12
TRACK_WIDTH = 9
GROUND = 7


@dataclass(frozen=True)
class Tick:
    observation: int
    expected: int
    observed: int
    old_period: int
    new_period: int

    @property
    def sample(self):
        return self.observation - 1


def source_bits():
    previous = 0
    for n in count(1):
        current = math.isqrt(2 * n * n)
        yield current - previous - 1
        previous = current


def run_clock():
    source = source_bits()
    word = bytearray([next(source)])
    borders = array("I", [0])
    ticks = []

    for observed in source:
        # The longest proper border of the prefix gives its shortest period.
        border = borders[-1]
        old_period = len(word) - border
        expected = word[border]

        while border and word[border] != observed:
            border = borders[border - 1]
        border += word[border] == observed
        word.append(observed)
        borders.append(border)

        if expected != observed:
            ticks.append(Tick(len(word), expected, observed, old_period, len(word) - border))
            if len(ticks) == WRAP:
                return word, ticks


def display(ticks):
    start = time.monotonic()
    print("0000", end="", flush=True)
    for index, tick in enumerate(ticks, 1):
        due = start + tick.sample / SAMPLE_RATE
        time.sleep(max(0, due - time.monotonic()))
        print(f"\r{index % WRAP:04b}", end="", flush=True)
    print()


def write_ledger(path, ticks):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("observation", "counter", "expected", "observed", "old_period", "new_period"))
        for index, tick in enumerate(ticks, 1):
            writer.writerow((tick.observation, f"{index % WRAP:04b}", tick.expected,
                             tick.observed, tick.old_period, tick.new_period))


def strike_response():
    base = SAMPLE_RATE / 128
    modes = ((base, 1.0, 7), (base * math.sqrt(2), 0.6, 14), (base * 2, 0.27, 23))
    tail = 5 * SAMPLE_RATE // 4
    response = array("d")
    for sample in range(tail):
        elapsed = sample / SAMPLE_RATE
        fade = min(1, (tail - 1 - sample) / 2048)
        response.append(fade * sum(
            amplitude * math.exp(-decay * elapsed) * math.sin(math.tau * frequency * elapsed)
            for frequency, amplitude, decay in modes
        ))
    return response


def recording_gain(signal):
    return 0.9 * 32767 / max(max(signal), -min(signal))


def write_sound(path, ticks):
    response = strike_response()
    signal = array("d", [0]) * (ticks[-1].sample + len(response))
    for tick in ticks:
        for position, value in enumerate(response, tick.sample):
            signal[position] += value

    gain = recording_gain(signal)
    pcm = array("h", (round(value * gain) for value in signal))
    if sys.byteorder == "big":
        pcm.byteswap()
    with wave.open(str(path), "wb") as file:
        file.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        file.writeframes(pcm.tobytes())


@dataclass(frozen=True)
class Band:
    tracks: list[bytearray]
    strike_phase: float


def dial_bands(word, ticks):
    ones = array("I", accumulate(word, initial=0))
    bands = []
    start = 1
    for index, tick in enumerate(ticks):
        period = tick.old_period
        radius = FIRST_RADIUS + BAND_PITCH * index
        tracks = []
        for offset in range(start, tick.observation, period):
            sectors = min(period, round(math.tau * (radius + len(tracks) * TRACK_PITCH)))
            boundaries = [(sector * period + sectors - 1) // sectors for sector in range(sectors + 1)]
            track = bytearray([GROUND]) * sectors
            for sector, (left, right) in enumerate(zip(boundaries, boundaries[1:])):
                lo = offset + left
                hi = min(offset + right, tick.observation)
                if lo >= hi:
                    break
                track[sector] = 32 + round(138 * (ones[hi] - ones[lo]) / (hi - lo))
            tracks.append(track)
        strike_phase = ((tick.sample - start) % period + 0.5) / period
        bands.append(Band(tracks, strike_phase))
        start = tick.observation
    return bands


def png_chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def write_dial(path, word, ticks):
    bands = dial_bands(word, ticks)
    origin = (SIDE - 1) / 2
    coordinates = [pixel - origin for pixel in range(SIDE)]
    max_tracks = max(len(band.tracks) for band in bands)
    max_track_end = (max_tracks - 1) * TRACK_PITCH + TRACK_WIDTH
    scanlines = bytearray()

    for y in coordinates:
        # Each row begins with the PNG filter byte for an unfiltered scanline.
        row = bytearray([0]) + bytearray([GROUND]) * SIDE
        for column, x in enumerate(coordinates, 1):
            radius = math.hypot(x, y)
            band_index, depth = divmod(radius - FIRST_RADIUS, BAND_PITCH)
            if not 0 <= band_index < len(bands) or depth >= max_track_end:
                continue

            band = bands[int(band_index)]
            phase = math.atan2(x, -y) / math.tau % 1.0
            track_index, track_depth = divmod(depth, TRACK_PITCH)
            if track_index < len(band.tracks) and track_depth < TRACK_WIDTH:
                track = band.tracks[int(track_index)]
                row[column] = track[int(phase * len(track))]

            separation = abs(phase - band.strike_phase)
            distance = math.tau * radius * min(separation, 1 - separation)
            if distance < 2.25:
                row[column] = max(row[column], round(248 * min(1, 2.25 - distance)))
        scanlines.extend(row)

    header = struct.pack(">IIBBBBB", SIDE, SIDE, 8, 0, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header)
                     + png_chunk(b"IDAT", zlib.compress(scanlines, 9)) + png_chunk(b"IEND", b""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="show the four-bit clock in real time")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent,
                        help="directory for the dial, sound and ledger")
    args = parser.parse_args()
    word, ticks = run_clock()
    if args.live:
        display(ticks)
    else:
        args.output.mkdir(parents=True, exist_ok=True)
        write_ledger(args.output / "ticks.csv", ticks)
        write_sound(args.output / "ticks.wav", ticks)
        write_dial(args.output / "dial.png", word, ticks)


if __name__ == "__main__":
    main()
