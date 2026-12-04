#!/usr/bin/env python3
"""Reproduce the exact S3.133 audit-repair image preflight and algebra controls."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import zipfile
import networkx as nx
import graph_adapter as p
import pwm_fresh_admission as f

SHA='3e187a5d1812c5831d09496462812112f225c3cb'
ZIP='7cc3de1a9ee868f50c27389015cf0f3dfe9169170408032d628aa9e22e32d7af'

def controls():
    rng=random.Random(32013340)
    cases=0
    for _ in range(1000):
        n=rng.randrange(5,12);nodes=[(2*i,) for i in range(n)]
        g=nx.DiGraph();g.add_nodes_from(nodes)
        g.add_edges_from(zip(nodes,nodes[1:]))
        # Preserve a final pair; add arbitrary forward branches earlier.
        for i in range(n-3):
            if rng.randrange(2):g.add_edge(nodes[i],nodes[rng.randrange(i+1,n-2)])
        blocked={x for x in nodes[:-3] if rng.randrange(2)}|{nodes[-1]}
        arm={x[0] for x in blocked if x!=nodes[-1] and rng.randrange(3)==0}
        ins={x[0]:(2,'sts','0x006e, r19') if x[0] in arm else (2,'nop','') for x in nodes}
        ins[nodes[-1][0]]=(2,'reti','')
        out=f.evaluate(g,nodes[0],ins,blocked,arm,p.cost,17,1000)
        # Independent recursion: continue through the complete graph,
        # never detect pairs or use its truncated own-time calculation.
        # At open boundaries choose immediate PWM, or an available E
        # followed by the resumed instruction. No time-based reassertion.
        def brute(x,available):
            op=ins[x[0]][1];succ=list(g.successors(x));results=[]
            if x not in blocked:
                results.append((0,False))
                if not available:return results
                charge=17
                available=False
            else:charge=0
            charge+=p.cost(op)
            if not succ:return [(charge,True)]
            if x[0] in arm:available=True
            for y in succ:
                results.extend((charge+t,escape) for t,escape in brute(y,available))
            return results
        root=brute(nodes[0],True)
        allrows=[row for x in nodes for avail in (False,True) for row in brute(x,avail)]
        assert max(t for t,_ in root)==out['freshAwareEntryUpper']
        assert max(t for t,_ in allrows)==out['freshAwareAnyStateUpper']
        assert max((t for t,e in root if e),default=None)==out['entryEscapeUpper']
        assert max((t for t,e in allrows if e),default=0)==out['anyEscapeUpper']
        cases+=1
    return cases


def pwm_inside_timer1(ins, labels, irq, foreground, out):
    pwm=irq['22'];rearm=pwm['eventCostDiagnostic']['phaseAndRearmDiagnostic']
    assert not pwm['interruptOpenSites'] and not pwm['unresolvedOwnCpuCycles']
    assert rearm['compareSpacingCycles']==4096 and rearm['compareFlagDelayCycles']==64
    assert rearm['visibleFlagToNextEqualityCycles']==4032 and rearm['rearmMustPrecedeNextEquality']
    # Only use the mandatory PUSH cycles in the straight-line prologue.
    # All other instructions, including the possible lease-fault call,
    # are credited zero in this lower bound. Fail closed on new entry code.
    pc=labels['__vector_22'];write=int(rearm['ocr0bWrite'],16);pushes=0
    assert ins[pc][1]=='push'
    while pc<write:
        w,op,arg=ins[pc]
        if op=='breq':break
        assert op in ('push','in','eor','lds','and','andi'),(hex(pc),op)
        pushes+=int(op=='push');pc+=w
    assert pc<write and pushes==25 and p.target(ins[pc][2])<write
    assert f.io_write(ins,write)[0]==0x48
    prefix_lower=2*pushes
    # Inductive previous-rearm premise: the prior PWM wrote its new OCR
    # before the equality which generated this flag. At visibility, at
    # least one timer tick (64 CPU clocks) has elapsed since that write.
    # If still in that ISR, no nesting interrupted its own execution.
    # Thus the remaining prior-PWM body cannot cost its full WCET again.
    previous_pwm_tail=max(0,pwm['ownCpuBodyCycles']-prefix_lower-64)
    other=max(irq[str(v)]['ownCpuBodyCycles']+10 for v in (21,23,25,26,32))
    carry=max(previous_pwm_tail,other)
    assert foreground['maxInFlightInstructionCycles']<=5
    current=out['scopes']['ordinaryXYonlyXzeroCMP']['freshAwareAnyStateUpper']
    endpoint=rearm['bodyThroughOcr0bWriteUpperCycles']+10
    # Covers a flag during a selected normal T1 invocation (including its
    # optional currently nested non-T1 carry) that is actually admitted
    # before that T1 returns. The additional ten clocks overcharge entry
    # even when T1 was already inside a nested handler.
    total=carry+5+10+current+endpoint
    assert total<=4031
    return dict(mandatoryPrefixPushes=pushes,priorPwmPrefixLowerCycles=prefix_lower,
                priorPwmElapsedAfterRearmLowerCycles=64,priorPwmResidualUpperCycles=previous_pwm_tail,
                otherNestedCarryUpperCycles=other,oneCarryUpperCycles=carry,
                inFlightOrResumedUpperCycles=5,optionalTimer1EntryUpperCycles=10,
                timer1UntilPairOrReturnUpperCycles=current,pwmEntryThroughRearmUpperCycles=endpoint,
                conditionalInsideSelectedTimer1RearmUpperCycles=total,deadlineCycles=4031,
                conditionalSlackCycles=4031-total,requiresPreviousPwmRearm=True,
                requiresAdmissionBeforeTimer1Return=True,globalDeadlineClosed=False,releaseProof=False)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('archive',type=Path);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    assert hashlib.sha256(a.archive.read_bytes()).hexdigest()==ZIP
    with zipfile.ZipFile(a.archive) as z:
        assert z.testzip() is None
        b='RF2000v2';q=json.loads(z.read('task0032/irq-cpu.json'));aa=json.loads(z.read('a73-linked.json'));ad=json.loads(z.read('task0032/advance-service.json'));s=json.loads(z.read('summary.json'))
        assert s['sha']==q['testedMerge']==aa['merge']==ad['testedMerge']==SHA
        assert not s['failures'] and not aa['archiveFailures'] and q['sha256']==aa['archiveSha256']==ad['sha256']
        raw=z.read(b+'/disassembly.txt');assert hashlib.sha256(raw).hexdigest()==aa['boards'][b]['hashes']['disassembly.txt']
        elf=hashlib.sha256(z.read(b+'/build/Repetier.ino.elf')).hexdigest();assert elf==ad['boards'][b]['elfSha256']==s['targets'][b]['elf_sha256']==aa['boards'][b]['hashes']['build/Repetier.ino.elf']
        ins,l=p.parse(raw.decode());g,r=p.graph17(ins,l);blocked=p.blocked_states(g,ins);tail=p.e_tail(ins,l,ad['boards'][b]);out=f.analyze(g,r,ins,blocked,p.cost,q['boards'][b],ad['boards'][b],tail)
        out['insideSelectedTimer1']=pwm_inside_timer1(ins,l,q['boards'][b],aa['boards'][b]['foregroundMask'],out)
        out.update(testedMerge=SHA,archiveSha256=ZIP,listingSha256=hashlib.sha256(raw).hexdigest(),elfSha256=elf,
                   sourceMemberSha256={n:hashlib.sha256(z.read(b+'/build/sketch/'+n)).hexdigest() for n in ('HAL.cpp','ExtrusionOutput.h','PhysicalEClock.h','StepExecutor.cpp')},
                   preflightGraph='local projection of canonical vector17 I/stack/control graph, checked state count; not hosted checker integration',syntheticDagControls=controls())
    a.out.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))

if __name__=='__main__':main()
