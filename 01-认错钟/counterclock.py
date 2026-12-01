#!/usr/bin/env python3
"""Make the companion that agrees with every recorded tick and then stays still.

Within the recovered interval, the lower endpoint is the fraction
with the smallest denominator. Its lower mechanical word still ticks
on the observation that lands exactly on the endpoint. Its phase is
then zero, so the period can predict the word indefinitely.

The original bell is sent to the left. The companion is sent to the
right with opposite polarity. On a mono fold the shared past cancels.
One octave of observation count takes five eighths of a second here.
"""

import argparse
import csv
import math
import sys
import wave
from array import array
from itertools import islice
from pathlib import Path

from chronology import lower_records
from clock import SAMPLE_RATE, recording_gain, strike_response
from fossil import inferred_intervals, read_pcm, recover_strikes


def rational_observations(slope):
    if not 0 < slope < 1:
        raise ValueError('the companion slope must be between zero and one')
    a, p = 0, 1
    b, q = 1, 1
    while True:
        numerator, denominator = a + b, p + q
        difference = slope.numerator * denominator - slope.denominator * numerator
        if difference < 0:
            b, q = numerator, denominator
        else:
            a, p = numerator, denominator
            yield p
            if not difference:
                return


def strike_frames(observations, first_observation):
    first_octave = math.log2(first_observation)
    return [round((math.log2(n) - first_octave) * SAMPLE_RATE * 5 / 8) for n in observations]


def place_strikes(frames, response, duration):
    signal = array('d', [0]) * duration
    for frame in frames:
        for offset, coefficient in enumerate(response, frame):
            signal[offset] += coefficient
    return signal


def write_duet(path, original_frames, companion_frames):
    response = strike_response()
    duration = original_frames[-1] + len(response)
    original = place_strikes(original_frames, response, duration)
    companion = place_strikes(companion_frames, response, duration)
    gain = min(recording_gain(original), recording_gain(companion))

    stereo = array('h')
    for left, right in zip(original, companion):
        stereo.append(round(left * gain))
        stereo.append(-round(right * gain))
    if sys.byteorder == 'big':
        stereo.byteswap()
    with wave.open(str(path), 'wb') as file:
        file.setparams((2, 2, SAMPLE_RATE, 0, 'NONE', 'not compressed'))
        file.writeframes(stereo.tobytes())


def main():
    directory = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output', type=Path, default=directory)
    args = parser.parse_args()

    recorded = [onset + 1 for onset in recover_strikes(read_pcm(directory / 'ticks.wav'))]
    slope, _ = list(inferred_intervals(recorded))[-1]
    companion = list(rational_observations(slope))
    if companion != recorded:
        raise ValueError('the rational companion does not reproduce the recorded history')

    original = [record.observation for record in islice(lower_records(2), 1, 2 * len(recorded) + 1)]
    if original[:len(recorded)] != recorded:
        raise ValueError('the original clock does not reproduce the recorded history')

    frames = strike_frames(original, recorded[0])
    args.output.mkdir(parents=True, exist_ok=True)
    write_duet(args.output / 'counterclock.wav', frames, frames[:len(companion)])
    with (args.output / 'counterclock.tsv').open('w', encoding='utf-8', newline='') as score:
        writer = csv.writer(score, delimiter='\t', lineterminator='\n')
        writer.writerow(('tick', 'observation', 'stereo_frame', f'companion_{slope}'))
        for i, (observation, frame) in enumerate(zip(original, frames), 1):
            writer.writerow((i, observation, frame, int(i <= len(companion))))


if __name__ == '__main__':
    main()
