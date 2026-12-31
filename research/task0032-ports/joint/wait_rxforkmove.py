"""X44 #2995. Moving Timer1 windows after the zero, 200 and 275 ms pauses."""
import json
from math import isqrt
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkcut as cut, wait_rxfullx as full

h,turn,fork=full.h,full.turn,cut.x
PINS={'FORKX':cut.PINS['FORKX'],
      'FORKCUT':'4d292e8816c38bd1e65571e871ccd0e3bc6bd2830a42ae02de38c8fd793b6a35'}
D=457140
JOINS={0:6797,200:7741,275:8107}
SCHEDULE={0:(6793,6798),200:(7734,7761),275:(8087,8112)}
POS=(7742,7749,7757,8093,8100)


def name(k,d):
    if type(k) is not int or type(d) is not int or not 0<=d<256:
        raise ValueError('Expected step and unsigned OCR0A distance')
    suffix='Old' if d<2 else 'New'
    if k==6797:
        return 'join'
    if k==7741:
        return 'roundJoin'
    if k in POS:
        return ('positive' if k==8093 else 'subtract' if k==8100 else 'keep')+suffix
    if k==8107:
        return 'turn'+suffix
    if k==8108:
        return 'cancel'
    if 7734<=k<7741:
        return 'plain'
    if 6793<=k<6797 or 7741<k<7761:
        return 'round'
    if 8087<=k<8112:
        return 'fall' if k<8089 else 'down'
    raise ValueError('Different Timer1 step')


def energy(k):
    if type(k) is not int:
        raise ValueError('Expected integer index')
    if 6792<=k<=6798 or 7733<=k<=7761:
        return 6080**2
    if 8086<=k<=8112:
        return min(6080**2,(61+8107-k)*D)
    raise ValueError('Different energy index')


def period(k):
    return 31999999//(isqrt(energy(k))+isqrt(energy(k+1)))+1


def slot(n):
    return 0xc63+65*((n+5)%40)


def geometry(ms,row,raw):
    """Ring descriptors are pinned by FORKX. Validate the consumed fields too."""
    first,stop=SCHEDULE[ms]
    head=row['n']
    xs=fork.job.moves()
    lines=[]
    for i,field in enumerate(('descriptorNow','successor','following')):
        n=head+i
        part=raw[slot(n):slot(n)+65]
        if part.hex()!=row[field]:
            raise ValueError('Different queue image')
        packet=fork.line(ms,n)
        begin,end=(v+1372 for v in xs[packet-15:packet-13])
        dx,dy,dz,de=struct.unpack_from('<IIII',part,4)
        limit,_,half,vmax,start,exit_rate,advance,left,task=struct.unpack_from('<IIIHHHHIB',part,40)
        assert dx==end-begin and dx in (30,31) and not dy and not dz and de in (3,4)
        assert part[1:4]==bytes((96 if n==221 else 0,0,159))
        assert start==3703+dx%2 and vmax==6080 and half==D//2 and not task
        assert left==(end-first+1 if not i else dx) and advance==(147 if dx==31 else 152)
        if n==235:
            # Successor of 234, ready and allowed to end at rest. Its
            # non-grid lookahead union is not a published reserve.
            assert part[0]==141 and exit_rate==0
        else:
            assert part[0]==207 and exit_rate==start
            assert limit=={233:61*D,234:30*D}.get(n,6080**2)
        lines.append(dict(n=n,start=begin+1,last=end,dx=dx,de=de,advance=advance))
    a,b,c=lines
    assert a['last']==JOINS[ms]==b['start']-1 and stop<=b['last'] and b['last']==c['start']-1
    assert row['queue']==[slot(head),(head+5)%40,(head+5+row['queue'][3])%40,row['queue'][3]]
    assert row['queue'][3]==fork.START[ms][4]>=3
    assert row['remaining']==a['last']-first+1 and row['phase']==row['remaining']*a['de']%a['dx']
    assert row['reserve']==(61*D if ms==275 else 6080**2)
    assert row['rate']==row['completed']==6080 and row['energy']==energy(first)==6080**2
    assert row['horizon']==81 and row['braking']==row['pending']==0 and row['lead']==14
    assert row['drive']==turn.DRIVE and row['mask']==517 and row['nextA'] is None
    assert row['neutral'] and row['z']==[row['plateau']['level']+256,256,0]+[row['plateau']['level']]*2
    # Cover all earlier Timer1 selections too, not just the observed endpoint.
    heights=list(fork.job.heights(fork.job.profile(),(first-1373,stop-1373)))
    assert heights==[row['plateau']['level']]*(stop-first+1)
    return lines


def targets(k,gain,old,pending):
    whole,rest=divmod(isqrt(energy(k))*gain,65536)
    assert rest
    return whole+int(whole<old and pending<=0)


def trajectory(ms,lines):
    first,stop=SCHEDULE[ms]
    a,b,_=lines
    basic=[]
    steps=[]
    lead,pending=14,0
    for k in range(first,stop):
        current=a if k<=a['last'] else b
        following=a if k<a['last'] else b
        phase=(-(k-current['start'])*current['de'])%current['dx']
        base=phase<current['de']
        if base:
            basic.append(k)
        assert base==(k in POS+(8108,))
        assert following['advance']==(152 if following['dx']==30 else 147)
        if ms==275:
            assert 0<energy(k)-energy(k+1)<=D
            assert energy(k+1)==30*D+(b['last']-k-1)*D
        assert 8192<=isqrt(energy(k))+isqrt(energy(k+1))<16384
        if k<8108:
            # Each positive base pulse precedes the rounding gate. After
            # the DIR start below allow zero, one or two reverse pulses.
            assert not base or not pending
            old=lead
            lead=targets(k,following['advance'],lead,pending)
            pending+=lead-old
            assert lead==14-int(k>=8100)-int(k>=8107) and pending==lead-14
        elif k==8108:
            # DIR already ran. Zero, one or two reverse edges may have
            # preceded this base. A positive residual is held on DIR -1.
            assert [targets(k,following['advance'],12,p) for p in (-1,0,1)]==[12,12,11]
        else:
            assert all(targets(k,following['advance'],v,p)==v for v in (11,12) for p in (-1,0))
        steps.append(dict(x=k,period=period(k),kinds=sorted({name(k,d) for d in (0,2)})))
    if ms==275:
        # The remaining braking corridor exactly equals the gain. This
        # forces UINT32_MAX as the horizon on the falling handoff.
        assert energy(a['last'])-30*D==b['dx']*D
    else:
        assert b['dx']*D//2>6080**2>>5
    return dict(first=first,stop=stop,period=[r['period'] for r in steps],steps=steps,
                positive=[k for k in basic if k in POS],reverse=8107 if ms==275 else None,
                joins=[JOINS[ms]],base=basic)


def reversal(dag,op,cost,kind):
    q=h.level.measure(dag,op,cost,'join')
    p,w,s=h.p,h.w,h.r.s
    restore=s.RESTORE.copy()
    del restore[0x8b68]
    restore[0x30f04]=(0x30efc,28,True)
    with patch.object(s,'RESTORE',restore):
        low,up=s.windows(dag,op)
    def span(a,b):
        area=(nx.descendants(dag,a)|{a})&(nx.ancestors(dag,b)|{b})
        return (nx.shortest_path_length(dag,a,b,weight='weight'),
                nx.dag_longest_path_length(dag.subgraph(area)))
    def stamp(pc,extra=0):
        return [w.ADMIT+extra+n for n in span(w.START,p.one(dag,pc))]
    probe,arm,gate=(p.one(dag,v) for v in (0x2ee12,0x2ee72,0x3131c))
    assert gate in low and not up&nx.descendants(dag,probe)&nx.ancestors(dag,gate)
    fields=set(range(0xa35,0xa46))|{0x6e}
    assert {(u[0],int(arg.split(', ')[name=='lds'],16)) for u in nx.descendants(dag,arm)
            for name,arg in [op(u[0])] if name in ('lds','sts')
            if int(arg.split(', ')[name=='lds'],16) in fields}=={(0x313ba,0xa45),(0x313c0,0xa45)}
    d=9 if kind.endswith('Old') else 27
    assert span(probe,arm)==(d-2,d-2)
    q.update(read=stamp(0x2ee12,1),arm=stamp(0x2ee72,2),firstOpen=stamp(0x3131c),
             minAfterRead=span(probe,w.END)[0]+w.RETI-1,toOpen=[n-2 for n in span(arm,gate)])
    # The DIR command remains inside the Timer1 owner, using the
    # allowance for the longest possible A vector in the interior check.
    h.level.pulse.interior(q)
    return q


def gates(kind):
    booking=kind.startswith(('positive','subtract'))
    join=kind.startswith('turn')
    if join:
        rules=h.r.j.gates('old' if kind.endswith('Old') else 'new')
        del rules[0x317be],rules[0xddb8],rules[0x30de4]
        rules.update({0x2d12e:0x2d130,0x2cb4c:0x2cb7c,
                      0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x3167c,
                      0x3168c:0x31692,0x316aa:0x316ae,0x316d4:0x316d8})
    else:
        rules=h.r.x.gates(booking or kind=='cancel',True)
        del rules[0xe7ae],rules[0x2cd66],rules[0x2dcea]
        rules.update({0x2dcfa:0x2dcfe,0x2dd1e:0x2dd20,0x2dd48:0x2dd4a,0x2cd8a:0x2ce08})
        if booking:
            rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                          0x2ee36:0x2ee68})
    del rules[0xe8f4]
    rules.pop(0x2ca5a,None)
    for pc in (0x2ce02,0x2ce20,0x2ce8c):
        del rules[pc]
    rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31300,0x3130c:0x3130e,0x2ee86:0x2eeae})
    rules.update({pc:v for pc,v in h.r.b.gates(True).items()
                  if 0x2ab00<=pc<=0x2acff or pc in (0x2cdb2,0x2cdde)})
    for pc in (0x2ac2e,0x2ac3a,0x2ab8a,0x2ac00):
        del rules[pc]
    if join:
        rules.update({0x2ee86:0x2ee88,0x2edec:0x2edee,0x2edf6:0x2edf8,0x2ee04:0x2ee0e})
    if kind=='fall':
        rules[0x312fe]=0x31312
    if kind.startswith('subtract'):
        rules[0x2ee86]=0x2ee88
    if kind=='cancel':
        del rules[0x2d458],rules[0x3130c],rules[0x2ee86],rules[0x2edb0]
    if kind=='down':
        del rules[0x312fe]
    return rules


def restrict(graph,kind,cuts):
    join=kind.startswith('turn')
    if kind in ('plain','round','join','roundJoin','keepOld','keepNew'):
        return turn.restrict(graph,kind,cuts)
    gate=gates(kind)
    if kind.startswith('subtract'):
        # The lead change follows an earlier positive booking. If the
        # cooldown already ended, startTimer(-1) must still defer.
        def allowed(u,v,base=gate):
            if len(u[1])==3 and u[0] in (0x2edec,0x2edf6):
                return v[0]=={0x2edec:0x2edee,0x2edf6:0x2edf8}[u[0]]
            return base.get(u[0],v[0])==v[0]
        graph=nx.subgraph_view(graph,filter_edge=allowed)
        gate={}
    dag=(h.x.prior.expand if join else h.r.x.unfold)(h.x.view(graph,gate),cuts)
    dag=h.x.view(dag,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    return dag


def path(g,cuts,op,cost,kind):
    dag=restrict(g,kind,cuts)
    label='join' if kind in ('join','roundJoin') else kind
    curve=reversal(dag,op,cost,kind) if kind.startswith('turn') else h.level.measure(dag,op,cost,label)
    curve['minFull']=turn.prior.minimum(dag,op)
    points={v[0] for v in dag}
    assert nx.is_directed_acyclic_graph(dag)
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,
                       0xe818,0x2d236,0x2cbaa,0xddf8,0x2cb2a,0x2cb58,0x2ca5c}
    assert (0x2d1ac in points)==(label=='join' or kind.startswith('turn'))
    assert (0x2d450 in points)==kind.startswith(('positive','subtract','keep','cancel'))
    assert (0x2ee72 in points)==kind.endswith(('New','Old'))==('arm' in curve)
    assert (0x2ee6a in points)==kind.endswith('New')
    assert (0x2ee88 in points)==kind.startswith(('turn','subtract','cancel'))
    assert (0x2aad0 in points)==kind.startswith(('turn','subtract','positive','cancel','down','fall'))
    if kind.startswith('subtract'):
        assert {0x2edee,0x2ee0c,0x2eeaa}<=points
        assert {len(u[1]) for u in dag if u[0]==0x2edac}=={2,3}
    if kind=='cancel':
        assert {0x2edb2,0x2ee0c,0x2eeaa,0x3130e}<=points and 0x2ee12 not in points
    return dag,curve


def seed(img,raw,row,i,d,offset):
    cpu=h.r.n.seed(img,i,d,offset)
    cpu.mem[0x200:0x1690]=raw[0x200:0x1690]
    cpu.put(0x6e,5)
    cpu.put(0x88,row['top'],2)
    assert cpu.state()==(0,14,70,0,1,0,5)
    return cpu


def charge(cpu,price):
    cpu.vector(21)
    assert cpu.cy-2==price and not cpu.get(0xa3e,4)
    if price in (183,231):
        sample,d=(135,41) if price==183 else (183,37)
        assert cpu.samples==[sample+3]
        assert (cpu.get(0x47)-cpu.get(0x46))%256==d and cpu.state()[-1]==7
    else:
        assert price in (145,168) and not cpu.samples and cpu.state()[-1]==5


def positive(cpu,early):
    turn.service(cpu)
    if early:
        charge(cpu,145)


def linked_step(cpu,raw,row,lines,k,d,offset):
    a,b,_=lines
    current=a if k<a['last'] else b
    n=current['n']
    left=current['last']-k
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+period(k)
    long=target>=3000
    limit=offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
    assert struct.unpack_from('<HBBB',cpu.mem,0x168b)==(
        slot(n),(n+5)%40,row['queue'][2],row['queue'][-1]-int(k>=a['last']))
    expected=bytearray(raw[slot(n):slot(n)+65])
    expected[60:64]=left.to_bytes(4,'little')
    assert cpu.mem[slot(n):slot(n)+65]==expected
    assert cpu.get(0x688,4)==current['dx']//2 and cpu.get(0x694,4)==left*current['de']%current['dx']
    assert cpu.get(0x792,4)==(30*D if n==234 else row['reserve'])
    assert cpu.get(0x796,2)==6080 and cpu.get(0x798,4)==current['dx']
    assert cpu.get(0x78f)==int(n==233)
    assert cpu.get(0x6a7,4)==(0xffffffff if n==234 else 81)
    assert cpu.get(0x78c,2)==isqrt(energy(k)) and cpu.get(0x6a3,4)==energy(k+1)
    assert cpu.get(0x6ab,2)==isqrt(energy(k+1)) and cpu.get(0x221,4)==period(k)
    assert (0x2d450 in pcs)==(k in POS+(8108,)) and (0x2d1ac in pcs)==(k==a['last'])
    assert (0x2ee72 in pcs)==(k in POS+(8107,))
    if 0x2ee72 in pcs:
        assert cpu.samples==[pcs[0x2ee12]+1]
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if d<2 else 27)
    if k<=8107:
        lead=14-int(k>=8100)-int(k>=8107)
        assert cpu.state()[:6]==(lead-14,lead,70,0,1,0)
    else:
        assert cpu.state()[:2] in ((-1,12),(0,12),(0,11)) and cpu.state()[2:6]==(70,0,-1,0)


def probes(img,ms,raw,row,lines,groups,cost):
    seen=set()
    count=0
    for i in range(3):
        for d in (0,1,2,255):
            # DIR is inside X8107. Vary how far the chain has progressed
            # when X8108 accepts a positive base step. Also permit the
            # completed X8100 cooldown before the deferred -1 publication.
            for reverse in ((1,2,3,4) if ms==275 else (0,)):
                offset=1600*(d%2)
                cpu=seed(img,raw,row,i,d,offset)
                for k in range(*SCHEDULE[ms]):
                    cpu.put(0x35,2*int(d%2==0))
                    cpu.put(0x46,255)
                    cpu.put(0x47,(255+d)%256)
                    if k in POS:
                        assert cpu.state()[-1]==5
                        early=k==8100 and i==1
                        with patch.object(h.r,'service',lambda c:positive(c,early)),h.old.lead.pulse(cpu) as events:
                            cpu.vector(17)
                        assert events==[145 if early else 231]
                    else:
                        cpu.vector(17)
                    kind=name(k,d)
                    dag,q=groups[kind]
                    h.p.verify(cpu,dag,q,cost)
                    assert cpu.cy>=q['minFull']
                    linked_step(cpu,raw,row,lines,k,d,offset)
                    if k==8107:
                        for price in (183,231,231,145)[:reverse]:
                            charge(cpu,price)
                    elif k==8108:
                        if reverse==1:
                            charge(cpu,231)
                        if reverse<4:
                            charge(cpu,145)
                    elif cpu.state()[-1]==7 and (k not in POS or i<2):
                        charge(cpu,145 if cpu.state()[0]==0 else 168)
                    seen.add(kind)
                    count+=1
                assert cpu.state()[0]==0 and cpu.state()[-1]==5
    return seen,count


def run(root,archive,sources,snapshots,*reports):
    if len(reports)!=len(PINS):
        raise ValueError('Expected FORKX and FORKCUT')
    history,entry=cut.rank.prior.load(PINS,reports)
    fork.anchors(sources)
    assert D==full.D and h.r.n.timer.service.q.PERIOD[0]==2470
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    h.x.prior.division(op)
    assert op(0x2ee04)==('brcc','.+8') and op(0x2eea8)==('sbrs','r22, 1')
    kinds={name(k,d) for span in SCHEDULE.values() for k in range(*span) for d in (0,2)}
    groups={kind:path(g,cuts,op,cost,kind) for kind in sorted(kinds)}
    motion={}
    cases=0
    seen=set()
    for ms in SCHEDULE:
        row=entry['cuts'][str(ms)]
        branch=history['branches'][str(ms)]
        raw=(snapshots/f"{ms}-{row['at']}").read_bytes()
        assert branch['entry']==fork.entry(ms,branch,raw) and row['memory']==branch['entry']['memory']
        lines=geometry(ms,row,raw)
        shape=trajectory(ms,lines)
        names,n=probes(img,ms,raw,row,lines,groups,cost)
        assert names=={kind for step in shape['steps'] for kind in step['kinds']}
        seen.update(names)
        cases+=n
        motion[ms]=shape|dict(lines=lines,nextT=row['nextT'],through=branch['through'],
                               firstByte=row['firstByte'],cases=n,level=row['plateau']['level'])
    assert seen==kinds and cases==1584
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,motion=motion,cases=cases,paths={k:q for k,(_,q) in groups.items()})


if __name__=='__main__':
    print('WAIT_RXFORKMOVE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
