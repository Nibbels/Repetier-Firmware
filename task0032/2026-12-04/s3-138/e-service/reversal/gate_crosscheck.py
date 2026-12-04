"""Forward propagation on Timer1 resume paths; compare restricted and full PWM costs."""
import argparse
import hashlib
import json
import runpy
import sys
from pathlib import Path
from zipfile import ZipFile
import networkx as nx


def explore(graph, blocked, ins, cost, starts):
    # Seed every possible first instruction (also a mandatory empty-flag RETI
    # resumption) and propagate only through successors with closed admission.
    best={}
    opened=returned=0

    def execute(state, elapsed):
        nonlocal opened, returned
        end=elapsed+cost(ins[state[0]][1])
        if graph.out_degree(state)==0:
            assert ins[state[0]][1]=='reti'
            returned=max(returned,end)
        for nxt in graph.successors(state):
            if nxt in blocked:
                best[nxt]=max(end,best.get(nxt,0))
            else:
                opened=max(opened,end)

    for state in starts:
        execute(state,0)
    for state in nx.topological_sort(graph.subgraph(blocked)):
        if state in best:
            execute(state,best[state])
    return dict(toOpen=opened,toReti=returned)


def check(source,artifact,published):
    sys.path.insert(0,str(source/'tools/task0034'))
    scope=runpy.run_path(str(source/'tools/task0034/irq-mask-cfg.py'))
    inventory=scope['inventory']
    gvars=inventory.__globals__
    gate_fn=gvars['pending_advance_gate']
    result={}

    def inspect(z,p,g,root,ins):
        gate=gate_fn(z,p,g,root,ins)
        seq=[int(s,16) for s in gate['gateInstructions']]
        # Restricting the gate-CLI return to E is safe only when the CLI has
        # no alternate entry and every route into SEI uses the OCF0A skip.
        for i,previous in [(7,6),(6,5),(5,3),(3,1),(1,0)]:
            pcs={x[0] for st in g if st[0]==seq[i] for x in g.predecessors(st)}
            assert pcs=={seq[previous]},(seq[i],pcs)
        gated=set()
        for st in g:
            if st[0]==seq[0]:
                gated.update(nx.descendants(g,st))
                gated.add(st)
        resumable=set()
        for a,b in g.edges:
            if b[-1] and ins[a[0]][1]!='sei':
                resumable.add(b)
        assert resumable <= gated
        lower={s for s in resumable if s[0]!=seq[-1]}
        assert resumable-lower
        blocked=gvars['admission_blocked_states'](g,ins)
        for name,states in [('afterGate',gated),('afterE',resumable),('afterLower',lower)]:
            out=explore(g,blocked,ins,gvars['cost'],states)
            assert all(published[name][k]==v for k,v in out.items())
            result[name]=out
        result['guardedCLIHasSolePendingGateEntry']=True
        return gate

    gvars['pending_advance_gate']=inspect
    import timer1_own_budget
    original=timer1_own_budget.diagnostic
    timer1_own_budget.diagnostic=lambda *_: {}
    with ZipFile(artifact) as z:
        meta=json.loads(z.read('summary.json'))
        assert meta['sha']==published['tested']
        board='RF2000'
        sha=hashlib.sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()
        assert published['elfSha256']==sha
        try: inventory(z,board,timer1_budget=True)
        finally: timer1_own_budget.diagnostic=original
        service=json.loads(z.read('task0032/advance-service.json'))['boards'][board]['pendingAdmission']
        all_costs=service['nonTimer1InvocationUpperCycles']
        cfg=json.loads(z.read('task0032/irq-cpu.json'))['boards'][board]
    charges=service['charges']
    f=charges['oneForegroundBlackout']+charges['nextNormalTimer1PrefixIncludingEntry']+charges['twoResumedInstructions']
    full_lower=max(v for k,v in all_costs.items() if k!='21')
    pwm=cfg['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
    assert pwm['conditionalOnValidObjectAccesses']
    correlated=max([pwm['phaseRestrictedPeakBodyCycles']+10]+[v for k,v in all_costs.items() if k not in ('21','22')])
    def bound(lower):
        carry=all_costs['21']
        extra=charges['twoResumedInstructions']
        survivors=[f, max(carry,lower)+f]
        for kind,prefix in [('afterGate',0),('afterE',carry),('afterLower',lower)]:
            survivors += [prefix+result[kind]['toOpen']+extra, prefix+result[kind]['toReti']+f]
        return max(survivors)
    assert bound(correlated)==published['pendingToSelectionUpper']<=bound(full_lower)
    result.update(sha=published['tested'],elfSha256=sha,unrestrictedLowerHandlerCycles=full_lower,
                  phaseRestrictedLowerHandlerCycles=correlated,
                  withoutPrivatePWMCounterPremise=bound(full_lower),withPrivatePWMCounterPremise=bound(correlated),
                  earlierHostedResponse=service['pendingToSelectionUpperCycles'])
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','archive','response','out'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    a.out.write_text(json.dumps(check(a.source,a.archive,json.loads(a.response.read_bytes())),indent=2)+'\n')
