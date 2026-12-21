"""Vary only the fourth host interruption in the native burst replay.

Pass ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT raw|full ADVANCE PAUSE_US ...
Use 0 or 20 for ADVANCE and 0..400000 us per additional pause. A single
case runs straight through. On POSIX a sweep forks the foreground and all
simulated hardware just before N232 for each independent continuation.
No outstanding offer backlog, byte-wise USART or thermal model. Speed in
mm/s over all internal X intervals of each specified group. The crossing
group includes the actual transition after N231, including any starvation.
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import patch


class Finished(Exception):
    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('sha256')
    parser.add_argument('commit')
    parser.add_argument('policy', choices=['raw', 'full'])
    parser.add_argument('advance', type=int, choices=[0, 20])
    parser.add_argument('pauses', nargs='+', type=int)
    args = parser.parse_args()
    if any(not 0 <= t <= 400000 for t in args.pauses) or len(set(args.pauses)) != len(args.pauses):
        parser.error('Use distinct pauses in 0..400000 us')
    tools = Path(__file__).parent
    probe = runpy.run_path(str(tools/'task0032-rise-avr.py'))
    ledger = runpy.run_path(str(tools/'task0032-e-distance.py'))
    load = runpy.run_path(str(tools/'task0032-refill-trace.py'))['load']
    timed, img, identity = load(args)
    hz = timed['CPU_HZ']
    assert hz == 16000000 and probe['CASES']['burst'] == (10000, 950, 150000, 25)
    print(json.dumps(dict(identity, advance=args.advance, overlap=True),sort_keys=True),flush=True)
    pause = args.pauses[0]
    split = len(args.pauses)>1
    child = False
    info = {}

    def offers(case):
        nonlocal child, pause
        for line, (interval, x, e) in enumerate(probe['schedule'](case), 1):
            if line == 232:
                assert interval == (950+150000)*16
                if split:
                    for pause in args.pauses:
                        pid = os.fork()
                        if pid == 0:
                            child = True
                            break
                        _, status = os.waitpid(pid, 0)
                        if status:
                            raise RuntimeError(f'N232 failed, pause {pause} us, status {status}')
                    else:
                        raise Finished
                interval = (950+pause)*16
            yield interval, x, e

    def measure(xs, ends):
        assert len(ends) == 256 and len(xs) == ends[-1] == 3466
        k = ends[230]
        assert k == 3276

        def speed(n):
            first, last = ends[n-2], ends[n+6]-1
            return hz*(last-first)/(probe['XY']*(xs[last]-xs[first]))

        info.update(before8=speed(224), crossing8=speed(228), after8=speed(232),
                    lastBefore=xs[k-1], gap=xs[k]-xs[k-1],
                    next24=xs[k+23]-xs[k-1],
                    worst24=max(xs[j]-xs[j-1] for j in range(k,k+24)))
        return probe['measurements'](xs, ends)

    status = 1
    try:
        with patch.dict(probe['replay'].__globals__, schedule=offers, measurements=measure):
            data = probe['replay'](timed, img, ledger, 'burst', args.policy, args.advance, True)
        assert not data['projected'] and data['frames']==256 and data['eNet']==398
        assert data['runningZeros']==len(data['stops'])
        assert all(t['x']>=3276 for t in data['stops'])
        assert data['emptyBeforeEnd']<=1
        print(json.dumps(dict(pauseUs=pause, local=info, replay=data), sort_keys=True),flush=True)
        status = 0
    except Finished:
        assert split and not child
    finally:
        if child:
            if status:
                import traceback
                traceback.print_exc()
            os._exit(status)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    main()
