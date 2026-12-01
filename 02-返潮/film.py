#!/usr/bin/env python3
"""Record both rewinds, including a single collision whose handedness changes."""

import argparse
import csv
import struct
import zlib
from pathlib import Path

from gas import POPULATION, experiment


TILE = 3
GAP = 12
PORTS = ((2, 1), (2, 2), (0, 2), (0, 1), (0, 0), (2, 0))
PALETTE = (
    (8, 13, 17), (14, 24, 27), (22, 39, 40), (32, 57, 54),
    (55, 82, 72), (91, 113, 90), (132, 146, 109), (164, 193, 171),
    (248, 172, 66), (159, 111, 224), (4, 7, 10), (0, 0, 0),
    (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0),
)
RGB = bytes(component for color in PALETTE for component in color)


def pixels(lattice, frame):
    side = lattice.size * TILE
    width = 2 * side + GAP
    image = bytearray([10]) * (width * side)
    offsets = [y * width + x for x, y in PORTS]
    brushes = [bytes([color]) * TILE for color in range(7)]
    for (q, r), intact, altered in zip(lattice.positions, frame.intact, frame.altered):
        left = TILE * (lattice.display_x(q, r) + r * width)
        right = left + side + GAP
        first, second = brushes[POPULATION[intact]], brushes[POPULATION[altered]]
        for row in range(0, TILE * width, width):
            image[left + row:left + row + TILE] = first
            image[right + row:right + row + TILE] = second
        for direction, offset in enumerate(offsets):
            bit = 1 << direction
            if intact & bit:
                image[left + offset] = 7
                image[right + offset] = 7 if altered & bit else 9
            elif altered & bit:
                image[right + offset] = 8
    return width, side, image


def lzw(data):
    """Encode the palette indices using the GIF variant of LZW."""
    initial_width = 4
    clear = 1 << initial_width
    end = clear + 1
    width = initial_width + 1
    decoder_next = end + 1
    decoder_has_prefix = False
    accumulator = pending_bits = 0
    compressed = bytearray()

    def emit(code):
        nonlocal accumulator, pending_bits, width, decoder_next, decoder_has_prefix
        accumulator |= code << pending_bits
        pending_bits += width
        while pending_bits >= 8:
            compressed.append(accumulator & 255)
            accumulator >>= 8
            pending_bits -= 8

        if code == clear:
            width, decoder_next, decoder_has_prefix = initial_width + 1, end + 1, False
        elif code != end:
            if decoder_has_prefix and decoder_next < 4096:
                decoder_next += 1
                if decoder_next == 1 << width and width < 12:
                    width += 1
            decoder_has_prefix = True

    dictionary = {}
    encoder_next = end + 1
    emit(clear)
    symbols = iter(data)
    prefix = next(symbols)
    for symbol in symbols:
        candidate = (prefix, symbol)
        combined = dictionary.get(candidate)
        if combined is not None:
            prefix = combined
            continue
        emit(prefix)
        if encoder_next < 4096:
            dictionary[candidate] = encoder_next
            encoder_next += 1
        else:
            emit(clear)
            dictionary.clear()
            encoder_next = end + 1
        prefix = symbol
    emit(prefix)
    emit(end)
    if pending_bits:
        compressed.append(accumulator)

    blocks = bytearray([initial_width])
    for start in range(0, len(compressed), 255):
        block = compressed[start:start + 255]
        blocks.append(len(block))
        blocks.extend(block)
    blocks.append(0)
    return blocks


def write_film(path, run):
    with path.open('wb') as stream:
        for index, frame in enumerate(run.frames):
            width, height, image = pixels(run.lattice, frame)
            if index == 0:
                stream.write(b'GIF89a' + struct.pack('<HHBBB', width, height, 0xF3, 10, 0) + RGB)
            delay = 7
            if index == 0 or frame.moment == run.turn:
                delay = 90
            if index == len(run.frames) - 1:
                delay = 380
            stream.write(b'\x21\xf9\x04\x04' + struct.pack('<H', delay) + b'\x00\x00')
            stream.write(b'\x2c' + struct.pack('<HHHHB', 0, 0, width, height, 0))
            stream.write(lzw(image))
        stream.write(b'\x3b')
    return width, height, image


def chunk(tag, body):
    return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body))


def write_still(path, width, height, pixels, palette=RGB):
    header = struct.pack('>IIBBBBB', width, height, 8, 3, 0, 0, 0)
    rows = b''.join(b'\x00' + pixels[i:i + width] for i in range(0, len(pixels), width))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'PLTE', palette)
                     + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()

    run = experiment()
    args.output.mkdir(parents=True, exist_ok=True)
    last = write_film(args.output / 'undertow.gif', run)
    write_still(args.output / 'after.png', *last)
    with (args.output / 'rewind.tsv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file, delimiter='\t', lineterminator='\n')
        writer.writerow(('moment', 'disagreeing_cells', 'radius', 'fault_q', 'fault_r'))
        writer.writerows((*row, *run.fault) for row in run.trace)


if __name__ == '__main__':
    main()
