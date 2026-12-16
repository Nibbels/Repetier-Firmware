#!/usr/bin/env python3
"""Task0032, exact Canonical #2935, conditional queue E bounds.

Pass the original firmware ZIP. Python >=3.10, g++. No instrumented build.
Initially empty p and lead. Normal, untruncated ordinary queue segments
(repeat = fresh segment),
one slot per Timer1, valid settled tool and step phase, no direct overlap,
pressure/safety interruption, owner reset, inhibit or calibration change.
Inherit ALL advance-service pending and ownership premises. No bound on a
held singleton, no mechanical tolerance, no CPU headroom or release claim.
"""
from fractions import Fraction as F
import hashlib
import heapq
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

SHA = '6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880'
DIGEST = 'a7d6488d5dd2bdac00bffd73adefd21d5c228613525b31022f20a1b4dd65d400'
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
UNIT = 1 << 23
FIVE = math.ceil(F(UNIT,20))
TIMER = '__vector_17'
ACTIVE = 'StepExecutor::performQueueMove()'
SLOT = 'long StepExecutor::performMove<(unsigned char)1>(PrintLine*)'
ONE = set('adc add and andi asr cli com cp cpc cpi dec eor in inc ldi lsr mov movw '
          'neg nop or ori out ror sbc sbci sei sub subi'.split())
TWO = set('adiw sbiw push pop cbi sbi ld st std ldd lds sts mul'.split())


def slot_floor(z, name):
    """Shortest relaxed vector17 through a committed slot on an E line.

    The E bit is set even on slots with no E emission. Verify it forces
    the unique queued E phase store before stepsRemaining--. Every other
    branch is nondeterministic. Ignore vector entry and nested work.
    Other calls are shortened to 7 cycles, tail exits to 6 (jump + RET).
    Source review fixes the sole call chain and the struct offsets here.
    """
    syms = {row[3]: (int(row[0],16), int(row[1],16))
            for row in (l.split(None,3) for l in z.read(name+'/symbols.txt').decode().splitlines())
            if len(row)==4}
    begin = {k:syms[k][0] for k in (TIMER, ACTIVE, SLOT)}
    end = {k:begin[k]+syms[k][1] for k in begin}
    data = z.read(name+'/disassembly.txt').decode()
    pattern = r'^ *([0-9a-f]+):\t((?:[\da-f]{2} ){1,4}) *\t(\w+)[ \t]*([^\n]*)$'
    ins = {int(pc,16):(len(bs.split()), op, args)
           for pc,bs,op,args in re.findall(pattern,data,re.M)}
    for k in begin:
        ptr = begin[k]
        while ptr<end[k]:
            size,op,args = ins[ptr]
            assert size in (2,4)
            ptr += size
        assert ptr==end[k]
    def site(op,args):
        pc, = [i for i,(_,o,a) in ins.items() if begin[SLOT]<=i<end[SLOT]
               and o==op and a.partition(';')[0].strip()==args]
        return pc
    load = site('ldd','r18, Y+3')
    test = site('sbrs','r18, 7')
    decrement = site('std','Y+60, r24')
    base,size = syms['StepExecutor::stepErrors']
    assert size==32
    phase = site('sts',f'0x{base-0x800000+28:04X}, r24')
    # Dijkstra on the caller, active queue dispatch (tail jump), kernel.
    # States 1,2,3,4 record dir load, E-bit test, E ledger, slot commit.
    heap = [(0,begin[TIMER],TIMER,0,0)]
    visited = set()
    answers = []
    while heap:
        d,pc,k,ret,s = heapq.heappop(heap)
        key = pc,k,ret,s
        if key in visited:
            continue
        visited.add(key)
        assert begin[k]<=pc<end[k]
        n,op,a = ins[pc]
        nxt = pc+n
        if pc==load:
            assert s==0
            s = 1
        elif pc==test:
            assert s==1
            s = 2
        elif pc==phase:
            assert s==2
            s = 3
        elif pc==decrement:
            assert s==3
            s = 4
        elif s==1 and k==SLOT:
            assert ('r18' not in a.partition(';')[0] or op=='sbrs') and op not in ('call','jmp','mul'), (hex(pc),op,a)
        def push(at,cost,f=k,b=ret):
            heapq.heappush(heap,(d+cost,at,f,b,s))
        if op in ('jmp','rjmp','call') or op.startswith('br'):
            tgt = int(re.search(r'; 0x([\da-f]+)',a)[1],16)
            if op=='call':
                if tgt==begin[ACTIVE]:
                    assert k==TIMER and not ret
                    push(tgt,4,ACTIVE,nxt)
                else:
                    push(nxt,7)
            elif op.startswith('br'):
                push(nxt,1)
                push(tgt,2)
            elif tgt==begin[SLOT] and k==ACTIVE:
                push(tgt,3,SLOT)
            elif begin[k]<=tgt<end[k]:
                push(tgt,2 if op=='rjmp' else 3)
            else:
                assert ret
                push(ret,6,TIMER,0)
        elif op in ('cpse','sbrc','sbrs','sbis','sbic'):
            if pc!=test:
                push(nxt,1)
            push(nxt+ins[nxt][0],2 if ins[nxt][0]==2 else 3)
        elif op=='ret':
            assert ret
            push(ret,4,TIMER,0)
        elif op=='reti':
            assert k==TIMER and not ret
            if s==4:
                answers.append(d+4)
        else:
            assert op in ONE|TWO, op
            push(nxt,2 if op in TWO else 1)
    return min(answers)


def service(interval,response):
    """From effective arm of eligible fixed-sign debt to pulse number n.

    B covers a pulse block, including all 254-tick continuation chunks.
    Charge once for a retained near OCR wake before a full cold cooldown,
    one excess over B for a possible 40-tick initial DIR/reset wait, and
    one fresh DIR alignment. An in-flight cooldown is no worse. A fixed
    pending sign allows at most one new direction change. No repayment.
    """
    assert 1<=interval<=0xffffffff and 0<response<16320
    chunks = math.ceil(F(interval,254))
    block = 64*(interval+2*chunks)+response*chunks
    direction = 42*64+response
    setup = response+128+max(0,direction-block)+direction+1
    return block,setup


def bound(slot,block,setup,density,ratio,lead):
    """Return conditional signed bounds or None when this slope fails.

    In a t-clock window at most 2+t/slot E-bearing slots can contribute
    (two partial handlers). For each segment ceil(k*E/N) is its exact
    emitted nominal prefix. All complete segments telescope exactly,
    a suffix cannot add excess, a partial last prefix adds <1. Q23 extra
    steps telescope with signed counts and a normalized remainder. For
    ratio=UNIT use the simpler two-per-base bound even across resets.
    """
    assert 0<=density<=1 and 0<=ratio<=UNIT and 0<=lead<=16383
    factor = F(UNIT+ratio,UNIT)
    slope = factor*density/slot
    burst = factor*(1+2*density)+int(0<ratio<UNIT)
    if slope*block>1:
        return None
    # In a signed epoch p>=2 or p<=-2, the preceding p in that sign
    # was <=1. Net lead telescopes. At least max(0,(t-L)/block) pulse
    # services by t, with one full block for integer rounding. Thus
    # max(arrivals-services) <= burst+slope*L. For q=p-lead charge
    # initial lead only in the negative direction.
    latency = setup+block
    b = math.floor(1+burst+slope*latency)
    assert b<=16382 and b+lead<=32765
    duration = None if slope*block==1 else math.ceil(
        (lead-1+burst+F(latency,block))/(F(1,block)-slope))
    return dict(pendingAbs=b+lead,qMin=-b-lead,qMax=b,
                fixedSignHighCycles=duration,drainCycles=setup+(b+lead)*block)


def owner_replay(z):
    """Compile the shared sketch sources with stub GPIO/registers, no clock simulation."""
    def source(file):
        bodies = {z.read(b+'/build/sketch/'+file).decode().split('\n',1)[1] for b in BOARDS}
        body, = bodies
        return body
    assert 'return (dir & 128);' in source('Motion.h')
    assert 'const fast8_t max_loops = 1;' in source('StepExecutor.cpp')
    hal = source('HAL.cpp')
    impl = hal[hal.index('namespace {\nconstexpr uint8_t advanceCompareGuard'):
               hal.index('// Inline the direction path')]
    executor = source('StepExecutor.h')
    errors = executor[executor.index('struct StepErrors {'):executor.index('enum class DirectionOwner')]
    harness = """
#include <cassert>
#include <cstdint>
#include <cstdio>
#define INLINE inline
#define _BV(x) (1U<<(x))
constexpr int EXTRUDER_OCIE=1, OCF0A=1;
uint8_t EXTRUDER_TIMSK,EXTRUDER_OCR,TCNT0,TIFR0;
bool heaterLeaseFailed;
struct InterruptProtectedBlock {};
namespace Printer {struct {bool machineFaulted(){return false;}} printJob;}
namespace Extruder {
    int direction, net, edges;
    void setDirection(bool positive){direction=positive?1:-1;}
    void timedStep(volatile int16_t &p, int16_t next){
        assert(direction && p-next==direction);
        p=next;net+=direction;++edges;
    }
}
#include "PhysicalEClock.h"
#include "ExtrusionOutput.h"
#include "ExtrusionPlanner.h"
#include "ExtrusionCompensation.h"
""" + impl + errors + """
static void pump(ExtrusionOutput& out) {
    for(int i=0; EXTRUDER_TIMSK; ++i) {
        assert(i<12);
        out.serviceTimerCompare();
    }
}
int main(){
    using namespace Extruder;
    for(int n=1;n<=256;++n)for(int e=0;e<=n;++e){
        StepErrors state;
        state.start(n);
        int nominal=0;
        for(int k=1;k<=n;++k){
            nominal+=state.advanceQueued(3,e,n);
            assert(nominal==(k*e+n-1)/n);
            assert(state.value[3]==nominal*n-k*e);
        }
    }
    for(int steps: {256,280})for(bool advance: {true,false})
      for(int sign: {-1,1})for(int old: {-1,0,1})for(int distance: {0,1,2,255}){
        EXTRUDER_TIMSK=0; TCNT0=245; EXTRUDER_OCR=uint8_t(TCNT0+distance);
        net=edges=direction=0;
        ExtrusionOutput out;
        out.setAdvanceEnabled(advance);
        auto ticks=PhysicalEClock::prepareInterval(25,steps);
        assert(ticks==(steps==256?40:36));
        out.setStepInterval(ticks);
        if(old){out.addSteps(2*old);pump(out);assert(edges==2 && net==2*old);}
        // Exact planner quantization and zero lead as on a pure E line.
        ExtrusionPlanner planner;
        ExtrusionPlanner::Prepared one;
        assert(planner.prepareSteps({float(sign)/steps,0},1,steps,one));
        assert(one.steps==sign && out.canAcceptBaseSteps(sign>0));
        int before=edges;
        out.postponeRelaxation();
        out.addSteps(one.steps);
        pump(out);
        for(int k=0;k<256;++k)out.onIdleTick();
        bool held=advance && old!=sign;
        assert(out.pendingSteps()==(held?sign:0) && !EXTRUDER_TIMSK);
        assert(edges==before+!held);
        assert(out.drain()==!held);
        pump(out);
        assert(out.drain() && edges==before+1 && net==2*old+sign);
    }
    // Arbitrary sequences of signed ECMP units telescope, including reversals.
    ExtrusionCompensation cmp;
    uint32_t rnd=1;
    int64_t total=0, extra=0;
    for(int i=0;i<100000;++i){
        rnd=rnd*1664525u+1013904223u;
        int ratio=rnd%419432;
        bool pos=rnd>>31;
        total+=pos?ratio:-ratio;
        cmp.publishRatio(ratio);
        if(cmp.addBaseStep(pos)){
            extra+=pos?1:-1;
            cmp.consumeExtraStep(pos);
        }
        auto r=cmp.remainderUnits();
        assert(r>=0 && r<cmp.unitsPerStep && extra*cmp.unitsPerStep+r==total);
    }
    puts("owner: n=1..256, 96 direction/idle/drain controls, 100000 Q23 transitions passed");
}
"""
    with tempfile.TemporaryDirectory() as work:
        for header in ('PhysicalEClock.h','ExtrusionOutput.h','ExtrusionPlanner.h',
                       'MotionNumericDomain.h','ExtrusionCompensation.h'):
            (Path(work)/header).write_text(source(header))
        subprocess.run(['g++','-std=c++17','-O2','-include','initializer_list',
                        '-x','c++','-','-o','test'],cwd=work,input=harness,text=True,check=True)
        subprocess.run(['./test'],cwd=work,check=True)


def run(path):
    if not __debug__:
        raise SystemExit('Python assertions required')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==DIGEST
    with ZipFile(path) as z:
        a,irq,e,old = [json.loads(z.read(x+'.json')) for x in
                       ('a73-linked','task0032/irq-cpu','task0032/advance-service',
                        'task0032/e-service-admission')]
        assert a['merge']==irq['testedMerge']==e['testedMerge']==old['testedMerge']==SHA
        assert not a['archiveFailures']
        owner_replay(z)
        for name in BOARDS:
            b = e['boards'][name]
            assert b['elapsedArrivalSourceReview']['reviewed']
            assert b['elfSha256']==hashlib.sha256(z.read(name+'/build/Repetier.ino.elf')).hexdigest()
            assert irq['boards'][name]['17']['selfMask']['statePairs']
            slot = slot_floor(z,name)
            r = b['pendingAdmission']['pendingToSelectionUpperCycles']+b['ownInvocationUpperCycles']
            interval = old['boards'][name]['periodTicks']
            assert interval==(40 if name=='RF2000v2' else 36)
            assert r+9==b['flagToRearmOrDisarmUpperCycles']
            block,setup = service(interval,r)
            assert slot==(549 if name=='RF1000' else 546)
            assert service(36,r)[0]==b['responseLimitedExamples10ms'][3]['pulseBlockUpperCycles']
            print(name,'floor',slot,'response',r,'block',block,'setup',setup,
                  'noAdvance2',setup+2*block)
            for ratio,den in ((FIVE,16),(UNIT,30)):
                low = bound(slot,block,setup,F(1,den),ratio,23)
                high = bound(slot,block,setup,F(1,den),ratio,16383)
                assert low and high and low['fixedSignHighCycles']
                assert low['qMax']==high['qMax']==5 and low['pendingAbs']==28
                # Check both sides of the actual slope boundary, no floats.
                dmax = F(slot*UNIT,block*(UNIT+ratio))
                assert bound(slot,block,setup,dmax,ratio,23)['fixedSignHighCycles'] is None
                assert bound(slot,block,setup,dmax+F(1,10**9),ratio,23) is None
                assert bound(slot,block,setup,F(1,8),ratio,23) is None
                print('ratioUnits',ratio,'density',f'1/{den}','lead23',low,'lead16383',high)
            assert 10000*(interval*64+1)>16000000  # hypothetical dense 5k/s +100%
            # Check all long chunk boundary classes against direct expansion.
            for i in (1,2,18,20,36,39,40,41,72,79,253,254,255,507,508,509,100000):
                chunks = [254]*(i//254)+([i%254] if i%254 else [])
                assert service(i,r)[0]==sum(r+64*(c+2) for c in chunks)
        print('conditional only, releaseProof=False')


if __name__=='__main__':
    run(Path(sys.argv[1]))
