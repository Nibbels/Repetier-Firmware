"""Compare the normal linked gate and service routines with hosted baseline reports."""
import argparse, hashlib, json, runpy, sys
from pathlib import Path
from zipfile import ZipFile

p=argparse.ArgumentParser()
for key in ('source','archive','out'):p.add_argument(key,type=Path)
a=p.parse_args()
sys.path[:0]=[str(a.source/'tools/task0034'),str(a.source/'tools/task0032')]
from advance_service import pending_admission_upper
with ZipFile(a.archive) as z:
    doc=lambda n:json.loads(z.read(n))
    sha=doc('summary.json')['sha']
    irq=doc('task0032/irq-cpu.json')
    service=doc('task0032/advance-service.json')
    fg=doc('a73-linked.json')
    assert sha==irq['testedMerge']==service['testedMerge']==fg['merge']
    source=runpy.run_path(str(a.source/'tools/task0034/irq-mask-cfg.py'))
    result={}
    # The official run already proved complete Timer1 work classes. Replay the
    # CFG independently with the same gate and self-exclusion implementations.
    # The gate is captured when the complete self-exclusion routine returns.
    inventory=source['inventory']
    g=inventory.__globals__
    original=g['timer1_exclusion']
    for board,rows in irq['boards'].items():
        graph_gate={}
        def capture(graph,root,instructions):
            graph_gate.update(g['pending_advance_gate'](z,board+'/',graph,root,instructions))
            return original(graph,root,instructions)
        g['timer1_exclusion']=capture
        linked=inventory(z,board)[17]
        for key in ('selfMask','admissionBoundaries','acyclicAdmissionMaskedBodyCycles','states'):
            assert linked[key]==rows['17'][key]
        reference=rows['17']['pendingAdvanceGate']
        for k,v in reference.items():assert graph_gate[k]==v
        rows['17']['pendingAdvanceGate']=graph_gate
        upper=pending_admission_upper(rows,fg['boards'][board]['foregroundMask'])
        assert upper['charges']==service['boards'][board]['pendingAdmission']['charges']
        result[board]=dict(elf=hashlib.sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest(),
            legacy=service['boards'][board]['pendingAdmission']['pendingToSelectionUpperCycles'],
            general=upper['pendingToSelectionUpperCycles'],withPwmPhase=upper['withReviewedPwmPhaseUpperCycles'],
            paths=graph_gate['resumePaths'],generalCases=upper['byInterruptedContextUpperCycles'])
    a.out.write_text(json.dumps(dict(testedSha=sha,boards=result,releaseProof=False),indent=2)+'\n')
