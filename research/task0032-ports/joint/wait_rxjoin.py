"""X44 #2995. N15 X1402 reaches N16 at reserved rate 987 and arms Advance."""
from math import isqrt
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbrakelate as l

b,c,x,s,w,p=l.b,l.c,l.x,l.b.s,l.w,l.p
N16=bytes.fromhex('cf00009f1f00000000000000000000000300000088719f4188719f410000000000000000135b863fc9bc8c001843d100da7c0300dd0bdb03dd0b93001f00000000')
N17=bytes.fromhex('cf00009f1e0000000000000000000000040000002a9bb2412a9bb2410000000000000000295ccf3f6499b000cc3cd800da7c03004a0ddc0b4a0d98001e00000000')


def previous(mem,regs):
    """Optional check against the already captured X986 dispatcher."""
    from joint import wait_rxlatercuts as prior
    t=3195133
    meta=(prior.v.C+t,0x36304,prior.cut.wake.state.move.eq.SP,36,816,0,3)
    at=prior.sample(meta,mem,regs)
    assert at['steps']==986 and at['remaining']==416
    return motion(mem[s.B+65:s.B+130],mem[s.B+130:s.B+195])


def gates(kind):
    if kind not in ('old','new'):
        raise ValueError('Expected OCIE0A start with old or new target')
    return x.gates(False,True)|s.NEXT|{
        0x2d98a:0x2d98e,0x2d99e:0x2d9a0,0x30ede:0x30ee0,0x2dc10:0x2dc14,
        0x2cfc2:0x2cfc4,0x2d078:0x2d0dc,0x2d0e6:0x2d0e8,0x2d0f6:0x2d0fa,
        0x30dd4:0x30dd6,0x30ddc:0x30dde,0x30de4:0x30de6,0x30df6:0x30df8,
        0x30e02:0x30e06,0x30e08:0x30e0c,0x30e0e:0x30e12,0x30e14:0x30e18,
        0x30e1a:0x30e1e,0x30e22:0x30e24,0x30e34:0x30e36,0x30e3e:0x30e40,
        0x30e48:0x30e4e,0x2d102:0x2d112,0x2d116:0x2d11a,
        0x31362:0x31366,0x3136a:0x3136e,0x31370:0x31372,0x31396:0x3139e,
        0x313a4:0x313a6,0x313a8:0x313aa,0x2d122:0x2d124,0x2d12e:0x2d132,
        0x2d140:0x2d144,0x2d148:0x2d14a,0x2d14e:0x2d1c6,0x2d180:0x2d18c,
        0x2c97c:0x2c97e,0x2845c:0x2845e,0x2ca28:0x2ca2a,0x20a44:0x20a46,
        0x2c80c:0x2c85c,0x1ee36:0x1edf6,0x2c872:0x2c876,0x3132a:0x3132e,
        0x31330:0x31334,0x31338:0x3133a,0x3133e:0x31340,0x2d1b8:0x2d1ba,
        0x312f0:0x312f2,0x312fe:0x31312,0x2ee86:0x2ee88,0x2eea8:0x2eeaa,
        0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind=='old' else 0x2ee1c,0x2ee36:0x2ee68,
        0x2cf06:0x2cf22,0x2cf26:0x2cf28,0x2cf44:0x2cf46,0x2cfa0:0x2cfa2,
        0x31580:0x31582,0x31586:0x315b4,0x315bc:0x315be,0x315c0:0x315c4,
        0x315ce:0x315d2,0x315de:0x315e2,0x315e2:0x315e4,0x315f0:0x315f2,
        0x315f8:0x315fa,0x315fa:0x315fc,0x31726:0x31728,0x317be:0x317c2,
        0x317c2:0x317c6,0x2ccf6:0x2ccf8,0x2cd08:0x2cd28,0x2cdb2:0x2cde2,
        0x2ca5a:0x2ca5c,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb4e,0xddb8:0xddca}


def expand(g,cuts):
    limits={}
    for part in nx.strongly_connected_components(g):
        if len(part)<2:
            continue
        edge,=((u,v) for u in part for v in g[u] if (u[0],v[0]) in cuts)
        budget=cuts[edge[0][0],edge[1][0]]['backedgeBudget']
        for u in part:
            limits[u]=edge,budget
    assert {(a[0],n) for (a,z),n in limits.values()}=={(0xddf8,14),(0x2cb58,4),(0x3c2a8,32)}
    out=nx.DiGraph()
    todo=[(w.START,0)]
    def at(u,i):
        return u+(i,) if i else u
    while todo:
        u,i=todo.pop()
        edge,n=limits.get(u,(None,0))
        for v in g[u]:
            j=i+int(edge==(u,v)) if edge and limits.get(v)==limits[u] else 0
            if j<=n:
                if at(v,j) not in out:
                    todo.append((v,j))
                out.add_edge(at(u,i),at(v,j))
    assert nx.is_directed_acyclic_graph(out)
    return out.subgraph(nx.ancestors(out,w.END)|{w.END}).copy()


def restrict(graph,kind,cuts):
    rules=gates(kind)
    view=nx.subgraph_view(graph,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in h if not h[u]}=={w.END}
    g=expand(h,cuts)
    points={u[0] for u in g}
    assert not points&{0x2d450,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                       0x2d236,0x2ca5e,0xd2c0,0x2cbaa,0x2aad0,0x2c84c,0x2c954}
    assert (0x2ee6a in points)==(kind=='new')
    for pc in (0x2d65e,0x2d694,0x2d960,0x2dc04,0x2cfa6,0x28454,0x2d1ac,0x2c7cc,
               0x2ceb2,0x2ee12,0x2ee72,0x3131c,0x3154e,0x2cc84,0x2cea0,0x2ce3a,0xe8f4):
        p.one(g,pc)
    for pc in (0x30dca,0x31354):
        assert len([u for u in g if u[0]==pc])==2
    return g


def measure(g,op,cost,kind):
    restore=s.RESTORE.copy()
    del restore[0x8b68]
    restore[0x30f04]=(0x30efc,28,True)
    with patch.object(s,'RESTORE',restore):
        low,up=s.windows(g,op)
    with patch.object(w,'guaranteed',return_value=low):
        curve=w.curves(g,op,cost)
    nx.set_edge_attributes(g,{(u,z):int(z in up) for u,z in g.edges},'admissions')
    slots=nx.dag_longest_path_length(g,weight='admissions')
    def span(u,v):
        area=(nx.descendants(g,u)|{u})&(nx.ancestors(g,v)|{v})
        return (nx.shortest_path_length(g,u,v,weight='weight'),
                nx.dag_longest_path_length(g.subgraph(area)))
    def stamp(pc,extra=0):
        return [w.ADMIT+n+extra for n in span(w.START,p.one(g,pc))]
    def after(pc,extra=0):
        return span(p.one(g,pc),w.END)[1]+w.RETI-extra
    sample,arm,opening,last=(p.one(g,pc) for pc in (0x2ee12,0x2ee72,0x3131c,0xe802))
    later=nx.descendants(g,arm)
    # No later direct access to pending, lead, E direction, clock or TIMSK0.
    # The second motor readiness check touches only the inhibition mask.
    e_fields=set(range(0xa35,0xa46))|{0x6e}
    assert {(u[0],int(arg.split(', ')[name=='lds'],16)) for u in later
            for name,arg in [op(u[0])] if name in ('lds','sts')
            if int(arg.split(', ')[name=='lds'],16) in e_fields}=={(0x313ba,0xa45),(0x313c0,0xa45)}
    d=9 if kind=='old' else 27
    assert span(sample,arm)==(d-2,d-2)
    assert opening in low and not up&nx.descendants(g,sample)&nx.ancestors(g,opening)
    assert last in low and not up&nx.descendants(g,last)
    return dict(**curve,slots=slots,head=stamp(0xe792,2)[1],x=stamp(0x2d65e),anchor=stamp(0x2d694),
                last=stamp(0xe802)[1],probe=stamp(0xe83c)[1],write=stamp(0xe854,2)[1],
                sample=stamp(0x2ee12),read=stamp(0x2ee12,1),arm=stamp(0x2ee72,2),
                firstOpen=stamp(0x3131c),toOpen=[n-2 for n in span(arm,opening)],
                afterSample=after(0x2ee12),afterArm=after(0x2ee72,2),afterAnchor=after(0x2d694),
                afterProbe=after(0xe83c),afterWrite=after(0xe854,2))


def motion(n16=N16,n17=N17):
    if n16!=N16 or n17!=N17:
        raise ValueError('Expected the N16 and N17 slots of the braking profile')
    assert l.LAST==1401 and c.tail_period(1401,987)==14659 and s.B==0x1177
    assert len(n16)==len(n17)==65 and n16[:4]==n17[:4]==bytes.fromhex('cf00009f')
    assert struct.unpack_from('<IIII',n16,4)==(31,0,0,3)
    assert struct.unpack_from('<IHHHHIB',n16,48)==(228570,3037,987,3037,147,31,0)
    assert struct.unpack_from('<IHHHHIB',n17,48)==(228570,3402,3036,3402,152,30,0)
    assert divmod(147*987,65536)==(2,14017)
    assert (3037**2-1)//l.D+1==21 and int.from_bytes(n16[40:44],'little')==3037**2
    energy=987**2+l.D
    assert energy==1431309<3037**2 and isqrt(energy)==1196
    assert 31999999//(987+1196)+1==14659
    return dict(last=1402,x=30,entry=987,energy=energy,rate=1196,delay=14659,
                reserved=3037**2,lead=2,remaining=31)


def anchors(op):
    for pc,row in {
        0x2d99e:('brlt','.+2'),0x2dc30:('jmp','0x2cfa6'),0x2d0fa:('call','0x30dca'),
        0x2d14e:('brcc','.+118'),0x2d190:('call','0x2c970'),0x2d1b0:('call','0x2c7cc'),
        0x2d042:('call','0x2ceb2'),0x2ceea:('call','0x312a8'),0x31314:('call','0x2ee78'),
        0x31318:('sei',''),0x315ea:('call','0x30dca'),0x317be:('brcc','.+2'),
        0x2cd08:('breq','.+30'),0x2cdb2:('brcc','.+46'),0x2cb4c:('brcc','.+46')
    }.items():
        assert op(pc)==row,(hex(pc),op(pc))


def source(files):
    def order(name,*items):
        w.job.mesh.ordered(files,name,*items)
    order('PreparedQueuedProfile.h','inline uint16_t continuationRate(',
          'if(previousActual>=previousNominal)return nextNominal;')
    order('StepExecutor.cpp','const uint32_t lead = uint32_t(speed) * uint16_t(move.stepProfile.advanceL);',
          'Printer::extrusionOutput.trackLead(lead);','if (!grid) return uint32_t(exit)*exit;',
          'if (n>=clock.steps) return brake ? 0 : bound;',
          'uint32_t StepExecutor::finishQueuedSegment(', 'auto* next=readyQueuedSuccessor();',
          'entry=PreparedQueuedProfile::continuationRate(', 'finishMove(move,true);',
          'PrintLine::queue.activateFront();','initializeQueuedPath(*next);',
          'return initializeQueuedEnergy(*next,entry)+anchor;',
          'if (pendingNominalExtrusion()) return 1000;', 'return finishQueuedSegment(*move,directAnchor);')


def seed(img,i,distance,offset,n):
    cpu=c.seed(img,(987,0,*x.CASES[i][2:]),distance,offset,913)
    cpu.mem[s.B+65:s.B+195]=N16+N17
    for a,v,z in ((0x88,16384,2),(0x221,14659,4),(0x694,4,4),
            (0x6a3,987**2,4),(0x6ab,987,2),(0x78c,1196,2),(0x78f,1,1),
            (0xa46,31,4),(0xa4e,31,4),(s.B+60,1,4),(0x168f,n,1),(0x168e,(20+n)%40,1),
            (0x428,(-2147483648,256,1)[i],4),(0x438,i,1),(0x43c,i+1,1)):
        cpu.put(a,v,z)
    assert cpu.get(0x792,4)==987**2 and cpu.state()==(0,0,0,0,1,0,5)
    return cpu


def trial(img,groups,cost,i,distance,offset,n):
    cpu=seed(img,i,distance,offset,n)
    cpu.vector(17)
    g,curve=groups['old' if distance<2 else 'new']
    p.verify(cpu,g,curve,cost)
    pc={a:t for a,t,_ in cpu.trace}
    target=offset+pc[0x2d694]+1+14659
    assert cpu.get(0x88,2)==target and not cpu.get(0x4ff,4)
    assert cpu.get(0x168b,2)==s.B+65 and cpu.get(0x168d)==21 and cpu.get(0x168f)==n-1
    assert cpu.mem[s.B+65:s.B+195]==N16+N17 and not cpu.get(s.B+60,4)
    assert cpu.get(0x78c,2)==987 and cpu.get(0x792,4)==3037**2 and not cpu.get(0x78f)
    assert cpu.get(0x221,4)==14659 and cpu.get(0x6a7,4)==21
    assert cpu.get(0x6a3,4)==1431309 and cpu.get(0x6ab,2)==1196
    assert cpu.get(0x688,4)==15 and not cpu.get(0x694,4) and cpu.get(0x798,4)==31
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==30 and not cpu.get(0x31)&2
    assert [edge[:2] for edge in cpu.edges]==[('X',1),('X',0)]
    assert cpu.get(0x47)==(255+min(distance,2))%256 and cpu.samples==[pc[0x2ee12]+1]
    assert pc[0x2ee72]+2-pc[0x2ee12]==(9 if distance<2 else 27)
    assert pc[0x3131c]-pc[0x2ee72]-2==8 and cpu.state()==(2,2,0,0,1,0,7)
    for job,steps,mask in [('pulse',1,7),('pulse',0,7),('off',0,5)]:
        cpu.vector(21)
        assert cpu.cy-2==c.e.A[job][2] and cpu.state()==(steps,2,0,0,1,0,mask)
    assert [edge[:2] for edge in cpu.edges[2:]]==[('E0',1),('E0',0)]*2


def linked(root,archive,sources):
    img,graph,cuts,op,cost=b.prepare(root,archive,sources)
    source(w.job.sense.sources(sources))
    anchors(op)
    groups={}
    for kind in ('old','new'):
        g=restrict(graph,kind,cuts)
        groups[kind]=g,measure(g,op,cost,kind)
    for distance in range(256):
        trial(img,groups,cost,distance%3,distance,1400*(distance%2),3+distance%38)
    return {k:curve for k,(_,curve) in groups.items()}


def run(root,archive,sources):
    return dict(build=2995,motion=motion(),paths=linked(root,archive,sources),
                cases=256,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    args=[Path(s).resolve() for s in sys.argv[1:]]
    if len(args)==5:
        mem,regs=args[3:]
        if previous(mem.read_bytes(),regs.read_bytes())!=motion():
            raise ValueError('Different N16 continuation')
        args=args[:3]
    print('WAIT_RXJOIN',json.dumps(run(*args),sort_keys=True))

