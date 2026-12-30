"""RF2000-X44 T1 application model on the #3000 / #1436 pair.

No devices. The first snapshot precedes all synthetic host input. The
subsequent dialog checks include the existing offline rejection probes.
"""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from textwrap import dedent
from zipfile import ZipFile
import inspect
import json
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cold_boot as cold

COMMIT = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
PROBE = 'ba7d56792e27ccfd9d0d417a67a7a3d6ce9370eced1f5063c844eb704e0f5f80'
INPUTS = {
    '3000': ('a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a',
             '1a8fe4e72721cbf3cc5e54ac4f015d4e6c3c36e6ca6a27d0244fae9ab7183d09',
             '3de4a0f144044c5385150710b21f6a1a7e65c8d986fa68a847a01de28314a89c'),
    '1436': ('3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc',
             'ab0c8b875f973f58bbffd356c7d37c1c7d4387ad4ccd1222fb4dbe8ca1c56ae6',
             '4805741a9bc46c7045b69656be4b73e8dc7c3e08040b3f5061acf5d00893fc5e'),
}
HALT, BEGIN, LOOP = 0x35b18, 0x35e2e, 0x36304


def digest(data):
    return sha256(data).hexdigest()


def image(path, run):
    archive, elf, hexfile = INPUTS[run]
    if digest(path.read_bytes()) != archive:
        raise ValueError('Expected original ZIP #' + run)
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None
        info = json.loads(z.read('summary.json'))
        assert info['sha'] == COMMIT and not info['failures']
        assert json.loads(z.read(cold.BOARD + '/verification.json')) == {
            'status': 'verified', 'recovery': True}
        for ext, value in (('elf', elf), ('hex', hexfile)):
            assert digest(z.read(cold.BOARD + '/build/Repetier.ino.' + ext)) == value
    return cold.linked.Image(path, cold.BOARD)


def observer(img):
    """Relocate only Python observation sites, with simultaneous substitution."""
    assert digest(Path(cold.__file__).read_bytes()) == PROBE
    assert img.board == 'RF2000-X44' and img.symbols['main'] == 0x359cc
    assert [img.addr(k) for k in img.symbols if 'outputsAdmitted' in k] == [0x7c3]
    assert img.code[HALT][:3] == (2, 'rjmp', ('.-2',))
    for pc, fn in ((BEGIN, 'UsbSerial::begin()'), (LOOP, 'serviceTransportFailure()')):
        assert img.code[pc][:2] == (4, 'call') and '<' + fn in img.code[pc][3]
    locations = {0x3530C: HALT, 0x35620: BEGIN, 0x35AF6: LOOP,
                 0x84A6: img.symbols['delayMicroseconds'], 0x84B4: img.symbols['micros'],
                 0x8516: img.symbols['delay'], 0x857C: img.symbols['millis']}
    assert len(set(locations.values())) == 7 and all(k in img.code for k in locations.values())
    src = dedent(inspect.getsource(cold.Probe.boundary))
    assert all(f'0x{p:X}' in src for p in locations)
    def replace(match):
        pc = int(match[0], 16)
        return hex(locations.get(pc, pc))
    scope = {'Done': cold.Done}
    exec(re.sub(r'\b0x[0-9a-fA-F]+\b', replace, src), scope)
    return scope['boundary']


def sample(probe):
    return dict(internal=digest(probe.ee), external=digest(probe.external),
                writes=probe.programs, markers=list(probe.writes), tx=digest(probe.output),
                count=len(probe.output), enabled=probe.get(0x7c3))


def cases(img):
    observe = observer(img)

    class Trial(cold.Probe):
        snapshot = None

        boundary = observe

        def dialog(self):
            super().dialog()
            # The first dialog check is at command-loop entry. The second
            # is immediately before filling "pending" for the first time.
            if self.started and not self.partitions:
                assert self.snapshot is None and not self.pending and not self.edges
                assert self.interrupted is None and self.tick == 391
                self.snapshot = sample(self)

    records = {}
    blank = b'\xff' * 4096
    pattern = bytes((i * 13 + i // 32) & 255 for i in range(4096))

    def test(name, bank, power, present=True, marks=False):
        trial = Trial(img, present, bank, power, markers=marks)
        with redirect_stdout(StringIO()):
            trial.verify()
        assert not trial.before_begin
        assert trial.ee[:0x800] == bank[:0x800] and trial.ee[0xc00:] == bank[0xc00:]
        state = sample(trial)
        if present:
            first = trial.partitions[0]
            assert trial.snapshot == dict(state, tx=digest(trial.output[:first]), count=first)
            assert not state['enabled'] and len(trial.partitions) == 9
        else:
            assert not trial.partitions and trial.snapshot is None and trial.ee == bank
        records[name] = dict(preHost=trial.snapshot, end=state, boundaries=trial.partitions)
        return trial

    test('wrongBoard', blank, 1, present=False)
    first = test('blank', blank, 1)
    assert first.programs == 331
    again = test('restart', first.ee, 0)
    assert again.ee == first.ee and not again.programs
    used = test('pattern', pattern, 1, marks=True)
    assert used.programs == 342 and used.output == first.output
    assert records['pattern']['preHost']['markers'] == [0x4000, 0x7600]
    return records


def compare(a, b):
    if set(a) != {'wrongBoard', 'blank', 'restart', 'pattern'} or a != b:
        raise AssertionError('Cold-start records differ or incomplete')
    return a


def run(arduino, native):
    if not __debug__:
        raise ValueError('Enable assertions')
    a, b = image(arduino, '3000'), image(native, '1436')
    assert len(a.flash) == len(b.flash) == 262144
    assert sum(x != y for x, y in zip(a.flash, b.flash)) == 530
    report = compare(cases(a), cases(b))
    return dict(sha=COMMIT, archives=INPUTS, cases=report, applicationOnly=True,
                simulated=True, releaseProof=False, hardware=False)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('wait_coldpair.py ARDUINO_3000_ZIP NATIVE_1436_ZIP')
    print('WAIT_COLDPAIR', json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True))
