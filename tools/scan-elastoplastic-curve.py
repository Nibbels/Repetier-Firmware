#!/usr/bin/env python3
"""Synthetic elastoplastic contact/release study; no hardware or firmware operation."""
from itertools import product
import math
from pathlib import Path
import random
import runpy
from statistics import mean

old = runpy.run_path(str(Path(__file__).with_name('scan-unloading-curve.py')))['curve_probe']
STEPS_MM = 1280
E = 10  # experimental per-reading uncertainty, not a measured hardware bound
TOL = 15


def fit(samples):
    """Consecutive low readings; return root and conditional linear-model interval.

    Use a recent loaded secant. Its uncertainty follows from bounded errors
    on the two force samples and an unloaded reference. A third loaded sample
    if available must agree with the secant within 2E. No D-in equality test.
    """
    if len(samples) < 4:
        return None
    b = samples[-1]
    if abs(b[1]) > TOL:
        return None
    a = samples[-2]
    # Use the longest consecutive low segment, sampled one step at a time.
    for p in reversed(samples[:-2]):
        if abs(p[1]) > TOL or abs(p[1]-b[1]) > TOL:
            break
        a = p
    if max(abs(a[1]), abs(b[1]), abs(a[1]-b[1])) > TOL:
        return None
    # The final low sample must be unloaded under the fitted model; the
    # first may still carry a small residual. Use only the final as zero.
    zero = b[1]
    loaded = [(z,d) for z,d in samples if z<a[0] and d>max(TOL,zero+2*E)]
    if len(loaded) < 2:
        return None
    x2,y2 = loaded[-1]
    x1,y1 = loaded[-min(len(loaded),3)]
    dx = x2-x1
    delta = y1-y2
    if dx<=0 or delta<=2*E:
        return None
    k = delta/dx
    kmin = (delta-2*E)/dx
    if kmin*(b[0]-a[0]) <= abs(a[1]-b[1])+2*E:
        return None
    for x,y in loaded[-3:-1]:
        if abs(y-(y2+k*(x2-x))) > 2*E:
            return None
    center = x2+(y2-zero)/k
    lo = x2+max(0,y2-zero-2*E)*dx/(delta+2*E)
    hi = min(b[0],x2+(y2-zero+2*E)*dx/(delta-2*E))
    if not lo<=center<=hi or hi-lo>2:
        return None
    return center,lo,hi


def candidate(start, read, polarity=-1):
    # RFx000 owner convention: compression decreases corrected digits.
    # -1 normalizes relative readings (raw-idle) to positive compression.
    # +1 exists only for polarity-inversion sensitivity in this host model.
    z=start
    samples=[]
    for n in range(100):
        if z>start+256:
            break
        d=polarity*read(z,n)
        if abs(d)>=8000 or d < -TOL:
            return None,n+1
        samples.append((z,d))
        result=fit(samples)
        if result is not None:
            return result,n+1
        # Sample each physical step near release. Away from the transition,
        # use the last observed unloading slope to request up to 200 digits
        # of relief (larger moves only when far from the baseline).
        step=1
        if d>350:
            if len(samples)==1:
                step=2
            else:
                xa,ya=samples[-2]
                delta=ya-d
                if delta>2*E:
                    dx=z-xa
                    k=delta/dx
                    step=max(1,min(8,round(min(200,d/2)/k)))
                    if d>1000:
                        step=max(step,min(64,int((d-650)/k)))
                    earliest=max(0,d-2*E)*dx/(delta+2*E)
                    step=min(step,max(1,int(earliest)))
        # Do not keep traversing the plateau searching for missing data.
        if len(samples)>=5 and all(abs(y)<=TOL for _,y in samples[-5:]):
            return None,n+1
        if len(samples)>=5 and max(y for _,y in samples[-5:])-min(y for _,y in samples[-5:])<=2*E:
            return None,n+1
        z+=step
    return None,len(samples)


def plant(kin,kout,phase,crush,noise,drift,creep,load,polarity,preload,seed,adhesion=0):
    rng=random.Random(seed)
    baseline=sum(round(preload+rng.uniform(-noise,noise)) for _ in range(3))/3
    # Initial contact on compressible film. A soft first segment transitions
    # continuously to the loading stiffness. Load is synthetic, never a
    # commanded force target. Start at an integer motor coordinate.
    soft=kin/5
    initial=phase+crush
    depth=load/soft if load<=soft*crush else crush+(load-soft*crush)/kin
    turn=math.floor(initial-depth)
    depth=initial-turn
    force=soft*min(depth,crush)+kin*max(0,depth-crush)
    # Release is elastic about the post-compression root. D-out need not
    # equal D-in. The uncompacted root is NOT the target. For a permanent
    # offset this root must not lie farther out than initial contact.
    root=turn+force/kout
    if root>initial+1e-9:
        return None
    def read(z,n):
        relax=creep*min(1,n/8)
        f=kout*max(0,root-relax-z)
        if root-relax<=z<root-relax+adhesion:
            f=-60  # tensile load; physical corrected digits rise above idle
        raw=round(preload+polarity*f+drift*min(1,n/8)+rng.uniform(-noise,noise))
        if abs(raw)>=10000:
            return polarity*10000
        return round(raw-baseline)
    return turn,root,read


def main():
    print('case,method,attempted,accepted,mean_abs_um,max_abs_um,mean_accepted_samples,mean_attempt_samples,interval_misses,final_root_mean_abs_um')
    cases=(('clean1000',0,5,0,0,1000),('crush1000',8,5,0,0,1000),
           ('crush200',8,5,0,0,200),('crush100',8,5,0,0,100),
           ('crush400',8,5,0,0,400),('crush-noise10',8,10,0,0,1000),
           ('crush-drift10',8,5,10,0,1000),('crush-creep1',8,5,0,1,1000),
           ('crush-creep2',8,5,0,2,1000),('crush-drift30',8,5,30,0,1000),
           ('crush-adhesion4',8,5,0,0,1000),('crush-adhesion1',8,5,0,0,1000))
    for name,crush,noise,drift,creep,load in cases:
        for method in ('previous','candidate'):
            errors=[];final_errors=[];ns=[];all_ns=[];misses=0
            for kin,ratio,phase,polarity,preload,seed in product((25.6,51.2,102.4),(1,1.25,2),(.125,.375,.625,.875),(-1,1),(-7000,0,7000),range(16)):
                model=plant(kin,kin*ratio,phase,crush,noise,drift,creep,load,polarity,preload,seed,
                            4 if name.endswith("adhesion4") else 1 if name.endswith("adhesion1") else 0)
                if model is None:
                    continue
                turn,root,read=model
                out,n=(old if method=='previous' else candidate)(turn,read,polarity)
                all_ns.append(n)
                if out is None:
                    continue
                if method=='candidate':
                    out,lo,hi=out
                    misses+=not lo-1e-9<=root<=hi+1e-9
                errors.append(abs(out-root)*1000/STEPS_MM);final_errors.append(abs(out-(root-creep))*1000/STEPS_MM);ns.append(n)
            print(f'{name},{method},{len(all_ns)},{len(ns)},'+
                  (f'{mean(errors):.4f},{max(errors):.4f},{mean(ns):.2f}' if ns else ',,')+
                  f',{mean(all_ns):.2f},{misses if method=="candidate" else ""},'+
                  (f'{mean(final_errors):.4f}' if final_errors else ''))

if __name__=='__main__':
    main()
