"""Finite-domain checks and wrap controls for the same private host overlays."""
import os
from pathlib import Path
import subprocess as sp
import tempfile
import sys
from policies import HERE, POLICIES, planner
from replay import decode, stimulus


def arithmetic():
    # Compile the actual candidate member and both source expressions.
    def expr(p):
        return planner(p).split('uint16_t sample=',1)[1].split(';',1)[0]
    with tempfile.TemporaryDirectory() as w:
        exe=Path(w)/'arithmetic'
        code='''#include <cassert>
#include <stdint.h>
struct State {
    uint16_t steps;
    uint8_t elapsed;
''' + (HERE/'exact.inc').read_text() + '''
} supply;
int main() {
    for (unsigned n=0; n<=256; ++n)
        for (unsigned t=0; t<=64; ++t) {
            supply.steps=n;
            supply.elapsed=t;
            const uint32_t reference=t>=4 ? 1000UL*n/t : 0;
            assert(reference<=64000);
            assert(('''+expr('stock')+''')==reference);
            assert(('''+expr('fast')+''')==reference);
            assert(('''+expr('exact')+''')==reference);
        }
}
'''
        sp.run([os.environ.get('CXX','c++'),'-O2','-std=c++11','-x','c++','-','-o',exe],
               input=code,text=True,check=True)
        sp.run([exe],check=True)
    print('16705 pre-clamp inputs, stock=fast=exact')


def wraps(directory):
    for p in POLICIES:
        for epoch in (2**32-128000, 2**32*1000-128000):
            def run(us):
                case=('wrap','overflow',('angle-0',.05,0,20,.375,1850,0),500,us,20)
                data,env=stimulus(case)
                raw=sp.check_output([directory/(p+'.elf'),'trace'],input=data,env=env)
                assert decode(raw,500,p)[2]['samples']>0
                return raw
            # 128 ms preserves the phase of millis, the hardware counter
            # and the fractional accumulator. Compare across both rollovers.
            assert run(epoch)==run(128000+epoch%128000)
    print('both wrap epochs passed with 640 us OVF delay for', *POLICIES)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    arithmetic()
    if len(sys.argv)>1:
        wraps(Path(sys.argv[1]).resolve())
