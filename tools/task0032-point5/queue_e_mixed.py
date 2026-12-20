"""Variable queue E demand and conditional COMPA service.

Use the reviewed diagnostic tree. Pass a canonical ZIP, event SHA, ZIP
SHA256 and optionally logs from task0032-junction-flow.py. Inherit the
complete-segment, owner, timer, calibration and response conditions of
queue_e_2943. Check each segment after all geometry and flow rounding,
including every logical repeat. No resets, skipped slots, zero-motion E
carry changes between segments or special motion. No singleton age,
mechanical tolerance or release claim.
"""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import queue_e_2943 as prior
from queue_e_bounds import BOARDS, FIVE, UNIT, bound, service

# Sufficient time budgets per nominal step, in clocks. No firmware cap.
CASES = ((FIVE, 8000), (UNIT, 15000))


def eligible(n, e, old, new, period, budget):
    # For each sign s charge max(s*e,0) + s*(new-old). Opposite
    # steps can be discarded only when their residual change also fits.
    assert 0 < n and abs(e) <= n and 0 < period
    assert all(-F(1,2) <= x < F(1,2) for x in (old,new))
    delta = F(new)-F(old)
    need = max(abs(e+delta),abs(delta))
    assert need == max(max(s*e,0)+s*delta for s in (-1,1))
    return need <= (n-1)*min(F(1,4),F(period,budget))


def controls():
    # A signed net test alone is insufficient when ECMP changes on
    # reversals. These exact phases alternate on the 1/256 grid. Count
    # both slots at 1000 clocks, including a full terminal interval.
    phase = F(127,256)
    for sign in (-1,1):
        assert abs(sign-2*sign*phase) <= F(1000,15000)
        assert not eligible(2,sign,sign*phase,-sign*phase,1000,15000)
    assert 16 > 2*(F(11,4)+F(16*4*1000,15000))
    for _,budget in CASES:
        for sign in (-1,1):
            assert eligible(1,0,0,0,512,budget)
            assert not eligible(1,sign,0,0,512,budget)
            assert eligible(5,sign,0,0,budget//4,budget)
            assert not eligible(5,sign,0,0,budget//4-1,budget)
            assert not eligible(4,sign,0,0,budget,budget)


def host(z):
    """Compile the actual carry, Bresenham and ECMP implementations.

    Generate changing lengths, directions, flow and ECMP. Check all
    contiguous slot windows by storing minima of both signed prefixes.
    This intentionally gives the final slot no elapsed time. The modeled
    periods are declared premises, not measurements of actual commands.
    """
    def source(name):
        body, = {z.read(b+'/build/sketch/'+name).decode().split('\n',1)[1] for b in BOARDS}
        return body

    executor = source('StepExecutor.h')
    phase = executor[executor.index('struct StepErrors {'):executor.index('enum class DirectionOwner')]
    code = r"""
#include <cassert>
#include <algorithm>
#include <cstdio>
#include "ExtrusionPlanner.h"
#include "ExtrusionCompensation.h"
""" + phase + r"""
int main() {
    constexpr int64_t u=ExtrusionCompensation::unitsPerStep;
    for (int ratio : {419431, int(u)}) for (int scale : {256,280}) {
        int64_t d=ratio==u ? 15000 : 8000;
        int64_t now=0,net=0,low[2]={},worst=0;
        uint32_t rng=32;
        ExtrusionPlanner planner;
        ExtrusionCompensation cmp;
        unsigned forward=0,reverse=0,empty=0;
        float pos=0;
        for (int i=0;i<16384;++i) {
            rng=rng*1664525u+1013904223u;
            const int j=(rng>>11)%3;
            const int n=(j==0 ? 9 : j==1 ? 16 : 30)+int(rng>>31);
            const int period=ratio==u ? (j==0 ? 2600 : 2000) : (j==0 ? 1400 : 1040);
            const int dir=i%11==0 ? 0 : (rng&256) ? 1 : -1;
            pos+=dir*(j==0 ? 0.0625f : j==1 ? 0.11f : 0.2f)/16;
            const float flow=(rng&64) ? 1.f : .75f;
            ExtrusionPlanner::Prepared p;
            const float old=planner.stepRemainder();
            assert(planner.prepareSteps({pos,0},flow,scale,p));
            planner.commitPrepared(p);
            // Emit the exact binary32 residuals to the rational checker.
            std::printf("%d %d %d %d %a %a %d\n",ratio,scale,n,p.steps,
                        double(old),double(p.remainder),period);
            forward+=p.steps>0; reverse+=p.steps<0; empty+=!p.steps;
            StepErrors state;
            state.start(n);
            int base=0;
            for (int k=1;k<=n;++k) {
                for (int a=0;a<2;++a) {
                    const int64_t prefix=(a ? net : -net)*d*u-now*(u+ratio);
                    low[a]=std::min(low[a],prefix);
                }
                if (state.advanceQueued(3,std::abs(p.steps),n)) {
                    const int sign=p.steps>0 ? 1 : -1;
                    base+=sign;
                    net+=sign;
                    cmp.publishRatio(i%3==0 ? 0 : i%3==1 ? ratio : int(rng%(ratio+1)));
                    if (cmp.addBaseStep(sign>0)) {
                        net+=sign;
                        cmp.consumeExtraStep(sign>0);
                    }
                }
                for (int a=0;a<2;++a) {
                    const int64_t prefix=(a ? net : -net)*d*u-now*(u+ratio);
                    worst=std::max(worst,prefix-low[a]);
                }
                if (k<n) now+=period;
            }
            assert(base==p.steps);
        }
        assert(forward && reverse && empty);
        assert(4*worst<=d*(11*(u+ratio)+(ratio==u ? 0 : 4*u)));
    }
}
"""
    with tempfile.TemporaryDirectory() as work:
        for h in ('ExtrusionPlanner.h','ExtrusionCompensation.h','MotionNumericDomain.h'):
            (Path(work)/h).write_text(source(h))
        subprocess.run(['g++','-std=c++17','-O2','-Wall','-Werror','-fsanitize=undefined',
                        '-fno-sanitize-recover=all','-x','c++','-','-o','test'],
                       cwd=work,input=code,text=True,check=True)
        lines = subprocess.check_output(['./test'],cwd=work,text=True).splitlines()
    last, counts, slots = {}, {}, 0
    for line in lines:
        r,scale,n,e,old,new,t = line.split()
        key = int(r),int(scale)
        old,new = map(float.fromhex,(old,new))
        assert old == last.get(key,0)
        assert eligible(int(n),int(e),old,new,int(t),dict(CASES)[int(r)])
        last[key] = new
        counts[key] = counts.get(key,0)+1
        slots += int(n)
    assert counts == {(r,s):16384 for r,_ in CASES for s in (256,280)}
    print('Host',len(lines),'segments',slots,'slots, both signs, all contiguous windows')


def envelope(block, setup, ratio, budget, lead):
    # Each nonfinal slot contributes at most T/D, capped at 1/4.
    # In a window of t clocks the associated intervals fit except
    # possibly at both ends. An initial suffix can include one free
    # terminal slot. Full segments cost exactly n-1 slot weights.
    # Linear interpolation of the residual telescopes (<1). Positive
    # Bresenham prefixes add <1; the initial prefix is subtracted.
    # Thus the one-sided base count is <= 2 + 3/4 + t/D. Use the
    # existing service theorem via its intercept and slope parameters.
    density = F(7,8)
    slot = density*budget
    assert 1+2*density == F(11,4) and density/slot == F(1,budget)
    assert bound(slot/2,block,setup,density,ratio,lead) is None
    result = bound(slot,block,setup,density,ratio,lead)
    assert result and result['fixedSignHighCycles'] and result['qMax']<= (7 if ratio==FIVE else 9)
    return result


def check(path,sha,digest,logs):
    assert sha256(path.read_bytes()).hexdigest()==digest
    prior.SHA,prior.DIGEST = sha,digest
    prior.run(path)
    with ZipFile(path) as z:
        host(z)
        summary = json.loads(z.read('summary.json'))
        assert summary['sha']==sha and not summary['failures']
        boards = json.loads(z.read('task0032/advance-service.json'))['boards']
        ticks = json.loads(z.read('task0032/e-service-admission.json'))['boards']
        for name in BOARDS:
            info=boards[name]
            response=info['pendingAdmission']['pendingToSelectionUpperCycles']+info['ownInvocationUpperCycles']
            b,f=service(ticks[name]['periodTicks'],response)
            for ratio,d in CASES:
                envelope(b,f,ratio,d,16383)
                print('MIXED',name,ratio,d,envelope(b,f,ratio,d,40),'releaseProof=False')
    for log in logs:
        results = [json.loads(s[9:]) for s in Path(log).read_text().splitlines() if s.startswith('JUNCTION ')]
        assert len(results) in (1,2)
        for row in results:
            board = row['wire']['board']
            assert row['sha']==sha and row['zip']==digest
            assert row['elf']==summary['targets'][board]['elf_sha256']
            lines = row['segments']
            assert len(lines)==256
            counts=[]
            for _,budget in CASES:
                carry=0
                failed=[]
                for i,(n,e,new,period,gain) in enumerate(lines,15):
                    if not eligible(n,e,carry,new,period,budget):
                        failed.append(i)
                    carry=new
                counts.append(len(failed))
            print('Observed periods only',board,row['work']['mode'],'outside',counts)
            assert counts[0]==0


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    controls()
    check(Path(sys.argv[1]),sys.argv[2],sys.argv[3],sys.argv[4:])
