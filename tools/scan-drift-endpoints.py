#!/usr/bin/env python3
"""Compare before/after DMS zero compensation on identical synthetic release traces.

No hardware, motion commands, or whole-firmware timing. Known geometry is used
only by the plant and score; the estimator sees timestamps, positions and digits.
"""
from itertools import product
import math
import random
from statistics import mean

STEPS_MM = 1280


def average_window(rows):
    return mean(t for t, _ in rows), mean(d for _, d in rows)


def estimate(trace, before, after, policy):
    t0, d0 = average_window(before)
    t1, d1 = average_window(after)
    def baseline(t):
        if policy == 'initial':
            return d0
        if policy == 'final':
            return d1
        return d0 + (d1-d0)*(t-t0)/(t1-t0)
    rows = [(z, baseline(t)-d) for t,z,d in trace]
    # The last two distinct release positions must agree with the zero band.
    if max(abs(rows[-1][1]), abs(rows[-2][1])) > 20:
        return None
    if any(f < -20 for _,f in rows):
        return None  # signed tension, not compression
    # Retain the last three contiguous loaded observations. A low observation
    # followed by renewed compression invalidates this release trace.
    loaded = []
    low = False
    for z, f in rows:
        if f > 30:
            if low:
                return None
            loaded.append((z,f))
        else:
            low = True
    if len(loaded) < 2:
        return None
    x0,y0 = loaded[-min(len(loaded),3)]
    x1,y1 = loaded[-1]
    dx = x1-x0
    df = y0-y1
    if dx<=0 or df<=20:
        return None
    k = df/dx
    if any(abs(y-(y1+k*(x1-x)))>20 for x,y in loaded[-3:-1]):
        return None
    root = x1+y1/k
    if not x1<=root<=rows[-1][0]:
        return None
    return root


def trial(k, phase, load, noise, drift, mode, seed, preload, spacing):
    rng = random.Random(seed)
    z0 = math.floor(phase-load/k)
    # Fixed schedule for comparison, not a proposed motion implementation.
    # Vary conversion cadence and microstep increments, then sample two
    # nominally free release positions. The fixture knows their geometry.
    positions = list(range(z0, math.ceil(phase)+1, spacing))
    positions += [max(positions[-1]+1, math.ceil(phase)+1), max(positions[-1]+2, math.ceil(phase)+2)]
    times = [.55+i*(.125+.065*(seed%3)/2) for i in range(len(positions))]
    post = times[-1]+.3
    end = post+.15
    def baseline(t):
        f = max(0,min(1,(t-.15)/(end-.15)))
        if mode=='exponential':
            f=(1-math.exp(-5*f))/(1-math.exp(-5))
        elif mode=='step':
            f=float(f>.5)
        elif mode in ('creep','badpost','adhesion'):
            f=0
        return preload+drift*f
    def reading(t, force):
        return round(baseline(t)-force+rng.uniform(-noise,noise))
    before=[(t,reading(t,0)) for t in (0,.15,.3)]
    trace=[]
    for t,z in zip(times,positions):
        root=phase-(drift/100 if mode=='creep' else 0)*min(1,(t-.55)/(times[-1]-.55))
        force=k*max(0,root-z)
        if mode=='adhesion' and 0<=z-root<2:
            force=-60
        trace.append((t,z,reading(t,force)))
    after=[(t,reading(t,drift if mode=='badpost' else 0)) for t in (post,post+.15,post+.3)]
    return before,trace,after


def main():
    print('case,policy,attempts,accepted,mean_abs_um,max_abs_um,over_one_step')
    cases=[('stationary',0,5,'linear'),('linear+15',15,5,'linear'),('linear-15',-15,5,'linear'),
           ('linear+40',40,5,'linear'),('linear-40',-40,5,'linear'),('linear+40noise10',40,10,'linear'),
           ('exponential+40',40,5,'exponential'),('step+40',40,5,'step'),('creep1',100,5,'creep'),
           ('badpost+40',40,5,'badpost'),('adhesion',0,5,'adhesion')]
    for name,drift,noise,mode in cases:
        results={p:[] for p in ('initial','final','interpolate','bounded')}
        attempts=0
        for k,phase,load,preload,spacing,seed in product((25.6,51.2,102.4),(.125,.375,.625,.875),(200,400,1000),(-7000,0,7000),(1,2),range(16)):
            before,trace,after=trial(k,phase,load,noise,drift,mode,seed,preload,spacing)
            attempts+=1
            for policy in results:
                if policy=='bounded':
                    # Reject excessive endpoint drift (experimental, not a hardware limit).
                    if abs(average_window(after)[1]-average_window(before)[1])>25:
                        continue
                root=estimate(trace,before,after,'interpolate' if policy=='bounded' else policy)
                if root is not None:
                    results[policy].append(abs(root-phase)*1000/STEPS_MM)
        for p,errors in results.items():
            print(f'{name},{p},{attempts},{len(errors)},'+(f'{mean(errors):.4f},{max(errors):.4f},{sum(e>1000/STEPS_MM for e in errors)}' if errors else ',,0'))

if __name__=='__main__':
    main()
