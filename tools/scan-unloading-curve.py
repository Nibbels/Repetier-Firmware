#!/usr/bin/env python3
"""Synthetic unloading-curve research. No printer connection or firmware changes."""
from itertools import product
import math
import random
from statistics import mean

STEPS_MM = 1280
TOL = 15


def estimate(samples):
    """Normalized digits, positive in contact; increasing motor Z unloads.

    Confirm two distinct low samples before estimating zero. Require three
    ordered loaded observations with mutually consistent positive stiffness.
    Negative force is not a contact-end witness (adhesion or drift).
    """
    if len(samples) < 5:
        return None
    a, b = samples[-2:]
    if max(abs(a[1]), abs(b[1]), abs(a[1]-b[1])) > TOL:
        return None
    zero = (a[1]+b[1])/2
    loaded = []
    for z, d in reversed(samples[:-2]):
        if d-zero < -TOL:
            return None
        if d-zero > 3*TOL:
            loaded.append((z,d))
            if len(loaded)==3:
                break
        elif loaded:
            return None
    if len(loaded)!=3:
        return None
    (x0,y0),(x1,y1),(x2,y2)=reversed(loaded)
    if not x0<x1<x2<a[0]:
        return None
    k=(y0-y2)/(x2-x0)
    if k<=0 or min(y0-y1,y1-y2)<=2*TOL:
        return None
    if abs(y1-(y0-k*(x1-x0)))>2*TOL:
        return None
    z0=x2+(y2-zero)/k
    return z0 if x2<=z0<=a[0]+TOL/k else None


def plant(k, phase, noise, drift, curvature, adhesion, polarity, seed, start_load, hysteresis=0):
    rng=random.Random(seed)
    depth=start_load/k
    start=math.floor(phase-depth)
    def read(z,n):
        # Hysteresis shifts the unloading branch; its root is not necessarily
        # the geometric contact height. This is intentionally unobservable.
        distance=max(0,phase+hysteresis-z)
        load=k*distance*(1+curvature*distance/depth)
        if phase<=z<phase+adhesion:
            load=-60
        return round(polarity*load+drift*min(1,n/12)+rng.uniform(-noise,noise))
    return start,read


def curve_probe(start,read,polarity):
    z=start
    samples=[]
    for n in range(100):
        if z>start+256:
            break
        d=polarity*read(z,n)
        if abs(d)>=8000:
            return None,n+1
        samples.append((z,d))
        value=estimate(samples)
        if value is not None:
            return value,n+1
        step=1 if d<350 else 2
        if n:
            (za,da),(zb,db)=samples[-2:]
            k_est=(da-db)/(zb-za)
            if db>1000 and k_est>0:
                step=max(1,min(64,int((db-650)/k_est)))
            elif db>45 and k_est>0:
                step=max(1,min(8,round((100 if db<450 else 200)/k_est)))
        z+=step
    return None,len(samples)


def legacy_probe(start,read,contact,release):
    # Model the checked-in 128-digit coarse-release arithmetic, then the
    # configured 5-step fine approach and 1-step fine release. Start at the
    # same first settled loaded sample. This is NOT a full firmware replay.
    z=start
    phase=0
    for n in range(100):
        d=abs(read(z,n))
        if d>=8000 or abs(z-start)>256:
            return None,n+1
        if phase==0:
            if d<release:
                phase=1
            else:
                z+=max(5,int((d-128)*STEPS_MM/131072))
                continue
        if phase==1:
            if d>contact:
                phase=2
            else:
                z-=5
                continue
        if phase==2:
            if d<release:
                return z,n+1
            z+=1
    return None,100


def sweep():
    scenarios=(
        ('ideal',0,0,0,0,0,1000),('noise5',5,0,0,0,0,1000),
        ('noise10',10,0,0,0,0,1000),('drift10',5,10,0,0,0,1000),
        ('curvature25',5,0,.25,0,0,1000),('curvature50',5,0,.5,0,0,1000),
        ('softening',5,0,-.25,0,0,1000),('adhesion4',5,0,0,4,0,1000),
        ('drift30',5,30,0,0,0,1000),('hysteresis2',5,0,0,0,2,1000),
        ('load200',5,0,0,0,0,200),('load400',5,0,0,0,0,400),
        ('load2000',5,0,0,0,0,2000),('load6000',5,0,0,0,0,6000))
    print('case,method,accepted,rejected,mean_abs_um,max_abs_um,mean_accepted_samples')
    for name,noise,drift,curve,adhesion,hyst,load in scenarios:
        for method in ('curve','legacy_hbs','legacy_zos'):
            errors=[];ns=[];reject=0
            for slope,phase,polarity,seed in product((32768,65536,98304,131072),(.125,.375,.625,.875),(-1,1),range(32)):
                start,read=plant(slope/STEPS_MM,phase,noise,drift,curve,adhesion,polarity,seed,load,hyst)
                if method=='curve':
                    z,n=curve_probe(start,read,polarity)
                else:
                    z,n=legacy_probe(start,read,*( (10,5) if method=='legacy_hbs' else (33,30)))
                if z is None:
                    reject+=1
                    continue
                errors.append(abs(z-phase)*1000/STEPS_MM);ns.append(n)
            summary=[name,method,len(errors),reject]
            summary += [f'{mean(errors):.4f}',f'{max(errors):.4f}',f'{mean(ns):.2f}'] if errors else ['','','']
            print(','.join(map(str,summary)))

if __name__=='__main__':
    sweep()
