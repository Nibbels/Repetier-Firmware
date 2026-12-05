#!/usr/bin/env python3
"""Standalone dirty-tip sensitivity control. Requires numpy; see baseline study README."""
import numpy as np, json
from pathlib import Path
BASE=np.arange(-17.5,40.01,2.5)
POSITIONS={'A':BASE,'replace1':np.sort(np.r_[BASE[BASE!=2.5],26.25]),
           'replace2':np.sort(np.r_[BASE[(BASE!=2.5)&(BASE!=5)],26.25,33.75]),
           'add1':np.sort(np.r_[BASE,26.25]),'add2':np.sort(np.r_[BASE,26.25,33.75])}
KNOTS=np.arange(-7.,12.001,.125)
def force(z,k,w):
 d=np.maximum(z,0.)
 return k*(d-w*(-np.expm1(-d/w))) if w else k*d
def noise(z,seed,sigma):
 out=[]
 for p in z:
  ind=round((float(p)+100)*100)
  out.append(np.random.default_rng((seed*1103515245+ind*2654435761+12345)&0xffffffff).normal(0,sigma))
 return np.array(out)
def observe(z,kind,seed,k,w,sigma):
 y=force(z,k,w)+noise(z,seed,sigma)
 if kind=='transition_noise':
  y+=noise(z,seed+10000,sigma*15)*np.exp(-.5*((z-2.5)/4.)**2)
 if kind=='residue_precontact':
  y+=k*.8*np.maximum(0,(z+4)/4)*np.exp(-np.maximum(z,0)/3.5)
  y+=noise(z,seed+10000,sigma*6)*np.exp(-.5*((z-1)/5.)**2)
 if kind=='transition_bias':
  y+=k*.7*np.exp(-.5*((z-2)/4.)**2)+noise(z,seed+10000,sigma*6)*np.exp(-.5*((z-2)/4.)**2)
 return y
def fit(z,y):
 h=np.maximum(0,z[None,:]-KNOTS[:,None])
 dx=h-h.mean(1,keepdims=True)
 yc=y-y.mean()
 m=np.maximum(0,np.divide(dx@yc,np.sum(dx*dx,axis=1),out=np.zeros(len(KNOTS)),where=np.sum(dx*dx,axis=1)>1.e-12))
 err=yc[None,:]-m[:,None]*dx
 return float(KNOTS[int(np.argmin(np.sum(err*err,axis=1)))])
def main():
 summary={}
 for kind in ('quiet','transition_noise','residue_precontact','transition_bias'):
  paired={name:[] for name in POSITIONS}
  for k in (45.,100.):
   for w in (0.,4.):
    for sigma in (2.,8.):
     for seed in range(24):
      for name,z in POSITIONS.items():
       paired[name].append(abs(fit(z,observe(z,kind,seed,k,w,sigma))))
  original=np.array(paired['A'])
  summary[kind]={}
  for name,vals in paired.items():
   a=np.array(vals);delta=original-a
   summary[kind][name]={'n':len(a),'median':float(np.median(a)),'p95':float(np.quantile(a,.95)),
    'mean':float(np.mean(a)),'better':int((delta>1.e-8).sum()),'worse':int((delta< -1.e-8).sum()),'equal':int((abs(delta)<=1.e-8).sum())}
 print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
