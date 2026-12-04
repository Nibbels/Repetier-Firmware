#!/usr/bin/env python3
"""One RF2000v2 representative G1 closure question; no hardware execution."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

BOARD = 'RF2000v2'
CLOCK = 16_000_000
# Conservative source-transfer ceiling; host arithmetic reports 7619/73.
# See README for the X-only geometry/root/rounding premises.
VMAX, GAIN = 7700, 74


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ceildiv(n, d):
    return -(-n // d)


def geometry(z, here):
    prefix=BOARD+'/build/sketch/'
    names=('MoveTarget.h','ExtrusionPlanner.h','MotionNumericDomain.h','RMath.h',
           'WobbleCorrection.h','FastRoot98.h','PhysicalEClock.h',
           'Motion.cpp','MotionPlanner.cpp','Printer.cpp')
    src={n:z.read(prefix+n).decode() for n in names}
    motion,planner,printer=(src[n] for n in ('Motion.cpp','MotionPlanner.cpp','Printer.cpp'))
    def span(s,a,b):
        i=s.index(a);return s[i:s.index(b,i+len(a))]
    sections=(span(motion,'void PrintLine::setAxisSteps','/** \\brief Put a move'),
              span(planner,'inline float MotionPlanner::safeSpeed','bool MotionPlanner::prepareMove('),
              span(planner,'__attribute__((noinline)) bool MotionPlanner::prepareCheckedMove','// Convert planned entry and exit speeds'),
              span(printer,'__attribute__((noinline)) bool Printer::prepareDestinationSteps','inline bool isExtrusionAllowed'))
    with tempfile.TemporaryDirectory() as d:
        d=Path(d)
        for n in names:
            if n.endswith('.h'):(d/n).write_text(src[n])
        (d/'avr').mkdir()
        (d/'avr/pgmspace.h').write_text('#pragma once\n#define PROGMEM\n#define pgm_read_word(p) (*(p))\n')
        template=(here/'representative.cpp.in').read_text()
        assert template.count('// EXTRACT')==1
        (d/'main.cpp').write_text(template.replace('// EXTRACT','\n'.join(sections)))
        subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fno-fast-math',
                        '-ffp-contract=off','-fsanitize=undefined,float-cast-overflow',
                        '-fno-sanitize-recover=all','-I',str(d),str(d/'main.cpp'),'-o',str(d/'main')],check=True)
        lines=subprocess.check_output([str(d/'main')],text=True).splitlines()
    assert lines[0]=='feed=50 interval=40 stepsPerMM=152.380005 256'
    assert lines[-1]=='total X=18285 E=1020 final X=140 E=3.984375'
    rows=[list(map(int,line.split())) for line in lines[1:-1]]
    assert len(rows)==60
    for i,(idx,n,e,vmin,vmax,gain,lead) in enumerate(rows):
        assert idx==i and n in (304,305) and e==17
        assert 0<vmin<=vmax<=VMAX and gain<=GAIN and lead<=VMAX*GAIN//65536
    return rows,dict(sourceMemberSha256={n:digest(s.encode()) for n,s in src.items()},
                     extractedSpanSha256=[digest(s.encode()) for s in sections],
                     templateSha256=digest(template.encode()),
                     actualHostOutput=lines)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--sha256',required=True)
    p.add_argument('--tools',type=Path,required=True,help='Exact checkout tools/task0032')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--preflight',action='store_true',help='Only the explicitly pinned failed S3.133 audit artifact')
    a=p.parse_args()
    assert digest(a.archive.read_bytes())==a.sha256
    sys.path.insert(0,str(a.tools.resolve()))
    from advance_arrival import NominalChainEnvelope
    from advance_service import ENTRY,pending_admission_upper,response_limited_lower_bound
    spec=importlib.util.spec_from_file_location('joint_case',a.tools/'joint-chain-window.py')
    joint=importlib.util.module_from_spec(spec);spec.loader.exec_module(joint)
    with zipfile.ZipFile(a.archive) as z:
        assert z.testzip() is None
        def read(n):return json.loads(z.read(n))
        summary=read('summary.json');irq=read('task0032/irq-cpu.json');a73=read('a73-linked.json')
        assert not summary['failures'] and not a73['archiveFailures']
        sha=summary['sha'];assert sha==irq['testedMerge']==a73['merge']
        assert irq['sha256']==a73['archiveSha256']
        elf=digest(z.read(BOARD+'/build/Repetier.ino.elf'))
        assert elf==summary['targets'][BOARD]['elf_sha256']==a73['boards'][BOARD]['hashes']['build/Repetier.ino.elf']
        q=irq['boards'][BOARD];fg=a73['boards'][BOARD]['foregroundMask']
        admission=pending_admission_upper(q,fg)
        latency=admission['pendingToSelectionUpperCycles'];own=q['21']['ownCpuBodyCycles']+ENTRY
        if a.preflight:
            assert sha=='236a7e21a66b5ec96d0d29c254c1f22268b6a93b'
            assert a.sha256=='a3a029cef603413741ecadf39400638274f529e362e40ec3a2a7eb285fb36125'
            assert not z.read('task0032/advance-service.json')
        else:
            advance=read('task0032/advance-service.json')
            assert advance['testedMerge']==sha and advance['sha256']==irq['sha256']
            b=advance['boards'][BOARD]
            assert b['elfSha256']==elf and b['pendingAdmission']==admission
            assert b['ownInvocationUpperCycles']==own and b['minimumOwnBodyCycles']>=65
            assert b['flagToRearmOrDisarmUpperCycles']<b['flagToNextUnchangedEqualityCycles']==16320
            # This script verifies evidence consistency, not GitHub run success.
            # Exact three-workflow qualification is an external prerequisite.
        rows,geom=geometry(z,Path(__file__).resolve().parent)
        period=ceildiv(CLOCK,VMAX)
        chain=NominalChainEnvelope([(n,e,1,period) for _,n,e,*_ in rows])
        gap=chain.minimum_span(2);lead=VMAX*GAIN//65536
        assert chain.nominal==1020 and gap==17*period and lead==8
        # All positive base publications, zero ECMP after fade. The owner
        # is continuously eligible in each fixed-sign |pending|>=2 epoch.
        # The crossing publication is I-closed inside one Timer1 dispatch.
        budget=q['17']['conditionalOwnCpuBudget']
        assert budget['closedConditionalGraph'] and not budget['includesNestedIrqTime']
        assert budget['completedSlotBound']['maximumCompletedSlots']==1
        assert budget['elfSha256']==elf
        arm=budget['bodyUpperCyclesByAssumedMaxGroup']['1']+ENTRY
        row=response_limited_lower_bound(160000,40,own,latency,1)
        block=row['pulseBlockUpperCycles'];direction=own+latency+row['directionWaitUpperCycles']
        H=arm+2*direction+2*block+1
        assert gap>=block and H>0
        def supply(t):
            remaining=t-arm-1
            return 0 if remaining<=0 else response_limited_lower_bound(remaining,40,own,latency,1)['completePulseLower']
        # Existing lower curve is exactly max(0,ceil((t-H)/B)). For all t,
        # n(t)<=ceil(t/g). Since g>=B, ceil((H+d)/g)<=ceil(H/g)+ceil(d/B).
        # Thus deficit <=ceil(H/g), including each newly eligible epoch.
        deficit=ceildiv(H,gap)
        critical={1,H,H+1,32000000}
        critical.update(i*gap+1 for i in range(ceildiv(32000000,gap)))
        critical.update(H+i*block for i in range(ceildiv(32000000-H,block)))
        for t in critical:
            assert supply(t)==max(0,ceildiv(t-H,block))
            assert ceildiv(t,gap)-supply(t)<=deficit
        assert chain.count_upper(H)-supply(H)==deficit
        assert chain.count_upper(H)-supply(H)>deficit-1 # lower proposal fails this abstract curve
        # Before crossing into positive high debt P<=1, hence Q=P-L<=1.
        # At |P|<=1 or negative epochs Q<=1 directly. Positive epoch
        # service moves Q down; L telescopes. With no negative base, Q
        # can never fall below -Lmax. This is a count/position bound,
        # not a finite wall-age claim for a held reverse singleton.
        qhigh=1+deficit;qlow=-lead;phigh=qhigh+lead;plow=-lead
        endpoint=q['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']['bodyThroughOcr0bWriteUpperCycles']+ENTRY
        # Diagnostic only: artificially omit all higher-priority charge.
        # If even this conservative expression fails, it cannot establish
        # the real G1 PWM deadline. Never call this an admitted workload.
        pwm=joint.pending_deadline_cover(q,fg,4031,0,0,0,0,22,endpoint)
        assert not pwm['conditionalEndpointWithinWindow']
        out=dict(testedMerge=sha,originalZipSha256=a.sha256,elfSha256=elf,
            preflight=a.preflight,qualificationClaimed=False,releaseProof=False,
            exactReportMemberSha256={n:digest(z.read(n)) for n in ('summary.json','task0032/irq-cpu.json','a73-linked.json')},
            geometry=geom,segments=len(rows),hostOccupancyControls=len(rows)*24,
            nominalPrimarySlots=sum(r[1] for r in rows),nominalESteps=chain.nominal,
            observedHostVmax=max(r[4] for r in rows),observedHostGain=max(r[5] for r in rows),
            conservativeVmax=VMAX,conservativeGain=GAIN,leadUpperSteps=lead,
            minimumLogicalPeriodCycles=period,minimumFirstStoreGapCycles=gap,
            nominalBaseUpper10ms=chain.count_upper(160000),
            maximumLongRunNominalBasePerSecond=CLOCK/gap,
            pendingAdmission=admission,ownInvocationUpperCycles=own,
            armPrefixUpperCycles=arm,pulseBlockUpperCycles=block,
            eligibleArmedServiceLower10ms=row['completePulseLower'],
            eligibleEpochServiceLower10ms=supply(160000),
            asymptoticEligibleServicePerSecond=CLOCK/block,
            eligibleEpochLatencyCycles=H,abstractDeficitUpperSteps=deficit,
            baseResidualLowerSteps=qlow,baseResidualUpperSteps=qhigh,
            pendingLowerSteps=plow,pendingUpperSteps=phigh,
            baseResidualFilamentMM=[qlow/256,qhigh/256],pendingFilamentMM=[plow/256,phigh/256],
            arithmeticBoundaryControls=len(critical),
            pwmCoverWithArtificialZeroHigherWork=pwm,
            firstMissingJointBound='PWM visible-flag to OCR0B rearm <=4031 cycles under continuous G1 refill; independently bound correlated higher-priority own work and foreground/resume blocking',
            mechanicalToleranceSelected=False,continuousHostRefillProved=False)
        a.out.write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':main()
