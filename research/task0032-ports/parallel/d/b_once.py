"""X44 #3002/#1438. COMPB with at most one TOV3 acknowledgement.

python3 -B -m parallel.d.b_once SOURCE 3002.zip 1438.zip
"""
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import wrap_current as w

# Abbreviated paths from the ADC test through restart. S and W denote
# entry of synchronizeHeaterSamples and the resulting TOV3 W1C.
MARKS = {0xe016:'C',0xe022:'L',0xe026:'H',0xe036:'N',0xe34a:'I',0xe102:'P',
         0xde54:'T',0xd13e:'S',0xd1fa:'W',0xe13e:'R'}
WORDS = {'C','CLHNIR'} | {'CLHNT'+'SW'*k+'PR' for k in range(3)}


def history(*, selection=4032, service=1567, conversion=14*128, period=65536*256):
    """Sufficient warm history, independent of the tighter service bound."""
    if min(selection,service,conversion,period) < 1:
        raise ValueError('positive durations required')
    latest = selection+service
    ready = latest+conversion
    age = 64*w.GRID+latest
    if ready >= 2*w.GRID or age >= period:
        raise ValueError('history does not separate ADC completions or Timer3 wraps')
    return dict(readyBy=ready,testToEnd=age,period=period)


def costs(g,root,markers,edge,reti):
    """Max-plus over paths distinguished by the exact short sequence of events."""
    at = {root:{'':0}}
    complete = {}
    for u in nx.topological_sort(g):
        for prefix,t in at.pop(u).items():
            word = prefix+markers.get(u[0],'')
            if not g[u]:
                complete[word] = max(complete.get(word,0),t+reti(u))
            for v in g[u]:
                dest = at.setdefault(v,{})
                dest[word] = max(dest.get(word,0),t+edge(u,v))
    assert not at and set(complete) == WORDS,complete
    return complete


def inspect(g,root,ins,labels,cost,target,loc=lambda x:x):
    from pwm_sample_state import edge_cycles, operands

    def op(pc):
        return ins[pc][1],operands(ins[pc][2])

    assert root[0] == labels['__vector_22']
    assert [a for k,a in labels.items() if 'synchronizeHeaterSamples(' in k] == [loc(0xd13e)]
    assert [a for k,a in labels.items() if 'heaterClockSnapshot(' in k] == [loc(0xde4e)]
    sites = {loc(0xde56),loc(0xde74),loc(0xde8a)}
    assert all(ins[p][1]=='call' and target(ins[p][2])==loc(0xd13e) and
               op(p-2)==('sbic',('0x18','0')) for p in sites)
    calls = {u[0] for u in g if ins[u[0]][1]=='call' and target(ins[u[0]][2])==loc(0xd13e)}
    assert calls == sites-{loc(0xde8a)}
    assert {u[0] for u in g if op(u[0])[0]=='out' and op(u[0])[1][0]=='0x18'} == {loc(0xd1fa)}
    assert op(loc(0xd1f8))==('ldi',('r24','0x01')) and op(loc(0xd1fa))==('out',('0x18','r24'))
    assert ins[loc(0xd1fc)][1]=='ret'
    for u in g:
        pc = u[0]
        if pc in calls or pc==loc(0xd1fa):
            assert {v[0] for v in g.pred[u]} == {pc-2}
        if pc==loc(0xd13e):
            assert {v[0] for v in g.pred[u]} <= calls
    assert [op(p) for p in (loc(0xe016),loc(0xe01a),loc(0xe01c),loc(0xe022),loc(0xe026),loc(0xe138),loc(0xe13c),loc(0xe13e))] == [
        ('lds',('r24','0x007a')),('andi',('r24','0xd0')),('cpi',('r24','0x90')),
        ('lds',('r14','0x0078')),('lds',('r15','0x0079')),('lds',('r24','0x007a')),
        ('ori',('r24','0x50')),('sts',('0x007a','r24'))]
    assert ins[loc(0xe01e)][1]=='breq' and target(ins[loc(0xe01e)][2])==loc(0xe022)
    assert ins[loc(0xe020)][1]=='rjmp' and target(ins[loc(0xe020)][2])==loc(0xe142)
    assert [op(p) for p in (loc(0x3608c),loc(0x36090),loc(0x36094),loc(0x36098),loc(0x3609c))] == [
        ('sts',(addr,'r1')) for addr in ('0x0091','0x0090','0x0092','0x0095','0x0094')]
    assert [op(p) for p in (loc(0x360b8),loc(0x360ba),loc(0x360bc),loc(0x360be))] == [
        ('ldi',('r25','0x0f')),('out',('0x18','r25')),
        ('ldi',('r25','0x04')),('sts',('0x0091','r25'))]

    def finish(u):
        assert ins[u[0]][1]=='reti'
        return cost('reti')

    return costs(g,root,{loc(p):label for p,label in MARKS.items()},lambda u,v:edge_cycles(ins,cost,target,u,v),finish)


def run(source,arduino,native):
    w.current.bind((arduino,native))
    _,(ctx,_,irq) = w.source_tools(source)
    import pwm_sample_state as pwm
    original = pwm.diagnostic
    samples = []

    def diagnostic(z,p,g,root,ins,labels,cost,target):
        samples.append(inspect(g,root,ins,labels,cost,target))
        return original(z,p,g,root,ins,labels,cost,target)

    with ZipFile(arduino) as z, ZipFile(native) as n:
        assert (source/'Repetier/HAL.cpp').read_bytes() == z.read(w.ROOT+'sketch/HAL.cpp').split(b'\n',1)[1]
        arm,aliases,_ = w.images((z,n),ctx['fg'])
        def event(z,p,g,root,ins,labels,cost,target):
            e = irq['event_costs'](z,p,g,root,ins,labels,cost,target)
            assert not any(u[0]==0x35ece+arm-w.carry.ARM for u in g)
            w.carry.adc(g,root,aliases,target,e)
            return e

        with patch.dict(irq['inventory'].__globals__,event_costs=event):
            q = irq['inventory'](z,w.BOARD,constant_pwm=True)
        assert w.prices(q)[:2] == (1402,690)
        prereq = pwm.timer3_prerequisite(q[22])
        assert prereq['passed'] and prereq['unrestrictedBodyCycles'] == 1557
        with patch.object(pwm,'diagnostic',diagnostic):
            constrained = irq['inventory'](z,w.BOARD,True,True,True,pwm_sample_state=True)
        sample = constrained[22]['sampleStateDiagnostic']
        sample['timer3WrapPrerequisite'] = prereq
        ci = json.loads(z.read('task0032/irq-cpu.json'))
        assert ci['testedMerge'] == w.current.CURRENT
        assert json.loads(json.dumps(sample)) == ci['boards'][w.BOARD]['22']['sampleStateDiagnostic']
    paths, = samples
    bodies = [max(value for path,value in paths.items() if path.count('W')==n) for n in range(3)]
    raw = sample['originalGraph']
    assert (raw['nodes'],raw['edges']) == (61243,66644)
    assert bodies == [853,982,1122] and max(bodies)==raw['edgeCostBodyCycles']
    ordinary = w.ENTRY+max(value for path,value in paths.items() if 'P' not in path)
    assert (paths['C'],paths['CLHNIR'],ordinary) == (593,622,632)
    assert w.ENTRY == 10 and w.GRID == 4096
    return dict(board=w.BOARD,sha=w.current.CURRENT,bodies=bodies,paths=paths,
                bound=w.ENTRY+max(bodies[:2]),ordinary=ordinary,conditional=True,releaseProof=False,
                history=history(service=w.ENTRY+prereq['unrestrictedBodyCycles']))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
