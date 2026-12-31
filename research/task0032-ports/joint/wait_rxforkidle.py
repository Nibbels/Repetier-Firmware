"""X44 #2995. Empty queue and the first warm-up of the 500 ms N238 burst."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkcut as split, wait_rxnext as n

w,batch,v=n.w,n.batch,n.v
PINS={'FORKCUT':'4d292e8816c38bd1e65571e871ccd0e3bc6bd2830a42ae02de38c8fd793b6a35',
      'FORKGRID':split.PINS['FORKGRID']}
STEPS={100001:32768,67232:32768,34463:34462}
FIRST,END=31147637,31247476


def state(row,raw):
    if (row['firstByte']!=FIRST or row['queue']!=[0,1,1,0] or row['z']!=[251,256,0,-5,-5]
            or row['plateau']['nominal']!=[6796,6796] or row['plateau']['level']!=-5
            or row['pending'] or row['lead'] or row['nextA'] is not None or not row['neutral']
            or row['mask']!=517 or not row['flags']&2 or row['top']!=3000 or row['fifo']
            or raw[0x672:0x674]!=bytes([15,15]) or raw[batch.RELAX] or raw[0xaa2]
            or raw[0x6e]!=5 or raw[0x4ff:0x503]!=bytes(4) or raw[0xa35:0xa39]!=bytes(4)):
        raise ValueError('Different idle, E, driver or correction state')
    assert split.retire(row,raw)==31148403
    return split.warmup(row,END)


def shape(count,rest):
    """First four published entries are waits. Head stays at slot one until retirement."""
    if (type(count) is not int or not 0<=count<=40 or type(rest) is not int or
            rest not in (0,67232,34463) or rest and count<3):
        raise ValueError('Different queue occupancy or continuation')
    if rest:
        return 'resume',STEPS[rest],rest-1-STEPS[rest]
    if not count:
        return 'idle',3000,0
    if count<=3:
        return 'retry',2000,0
    return 'retire',STEPS[100001],67232


def sample(img,raw,paths):
    """Run through the last instruction before RETI with fixed counter reads."""
    total=0
    highest={}
    for rest in (0,67232,34463):
        read=1+int(bool(rest))
        for count in range(3 if rest else 0,41):
            key,top,next_rest=shape(count,rest)
            retired=int(key=='retire')
            phases=[0,1840,1841,2872,2873,19000] if count in (0,1,3,4,40) else [0]
            for phase in phases:
                cpu=batch.Piece(img)
                cpu.mem[:]=raw[:8704]
                cpu.r[:]=raw[8704:]
                # No pending Timer1 compare, stale COMPA still latched and disabled.
                cpu.put(0x36,0)
                cpu.put(0x35,2)
                cpu.put(0x84,phase,2)
                cpu.put(0x88,32768 if rest else 3000,2)
                cpu.put(batch.WAIT,rest,4)
                cpu.put(batch.COUNT,count)
                cpu.put(batch.READ,read)
                cpu.put(batch.WRITE,(count+read)%40)
                for j in range(4):
                    addr=batch.QUEUE+65*(1+j)
                    for i,x in enumerate((7,1,3-j,0)):
                        cpu.put(addr+i,x)
                    cpu.put(addr+64,0)
                cpu.part(w.START[0],w.END[0])
                assert cpu.get(0x88,2)==max(top,phase+paths[key]['guard'])
                assert cpu.get(batch.WAIT,4)==next_rest
                assert not cpu.get(batch.FRONT,2) and cpu.get(batch.COUNT)==count-retired
                assert cpu.get(batch.READ)==read+retired and (0x31464 in cpu.steps)==bool(retired)
                assert cpu.get(0x6e,2)==517 and cpu.get(0x35)&2 and not cpu.get(0xa35,4)
                assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
                assert cpu.get(0x673)==15 and w.work.ARM not in cpu.steps
                ticks=cpu.cy+w.ADMIT+w.RETI
                assert ticks<=paths[key]['full']
                highest[key]=max(highest.get(key,0),ticks)
                total+=1
    return dict(cases=total,own=highest)


def measure(timer,key,op,cost):
    base=w.restrict(timer,w.BASE|w.READY,key)
    gates=v.ZERO|{0x31422:0x31424}  # Published warm-up flag 1 cannot be blocked.
    view=nx.subgraph_view(base,filter_edge=lambda u,z:gates.get(u[0],z[0])==z[0])
    graph=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in graph if not graph[u]}=={w.END}
    pcs={u[0] for u in graph}
    assert not {0x311e8,0x3127a,0x30fb0,0x30d6a,0x31472,0x31480,w.work.ARM}&pcs
    assert (0x31456 in pcs)==(key in ('retry','retire'))
    assert (0x31464 in pcs)==(key=='retire')
    assert not any(batch.marker.writes(op,pcs,a) for a in (0x6e,0xa35,0xa36,0xa37,0xa38))
    # No OUT can restore I=1. The sole restore is the stacked ISR SREG.
    assert {p for p in pcs if op(p)[0]=='out' and op(p)[1].startswith('0x3f,')}=={0xe69c}
    order=list(nx.topological_sort(graph))
    possible=set()
    on={}
    for u in order:
        if any(on[p] and op(p[0])[0]!='sei' for p in graph.pred[u]):
            possible.add(u)
        name=op(u[0])[0]
        on[u]=name=='sei' or (name!='cli' and any(on[p] for p in graph.pred[u]))
    assert possible==w.guaranteed(graph,order,op)
    row=w.curves(graph,op,cost)
    assert row['minimum']==len(possible)
    def mandatory(p):
        node,=(u for u in graph if u[0]==p)
        assert not nx.has_path(nx.restricted_view(graph,[node],[]),w.START,w.END)
        return node
    temporary=mandatory(0xe792)
    probe=mandatory(0xe8fa if key=='retry' else 0xe83c)
    prefix=nx.ancestors(graph,temporary)|{temporary}
    tail=nx.descendants(graph,probe)|{probe}
    assert not possible&(prefix|tail)
    head=w.ADMIT+nx.dag_longest_path_length(graph.subgraph(prefix))+2
    after=nx.dag_longest_path_length(graph.subgraph(tail))+w.RETI
    return dict(**row,head=head,afterProbe=after,guard=160 if key=='retry' else 128)


def linked(root,archive,sources,raw):
    split.x.anchors(sources)
    files=w.job.sense.sources(sources)
    w.profile(files)
    order=partial(w.job.mesh.ordered,files)
    order('Motion.h','FLAG_WARMUP = 1;', 'FLAG_BLOCKED = 128;', 'FLAG_JOIN_GRID = 64;')
    order('MotionPlanner.cpp','void MotionPlanner::updateLookahead(',
          'tail.queueTaskId()==QueueTask::None && !tail.isWarmUp()', '&& !tail.isBlocked()')
    order('MoveQueue.cpp','bool MoveQueue::storeRepeat()', 'if (a.flags || b.flags ||',
          'FLAG_WARMUP|FLAG_QUEUE_TASK|FLAG_ABORT_AT_ENDSTOPS|FLAG_BLOCKED',
          'if ((a.flags & FLAG_QUEUE_TASK) || !(a.joinFlags & FLAG_JOIN_GRID)) break;')
    w.job.sense.writes(files)
    w.job.sense.anchors(files)
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c=w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op=partial(w.fault.dms.axes.op,ins)
    cost=partial(edge_cycles,ins,irq['cost'],irq['target'])
    build=w.fault.builds.inspect(archive)
    code=build.flash[:build.text_size]
    img=batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    w.anchors(ins)
    batch.anchors(ins)
    v.settled.anchors(ins)
    v.entry.anchors(ins,irq)
    n.anchors(ins)
    w.wake(ins,img)
    assert [op(p) for p in (0xe5be,0xe5c0,0xe69a,0xe69c)]==[
        ('in','r0, 0x3f'),('push','r0'),('pop','r0'),('out','0x3f, r0')]
    assert [op(p) for p in (0xe78a,0xe78c,0xe78e,0xe792)]==[
        ('ldi','r24, 0x48'),('ldi','r25, 0xee'),('sts','0x0089, r25'),('sts','0x0088, r24')]
    graph=(None,g,r,c)
    batch.dispatch(code,img,ins,graph)
    batch.idle(graph,img,ins)
    published=batch.publish(img)
    assert published==440 and batch.timer(code,ins,irq)['prefix']==1943
    timer,_=w.work.phase.irq_graph(code,17)
    assert v.ZERO.items()<={(a[0],b[0]) for a,b in timer.edges}
    paths={key:measure(timer,key,op,cost) for key in w.CASES}
    return dict(paths=paths,published=published,samples=sample(img,raw,paths))


def compare(paths,foreign,foreground):
    """Induction up to the burst horizon. Any single admissible nested job costs
    at most foreign clocks. The highest-priority timer has no predecessor still
    in flight after this check. Count the residual job before entry separately.
    """
    if set(paths)!=set(w.CASES) or min(foreign,foreground)<1:
        raise ValueError('Missing timer class or nonpositive price')
    lag=foreign+foreground+6
    result={}
    for key,p in paths.items():
        limit=2000 if key=='retry' else 3000 if key=='idle' else 32768
        latest=lag+p['full']+p['minimum']*foreign
        if (lag+p['head']>=2000 or p['afterProbe']>=p['guard'] or
                latest+p['guard']>=61000 or limit==32768 and latest+p['guard']>=32768):
            raise ValueError('Temporary TOP, clamp or RETI not separated')
        result[key]=[limit,latest]
    assert split.x.chunks()==[32769,32769,34463]
    return dict(lag=lag,periods=result)


def run(root,archive,sources,directory,*reports):
    cuts,clock=split.rank.prior.load(PINS,reports)
    assert len(reports)==2
    row=cuts['cuts']['500']
    raw=(directory/f"500-{row['at']}").read_bytes()
    split.boot.checked(500,json.loads((directory/'500.json').read_text()),raw)
    bound=state(row,raw)
    assert cuts['warmup']==bound and bound['margin']==928
    group=clock['branches']['500']['windows'][0]
    assert group[:4]==[238,244,FIRST,END-split.x.TAIL]
    b,o=split.grid.calendar(row['at'],END)
    assert max(fee for _,_,fee in b+o)==group[4]==495
    info=linked(root,archive,sources,raw)
    # Permit the larger pre-feature foreground bound for this part.
    timing=compare(info['paths'],495,249)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,compa=False,activeOnReturn=False,first=FIRST,through=END,
                warmup=bound,compare=timing,**info)


if __name__=='__main__':
    print('WAIT_RXFORKIDLE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
