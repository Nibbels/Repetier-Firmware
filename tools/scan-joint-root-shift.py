#!/usr/bin/env python3
"""Synthetic identifiability check; no motion or firmware replay."""
from collections import Counter
from itertools import product
from pathlib import Path
import random
import runpy

oracle = runpy.run_path(str(Path(__file__).with_name('scan-joint-contact.py')))
# Fixed commanded sampling positions: not a proposed probe trajectory.
PATHS = ((8, 3, -2, -7), (-7, -4, -1, 2), (2, -1), (-1, 0, 1, 2))
METHODS = ('approach', 'release', 'joint', 'both', 'hull', 'play1', 'play3')


def trace(phase, shift, slopes, drift, seed):
    rng = random.Random(seed)
    t = 0
    legs = []
    for i, path in enumerate(PATHS):
        root = phase / 8 + (shift if i % 2 else 0)
        first, later = slopes[i % 2]
        samples = []
        for z in path:
            p = max(0, root-z)
            force = min(p, 1.5)*first + max(0, p-1.5)*later
            q = round(500 + drift * t / 1000 - force) + rng.randint(-10, 10)
            samples.append((z,q,t,t+125))
            t += 150
        legs.append(samples)
    return legs


def main():
    slopes = ((25.6, 25.6), (25.6, 102.4), (102.4,25.6), (102.4,102.4))
    print('release_shift_steps,method,tolerance,trials,accepted,bad,worst_error_um')
    for shift in (0, 0.5, 1, 2, 3, -1, -3):
        c=Counter(); n=0
        for phase, k1, k2, drift, seed in product((1,3,5,7), slopes, slopes, (-5,0,5), range(16)):
            n += 1
            values=oracle['intervals'](trace(phase,shift,(k1,k2),drift,seed))
            assert oracle['contains'](values['approach'],phase)
            if values['hull'] is not None:
                assert oracle['contains'](values['hull'],phase)
            for method, tol in product(METHODS,oracle['TOLERANCES']):
                value=oracle['estimate'](values[method],10,tol)
                if value is None: continue
                err8=abs(8*value-phase)
                bad=err8>8 if tol=='step' else err8*1000>tol*8*oracle['STEPS_MM']
                if shift==0 or method in ('approach','hull') or (method == 'play1' and abs(shift) <= 1) or (method == 'play3' and abs(shift) <= 3):
                    assert not bad
                c[method,tol,'accepted'] += 1
                c[method,tol,'bad'] += bad
                c[method,tol,'max8'] = max(c[method,tol,'max8'],err8)
        for method,tol in product(METHODS,oracle['TOLERANCES']):
            accepted=c[method,tol,'accepted']
            print(shift,method,tol,n,accepted,c[method,tol,'bad'],round(c[method,tol,'max8']*1000/(8*oracle['STEPS_MM']),5) if accepted else '-',sep=',',flush=True)


if __name__=='__main__':
    main()
