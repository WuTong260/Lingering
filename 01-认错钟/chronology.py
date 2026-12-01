#!/usr/bin/env python3
"""Read the clock's whole future without replaying its observations.

Write h(n) = floor(n*a), where a is the fractional part of sqrt(D),
and let bit n be h(n) - h(n-1). A period p predicts correctly for j
successive bits precisely while h(p+i) - h(p) == h(i) for all 1 <= i <= j.
The first failure is therefore the first n > p with {n*a} < {p*a}.
If p was a new lower record of {p*a}, so is n. At n every smaller
period q fails: {q*a} + {(n-q)*a} wraps, so the two candidate pieces
have one fewer 1 between them than the full prefix. The first possible
period, 1, is a record. This identifies every tick by induction.

To find the records, start with consecutive integers bracketing sqrt(D).
When the bracket is a/p < sqrt(D) < b/q, the two errors are p*sqrt(D)-a
and b-q*sqrt(D). A fraction inside the bracket has denominator at least
p+q, because a/p and b/q have determinant one. A fraction outside it
cannot improve on the error of its nearer endpoint at a greater
denominator. The mediant (a+b)/(p+q) subtracts the smaller error from
the larger one and supplies the next record on that side. Only the
lower records tick.

For D=2, set u = 1+sqrt(2) and write each fraction A/B as A+B*sqrt(2).
Starting from (u, 1), where 1 represents the infinite upper endpoint
1/0, two mediants update the upper endpoint to u**2. The following
two mediants update the lower endpoint first to (1+u)*u and then to
u**3. The new pair (u**3, u**2) is the starting pair multiplied by
u**2, which scales both errors by the same positive factor. The four
updates therefore repeat. The actual bracket (1/1, 2/1) skips the
first virtual upper update; the lower records are identical.
"""

import argparse
import csv
import math
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Record:
    tick: int
    numerator: int
    observation: int


def lower_records(radicand):
    integer_part = math.isqrt(radicand)
    if integer_part ** 2 == radicand:
        raise ValueError("the radicand must be nonsquare")

    a, p = integer_part, 1
    b, q = a + 1, 1
    tick = 0
    yield Record(tick, a, p)
    while True:
        numerator, denominator = a + b, p + q
        if numerator ** 2 < radicand * denominator ** 2:
            a, p = numerator, denominator
            tick += 1
            yield Record(tick, a, p)
        else:
            b, q = numerator, denominator


def multiply(left, right):
    a, b = left
    c, d = right
    return a * c + 2 * b * d, a * d + b * c


def sqrt2_record(tick):
    if tick < 0:
        raise ValueError("the record index must be nonnegative")

    exponent = (tick // 2) * 2 + 1
    product = (1, 0)
    power = (1, 1)
    while exponent:
        if exponent & 1:
            product = multiply(product, power)
        exponent >>= 1
        if exponent:
            power = multiply(power, power)
    if tick % 2:
        product = multiply(product, (2, 1))
    return Record(tick, *product)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('tick', type=int, nargs='+', help='record index, with 0 for the initial observation')
    requested = parser.parse_args().tick
    if min(requested) < 0:
        parser.error('record indices must be nonnegative')

    if hasattr(sys, 'set_int_max_str_digits'):
        # These integers come from the calculation itself, for local export.
        sys.set_int_max_str_digits(0)
    writer = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
    writer.writerow(('tick', 'observation', 'ones'))
    for tick in requested:
        record = sqrt2_record(tick)
        writer.writerow((tick, record.observation, record.numerator - record.observation))


if __name__ == '__main__':
    main()
