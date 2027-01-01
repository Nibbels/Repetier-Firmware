"""Timer1 opening curves and COMPB prices from X44 #3006 and #1442."""
from pathlib import Path
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import b_once, solo6_fg, wrap_early as e, x_topology

w=e.w


def timer(z,irq,vectors,pc):
    from foreground_open_budget import path_bounds
    g,masked,_,ins=vectors[17]
    root=next(iter(g))
    arm=pc(e.ARM)
    outside={pc(p) for p in e.SWITCH | {e.RETREAT}}
    assert not any(u[0] in outside for v in vectors.values() for u in v[0])
    e.bypass(g,root,ins,irq['target'],loc=pc)
    gate=irq['pending_advance_gate'](z,w.BOARD+'/',g,root,ins)
    assert (gate['entryBeforeGateUpperCycles'],gate['bodyToPendingAdmissionUpperCycles'])==(390,392)
    assert pc(0xe7a0)==int(gate['gateEntry'],16)
    first,=(u for u in g if u[0]==pc(0xe7a0))
    assert not any(u[0]==arm for u in nx.ancestors(g,first))
    part=g.subgraph(nx.descendants(g,first)|{first})
    assert all(part.out_degree(u) or ins[u[0]][1]=='reti' for u in part)
    index={u:i for i,u in enumerate(part)}
    edges=[[index[v] for v in part[u]] for u in part]
    closed=[u in masked for u in part]
    def walk(cost):
        frag,pre=path_bounds(edges,closed,cost,w.LIMIT,root=index[first])
        suff,back=path_bounds(edges,closed,cost,w.LIMIT,root=index[first],return_only=True)
        assert back[:3]==[None]*3 and back[3] is not None
        return [frag,pre,suff]
    assert [max(row) for row in walk([int(u[0]==arm) for u in part])]==[2,1,1]
    result=walk([irq['cost'](ins[u[0]][1])+w.A*int(u[0]==arm) for u in part])
    assert result[1][:3]==[2,3,4]
    return result


def adc(g,root,ins,target,event,pc,addr):
    # Recheck the ADC counter in the current graph, including skipped conversions.
    reset=int(event['eventSites']['adcPublication'],16)
    assert reset==pc(0xe102)
    def op(p):
        return ins[p][1],ins[p][2].split(';')[0].strip().lower()
    count=f'0x{addr:04x}'
    inc,init=pc(0xe34a),pc(0x35e68)
    assert {p for p in ins if op(p)[0]=='sts' and op(p)[1].startswith(count+',')}=={init,reset,inc}
    assert op(init)==op(reset)==('sts',count+', r1')
    assert all(u[0]!=init for u in g)
    assert all(dict(u[4]).get(1)==0 for u in g if u[0]==reset)
    seq=list(map(pc,(0xe036,0xe03a,0xe03c,0xe03e,0xe040,0xe342,0xe346,0xe34a)))
    publish=pc(0xe042)
    assert list(map(op,seq[:3]))==[('lds','r24, '+count),('subi','r24, 0xff'),('cpi','r24, 0x20')]
    for i,name,dest in [(3,'brcc',publish),(4,'rjmp',seq[5])]:
        assert op(seq[i])[0]==name and target(ins[seq[i]][2])==dest
    assert list(map(op,seq[5:]))==[('sts',f'0x{addr+2:04x}, r15'),('sts',f'0x{addr+1:04x}, r14'),
                                   ('sts',count+', r24')]
    for s,t in [*zip(seq,seq[1:]),(seq[3],publish)]:
        assert {v[0] for u in g if u[0]==t for v in g.pred[u]}=={s}
    bypass=g.subgraph(u for u in g if u[0]!=publish)
    assert not any(u[0]==reset for u in nx.descendants(bypass,root))
    hits={}
    for u in nx.topological_sort(g):
        hits[u]=int(u[0] in (reset,inc))+max((hits[v] for v in g.pred[u]),default=0)
    assert max(hits.values())==1


def prices(z,irq,pc,addr):
    import pwm_sample_state as pwm
    original=pwm.diagnostic
    samples=[]
    def event(z,p,g,root,ins,labels,cost,target):
        result=irq['event_costs'](z,p,g,root,ins,labels,cost,target)
        adc(g,root,ins,target,result,pc,addr)
        return result
    def diagnostic(z,p,g,root,ins,labels,cost,target):
        samples.append(b_once.inspect(g,root,ins,labels,cost,target,loc=pc))
        return original(z,p,g,root,ins,labels,cost,target)
    with patch.dict(irq['inventory'].__globals__,event_costs=event):
        q=irq['inventory'](z,w.BOARD,constant_pwm=True)
    broad=w.prices(q)
    assert broad[:2]==(1402,690)
    prereq=pwm.timer3_prerequisite(q[22])
    assert prereq['passed'] and prereq['unrestrictedBodyCycles']==1557
    with patch.object(pwm,'diagnostic',diagnostic):
        tight=irq['inventory'](z,w.BOARD,True,True,True,pwm_sample_state=True)
    sample=tight[22]['sampleStateDiagnostic']
    sample['timer3WrapPrerequisite']=prereq
    ci=json.loads(z.read('task0032/irq-cpu.json'))
    assert ci['testedMerge']==solo6_fg.BUILD
    assert json.loads(json.dumps(sample))==ci['boards'][w.BOARD]['22']['sampleStateDiagnostic']
    paths,=samples
    bodies=[max(t for word,t in paths.items() if word.count('W')==n) for n in range(3)]
    assert bodies==[853,982,1122] and max(bodies)==sample['originalGraph']['edgeCostBodyCycles']
    ordinary=w.ENTRY+max(t for word,t in paths.items() if 'P' not in word)
    assert ordinary==632
    return dict(paths=paths,heavy=w.ENTRY+max(bodies[:2]),ordinary=ordinary,coarse=broad[0],
                base=broad[1],tail=w.wrap.PREFIX,history=b_once.history())


def run(source,ref,arduino,native,report):
    data=solo6_fg.inputs(ref,arduino,native,report)
    _,(_,_,irq)=w.source_tools(source)
    with ZipFile(ref) as old,ZipFile(arduino) as z,ZipFile(native) as n:
        pc,a,b=solo6_fg.identify(old,z)
        vectors,q=x_topology.capture(irq,z,n)
        assert q[17]['admissionBoundaries']['entryToReturnWithoutAdmissionCycles']+w.ENTRY==306
        curves=timer(z,irq,vectors,pc)
        print('timer',list(map(max,curves)),file=sys.stderr,flush=True)
        result=prices(z,irq,pc,a.ram.translate(0x4cd,b.ram))
        return dict(sha=data['sha'],curves=curves,conditional=True,releaseProof=False,**result)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('SOURCE 3002.zip 3006.zip 1442.zip x_pair.json')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
