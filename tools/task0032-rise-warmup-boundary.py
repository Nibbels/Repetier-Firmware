"""Bracket N2's first zero exit as N3 races the final warmup retirement.

Use the same arguments as task0032-rise-warmup.py. The leading 10 mm move
is followed by alternating 50 and 200 um segments. The first 16 admissions
share an interval, so N3 arrives two intervals after N1.
"""
from pathlib import Path
import runpy
import sys

probe = runpy.run_path(str(Path(__file__).with_name('task0032-rise-warmup.py')))


def main():
    waits = probe['WAITS']
    # The first token retires at zero. At 16 MHz, the fourth goes away
    # after the first three waits. Timer1 wins an exact tie with admission.
    thresholds = [sum(w[:3]) for w in waits]
    times = {10000}
    for ticks in thresholds:
        crossing = (ticks+31)//32
        times.update((crossing-1,crossing))
    trials = [('alternating',seed,2500,150000,20,1) for seed in sorted(times)]
    rows = list(probe['replay'](Path(sys.argv[-1]).resolve(),trials))
    print('waits fourth_tick seed_us N3_tick before2 before3 n1Rate n2Rate n2Depth')
    for i,threshold in enumerate(thresholds):
        crossing = (threshold+31)//32
        for row in rows[i::len(waits)]:
            seed = row[1]
            if seed not in (10000,crossing-1,crossing):
                continue
            before2,before3,n1,n2,depth = map(int,row[8:13])
            assert before2>=3 and n1>0 and depth>2
            assert (before3>=3)==(n2>0)==(32*seed<threshold)
            print(row[6],threshold,seed,32*seed,before2,before3,n1,n2,depth)


if __name__=='__main__':
    main()
