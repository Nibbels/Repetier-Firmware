"""Conditional E service for arbitrary mixtures of the two server geometries
and intermediate sizes. No claim for unrestricted planner/profile inputs.

Requires the same #2943 response, owner, CTC and complete-segment premises
as queue_e_2943. Each nonfinal slot pays at least the assumed period.
Require the computed E difference +/-k/256 mm at unit flow, fixed 256 or
280 steps/mm, initial carry j/32 steps (-16 <= j <= 15), and no carry
reset or other modification. Zero-E travel can preserve it and add time.
Require bounded profile rates on both sides, Q16 gain <=160 (or the stated
lead bound directly), carried ECMP residue without resets and a ratio
within the selected Q23 limit. No singleton age or physical print claim.
"""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from queue_e_2943 import BOARDS, DIGEST, SHA, FIVE, UNIT, bound, service

# k/16 mm along a primary axis at 152.38 steps/mm, allowing both rounded
# endpoint differences. Actual slot counts and requested E are premises.
SLOTS = {1:(9,10), 2:(19,20), 3:(28,29), 4:(38,39)}


def verify_source(z):
    """Compile the real planner and slot owners and check the integer model."""
    def source(name):
        body, = {z.read(b+'/build/sketch/'+name).decode().split('\n',1)[1] for b in BOARDS}
        return body
    steps = source('StepExecutor.h')
    errors = steps[steps.index('struct StepErrors {'):steps.index('enum class DirectionOwner')]
    harness = """
#include "ExtrusionPlanner.h"
#include <cassert>
#include <initializer_list>
""" + errors + """
int main(){
    for(int scale: {256,280}) for(int phase=-16;phase<16;++phase)
    for(int k=-4;k<=4;++k){
        ExtrusionPlanner planner;
        planner.restoreStepRemainder(phase/32.f);
        ExtrusionPlanner::Prepared p;
        assert(planner.prepareSteps({k/256.f,0.f},1.f,scale,p));
        assert(p.requestedSteps==k*(scale/8)/32.f);
        const int numerator=phase+k*(scale/8);
        const int count=(numerator+16+160)/32-5; // floor even when negative
        assert(p.steps==count && p.remainder*32==numerator-32*count);
        planner.commitPrepared(p);
        assert(planner.stepRemainder()==p.remainder);
        for(int n: {9,10,19,20,28,29,38,39}){
            StepErrors state;
            state.start(n);
            int total=0;
            for(int j=1;j<=n;++j){
                total+=state.advanceQueued(3,abs(count),n);
                assert(total==(j*abs(count)+n-1)/n);
            }
        }
    }
}
"""
    with tempfile.TemporaryDirectory() as work:
        for name in ('ExtrusionPlanner.h','MotionNumericDomain.h'):
            (Path(work)/name).write_text(source(name))
        subprocess.run(['g++','-std=c++17','-O2','-x','c++','-','-o','check'],
                       input=harness,text=True,cwd=work,check=True)
        subprocess.run(['./check'],cwd=work,check=True)


def envelope(scale, minimum=1):
    # For one selected direction count only base pulses in that direction.
    # Work in exact integer units. Charge rho=scale/2048 per nonfinal slot
    # at minimum=1, or the largest actual ratio for the requested family.
    shapes = [(k,n) for k,lengths in SLOTS.items() if k>=minimum for n in lengths]
    rho = max(F(scale*k,256*(n-1)) for k,n in shapes)
    unit = math.lcm(32,rho.denominator)
    price = int(rho*unit)
    bounds = []
    transitions = 0
    for direction in (-1,1):
        inside = prefix = suffix = 0
        for phase in range(-16,16):
            for k,n in shapes:
                for sign in (-1,1):
                    raw = phase + sign*k*(scale//8)
                    steps = (raw+16)//32
                    final = raw - 32*steps
                    assert -16 <= final < 16
                    transitions += 1
                    # P = signed carry. For a complete segment,
                    # counted pulses - price <= P(before) - P(after).
                    before = direction*phase*(unit//32)
                    after = direction*final*(unit//32)
                    count = max(0, direction*steps)
                    trace = [unit*((i*count+n-1)//n)-price*min(i,n-1)
                             for i in range(n+1)]
                    assert trace[-1] <= before-after
                    # On a mixed window the full lines telescope and
                    # only two partial lines remain. Also handle a window
                    # contained entirely within one line.
                    prefix = max(prefix, max(trace)-before)
                    suffix = max(suffix, trace[-1]-min(trace)+after)
                    low = 0
                    for value in trace:
                        low = min(value,low)
                        inside = max(inside,value-low)
        bounds.append(F(max(inside,prefix+suffix),unit))
    # Drop both boundary slots even if their compare intervals lie
    # partly in the window. Interior nonfinal intervals fit in t.
    return max(bounds)+2*rho, rho, transitions


def controls(scale):
    # A cycle of 32 shortest positive lines returns to the start phase.
    # This proves sharpness of the long-run base slope for the shape set.
    # Resetting a 280-step carry before each segment would break it.
    phase = 15
    total = 0
    for _ in range(32):
        steps = (phase+scale//8+16)//32
        phase += scale//8-32*steps
        total += steps
    assert phase == 15 and total == 32*8*F(scale,2048)
    if scale == 280:
        assert (15+scale//8+16)//32 == 2 and 32*2 > total


def run(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==DIGEST
    with ZipFile(path) as z:
        a, t = [json.loads(z.read('task0032/'+name+'.json'))
                for name in ('advance-service','e-service-admission')]
        assert a['testedMerge'] == t['testedMerge'] == SHA
        verify_source(z)
        for board in BOARDS:
            info = a['boards'][board]
            assert info['elapsedArrivalSourceReview']['reviewed']
            response = info['pendingAdmission']['pendingToSelectionUpperCycles']+info['ownInvocationUpperCycles']
            scale = 256 if board=='RF2000v2' else 280
            interval = t['boards'][board]['periodTicks']
            assert interval == (40 if scale==256 else 36)
            block,setup = service(interval,response)
            controls(scale)
            for minimum in range(1,5):
                burst,rho,checks = envelope(scale,minimum)
                assert checks == (5-minimum)*256
                if minimum == 1:
                    assert burst == (F(67,32) if scale == 256 else F(539,256))
                for ratio, cap, limit in ((FIVE,12000,36),(UNIT,7000,25),
                                          (FIVE,15000,43),(UNIT,8000,27)):
                    # Translate the affine base bound into the two statistics
                    # consumed by the existing signed service theorem.
                    density = (burst-1)/2
                    period = math.ceil(F(16000000,cap))
                    slot = density*period/rho
                    lead = math.ceil(F(160*cap,65536))
                    assert 1+2*density==burst and density/slot==rho/period
                    result = bound(slot,block,setup,density,ratio,lead)
                    assert result and result['fixedSignHighCycles']
                    assert result['pendingAbs'] <= limit
                    assert bound(slot/2,block,setup,density,ratio,lead) is None
                    if minimum == 1:
                        print('MIXED',board,ratio,cap,str(burst),str(rho),result,'releaseProof=False')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    run(Path(sys.argv[1]))
