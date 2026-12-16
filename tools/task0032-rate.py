"""Exhaust the linked short-interval vMax projection of prepareCheckedMove.

Set TARGET_SHA and ZIP_SHA. Pass the evidence directory, archive and board.
The measured slice starts at the unsigned interval test and ends with the
low-byte store. The divisor is supplied in the live registers. This tests
the arithmetic and its writes in isolation, without any interrupt model.
"""
from hashlib import sha256
import os
from pathlib import Path
import sys
from zipfile import ZipFile

import g1_stream_linked as stream


def entry(image):
    # Locate the one divider call within this planner, allowing relocation.
    # Reject a changed register allocation or frame layout pending review.
    name, = [n for n in image.symbols if n.startswith('MotionPlanner::prepareCheckedMove(')]
    first = image.symbols[name]
    end = first + image.sizes[name]
    targets = {pc for n, pc in image.symbols.items()
               if n.startswith('PreparedDirectProfile::ceilEnergyPeriod(')}
    call, = [pc for pc, (_, op, args, _) in image.code.items()
             if first <= pc < end and op == 'call' and int(args[0], 0) in targets]
    pc = call - 0x10
    assert first <= pc and pc + 0x46 <= end
    assert image.code[pc][1:3] == ('cp', ('r8', 'r1'))
    assert image.code[pc+2][1:3] == ('cpc', ('r9', 'r1'))
    assert image.code[pc+4][1:3] == ('ldi', ('r21', '0x01'))
    assert image.code[pc+6][1:3] == ('cpc', ('r10', 'r21'))
    assert image.code[pc+8][1:3] == ('cpc', ('r11', 'r1'))
    assert image.code[call-2][1:3] == ('movw', ('r24', 'r8'))
    assert image.code[pc+0x3e][1:3] == ('ldd', ('r30', 'Y+1'))
    assert image.code[pc+0x40][1:3] == ('ldd', ('r31', 'Y+2'))
    assert image.code[pc+0x42][1:3] == ('std', ('Z+53', 'r23'))
    assert image.code[pc+0x44][1:3] == ('std', ('Z+52', 'r22'))
    return pc


class Complete(Exception):
    pass


def sweep(module, image):
    pc = entry(image)
    frame, move = 0x1c00, 0x1d00

    class Witness(module.CPU):
        high_written = False

        def write(self, address, value):
            # The interpreter pushes CALL return addresses separately.
            assert address == move + (52 if self.high_written else 53)
            super().write(address, value)
            if self.high_written:
                raise Complete
            self.high_written = True

    low, high = sys.maxsize, 0
    corrected = 0
    for d in range(512, 65536):
        cpu = Witness(image)
        cpu.setpair(8, d)
        assert cpu.pair(10) == 0 and cpu.r[1] == 0
        cpu.setpair(28, frame)
        cpu.put(frame+1, move, 2)
        try:
            cpu.run(pc)
        except Complete:
            pass
        else:
            raise AssertionError(('missing vMax stores', image.board, d))
        assert cpu.high_written and cpu.pc == pc + 0x46
        assert cpu.hit['call'] == 1 and cpu.return_stack == [0x3fffe]
        assert cpu.sp == 0x21fc and cpu.r[1] == 0 and cpu.pair(8) == d
        actual = cpu.get(move+52, 2)
        assert actual == 16000000 // d, (image.board, d, actual)
        corrected += ((32000000+d-1)//d >> 1) != actual
        low, high = min(low, cpu.cy), max(high, cpu.cy)
    assert corrected == 32372
    print('RATE', image.board, hex(pc), '65024 intervals passed,', corrected,
          'corrected, cycles', low, high, 'releaseProof=False', flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source, zipname, board = sys.argv[1:]
    evidence, archive = Path(source), Path(zipname)
    assert sha256(archive.read_bytes()).hexdigest() == os.environ['ZIP_SHA']
    with ZipFile(archive) as z:
        for path in ('summary.json', 'task0032/irq-cpu.json', 'task0032/linked-transport.json',
                     board+'/symbols.txt', board+'/disassembly.txt'):
            assert z.read(path) == (evidence / path).read_bytes()
    mod, img, summary, *_ = stream.load_inputs(evidence, archive, board)
    assert summary['sha'] == os.environ['TARGET_SHA']
    sweep(mod, img)
