"""Evaluate the existing exact-image IRQ CFG at the normal pending-E gate."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile
from resume_paths import path_limits


def board_result(source, artifact, board):
    sys.path.insert(0,str(source/'tools/task0034'))
    inventory=runpy.run_path(str(source/'tools/task0034/irq-mask-cfg.py'))['inventory']
    scope=inventory.__globals__
    original=scope['pending_advance_gate']
    found={}
    def inspect(z,p,g,root,ins):
        gate=original(z,p,g,root,ins)
        found.update(path_limits(g,ins,scope['admission_blocked_states'](g,ins),scope['cost'],gate))
        return gate
    scope['pending_advance_gate']=inspect
    # The host report already checked the whole graph's path budgets. Reuse
    # its Timer1 exclusion and normal pending gate; only add resume paths.
    import timer1_own_budget
    old_diagnostic=timer1_own_budget.diagnostic
    timer1_own_budget.diagnostic=lambda *args: {}
    with ZipFile(artifact) as z:
        meta=json.loads(z.read('summary.json'))
        expected=json.loads(z.read('task0032/irq-cpu.json'))
        data=json.loads(z.read('task0032/advance-service.json'))
        assert data['testedMerge']==expected['testedMerge']==meta['sha']
        try:
            linked=inventory(z,board,timer1_budget=True)[17]
        finally:
            timer1_own_budget.diagnostic=old_diagnostic
        ref=expected['boards'][board]['17']
        for key in ('states','admissionBoundaries','acyclicAdmissionMaskedBodyCycles','selfMask','pendingAdvanceGate'):
            assert linked[key]==ref[key], (board,key)
        elf=hashlib.sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()
        assert elf==meta['targets'][board]['elf_sha256']==data['boards'][board]['elfSha256']
        adm=data['boards'][board]['pendingAdmission']
        charges=adm['charges']
        carry=charges['oneNonTimer1CarryIn']
        later=charges['oneForegroundBlackout']+charges['nextNormalTimer1PrefixIncludingEntry']+charges['twoResumedInstructions']
        old=adm['pendingToSelectionUpperCycles']
        current=charges['currentTimer1BlackoutIncludingEntry']
        pwm=expected['boards'][board]['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
        assert set(pwm['excludedEventCombination'])=={'heaterFrame','keyScan'}
        lower=max(pwm['phaseRestrictedPeakBodyCycles']+10,
                  *(v for k,v in adm['nonTimer1InvocationUpperCycles'].items() if k not in ('21','22')))
        e=adm['nonTimer1InvocationUpperCycles']['21']
        cases={
            'foregroundOrBeforeGate':later,
            'afterGateThenOpen':found['afterGate']['toOpen']+charges['twoResumedInstructions'],
            'afterGateThenReturn':found['afterGate']['toReti']+later,
            'carryReturningToForeground':max(e,lower)+later,
            'lowerCarryThenOpen':lower+found['afterLower']['toOpen']+charges['twoResumedInstructions'],
            'lowerCarryThenReturn':lower+found['afterLower']['toReti']+later,
            'eCarryThenOpen':e+found['afterE']['toOpen']+charges['twoResumedInstructions'],
            'eCarryThenReturn':e+found['afterE']['toReti']+later,
        }
        return dict(tested=meta['sha'],elfSha256=elf,**found,
                    original=old,charges=charges,cases=cases,
                    pendingToSelectionUpper=min(old,max(cases.values())),releaseProof=False)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path);ap.add_argument('archive',type=Path)
    ap.add_argument('board');ap.add_argument('output',type=Path)
    args=ap.parse_args()
    args.output.write_text(json.dumps(board_result(args.source,args.archive,args.board),indent=2)+'\n')
