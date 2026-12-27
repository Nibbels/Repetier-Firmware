"""Production Z deadline arithmetic and two linked functions on Solo #2994."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cold_boot import linked
from joint_dated import ELF, FLASH
from solo_compare import BOARD, CI_SHA, verify

NAME = "ZMotion::physicalClock_"
PREP, RISE = 0x2ceb4, 0x3759c
LIMIT = 0xffffff
ROOT = Path(__file__).resolve().parent


def host(source, archive):
    path = source/'tools/task0032'
    replay = path/'compare-phase-clock-replay.cpp'
    old = path/'compare-phase-clock.h'
    prod = source/'Repetier/ComparePhaseClock.h'
    verify(replay, '3eaf376deb68f82210ea60169698fafcfb105cffd51710dd3e9d3aba4b196320')
    verify(old, 'e3664817ffd67694aa44a04ef9c30ca397dfc29a325e714d04d5aeccee82d764')
    verify(prod, '821666ee2384223fb1e65698e6c3797aaf1354a3e9fa08c246ded78f4f488e7c')
    assert b'edgeDeadline(' not in old.read_bytes()
    with ZipFile(archive) as z:
        assert z.read(BOARD+'/build/sketch/ComparePhaseClock.h').split(b'\n',1)[1] == prod.read_bytes()
        assert sha256(z.read(BOARD+'/build/Repetier.ino.elf')).hexdigest() == ELF
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        def run(test):
            binary = tmp/'test'
            subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror',
                            '-fsanitize=undefined','-fno-sanitize-recover=all',
                            '-I'+str(prod.parent), str(test), '-o', str(binary)], check=True)
            return subprocess.check_output([binary]).decode().strip()
        baseline = run(replay)
        # Reuse the unchanged test body with the exact production header.
        (tmp/replay.name).write_bytes(replay.read_bytes())
        (tmp/old.name).write_bytes(prod.read_bytes())
        assert run(tmp/replay.name) == baseline and '3200000 operations' in baseline
        result = run(ROOT/'solo_z_deadline.cpp')
        assert result == 'SOLO_Z_DEADLINE 67502076 arithmetic checks'
        print('BOTH HEADERS', baseline, flush=True)
        print(result, flush=True)


class Probe(linked.CPU):
    def read(self, address):
        if address == 0x84:
            self.samples.append(self.cy+1)  # LDS ends one cycle after read callback
        return super().read(address)

    def write(self, address, value):
        super().write(address, value)
        if self.wrap and address == 0x31 and value & 8:
            self.mem[0x36] = 2
            self.put(0x84, 7, 2)


def exercise(archive):
    verify(Path(linked.__file__), 'bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e')
    img = linked.Image(archive, BOARD)
    assert sha256(img.flash).hexdigest() == FLASH and img.addr(NAME) == 0x208
    assert img.find('ZMotion::prepareGuardedEdge(') == PREP
    assert img.find('ZMotion::guardedRise(') == RISE
    c = Probe(img)
    counts = Counter()

    def prepare(age, period):
        c.cy, c.edges, c.samples, c.wrap = 0, [], [], False
        c.symput(NAME, age, 4)
        c.symput(NAME, 0, 1, 4)
        c.setpair(24, period)
        early = c.run(PREP)
        assert not c.edges and not c.samples and c.cy == 41
        assert early == max(0, period-age-9)
        assert c.symget(NAME, 4, signed=True) == age
        counts['prepared'] += 1
        return early

    def edge(age, minimum, phase, mode):
        early = prepare(age, minimum)
        c.mem[0x31] = 0x80
        c.put(0x84, phase, 2)
        c.mem[0x36] = 2 if mode == 'pending' else 0
        c.wrap = mode == 'race'
        c.setpair(24, 0x31)
        c.r[22] = 8
        c.setpair(20, minimum)
        c.setpair(16, early)
        c.setpair(18, early >> 16)
        c.cy = 0
        value = c.run(RISE)
        skip = c.symget(NAME, 1, 4)
        new = c.symget(NAME, 4, signed=True)
        if early > 65535:
            assert not c.samples and value == early and (new, skip) == (age, 0)
            counts['wide'] += 1
        elif mode == 'pending':
            assert len(c.samples) == 2 and value == phase+minimum and (new, skip) == (age, 0)
            counts['pending'] += 1
        elif age+phase+9 < minimum:
            assert c.samples == [17] and value == early and (new, skip) == (age, 0)
            counts['below'] += 1
        else:
            assert value == 0 and c.mem[0x31] == 0x88
            assert c.edges == [('Z', 1, c.samples[0]+9)] and c.samples[0] == 17
            if c.wrap:
                assert len(c.samples) == 2 and (new, skip) == (-7, 1)
            else:
                assert phase+10 <= 65535 and (new, skip) == (-phase-10, 0)
            counts[mode] += 1
            return
        assert not c.edges and c.mem[0x31] == 0x80

    # Synthetic function inputs, including unreachable arithmetic boundaries.
    # Near the 16-bit phase limit a successful pulse must see the wrap.
    for minimum in (1, 9, 10, 11, 64, 255, 256, 1664, 3001, 3200, 51017, 65280, 65535):
        values = {-65535, -65534, -32768, -1, 0, 1, 255, 65535, LIMIT-1, LIMIT}
        for threshold in (0, 1, 255, 256, 32767, 65525, 65535, 65536):
            values.update(minimum-9-threshold+d for d in (-1, 0, 1))
        for age in sorted(x for x in values if -65535 <= x <= LIMIT):
            limit = max(0, minimum-age-9)
            for phase in sorted({0, 1, 255, 256, 65525, 65535, limit-1, limit, limit+1}):
                if 0 <= phase <= 65535:
                    edge(age, minimum, phase, 'pending')
                    if phase <= 65525:
                        edge(age, minimum, phase, 'stable')
                    if phase >= limit:
                        edge(age, minimum, phase, 'race')
    assert all(counts[k] for k in ('wide', 'below', 'stable', 'race', 'pending'))
    print('LINKED_Z', dict(counts), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Supply #2994 source checkout and Arduino archive')
    checkout, zip_path = map(lambda x: Path(x).resolve(), sys.argv[1:])
    verify(zip_path, CI_SHA)
    host(checkout, zip_path)
    exercise(zip_path)
