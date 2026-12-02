#!/usr/bin/env python3
"""Synthetic loading/release identifiability; no firmware or printer operation."""
from itertools import product
import math
from pathlib import Path
import random
import runpy
from statistics import mean

reference = runpy.run_path(str(Path(__file__).with_name('scan-unloading-curve.py')))
curve_probe = reference['curve_probe']
STEPS_MM = 1280
TOL = 15


def trial(k, phase, polarity, seed, noise, shift, continuous, ratio, contact, preload):
    rng = random.Random(seed)
    def noisy(load):
        return round(preload + polarity * load + rng.uniform(-noise, noise))
    zero = sum(noisy(0) for _ in range(3)) / 3
    z = math.ceil(phase) + 128 + seed % 75
    last_free = None
    count = 0
    # Model the existing coarse approach. Never intentionally increase the
    # peak force to obtain a second loaded approach observation.
    for _ in range(30):
        raw = noisy(k * max(0, phase-z))
        count += 1
        d = raw-zero
        if abs(raw) >= 10000 or abs(d) >= 8000:
            return None
        if abs(d)>contact:
            break
        last_free = z
        headroom = min(8000-abs(d), 10000-abs(raw))-512
        step = min(75, int(headroom*STEPS_MM/131072))
        if step<=0:
            return None
        z -= step
    else:
        return None
    if last_free is None or polarity*d<=0:
        return None
    # A continuous shifted branch matches force at reversal exactly in the
    # noiseless case. A jump model instead permits creep at fixed Z.
    depth = max(0, phase-z)
    release_depth = max(0, phase+shift-z)
    if continuous and release_depth<=0:
        return None
    kr = k*depth/release_depth if continuous else k*ratio
    if kr<=0:
        return None
    readings=[]
    def read(x,n):
        raw = noisy(kr*max(0, phase+shift-x))
        rel = round(raw-zero)
        if abs(raw)>=10000 or abs(rel)>=8000:
            return polarity*10000
        readings.append((x,polarity*rel))
        return rel
    root, samples = curve_probe(z,read,polarity)
    if root is None:
        return None
    # Compare no-extra-motion witnesses. The bracket is expanded for
    # uncertainty in the contact threshold, using only the assumed model
    # lower stiffness (25.6 digits/step), not a hardware guarantee.
    bracket = z-(2*noise)/25.6 <= root <= last_free+(contact+2*noise)/25.6
    reversal = abs(readings[0][1]-polarity*d)<=30
    return root, bracket, reversal, count+samples


def fine_trial(k, phase, polarity, seed, noise, shift, contact, preload, prediction_error=None):
    rng = random.Random(seed)
    def noisy(load):
        return round(preload + polarity * load + rng.uniform(-noise, noise))
    zero = sum(noisy(0) for _ in range(3)) / 3
    z = math.ceil(phase) + 128 + seed % 75
    loaded=[]
    # Deliberately expensive experimental approach: use short increments
    # over the entire clearance. 1000 is a synthetic force cap, not an
    # authorized physical target or proven upper stiffness bound.
    for count in range(1,100):
        raw = noisy(k*max(0,phase-z))
        d = polarity*(raw-zero)
        if abs(raw)>=10000 or abs(d)>=8000 or d>1000:
            return None
        if d>max(contact,3*TOL):
            loaded.append((z,d))
            if len(loaded)==3:
                break
        request=5
        # A predicted height changes only scheduling, never the existing
        # approach headroom. It is not a certified clearance bound.
        if prediction_error is not None and not loaded and d<=3*TOL:
            request=max(5,min(75,z-math.ceil(phase+prediction_error+16)))
        step=min(request, int((min(8000-abs(d),10000-abs(raw))-512)*STEPS_MM/131072))
        if request==5:
            step=min(step,int((1000-max(0,d)-20)/102.4))
        if step<=0:
            return None
        z-=step
    else:
        return None
    (a,da),(b,db),(c,dc)=loaded
    ka=(dc-da)/(a-c)
    if ka<=0 or min(db-da,dc-db)<=2*TOL or abs(db-(da+ka*(a-b)))>2*TOL:
        return None
    loading_root=c+dc/ka
    depth=phase-z
    if depth+shift<=0:
        return None
    kr=k*depth/(depth+shift)
    def read(x,n):
        raw=noisy(kr*max(0,phase+shift-x))
        rel=round(raw-zero)
        return polarity*10000 if abs(raw)>=10000 or abs(rel)>=8000 else rel
    root,samples=curve_probe(z,read,polarity)
    if root is None:
        return None
    return root, abs(root-loading_root)<=1, count+samples


def main():
    print('case,approach_threshold,attempted,fit,bracket,bracket_and_reversal,mean_error_um,max_error_um,mean_samples')
    cases=(('ideal',0,0,False,1),('noise5',5,0,False,1),('noise10',10,0,False,1),
           ('jump+2',5,2,False,1),('jump-2',5,-2,False,1),
           ('continuous+2',5,2,True,1),('continuous-2',5,-2,True,1),
           ('stiffness+25%',5,0,False,1.25),('stiffness-25%',5,0,False,.75))
    for name,noise,shift,continuous,ratio in cases:
        for contact in (10,33):
            results=[];attempted=0
            for slope,phase,polarity,seed,preload in product((32768,65536,98304,131072),(.125,.375,.625,.875),(-1,1),range(32),(-7000,0,7000)):
                attempted+=1
                r=trial(slope/STEPS_MM,phase,polarity,seed,noise,shift,continuous,ratio,contact,preload)
                if r is not None:
                    root,bracket,reversal,n=r
                    results.append((abs(root-phase)*1000/STEPS_MM,bracket,reversal,n))
            kept=[r for r in results if r[1] and r[2]]
            vals=[r[0] for r in kept]
            print(f'{name},{contact},{attempted},{len(results)},{sum(r[1] for r in results)},{len(kept)},'+
                  (f'{mean(vals):.4f},{max(vals):.4f},{mean(r[3] for r in kept):.2f}' if kept else ',,'))

    print('fine_case,threshold,attempted,fit,agreed,mean_error_um,max_error_um,mean_samples')
    for noise,shift in product((0,5,10),(0,-2,2)):
        for contact in (10,33):
            results=[];attempted=0
            for slope,phase,polarity,seed,preload in product((32768,65536,98304,131072),(.125,.375,.625,.875),(-1,1),range(32),(-7000,0,7000)):
                attempted+=1
                r=fine_trial(slope/STEPS_MM,phase,polarity,seed,noise,shift,contact,preload)
                if r is not None:
                    root,agree,n=r
                    results.append((abs(root-phase)*1000/STEPS_MM,agree,n))
            kept=[r for r in results if r[1]]
            vals=[r[0] for r in kept]
            print(f'noise{noise}/shift{shift},{contact},{attempted},{len(results)},{len(kept)},'+
                  (f'{mean(vals):.4f},{max(vals):.4f},{mean(r[2] for r in kept):.2f}' if kept else ',,'))

    print('prediction_case,attempted,fit,agreed,mean_error_um,max_error_um,mean_samples')
    for span,noise,shift in product((16,64),(5,10),(0,-2,2)):
        results=[];attempted=0
        for slope,phase,polarity,seed,preload in product((32768,65536,98304,131072),(.125,.375,.625,.875),(-1,1),range(32),(-7000,0,7000)):
            attempted+=1
            err=span*(2*seed/31-1)
            r=fine_trial(slope/STEPS_MM,phase,polarity,seed,noise,shift,10,preload,err)
            if r is not None:
                root,agree,n=r
                results.append((abs(root-phase)*1000/STEPS_MM,agree,n))
        kept=[r for r in results if r[1]]
        vals=[r[0] for r in kept]
        print(f'span{span}/noise{noise}/shift{shift},{attempted},{len(results)},{len(kept)},'+
              (f'{mean(vals):.4f},{max(vals):.4f},{mean(r[2] for r in kept):.2f}' if kept else ',,'))

if __name__=='__main__':
    main()
