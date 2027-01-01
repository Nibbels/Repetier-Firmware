"""Replay the four X44 profiles on Arduino #3000 and compare full #2995 traces.

PyPy 3.11+, Linux. Arguments: 35798809 2992.zip boot.hex avr-objdump
2995.zip 3000.zip reference-directory fresh-output-directory
"""
from functools import partial
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import traceback
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from joint import solo_focus as focus
from joint.solo_focus_pins import PINS
from solo_pair_audit_watchdog_3000 import ARDUINO, BUILD, IMAGES
from solo_consumers import CI
import solo_build_print as pair

bank = focus.warm.heat.bank
route = bank.watch.solo_route
DATE = 0x1191


class CheckedFlash(bytearray):
    reads = 0

    def __getitem__(self, key):
        if isinstance(key, slice):
            assert DATE not in range(*key.indices(len(self)))
        else:
            assert 0 <= key < len(self) and key != DATE
            self.reads += 1
        return super().__getitem__(key)


def image(old, archive, objdump, ref, constructor):
    previous = route.cold_boot.linked.Image(old, pair.BOARD)
    with ZipFile(archive) as z:
        irq = json.loads(z.read('task0032/irq-cpu.json'))
    vector = irq['boards'][pair.BOARD]['17']
    assert irq['testedMerge'] == BUILD
    assert vector['conditionalOwnCpuBudget']['elfSha256'] == IMAGES[0]['ELF']
    with patch.object(pair, 'BUILD', BUILD), patch.multiple(pair.reference, **IMAGES[0]):
        img = pair.image(archive, objdump, ref, constructor, gates=vector['pendingAdvanceGate'], native=False)
    assert previous.symbols == img.symbols and previous.code == img.code and previous.initial == img.initial
    assert previous.flash[DATE] == ord('7') and img.flash[DATE] == ord('8')
    assert previous.flash[:DATE] == img.flash[:DATE] and previous.flash[DATE+1:] == img.flash[DATE+1:]
    assert all(not pc <= DATE < pc + row[0] for pc, row in img.code.items())
    img.flash = CheckedFlash(img.flash)
    return img


class Finished(Exception):
    pass


class Branch(focus.warm.Heated):
    batches_to_run = (('steady', 'pause'), ('fault', 'aligned'))

    def boundary(self, pc):
        if (pc == self.at_loop and not self.skip and self.idx == 2 and self.moment
                and self.cy - self.moment > 240000 and len(self.commands) == 7 and not self.host and not self.fifo):
            assert self.cy == 120503505
            print('BRANCH', self.cy, self.img.flash.reads, flush=True)
            for batch in self.batches_to_run:
                children = []
                for name in batch:
                    pid = os.fork()
                    if not pid:
                        with (self.out / (name + '.log')).open('x') as log:
                            sys.stdout = sys.stderr = log
                            try:
                                self.replay(pc, name)
                            except BaseException:
                                traceback.print_exc()
                                log.flush()
                                os._exit(1)
                            log.flush()
                            os._exit(0)
                    children.append(pid)
                status = [os.waitpid(pid, 0)[1] for pid in children]
                assert status == [0] * len(batch), (batch, status)
                for name in batch:
                    raw = (self.out / name).read_bytes()
                    assert sha256(raw).hexdigest() == PINS[name], name
                    if self.reference is not None:
                        assert raw == (self.reference / name).read_bytes(), name
                    print('MATCH', name, sha256(raw).hexdigest(), flush=True)
            raise Finished
        return super().boundary(pc)

    def replay(self, pc, name):
        out = self.out
        prior = self.img.flash.reads
        self.__class__ = focus.Focused
        self.setup_focus(name)
        try:
            self.run(pc, 150000000)
        except route.cold_boot.Done:
            assert self.img.flash.reads > prior > 0
            print('DONE', name, self.cy, self.img.flash.reads)
            (out / name).write_text(json.dumps(self.record(self.ee), separators=(',', ':')) + '\n')
        else:
            raise AssertionError('incomplete route')


def run(source, previous, loader, objdump, old, candidate, reference, out):
    pair.solo_compare.verify(old, CI)
    pair.solo_compare.verify(candidate, ARDUINO)
    assert sorted(n for batch in Branch.batches_to_run for n in batch) == sorted(PINS)
    out.mkdir()
    Branch.out, Branch.reference = out, reference
    with patch.object(route.base, 'image', partial(image, old)), \
            patch.object(route.start, 'synthetic', partial(bank.commissioned, archive=previous)):
        try:
            route.simulate(source, previous, loader, objdump, candidate, 'mesh', out / 'unexpected',
                           IMAGES[0]['PINS'], 0x3b2ec, Branch)
        except Finished:
            print('X44 4 matched, releaseProof=False')
        else:
            raise AssertionError('missing profile fork')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 9:
        raise SystemExit(__doc__)
    run(*(Path(p).resolve() for p in sys.argv[1:]))
