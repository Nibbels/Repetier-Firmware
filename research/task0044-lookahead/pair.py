#!/usr/bin/env python3
"""Task0044, isolated prepared X path. On source-equivalent prepared X fixtures.
Requires Python 3.9+, C++11 and UBSan. No device I/O. See README.md for limits."""
import math, pathlib, subprocess, sys
from tempfile import TemporaryDirectory

BASE = 'de05cafd8ebd027636b58f34dd9d47d58209cdf0'
ROOT = pathlib.Path.cwd()
N, A, MAX = 192, 152380, 15238
COUNTS = (1, 2, 3, 4, 6, 8, 12)

def host():
    fixture = ROOT / 'tests/task0032-queue-junction.py'
    files = [str(fixture.relative_to(ROOT)), 'Repetier/MotionPlanner.cpp',
             'Repetier/MotionNumericDomain.h', 'Repetier/Motion.h',
             'Repetier/PreparedQueuedProfile.h', 'Repetier/PreparedDirectProfile.h',
             'tools/task0032/junction-reference.h']
    subprocess.run(['git', 'diff', '--exit-code', '--quiet', BASE, '--', *files], check=True)
    src = fixture.read_text()
    assert src.count('int main(){') == 1
    # Compile the exact maintained source extraction and run the original suite too.
    src = src.replace('int main(){', r"""
static void trace44(unsigned count) {
    MoveQueue q;
    q.n = q.write = 10;
    q.slot(9).endFixed = true;
    assert(192 % count == 0 && count <= 14);
    for (unsigned i=0; i<count; ++i) {
        q.writeSlot() = make(Geometry{{int(192/count),0,0,0}},15238,152380);
        MotionPlanner::updateLookahead(q);
        ++q.n;
        ++q.write;
    }
    auto root=[](uint32_t x){return uint16_t(std::sqrt(double(x)));};
    uint16_t incoming=0;
    for (unsigned i=0; i<count; ++i) {
        const auto& p=q.slot(10+i);
        const auto& v=p.stepProfile;
        assert(v.vStart == incoming && p.stepsRemaining == int(192/count));
        const auto lim=PreparedQueuedProfile::prepare<false>(v.vMax,v.vEnd,p.lookahead.accelerationPrim);
        uint32_t energy=uint32_t(incoming)*incoming;
        for (int j=p.stepsRemaining; j>0; --j) {
            const auto group=PreparedQueuedProfile::arm<false>(lim,energy,root(energy),j,lim.ceiling,root);
            assert(group.steps == 1 && group.ticks > 0);
            energy=group.energy;
            printf("Q44 %u %u %u\n",count,energy,group.ticks);
        }
        assert(energy==lim.exitEnergy);
        incoming=v.vEnd;
    }
    assert(!incoming);
}
int main(){
    for (unsigned count : {1U,2U,3U,4U,6U,8U,12U}) trace44(count);
""")
    with TemporaryDirectory() as tmp:
        runner = pathlib.Path(tmp) / 'host.py'
        runner.write_text('__file__ = ' + repr(str(fixture)) + '\n' + src)
        out = subprocess.check_output([sys.executable, str(runner)], text=True)
    data = {n: [] for n in COUNTS}
    for line in out.splitlines():
        if line.startswith('Q44 '):
            _, n, e, ticks = line.split()
            data[int(n)].append((int(e),int(ticks)))
        else:
            print(line,file=sys.stderr)
    return data

def envelope(n, pair):
    """Integer X-only upper envelope. No RFx planner calls and no ISR model."""
    steps = N//n
    gain = 2*A*steps
    # Both ends at rest, integer rates at every join. Propagate reachable
    # rates from each end independently and intersect at every boundary.
    reachable = [0]
    for _ in range(n):
        reachable.append(min(MAX, math.isqrt(reachable[-1]**2+gain)))
    rates = [min(reachable[i], reachable[n-i], reachable[1] if pair else MAX)
             for i in range(n+1)]
    energy = [0]
    for entry, end in zip(rates,rates[1:]):
        assert abs(entry**2-end**2)<=gain and energy[-1]==entry**2
        for k in range(1,steps+1):
            energy.append(min(MAX**2,entry**2+2*A*k,end**2+2*A*(steps-k)))
    assert len(energy)==N+1 and energy[0]==energy[-1]==0
    ticks=[]
    for a,b in zip(energy,energy[1:]):
        assert abs(a-b)<=2*A
        denom=math.isqrt(a)+math.isqrt(b)
        ticks.append((32000000+denom-1)//denom)
    return {'joins':rates,'energy':energy,'ticks':sum(ticks)},ticks

def main():
    actual=host()
    result={}
    print("parts x steps | pair and model ticks | nominal ms",file=sys.stderr)
    for n in COUNTS:
        pair,ticks=envelope(n,True)
        chain,_=envelope(n,False)
        assert list(zip(pair['energy'][1:],ticks)) == actual[n], n
        assert chain['ticks']<=pair['ticks']
        result[n]={'pair':pair,'chain':chain}
        print(f"{n:2} x {N//n:3}   {pair['ticks']:8}  {chain['ticks']:8}   "
              f"{pair['ticks']/16000:7.3f}  {chain['ticks']/16000:7.3f} ms",
              file=sys.stderr)
    assert result[1]['pair']['ticks']==1136218
    assert result[12]['pair']['ticks']==1506464
    assert result[12]['pair']['joins'][1:-1]==[2208]*11
    print("PASS 7 segmentations, per-step energy and ticks from actual pair kernel")
if __name__ == '__main__':
    main()
