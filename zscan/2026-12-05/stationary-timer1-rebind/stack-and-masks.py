#!/usr/bin/env python3
"""Context-specific stack bounds using the exact canonical A73 guard model."""
import base64, gzip, hashlib, inspect, json, pathlib, runpy, sys, zipfile

HERE=pathlib.Path(__file__).resolve().parent
def sha(data): return hashlib.sha256(data).hexdigest()
def retained(name):
    p=HERE/'transition-and-lcd-2d3b1643'
    entry=json.loads((p/'manifest.json').read_text())[name]
    raw=gzip.decompress(base64.b64decode((p/(name+'.gz.b64')).read_text()))
    assert sha(raw)==entry['sha256'] and len(raw)==entry['bytes']
    return json.loads(raw)

def main():
    repo,archive,out=map(pathlib.Path,sys.argv[1:])
    sys.setrecursionlimit(30000)
    sys.path.insert(0,str(repo/'tools/task0034'))
    ctx=runpy.run_path(str(repo/'tools/task0034/contextual-stack-diagnostic.py'))
    inventory=ctx['inventory']; original=ctx['diagnostic']
    code=inspect.getsource(original)
    # Keep every original entry, recursion, source-guard and tail check.
    # A path is eligible for the maximum only once the target root is
    # actually on its live call stack. Its full original descendant peak
    # is still included. No optional phase or lifetime exclusion.
    for a,b in (
        ('def visit(state):','def visit(state, seen_target=False):'),
        ('a = state[0]\n        best = local[a], [(a, local[a], None)]',
         'a = state[0]\n        seen_target = seen_target or a in target_entries\n        best = (local[a], [(a, local[a], None)]) if seen_target else (-1, [])'),
        ('child, witness = visit(nxt)\n            if depth + child > best[0]:',
         'child, witness = visit(nxt, seen_target)\n            if child >= 0 and depth + child > best[0]:'),
    ):
        assert code.count(a)==1,a
        code=code.replace(a,b)
    ns=dict(original.__globals__)
    exec(compile(code,'targeted-contextual-stack','exec'),ns)
    target=ns['diagnostic']
    records={}
    with zipfile.ZipFile(archive) as z:
        a73=json.loads(z.read('a73-linked.json'))
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        summary=json.loads(z.read('summary.json'))
        assert summary['sha']==a73['merge']==irq['testedMerge'] and not summary['failures']
        digest=sha(archive.read_bytes())
        transition=retained('transition-composition.json')
        pwm=retained('pwm-carry.json')
        assert transition['tested_commit']==pwm['tested_commit']==summary['sha']
        assert transition['archive_sha256']==pwm['archive_sha256']==digest
        for board,r in a73['boards'].items():
            assert sha(z.read(board+'/build/Repetier.ino.elf'))==r['hashes']['build/Repetier.ino.elf']
            assert sha(z.read(board+'/disassembly.txt'))==r['hashes']['disassembly.txt']
            targeted={}
            def wrapper(frame,phase=False,reviewed_owners=False,split_homing=False):
                assert not phase and not reviewed_owners
                whole=original(frame,phase,reviewed_owners,split_homing)
                assert whole['diagnosticBytes']==r['foreground']['diagnosticBytes']
                for label,fragment in [('fit','ProbeTrace::advanceFit('),('m112Preview','pendingEmergency(')]:
                    entries={f['address'] for f in frame['frames'] if fragment in f['name']}
                    assert entries,(board,label,'missing target frame')
                    ns['target_entries']=entries
                    row=target(frame,phase,reviewed_owners,split_homing)
                    assert 0<row['diagnosticBytes']<=whole['diagnosticBytes']
                    assert any(fragment in w['function'] for w in row['witness'])
                    row['fit_or_preview_call_sites']=[e for e in frame['calls'] if e['callee'] in entries]
                    row['target_frames']=[f for f in frame['frames'] if f['address'] in entries]
                    # General exact-image nested IRQ diagnostic, not a
                    # new independent hardware stack qualification.
                    row['interruptBytes']=r['conditionalInterruptBytes']
                    row['staticFreeBytes']=r['staticFree']
                    row['remainingBytes']=r['staticFree']-r['conditionalInterruptBytes']-row['diagnosticBytes']
                    targeted[label]=row
                return whole
            inventory.__globals__['diagnostic']=wrapper
            generic=inventory(z,board,False,False)
            assert generic['diagnosticBytes']==r['foreground']['diagnosticBytes']
            f=r['foregroundMask']
            # Top masks for entry I=1; entry I=0 callees are already
            # included in a caller, not separate continuous blackouts.
            mask_rows=sorted([row for row in f['rows'] if row['entryI']==1],
                             key=lambda v:v['localPlusClosedCalleeCycles'] or 0,reverse=True)
            result=dict(genericForegroundBytes=generic['diagnosticBytes'],
                genericRemainingBytes=r['conditionalFreeBytes'],
                targets=targeted,
                mask=dict(general=f['continuousForegroundHeaterResponseCycles'],
                    timer3Refinement=f.get('conditionalTimer3SnapshotRefinement'),
                    maxInFlight=f['maxInFlightInstructionCycles'],
                    unresolved=f['unresolvedContexts'],changedReturn=f['changedReturnIContexts'],
                    topRows=mask_rows[:32],
                    allEntryI1Costs=[(v['function'],v['localPlusClosedCalleeCycles']) for v in mask_rows]),
                nonstoppablePwm=pwm['boards'][board]['direct_idle_path'])
            records[board]=result
            print('STACK',board,json.dumps({'generic':result['genericForegroundBytes'],
                    'genericRemain':result['genericRemainingBytes'],
                    'targets':{k:{'fore':v['diagnosticBytes'],'irq':v['interruptBytes'],
                                   'remain':v['remainingBytes'],'witness':v['witness']} for k,v in targeted.items()}},sort_keys=True),flush=True)
            print('MASK',board,json.dumps({'general':result['mask']['general'],
                    'refinement':result['mask']['timer3Refinement'],
                    'top':[(v['function'],v['localPlusClosedCalleeCycles']) for v in mask_rows[:12]],
                    'ownedPWM':result['nonstoppablePwm']['phaseAndRearmDiagnostic']['phaseRestrictedPeakBodyCycles']},sort_keys=True),flush=True)
    out.write_text(json.dumps(dict(tested_sha=summary['sha'],archive_sha256=digest,boards=records,
        release_proof=False,scope='Conditional valid-object exact-image A73 context stack with target root on live stack. No phase exclusions.'),indent=2)+'\n')
if __name__=='__main__':main()
