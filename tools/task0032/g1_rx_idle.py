"""Measure the linked foreground transport poll with empty and active TX.

Direct entry through RET including the three-byte return stack slot, no IRQ
interference or host progression. The clock starts at zero. These finite
costs do not bound an interrupt, a fault path, or a full scheduler visit.
"""
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
import argparse
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'avr-motion-diagnostics'))
from linked_motion import Image, CPU


def check(image, head, tail, line, warm):
    def ram(name, size):
        key, = [k for k in image.symbols if name in k and image.sizes[k] == size
                and image.symbols[k] >= 0x800000]
        return image.addr(key)

    c = CPU(image)
    ring = ram('UsbSerial::tx_', 66)
    ack = ram('pendingAck', 5)
    timer = ram('txDeadline', 7)
    c.put(ring + 64, head, 1)
    c.put(ring + 65, tail, 1)
    c.put(timer + 6, int(warm), 1)
    if line is not None:
        c.put(ack, line, 4)
        c.put(ack + 4, 1, 1)
    reply = b'' if line is None else f'ok {line}\r\n'.encode()
    free = (tail - head - 1) & 63
    pending = len(reply) > free
    sent = b'' if pending else reply
    expected = bytearray(c.mem[ring:ring+64])
    for i, b in enumerate(sent):
        expected[(head+i) & 63] = b
    c.sreg = 128
    c.run(image.find('serviceTransportFailure()'))
    assert c.sp == 0x21ff and c.flag(7) and not c.edges and not c.r[24]
    assert not c.symget('UsbSerial::lossFlags_') and c.get(ack + 4, 1) == pending
    assert c.mem[ring:ring+64] == expected and c.get(ring + 65, 1) == tail
    after = (head + len(sent)) & 63
    assert c.get(ring + 64, 1) == after
    assert c.get(timer + 6, 1) == (after != tail)
    return dict(cycles=c.cy, stack=0x21ff - c.minsp)


def measure(archive):
    results = {}
    with ZipFile(archive) as z:
        meta = json.loads(z.read('summary.json'))
        assert not meta['failures'] and len(meta['targets']) == 4
        for board, summary in meta['targets'].items():
            for ext, digest in [('elf', summary['elf_sha256']), ('hex', summary['image_sha256']['Repetier.ino.hex'])]:
                assert sha256(z.read(f'{board}/build/Repetier.ino.{ext}')).hexdigest() == digest
            image = Image(str(archive), board)
            results[board] = dict(elf=summary['elf_sha256'], idle=check(image, 0, 0, None, False),
                drained=check(image, 38, 38, None, True), occupied=check(image, 1, 0, None, False),
                single=check(image, 0, 0, 7, False), wrap=check(image, 60, 60, 4294967295, False),
                full=check(image, 63, 0, 123, False))
    return dict(sha=meta['sha'], archive=sha256(archive.read_bytes()).hexdigest(),
                boards=results, releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('archives', type=Path, nargs='+')
    for archive in arg.parse_args().archives:
        print(json.dumps(measure(archive)), flush=True)
