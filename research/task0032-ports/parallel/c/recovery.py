"""Replay V1 status and motion windows against the pinned receiver sources.

Pass a separate c48c392c firmware checkout. Each case starts a fresh process.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from joint import solo_window as window

# Same source trees and PTY windows as joint/solo_window_{ring,check}.py.
TREES = {'Repetier': '538217bce4679ced12457f3b4cce7d0ae25956a5',
         'tests': '52da9c414de63e4f1f3c85b395c64210731d337b'}
FW = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'


def windows():
    gap = window.commands('gap')
    assert sha256(b''.join(gap[33:39])).hexdigest() == 'abd732075792a2d7ef758ddafb785729ab334478f62f684501697252944d6ced'
    assert sha256(b''.join(gap[39:45])).hexdigest() == 'ebfbabe4462f0695013d4e1a300d0eee4d4e7d441054903387b26ba316d0173a'
    five, buf = window.frames.make('buffer')
    assert five == 5
    # (preceding checked frame, then all original frames) per case.
    for src, n, size, total in [(gap, 48, 6, 102), (gap, 54, 6, 98),
                                (buf, 58, 5, 83), (buf, 91, 5, 95),
                                (buf, 58, 6, 102), (buf, 85, 6, 114)]:
        frames = src[n-16:n-15+size]
        assert len(frames) == size+1 and sum(map(len, frames[1:])) == total
        for line, packet in enumerate(frames, n-1):
            assert int.from_bytes(packet[2:4], 'little') == line
            assert packet[4] in (1, 105) and len(packet) in (7, 15, 19)
        yield frames


def cases(samples):
    for i, frames in enumerate(samples):
        total = sum(map(len, frames[1:]))
        stale = total - len(frames[1])
        for tail in range(stale+1):
            yield f'{i}:all:{tail}'
            if tail + 64 + total > 255:
                yield f'{i}:poll:{tail}'
                yield f'{i}:one:{tail}'


def insert(path, target, replacement):
    text = path.read_text()
    assert text.count(target) == 1, target
    path.write_text(text.replace(target, replacement))


def replay_cases(root, samples, jobs, fixture):
    for path, pin in TREES.items():
        assert subprocess.check_output(['git', 'rev-parse', FW+':'+path], cwd=root, text=True).strip() == pin
    archive = subprocess.check_output(['git', 'archive', '--format=zip', FW, *TREES], cwd=root)
    assert len(set(jobs)) == len(jobs)
    with TemporaryDirectory() as work:
        with ZipFile(BytesIO(archive)) as files:
            files.extractall(work)
        tests = Path(work)/'tests'
        source = tests/'serial-protocol.cpp'
        # Insert binary literals with explicit lengths. The UART accepts no Python-side state.
        def literal(packet):
            return 'std::string("' + ''.join('\\x%02x' % b for b in packet) + '",%d)' % len(packet)
        packets = ',\n'.join('{' + ','.join(map(literal, frames)) + '}' for frames in samples)
        marker = 'int main(int argc, char** argv) {'
        insert(source, marker, fixture.replace('PACKETS', packets) + '\n' + marker)
        marker = '    if(scenario.compare(0,3,"rx-")'
        insert(source, marker, '    if(scenario[0]==\'@\'){recoveryWindow(scenario.substr(1));return 0;}\n'+marker)
        # Reuse the stock compiler flags, transport hooks and source extraction.
        driver = tests/'serial-protocol.py'
        stop = '        subprocess.run([str(replay), "m3904-retired-wire"]'
        code = driver.read_text()
        assert code.count(stop) == 1
        driver.write_text(code.split(stop)[0] + f'''
        for case in {jobs!r}:
            subprocess.run([replay, "@"+case], check=True, timeout=10)
main()
''')
        subprocess.run([sys.executable, '-B', driver], cwd=work, check=True)


def run(root):
    samples = list(windows())
    jobs = list(cases(samples))
    replay_cases(root, samples, jobs, (HERE/'recovery.inc').read_text())
    for frames in samples:
        total = sum(map(len, frames[1:]))
        stale = total - len(frames[1])
        print('N%d, %d commands, %d B, tails 0..%d, no-read demand %d, overflow cases %d' %
              (frames[1][2], len(frames)-1, total, stale, stale+64+total, max(0, stale+64+total-255)))
    print('V1 receiver', len(jobs), 'PASS releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve())
