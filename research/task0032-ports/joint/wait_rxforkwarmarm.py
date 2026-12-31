"""X44 #2995. Price the first activation from the empty N238 queue without dating it."""
from functools import partial
from itertools import product
from math import isqrt
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwakesuccess as arm, wait_rxforkidlewait as prior
from joint import wait_rxfirstscale as scale, wait_rxmove as move

idle,w,z=prior.idle,arm.w,arm.z
B=move.size.BASE+5*65


def period(slot):
    """No entry energy. The reserve may change without narrowing the first step."""
    if (len(slot)!=65 or slot[:4]!=bytes.fromhex('8d00009f') or slot[64] or
            struct.unpack_from('<IIII',slot,4)!=(31,0,0,4) or
            struct.unpack_from('<IHHHHI',slot,48)!=(228570,3037,0,0,147,31)):
        raise ValueError('Different first published segment')
    drop=2*228570
    assert 3037**2>drop and 1+(3037**2-1)//drop==21<31
    assert isqrt(drop)==676 and 31999999//676+1==47338
    return 47338


def planner(img,raw,cost):
    """Evaluate G1 with the N238 planner inputs, through all possible clock samples."""
    eq=move.eq
    packet=move.p.gap.PACKETS[238-15]
    assert packet==prior.quiet.job()[(238-15)*22:(239-15)*22]
    scale.fields(raw[:8704])
    assert img.addr('__bss_end')==0x17d5 and B==3496
    now=int.from_bytes(raw[0x4a9:0x4ad],'little')
    start=int.from_bytes(raw[0x4c0:0x4c4],'little')
    assert now-start==495 and now+64-start<=1000
    profiles=set()
    seen=set()
    for slot,ms in product(range(2),range(now,now+65)):
        cmd=move.p.Q+45*slot
        fields={cmd+k:b for k,b in move.p.fields(packet).items()}
        inputs=dict(enumerate(raw[:0x17d5]))|fields|dict(enumerate(ms.to_bytes(4,'little'),0x4a9))
        cpu=eq.Trace(img)
        # No foreground refill, secondary producer or queue mutation before publishWarmup.
        cpu.part(eq.EXEC,eq.PUBLISH,cmd,inputs)
        seen.update(cpu.seen-set(fields))
        assert not {0x168d,0x168e,0x168f}&cpu.written
        assert [p for p,t in cpu.trace if p in (0x8b58,0x17056,eq.PUBLISH)]==[0x8b58,eq.PUBLISH]
        assert cpu.get(0x168e)==1 and not cpu.get(0x168f)
        for (u,s),(v,t) in zip(cpu.trace,cpu.trace[1:]):
            assert cost((u,),(v,))==t-s
        profiles.add(bytes(cpu.mem[B:B+65]))
    prepared,=profiles
    assert prepared[:4]==bytes.fromhex('0800009f')
    # A linked witness for the join fields after warm-up publication. No successor exists yet.
    cpu=eq.Trace(img)
    cpu.part(eq.EXEC,move.size.PUBLISH,cmd,inputs)
    published=bytes(cpu.mem[B:B+65])
    assert published[1:54]==prepared[1:54] and published[58:]==prepared[58:]
    assert cpu.mem[0x168d:0x1690]==bytes((1,5,4))
    return published,seen,dict(cases=130,inputs=len(seen),age=[495,559],top=period(published))


def inputs(ins,op,g,r,c,code,graph,live,raw):
    """Direct preflight writers. The active caller at the cut is in the allowed prefix."""
    eq=move.eq
    eq.anchors(ins)
    move.anchors(ins)
    f=prior.quiet.front
    skip=f.ack.NORMAL|f.MOTION|f.HOT|f.PAUSE|f.FAILURE|{0x342ee,0x16688,0x166c6,0x9e6a,0x7132,0x364c2}
    fg=f.ack.paths((ins,g|{0x9f64:{0x9f6e}},r,c),{f.d.HEAD},skip)
    assert 0xf162 in fg and eq.EXEC not in fg and r[eq.EXEC]=={0x364c2}
    irq={u[0] for u in w.restrict(graph,w.BASE|w.READY,'idle')}
    for vector in (22,23,25,26):
        irq.update(prior.quiet.stop.tick.phase.timer.raw.audit(code,vector)[1])
    def writes(pcs):
        return {p:int(op(p)[1].split(',')[0],16) for p in pcs if op(p)[0]=='sts'
                and int(op(p)[1].split(',')[0],16) in live|{0x5c}}
    assert writes(fg)=={0x1607c:0x6cc,0x2223a:0x856}
    assert writes(irq)=={0xec08:0xa39,0x2223a:0x856,**{0xa6da+4*i:0x4a9+i for i in range(4)}}
    assert not any(op(p)[0]=='out' and op(p)[1].startswith('0x3c,') for p in fg|irq)
    assert set.union(*(live&targets for targets in w.batch.marker.objects.expected().values()))=={0xa45,0x856}
    assert [raw[k] for k in (0x6cc,0x856,0xa39,0xa45,0x20e)]==[1,0,0,0,255]
    assert int.from_bytes(raw[0x428:0x42c],'little',signed=True)==-2147483648
    assert op(0xa6d0)==('adiw','r24, 0x01') and op(0xa704)==('adiw','r24, 0x02')
    # With no direct move the state is zero. stopDirectMove skips the only store.
    assert [op(i) for i in (0x2222c,0x22230,0x22232,0x22234,0x22236,0x22240,0x22242,
                            0x22244,0x22246,0x22254,0x22256,0x22258,0x2223e)]==[
        ('lds','r24, 0x0856'),('ldi','r25, 0xff'),('add','r25, r24'),('cpi','r25, 0x03'),
        ('brcc','.+8'),('ldi','r25, 0xfa'),('add','r25, r24'),('cpi','r25, 0x02'),
        ('brcc','.+12'),('subi','r24, 0x04'),('cpi','r24, 0x02'),('brcc','.-28'),('ret','')]


def expand(g,cuts):
    """Four bounded arithmetic loops as in the cold activation, with a different caller."""
    limits={}
    for part in nx.strongly_connected_components(g):
        if len(part)<2:
            continue
        edge,=((u,v) for u in part for v in g[u] if (u[0],v[0]) in cuts)
        n=cuts[edge[0][0],edge[1][0]]['backedgeBudget']
        limits.update(dict.fromkeys(part,(edge,n)))
    assert sorted((a[0],n) for (a,b),n in set(limits.values()))==[
        (0xddf8,14),(0x2cd1c,9),(0x3c2a8,32),(0x3c2a8,32)]
    out=nx.DiGraph()
    def node(u,i):
        return u+(i,) if i else u
    for u,v in g.edges:
        edge,n=limits.get(u,(None,0))
        for i in range(n+1):
            j=i+int(edge==(u,v)) if edge and limits.get(v)==limits[u] else 0
            if j<=n:
                out.add_edge(node(u,i),node(v,j))
    keep=(nx.descendants(out,w.START)|{w.START})&(nx.ancestors(out,w.END)|{w.END})
    dag=out.subgraph(keep).copy()
    assert nx.is_directed_acyclic_graph(dag) and len(dag)==3312
    return dag


def activation(graph,cuts,op,cost):
    # Retain no successor, blocked successor, ready successor, repeat and grid.
    # Both the delta and the remaining length exceed the horizon (31 > 21).
    gates={a:b for a,b in arm.RULES.items() if a not in (0x31580,0x315de,0x315e2,0x315fa)}
    gates.update({0x3176e:0x3179a,0x317be:0x317c2})
    ready={a:b for a,b in arm.FIRST.items() if not 0x30ce6<=a<=0x30d76}|arm.NEXT
    def keep(u,v):
        labels={p[0] for p in u[1]}
        more=ready if 0x31478 in labels else arm.NEXT if 0x315f6 in labels else {}
        return gates.get(u[0],v[0])==more.get(u[0],v[0])==v[0]
    view=nx.subgraph_view(graph,filter_edge=keep)
    sub=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in sub if not sub[u]}=={w.END}
    g=expand(sub,cuts)
    pcs={u[0] for u in g}
    assert {0x315fe,0x3171a,0x3172e,0x3179a,0x317c2}<=pcs
    assert not {0x31426,0x30d38,0x2ee72,0x2d65e,0x246cc,0x2cbaa,0x2aad0,
                0x311e8,0x3127a,0x2c84c,0x2c954,0x316fe,0x317c0,0x31770,w.work.ARM}&pcs
    def one(pc):
        u,=(u for u in g if u[0]==pc)
        assert not nx.has_path(nx.restricted_view(g,[u],[]),w.START,w.END)
        return u
    for pc in (0x31480,0x30c8a,0x2ceb2,0x3154e,0x2cc84,0x2cea0,0x2ce3a,0xe854):
        one(pc)
    # A ready motor returns before millis() and its saved SREG.
    with patch.object(arm,'RESTORE',{p:v for p,v in arm.RESTORE.items() if p!=0x8b68}):
        low,up=arm.windows(g,op)
    with patch.object(w,'guaranteed',return_value=low):
        curve=w.curves(g,op,cost)
    head,probe,last=one(0xe792),one(0xe83c),one(0xe802)
    prefix=nx.ancestors(g,head)|{head}
    tail=nx.descendants(g,probe)|{probe}
    assert not prefix&up and last in low and not nx.descendants(g,last)&up
    return g,dict(**curve,head=w.ADMIT+nx.dag_longest_path_length(g.subgraph(prefix))+2,
                  afterProbe=nx.dag_longest_path_length(g.subgraph(tail))+w.RETI)


def samples(img,g,cost,raw,slot):
    """Check linked edges and the settled ledgers, with or without a usable successor."""
    trials=0
    for repeat,grid,end,following in product((0,32),(0,64),(0,2947,3037),(0,1,2)):
        cpu=arm.f.Fresh(img,q=0,direction=1)
        cpu.mem[:]=raw[:8704]
        cpu.r[:]=raw[8704:]
        cpu.mem[B:B+130]=2*slot
        size=1+int(bool(following))
        for addr,val,n in ((0x88,34462,2),(0x36,0,1),(0x35,2,1),
                (0x168d,5,1),(0x168e,5+size,1),(0x168f,size,1),
                (B,0x8d|grid|2*bool(end),1),(B+1,repeat,1),(B+40,end**2,4),(B+56,end,2),
                (B+65,0x8f,1),(B+66,128*int(following==2),1),(B+65+54,end,2)):
            cpu.put(addr,val,n)
        cpu.vector(17)
        assert cpu.get(0x88,2)==47338 and cpu.get(0x168b,2)==B and cpu.get(0x168f)==size
        assert cpu.get(0x6a3,4)==457140 and cpu.get(0x6a7,4)==21 and cpu.get(0x6ab,2)==676
        assert not cpu.get(0x78c,2) and cpu.get(B+60,4)==31 and not cpu.edges
        assert not cpu.get(0x4ff,4) and not cpu.get(0xa35,4) and cpu.get(0x6e,2)==517
        assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
        here=w.START
        assert cpu.trace[1][:2]==(here[0],w.ADMIT)
        for (_,t,_),(pc,finish,_) in zip(cpu.trace[1:],cpu.trace[2:]):
            if pc==arm.f.a.hand.RETURN:
                assert here==w.END and finish-t==w.RETI
            else:
                nxt,=(u for u in g[here] if u[0]==pc)
                assert finish-t==cost(here,nxt)
                here=nxt
        trials+=1
    return trials


def linked(root,archive,raw):
    files=w.job.sense.sources(root)
    order=partial(w.job.mesh.ordered,files)
    scale.source(files)
    order('Motion.cpp','const bool warmup = !queue.count()', 'const uint8_t occupancy = warmup',
          'MotionPlanner::prepareCheckedMove(', 'if (warmup) PrintLine::publishWarmup();',
          'MotionPlanner::updateLookahead(queue);','MotionPlanner::recordSupply(*p);','queue.publish(true)')
    order('StepExecutor.cpp','const bool repeat=', 'if (total>=clock.steps) bound=ceiling;',
          'if (n>=clock.steps) return brake ? 0 : bound;', 'stepClocks[FOR_QUEUE].ticks=0;',
          'return initializeQueuedEnergy(move,0);','updateAdvanceSteps(move,entry);',
          'clock.steps=(ceiling-1)/(acceleration<<1)+1;','queuedExitEnergy=reserveQueuedExit(move);',
          'const uint32_t delay=armQueuedEnergy(move);','uint32_t(move.stepsRemaining)>clock.steps',
          'end=next<targetEnergy ? next : targetEnergy;','queuedFloorRoot(end);')
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c=w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op=partial(w.fault.dms.axes.op,ins)
    def cost(u,v):
        return edge_cycles(ins,irq['cost'],irq['target'],u[:2],v[:2])
    build=w.fault.builds.inspect(archive)
    code=build.flash[:build.text_size]
    img=w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    z.anchors(ins)
    arm.anchors(ins)
    scale.anchors(ins)
    assert op(0x3176e)==('brcc','.+42') and op(0x317be)==('brcc','.+2')
    fg=prior.quiet.routes(ins,irq,g,r,c,code)
    graph,_=w.work.phase.irq_graph(code,17)
    paths,active=activation(graph,w.work.witnesses(archive),op,cost)
    h=z.restrict(graph,'blocked')
    blocked=z.measure(h,op,cost,'blocked')
    probe,=(u for u in h if u[0]==0xe8fa)
    blocked['afterProbe']=nx.dag_longest_path_length(h.subgraph(nx.descendants(h,probe)|{probe}))+w.RETI
    slot,live,profile=planner(img,raw,cost)
    inputs(ins,op,g,r,c,code,graph,live,raw)
    return dict(activate=active,blocked=blocked,planner=profile,foreground=fg,
                samples=samples(img,paths,cost,raw,slot))
