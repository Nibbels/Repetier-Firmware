"""Probe V1 status, mixed M400 and terminal paths. Supply a c48c392c Git checkout."""
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if __package__:
    from . import recovery
else:
    import recovery


def hardware(root, payload):
    """Four complete characters. Compare event order and strict FIFO criterion."""
    files = ['tools/task0032/'+name+'.py' for name in ('usart_rx', 'uart_fifo2')]
    archive = subprocess.check_output(['git', 'archive', '--format=zip', recovery.FW, *files], cwd=root)
    with TemporaryDirectory() as work:
        with ZipFile(BytesIO(archive)) as source:
            source.extractall(work)
        sys.path.insert(0, str(Path(work)/'tools/task0032'))
        try:
            from usart_rx import UsartRx
        finally:
            sys.path.pop(0)
    # Detected start = byte end - 608 in joint/wait_overlap. The first
    # read time is supplied. Following reads are spaced to drain without
    # further loss. No assertion about interrupt reachability.
    frames = [(32+640*i, 640+640*i, v) for i, v in enumerate(payload)]
    outputs = {}
    for peripheral in (False, True):
        for delay in (1279, 1280, 1311, 1312, 1313):
            uart = UsartRx(frames, peripheral_first=peripheral)
            at = 640+delay
            while uart.unfinished:
                uart.advance(at-1)
                if uart.pending:
                    uart.begin_read(at-1, at)
                    uart.advance(at)
                    at += 100
                else:
                    at = uart.next_event + 33
            report = uart.report()
            lose = delay > 1312 or (delay == 1312 and peripheral)
            assert report['fifo2Certificate']['sufficient'] == (delay < 1280)
            assert report['lostByteIds'] == ([2] if lose else [])
            rows = report['byteReads']
            assert [r['id'] for r in rows] == ([0, 1, 3] if lose else [0, 1, 2, 3])
            assert [r['status'] for r in rows] == ([0, 0, 8] if lose else [0]*4)
            events = bytes(v for r in rows for v in (r['value'], r['status']))
            outputs.setdefault(lose, events)
            assert outputs[lose] == events
    return outputs


def run(root):
    _, buf = recovery.window.frames.make('buffer')
    # N57, N58 M105, N59 G1 and the actual closeout around N229 M400.
    packets = buf[42:45] + buf[212:217]
    assert [p[2] if p[0] & 128 else -1 for p in packets] == [57, 58, 59, 227, 228, -1, 230, 231]
    assert packets[1][4] == 105 and packets[5] == b'N229 M400*46\n'
    events = hardware(root, packets[1][:4])
    jobs = ['missing-status', 'bad-number', 'missing-motion', 'bad-m400', 'bad-after',
            'missing-m400', 'good-closeout', 'retry-ok', 'retry-exhausted']
    for tail in (56, 57):
        for age in (1999, 2000, 2001):
            jobs.append(f'age-{tail}-{age}')
    for phase in ('healthy', 'locked', 'open'):
        for error in ('normal', 'dor', 'fe', 'upe'):
            jobs.append(f'wire-{phase}-{error}')
    recovery.replay_cases(root, [packets+[events[False], events[True]]], jobs,
                          (recovery.HERE/'recovery_fault.inc').read_text())
    print('V1 event schedules 10, source cases', len(jobs), 'PASS releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve())
