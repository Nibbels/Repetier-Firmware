"""Bound Timer0 COMPB carry at physical Timer0 overflow on #2943.

Healthy normal mode /64, one counter, no prescaler/counter writes,
stable OCR0B residue under +64, sticky one-bit flag, one vector per
acknowledgement, no software flag injection. Require the reviewed
compare chronology and nonnesting B service through return. No claim
of a timely preceding rearm or of a Timer1/COMPA arrival envelope.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

from irq_response_cover import joint_open_charge, whole_group_work
from avr_peripherals import NormalTimer


def geometry(seed):
    # First compare flag strictly after wrap. Tick 0 is wrap itself.
    after=((seed+1)%64)*64
    assert 0<after<4096
    before=4096-after
    timer=NormalTimer(8,64,ocr=(0,seed))
    wrap=timer.next_flag(1)
    assert wrap==16384
    # Observe the occurrence grid, not a fictional interrupt per event.
    # Enumerate every reachable OCR value, including any stale target.
    times=[]
    for old in sorted({(seed+64*i)%256 for i in range(4)}):
        t=NormalTimer(8,64,ocr=(0,old))
        due=t.next_flag(4)
        t.advance(2*wrap)
        assert t.events[4]==[due,due+wrap]
        times.extend(x-wrap for x in t.events[4])
    assert sorted(times)==list(range(after-wrap,wrap,4096))
    assert max(x for x in times if x<0)==-before
    return before,after


def carry(before,own):
    """Max B work units touching wrap, including an old pending bit."""
    # No active vector gives at most one sticky request. Otherwise the
    # selection is in [-own,0]. A flag pending during entry belongs to
    # this vector until acknowledged. A second unit needs a flag at or
    # after acknowledgement. Allow even zero delay and ties, so a flag
    # at or after selection is a necessary (not sufficient) condition.
    assert min(before,own)>0
    last=-before
    return max(1+int(last>=-age) for age in range(own+1))


def response(z,board,q):
    # Same full one-slot graph, open-instruction convolution, visibility
    # allowance and periodic surcharge assumptions as slow-e-overflow.
    # Counts of T1 and COMPA are external bounds INCLUDING any carry.
    ref=json.loads(z.read('task0032/slow-e-overflow.json'))
    a73=json.loads(z.read('a73-linked.json'))
    assert ref['testedMerge']==a73['merge']==os.environ['TARGET_SHA']
    row=ref['boards'][board]
    assert not a73['archiveFailures'] and row['elfSha256']==a73['boards'][board]['hashes']['build/Repetier.ino.elf']
    fg=a73['boards'][board]['foregroundMask']
    assert fg['maskedCalleesAllClosed'] and not fg['unresolvedContexts']
    assert not fg['changedReturnIContexts'] and fg['maxInFlightInstructionCycles']<=5
    paths=q['17']['conditionalOwnCpuBudget']['pathBudget']
    graph=q['17']['cumulativeAdmission']
    total,blocked=whole_group_work(paths,1,10)
    stored=row['generalConditionalCountFrontierInputs']
    assert stored['countsAreIndependentPremises'] and stored['maxGroup']==1
    assert total==stored['fullOwnUpperIncludingEntry']
    assert blocked==stored['totalAdmissionBlockedOwnUpperIncludingEntry']
    demand=runpy.run_path(str(Path(__file__).with_name('task0032')/'finite-window-demand.py'))
    assert demand['ENTRY']==10
    def cost(key):
        v=q[str(key)]
        assert not v['interruptOpenSites'] and not v['unresolvedOwnCpuCycles']
        return 10+v['ownCpuBodyCycles']
    lower=max(cost(v) for v in (23,25,26,32))
    def charge(n,e,p):
        shared=joint_open_charge(fg['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount'],
            graph['maxOwnClocksByOpenInstructionCount'],n,e+p,n*blocked,n*total,10,
            endpoints=graph['endpointPathClocks'])
        assert shared['available']
        return 64+10+lower+e*cost(21)+demand['pwm_own_upper'](q['22'],p)+(
            shared['combinedOwnUpperCycles']+5*shared['openInstructionsUpper'])
    for name in ('generalConditionalCountFrontier','wrapPhaseConditionalCountFrontier'):
        entries=row[name]
        assert len(entries)==77
        for item in entries:
            witness=item['conditionalCover']
            if witness:
                n,e=item['timer1Count'],item['timer0aCount']
                assert charge(n,e,witness['pwmInvocations'])==witness['upper']
    assert charge(4,10,5)<16384
    for e in (9,10,11):
        print('CHARGE',board,'T1=4 E',e,'B=6/5',charge(4,e,6),charge(4,e,5))


def check(z,board):
    reference=runpy.run_path(str(Path(__file__).with_name('task0032')/'slow-e-overflow.py'))
    reference['source_identity'](z,board)
    irq=json.loads(z.read('task0032/irq-cpu.json'))
    assert irq['testedMerge']==os.environ['TARGET_SHA']
    q=irq['boards'][board]
    assert sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()==q['17']['conditionalOwnCpuBudget']['elfSha256']
    pwm=q['22']
    assert not pwm['interruptOpenSites'] and not pwm['unresolvedOwnCpuCycles']
    phase=pwm['eventCostDiagnostic']['phaseAndRearmDiagnostic']
    assert phase['compareSpacingCycles']==4096 and phase['compareFlagDelayCycles']==64
    own=pwm['ownCpuBodyCycles']+10
    for seed,expected in ((64,(4032,64)),(95,(2048,2048))):
        before,after=geometry(seed)
        assert (before,after)==expected
        assert carry(before,own)==1
        assert carry(before,before)==2 and carry(own,own)==2
        assert len(range(after,16384,4096))==4
        print('WRAP',board,seed,'B own',own,'quiet minus own',before-own,
              'carry<=1 new<=4 releaseProof=False')
    response(z,board,q)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    archive,board=sys.argv[1:]
    assert sha256(Path(archive).read_bytes()).hexdigest()==os.environ['ZIP_SHA']
    with ZipFile(archive) as z:
        check(z,board)
