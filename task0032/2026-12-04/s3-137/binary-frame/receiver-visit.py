"""Measure healthy RX-ring to G1 queue publication on two original AVR images.

No interrupts arrive during this measurement. The receiver does not dispatch
any queued command or retire a later ACK.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile


def binary_g1(v2, argument_mask, extension_mask):
    flags = 0x85 | argument_mask | (0x1000 if v2 else 0)
    data = bytearray(struct.pack('<H', flags))
    if v2:
        data.extend(struct.pack('<H', extension_mask))
    data.extend(struct.pack('<H', 1))  # N1
    data.extend(struct.pack('<H' if v2 else '<B', 1))  # G1
    for bit in (8, 16, 32, 64, 256):
        if flags & bit:
            data.extend(struct.pack('<f', bit / 8.0))
    for field in range(11):
        if extension_mask & (1 << field):
            data.extend(struct.pack('<f', field + 0.125))
    first = second = 0
    for value in data:
        first = (first + value) % 255
        second = (second + first) % 255
    return data + bytes((first, second))


def receive(cpu, image, frame, single_byte_visits):
    cpu.sreg = 0x80
    ring = image.addr('UsbSerial::rx_')
    cpu.mem[ring:ring + len(frame)] = frame
    queue_name, = [name for name in image.symbols if '12commandQueueE.' in name]
    queue = image.addr(queue_name)
    queue_bytes = image.sizes[queue_name]
    assert image.sizes['UsbSerial::rx_'] == 130
    assert cpu.get(ring + 128) == cpu.get(ring + 129) == cpu.get(queue + queue_bytes - 1) == 0

    visits = range(1, len(frame) + 1) if single_byte_visits else [len(frame)]
    visit_cycles = []
    for published in visits:
        start = cpu.cy
        cpu.put(ring + 128, published)
        cpu.run(image.symbols['GCodeInput::readFrame()'])
        visit_cycles.append(cpu.cy - start)
        assert cpu.get(ring + 129) == published
        assert cpu.get(queue + queue_bytes - 1) == int(published == len(frame))
    assert cpu.sp == 0x21ff and cpu.r[1] == 0 and cpu.flag(7) and not cpu.edges
    return {
        'ownCycles': cpu.cy,
        'visitCycles': visit_cycles,
        'queueSha256': hashlib.sha256(cpu.mem[queue:queue + queue_bytes]).hexdigest(),
        'stackBytes': 0x21ff - cpu.minsp,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('previous', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--board', default='RF2000')
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve() / 'tools/avr-motion-diagnostics'))
    from linked_motion import Image, CPU

    shapes = {
        'v1-XYE': (False, 88, 0),
        'v2-XYE': (True, 88, 0),
        'v2-XYZEF': (True, 376, 0),
        'v2-one-high-extra': (True, 88, 0x400),
        'v2-all-extras': (True, 88, 0x7ff),
    }
    results = {}
    for variant, archive in [('base', args.previous), ('candidate', args.candidate)]:
        image = Image(archive, args.board)
        with ZipFile(archive) as binary:
            elf_digest = hashlib.sha256(binary.read(args.board + '/build/Repetier.ino.elf')).hexdigest()
        samples = {}
        for shape, fields in shapes.items():
            frame = binary_g1(*fields)
            samples[shape] = {
                'allBuffered': receive(CPU(image), image, frame, False),
                'oneBytePerVisit': receive(CPU(image), image, frame, True),
            }
        results[variant] = {'elfSha256': elf_digest, 'measurements': samples}
        del image
    for shape in shapes:
        for visit in ('allBuffered', 'oneBytePerVisit'):
            old = results['base']['measurements'][shape][visit]
            new = results['candidate']['measurements'][shape][visit]
            assert old['queueSha256'] == new['queueSha256']
    print(json.dumps({'board': args.board, 'releaseProof': False, 'variants': results}, indent=2))


if __name__ == '__main__':
    main()
