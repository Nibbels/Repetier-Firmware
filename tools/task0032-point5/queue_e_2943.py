"""Conditional queue E service on #2943. Run beside queue_e_bounds.py.

Keep all owner, timing, complete-segment and calibration assumptions of
the original proof. The dense case additionally requires the profile
and CTC premises below. No singleton age, mechanical, or release claim.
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

from queue_e_bounds import BOARDS, FIVE, UNIT, bound, owner_replay, service, slot_floor

SHA = '32aaa27be99367a2d2836580fc2b2e042d80c9e8'
DIGEST = 'e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870'


def cadence(z):
    """Check the shared period functions and the source of the CTC premise."""
    def source(name):
        s, = {z.read(b+'/build/sketch/'+name).decode().split('\n',1)[1] for b in BOARDS}
        return s

    steps = source('StepExecutor.cpp')
    for s in ('const uint16_t denom=uint16_t(clock.peak+nextRoot);',
              'const uint32_t delay=reuse ? stepIntervalTicks : armQueuedEnergy(*move);',
              'stepIntervalTicks=delay;', 'return delay+directAnchor;',
              'const uint32_t delay=queuedEnergyPeriod(denom);',
              'return delay<floor?floor:delay;'):
        assert s in steps
    hal = source('HAL.cpp')
    for s in ('if (top < earliest) top = earliest;', 'stepperWait = delay + 1U;',
              'delay = remaining - 1U;', 'setMotionTimer(delay, remaining != 0);',
              'CompareDeadline::remaining(delay, actual, TIFR1 & _BV(OCF1A))'):
        assert s in hal
    first = steps.index('uint32_t queuedEnergyPeriod(uint16_t d) {')
    period = steps[first:steps.index('\n}', first)+2]
    harness = """
#include <cassert>
#include "ExactQueuedPeriod.h"
#include "PreparedDirectProfile.h"
#include "CompareDeadline.h"
""" + period + """
int main() {
    for(unsigned d=1;d<=30000;++d)
        assert(queuedEnergyPeriod(d)==(32000000UL+d-1)/d);
    for(unsigned top=0;top<65536;++top) {
        for(unsigned n: {0u,1067u,2000u,top,top+1,32065535u}) {
            assert(CompareDeadline::remaining(n,top,true)==n+1);
            assert(top+1+CompareDeadline::remaining(n,top,false)>=n+1);
        }
    }
}
"""
    with tempfile.TemporaryDirectory() as work:
        for h in ('ExactQueuedPeriod.h','PreparedDirectProfile.h','StopTailEnergy.h','CompareDeadline.h'):
            (Path(work)/h).write_text(source(h))
        subprocess.run(['g++','-std=c++17','-O2','-include','initializer_list',
                        '-x','c++','-','-o','test'],cwd=work,input=harness,text=True,check=True)
        subprocess.run(['./test'],cwd=work,check=True)


def dense(block, setup, rate, ratio, lead):
    # Every E segment has >=38 slots and <=5/38 base density. Require
    # both energy roots <= rate, valid periods (including reuse/rest),
    # and no timer reset, wrap ambiguity, lost flag, or arm cancellation.
    # A nonfinal slot requests >=period plus a nonnegative anchor.
    # Count from the compare admitting that slot to the compare admitting
    # its successor. Split TOPs pay actual+1 and carry the rest. A sticky
    # flag pays zero but preserves the entire request. No early repayment.
    # For N contributing E slots in t, discard first and last. The N-2
    # interior compare intervals fit even if selection was delayed.
    # At most ceil((N-2)/38) of them are final slots and pay zero.
    # Therefore t >= (N-3)*M. Rescale existing 2+density-window formula
    # by 3/2 to charge three boundary slots with unchanged exact slope.
    period = math.ceil(F(16000000, rate))
    m = F(37*period,38)
    for n in range(38*3):
        assert (n-math.ceil(F(n,38)))*period >= (n-1)*m
    return bound(m*F(3,2), block, setup, F(5,38)*F(3,2), ratio, lead)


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
        cadence(z)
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
            for ratio,den,rate in ((FIVE,15,15000),(UNIT,27,8000)):
                for lead in (23,16383):
                    low = bound(slot,block,setup,F(1,den),ratio,lead)
                    high = dense(block,setup,rate,ratio,lead)
                    assert low['qMax']==5 and low['fixedSignHighCycles']
                    assert high['qMax']<=6 and high['fixedSignHighCycles']
                    if lead==23:
                        print(name,'1/'+str(den),low,'5/38 at',rate,high)
                # The slot-only test cannot certify 5/38. Worst board
                # also rules out rounding either denominator down.
                assert bound(slot,block,setup,F(5,38),ratio,23) is None
                if name=='RF2000v2':
                    assert bound(slot,block,setup,F(1,den-1),ratio,23) is None
                    assert dense(block,setup,rate+1000,ratio,23) is None
        print('conditional only, releaseProof=False')


if __name__=='__main__':
    run(Path(sys.argv[1]))
