#!/usr/bin/env python3
"""Recover the interval enclosing the clock's oscillator from its recorded strikes.

The last isolated strike calibrates the gain of the bell. The first
nonzero response sample then makes every earlier strike detectable
even when it sits inside the ring of a previous one. After recovery,
the synthesized PCM must match the recording frame for frame.

Adjacent lower records a/p and c/r satisfy c*p - a*r = 1. The older
lower endpoint and the preceding upper endpoint add up to the newer
lower endpoint. Thus p and r suffice to recover c from a, and the
upper endpoint is (c-a)/(r-p). Start at 0/1 to recover the oscillator's
fractional part, which is the part that generated the source bits.
"""

import argparse
import csv
import sys
import wave
from array import array
from fractions import Fraction
from pathlib import Path

from clock import SAMPLE_RATE, recording_gain, strike_response


def read_pcm(path):
    with wave.open(str(path), 'rb') as stream:
        if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) != (1, 2, SAMPLE_RATE):
            raise ValueError('expected mono 16-bit PCM at the clock sample rate')
        pcm = array('h')
        pcm.frombytes(stream.readframes(stream.getnframes()))
    if sys.byteorder == 'big':
        pcm.byteswap()
    return pcm


def calibrate(pcm, response):
    isolated = None
    previous = -1
    for offset, sample in enumerate(pcm):
        if sample:
            if offset - previous > SAMPLE_RATE // 10:
                isolated = offset - 1
            previous = offset
    reference = response[:4096]
    if isolated is None or isolated + len(reference) > len(pcm):
        raise ValueError('the recording needs an isolated strike to calibrate its amplitude')
    return (sum(frame * value for frame, value in zip(pcm[isolated:], reference))
            / sum(value * value for value in reference))


def recover_strikes(pcm):
    response = strike_response()
    gain = calibrate(pcm, response)
    threshold = max(2, gain * response[1] / 2)
    modeled = array('d', [0]) * len(pcm)
    onsets = []
    for sample, observed in enumerate(pcm):
        residual = observed - gain * modeled[sample]
        if residual > threshold:
            onset = sample - 1
            if onset < 0 or onset + len(response) > len(pcm):
                raise ValueError('a strike response extends beyond the recording')
            onsets.append(onset)
            for index, value in enumerate(response, onset):
                modeled[index] += value

    if not onsets:
        raise ValueError('no strikes recovered')
    gain = recording_gain(modeled)
    if any(round(gain * value) != sample for value, sample in zip(modeled, pcm)):
        raise ValueError('the recovered strikes do not reproduce the recording')
    return onsets


def inferred_intervals(observations):
    previous_denominator = 1
    previous_numerator = 0
    lower, upper = Fraction(0), Fraction(1)
    for denominator in observations:
        if denominator <= previous_denominator:
            raise ValueError('strike observations must be strictly increasing')
        numerator, remainder = divmod(previous_numerator * denominator + 1, previous_denominator)
        if remainder:
            raise ValueError('consecutive strikes did not determine a Farey pair')

        new_lower = Fraction(numerator, denominator)
        new_upper = Fraction(numerator - previous_numerator, denominator - previous_denominator)
        if not lower < new_lower < new_upper <= upper:
            raise ValueError('the inferred oscillator intervals are not nested')
        yield new_lower, new_upper
        lower, upper = new_lower, new_upper
        previous_numerator, previous_denominator = numerator, denominator


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('recording', type=Path, nargs='?', default=Path(__file__).with_name('ticks.wav'))
    args = parser.parse_args()
    try:
        observations = [onset + 1 for onset in recover_strikes(read_pcm(args.recording))]
        intervals = list(inferred_intervals(observations))
    except (OSError, EOFError, ValueError, wave.Error) as error:
        parser.error(str(error))

    writer = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
    writer.writerow(('tick', 'observation', 'lower', 'upper'))
    for i, (observation, (lower, upper)) in enumerate(zip(observations, intervals), 1):
        writer.writerow((i, observation, lower, upper))


if __name__ == '__main__':
    main()
