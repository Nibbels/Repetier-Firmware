"""X44 #2995, check whole-slot X work, E rounding and signed ECMP.
Same CHECKOUT and CI2995_ZIP as solo_e_inputs. Requires NumPy and C++11.
"""
from fractions import Fraction
from hashlib import sha256
from heapq import heappop, heappush
from itertools import count
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import edge_floor
import solo_e_inputs as inputs

density = inputs.density
UNIT, AUTO = density.UNIT, inputs.book.AUTO
H, LAST = 1040, 986


def minimum(graph, start, ins, choices):
    # Carry the observed X rise through the full context graph. Stop at
    # the first RETI reached after a rise, excluding RETI and vector entry.
    serial, seen = count(), set()
    heap = [(0, next(serial), False, start)]
    while heap:
        ticks, _, rise, u = heappop(heap)
        if (rise,u) in seen:
            continue
        seen.add((rise,u))
        pc = u[0]
        if rise and ins[pc][1] == 'reti':
            return ticks
        for v in graph[u]:
            if choices.get(pc,v[0]) == v[0]:
                cost = edge_floor.clocks(ins,pc,v[0])
                heappush(heap,(ticks+cost,next(serial),rise or pc == 0x2d65e,v))
    raise AssertionError('no complete X slot')


def numeric(root,B,F):
    jobs = list(inputs.inputs())
    raw = inputs.probe(root,jobs)
    f = np.float32
    flow = np.arange(33,301,dtype=f)[:,None,None]/100
    digit = np.arange(30,101,dtype=f)[None,:,None]/100
    total = 0
    for name,initial,pairs,expected in jobs:
        x = np.array([initial]+[x for x,e in pairs],dtype=f)
        n = np.abs(np.diff(np.floor((x*f(152.38)).astype(np.float64)+.5))).astype(f)[None,None,:]
        dx = np.abs(np.diff(x)*f(152.38))[None,None,:]
        de = np.diff(np.array([0]+[e for x,e in pairs],dtype=f))[None,None,:]
        rows = np.array([next(raw).split() for _ in range(len(pairs)*268)],np.int64).reshape(268,-1,6)
        rates = np.array([int(next(raw)) for _ in range(476)])
        assert np.all(rows[:,:,0]==n[0])
        assert rows[100-33][:,[0,2,3]].tolist() == [list(v) for v in expected]
        w = de*(flow*digit)*280
        total += w.size
        error = np.abs(dx-n)
        adjust = (w<=1)&(dx>=1)&(error<1)&(error<=f(.125)*dx)&(error>f(.01)*dx)
        gain = np.floor((w/np.where(adjust,dx,n))*(f(20)*f(65.536)))
        assert np.all(gain<=rows[:,None,:,4]) and np.all(gain[:,-1,:]==rows[:,:,3])
        assert np.all(np.ceil(w[:,-1,:]) == rows[:,:,1])
        base = np.floor(w.astype(np.float64)+.5).astype(f)
        for rem in (f(-.5),f(-.1),f(0),f(.08),f(.34),np.nextafter(f(.5),f(0))):
            carry = w-base+rem
            steps = base+(carry>=f(.5))-(carry<f(-.5))
            assert np.all((steps>=0)&(steps<=rows[:,None,:,1]))

        for tighter in (False,True):
            results = []
            for limit in ((None,) if tighter else (None,100,50,25)):
                if limit is None:
                    h = H if tighter else density.H
                    work = h*rows[:,:,0] - (H-LAST)*rows[:,:,1]
                else:
                    v = int(max(rates[:limit-24]))
                    gap = (16000000+v-1)//v + 498
                    assert gap == {100:1570,50:2641,25:4785}[limit]
                    work = gap*(rows[:,:,0]-1)
                for ratio in (AUTO,UNIT):
                    ok = np.all(work*UNIT > B*(UNIT+ratio)*rows[:,:,1],axis=1)
                    assert np.all(np.diff(ok.astype(int))<=0)
                    results.append(32+int(sum(ok)) if ok.any() else 0)
            old = {'short':[114,57,171,85,285,142,300,285],
                   'mixed':[114,0,114,0,228,114,300,228],
                   'long':[197,104,300,160,300,269,300,300]}[name]
            assert results == (old if not tighter else [200,105] if name=='long' else old[:2])
            print('CROSS_INPUTS',name,tighter,results)
        if name == 'long':
            for m in (200,201):
                xsteps,bound,actual,_,gain,_ = map(int,rows[m-33,0])
                budget = Fraction(H*xsteps,bound) - (H-LAST)
                factor = Fraction(UNIT+AUTO,UNIT)
                assert (budget > B*factor) == (m==200)
                L = (65535*gain)//65536
                U = int(2+factor*(1+Fraction(F+2*H,budget)))
                print('CROSS_LIMIT',m,xsteps,bound,actual,int(budget), (L,U,L+U) if m==200 else None)
    assert total == 9761364 and next(raw,None) is None
    k = np.arange(1,1000001,dtype=np.int64)
    for n,d,r,expected in ((7,1,0,4),(7,1,AUTO,5),(12191,896,UNIT,5)):
        elapsed = ((k-1)*n//d)*density.H-(k-1)*(density.H-density.LAST)-density.H
        U = 1+k+(k*r+UNIT-1)//UNIT-np.maximum(0,(elapsed-F+B-1)//B)
        assert U.max() == expected
    print('CROSS_ROUNDING',total,6,'releaseProof=False')


def ecmp(root):
    source = r'''
#include "ExtrusionCompensation.h"
#include <cassert>
#include <cstdlib>
#include <random>
#include <vector>
int main() {
    const int64_t u=ExtrusionCompensation::unitsPerStep;
    std::mt19937 mt(83);
    for (int64_t r : {int64_t(0),int64_t(419431),u})
        for (int a : {0,1,int(u/2),int(u-1)}) {
            ExtrusionCompensation c;
            c.restoreRemainderUnits(a);
            std::vector<int64_t> paid{0}, exact{0}, rest{a};
            for (int64_t k=1;k<=300000;++k) {
                const bool positive=mt()&1;
                const int64_t sign=positive?1:-1;
                const int64_t ratio=mt()%4>0?r:mt()%(r+1);
                c.publishRatio(int(ratio));
                const bool extra=c.addBaseStep(positive);
                if (extra) c.consumeExtraStep(positive);
                rest.push_back(c.remainderUnits());
                assert(0<=rest[k] && rest[k]<u);
                paid.push_back(paid.back()+sign*(1+extra));
                exact.push_back(exact.back()+sign*(u+ratio));
                for (auto j : {k-1,k>25?k-25:0,int64_t(mt()%k)}) {
                    assert(u*(paid[k]-paid[j])==exact[k]-exact[j]+rest[j]-rest[k]);
                    assert(std::abs(paid[k]-paid[j])<=k-j+((k-j)*r+u-1)/u);
                }
            }
        }
}'''
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work)/'ecmp'
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Werror',
                        '-fsanitize=undefined','-fno-sanitize-recover=all','-I',root/'Repetier',
                        '-x','c++','-','-o',exe],input=source,text=True,check=True)
        subprocess.run([exe],check=True)
    print('CROSS_ECMP',10800000)


def run(root,archive):
    inputs.pacing.verify(root,archive)
    assert sha256(Path(edge_floor.__file__).read_bytes()).hexdigest() == (
        '84ff31260477fa4d7951bf80dd65b72523a6e7adb8960dc76fbe83266e01e828')
    original = density.minimum
    results = []

    def compare(*args):
        old = original(*args)
        results.append((old,minimum(*args)))
        return old
    with patch.object(density,'minimum',compare):
        density.run(root,archive)
    assert results == [(970,LAST),(1024,H)]
    print('CROSS_SLOT',results)
    with ZipFile(archive) as z:
        _,t = inputs.book.timing(z)
        assert inputs.scope.cadence(z,inputs.scope.graph(z,root/'tools/task0034')) == 1570
    numeric(root,t['block'],t['first'])
    ecmp(root)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
