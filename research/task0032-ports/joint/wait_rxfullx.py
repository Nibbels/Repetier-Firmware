"""X44 #2995. Bounded ramps and a single negative Z correction during N185."""
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnexttailx as prior, wait_rxtailcut as capture

base,h,D=prior.prior,prior.h,prior.D
turn=base.turn
AT=16370157
TABLE='0952ccaf63d012551c6a2f5f84bc873e985c7c6cab9d2de2317fda287ff611ed'
PINS={'NEXTTAILX':'ee72c9564d39a883c1f15cdce0ec5f10a37325b2a0ab62b5399c82560917095a',
      'NEXTTAILCUT':'9a43da3bf57b04c74c435afc4e004d8cc4629ea1f01530ab8888711774b6e29c'}
RING=range(129,144)
DE=(3,3,4,3,4,4,3,4,3,4,3,3,4,3,4)
DX=tuple(30+(1-n%2 if n<=139 else n%2) for n in range(129,145))
RATES=(5105,)*6+(5045,)*5+(5675,)*2+(5797,)*3
WINDOWS={176:(4928,4932),177:(4959,4963),178:(4988,4993),179:(5019,5024),
         180:(5054,5059),181:(5079,5083),182:(5110,5115),183:(5139,5144),
         184:(5171,5175),185:(5201,5205),186:(5238,5242),187:(5266,5271)}
ZSTEPS=range(*WINDOWS[185])


def advance(k,a,b,rate,previous):
    lead,pending,net,_=previous
    pulse=(-a['de']*(k-a['first']))%a['dx']<a['de']
    pending+=pulse
    if pending>0:
        assert pending==1
        pending=0
        net+=1
    else:
        pulse=False
    amount,rest=divmod(rate*b['advance'],65536)
    target=amount+int(amount<lead and rest!=0 and pending<=0)
    if target>lead:
        # Only outside packet windows. The next cut checks the assumed service.
        assert target==lead+1 and not pending and not pulse
        net+=1
        pulse=True
    else:
        pending+=target-lead
    assert -1<=pending<=0 and turn.debt.deferred(turn.DRIVE,pending)
    return target,pending,net,pulse


class Ramp(base.Section):
    def __init__(self,*args):
        with patch.object(turn,'advance',advance):
            super().__init__(*args)

    def energy(self,k):
        n,_=self.locate(k-1)
        a=self.plan(n)
        peak=a['vmax']**2
        start=peak if n==self.ring[0] else self.plan(n-1)['exitEnergy']
        assert peak-start<=D*a['dx'] and peak-a['exitEnergy']<=D*a['dx']
        return min(peak,start+(k-a['first']+1)*D,a['exitEnergy']+(a['last']-k)*D)

    def name(self,k,distance):
        self.period(k)
        if type(distance) is not int or not 0<=distance<256:
            raise ValueError('Expected OCR0A distance')
        if self.energy(k+1)<self.energy(k):
            assert k not in self.base and k not in self.join
            assert 0<self.energy(k)-self.energy(k+1)<=D
            return 'brake' if self.rounded(k) else 'fall'
        return super().name(k,distance)

    def snapshot(self,args,observation,table,at,row):
        if len(args)==1:
            raw=args[0].read_bytes()
        elif len(args)==6:
            found=[]
            def save(t,data):
                if t==at:
                    found.append(data)
            observation(args,save)
            raw,=found
        else:
            raise ValueError('Expected the prior observation or six simulation inputs')
        return self.image(raw,table,at,row)

    def image(self,raw,table,at,row):
        if len(raw)!=8736 or sha256(raw).hexdigest()!=row['memory'] or row['at']!=at:
            raise ValueError('Different memory or registers')
        head=self.ring[0]
        assert row['step']==self.step and row['n']==head and row['remaining']<self.plan(head)['dx']
        assert list(struct.unpack_from('<HBBB',raw,0x168b))==row['queue']
        assert all(row[k]==v for k,v in self.initial(row['packet'],self.step,row['queue'][-1]).items())
        mem=raw[:8704]
        for n,key in enumerate(('descriptorNow','successor','following'),head):
            assert self.descriptor(mem,n).hex()==row[key]
        xs=h.z.z.job.moves()
        entries=[]
        for n in self.ring:
            a=self.plan(n)
            raw=bytearray(self.descriptor(mem,n))
            self.validate_slot(raw,n,row['remaining'] if n==head else a['dx'])
            raw[60:64]=a['dx'].to_bytes(4,'little')
            entries.append(raw)
            assert xs[n-14:n-12]==(a['first']-1373,a['last']-1372)
            if n<self.ring[-1]:
                b=self.plan(n+1)
                assert b['first']==a['last']+1 and a['gain']==D*b['dx']
                assert a['exitEnergy']==min(a['vmax'],b['vmax'])**2
                assert (a['vmax']**2-a['exitEnergy'])+(b['vmax']**2-a['exitEnergy'])<=D*min(a['dx'],b['dx'])
        assert sha256(b''.join(entries)).hexdigest()==table
        return mem




def zgraph(g,kind):
    """Split pending-T1 deferral from a step at negative correction difference one."""
    wait=kind.startswith('wait')
    booking=kind.endswith(('New','Old'))
    rules=h.r.x.gates(booking,True)
    del rules[0xe7ae],rules[0xe8f4]
    rules.update({0x2d5be:0x2d5c2,0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd48:0x2dd4c,
                  0x2dd50:0x2dd54,0x2dd68:0x2dd6c,0x2dd70:0x2dd74,0x2dd94:0x2dd98,
                  0x312f0:0x312f2,0x312fe:0x31300,0x3130c:0x3130e,0x310f0:0x31128})
    if booking:
        rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                      0x2ee36:0x2ee68})
    if wait:
        rules.update({0x31130:0x31132,0x30f8e:0x30fb0,0x30fbe:0x30fc0,
                      0x30fc4:0x30fc8,0x30ff0:0x30ff2,0x30ffc:0x30ffe,
                      0x31004:0x31008,0x31010:0x31012,0x1fdfe:0x1fe02,
                      0x1fe08:0x1fe0a,0x1fe3e:0x1fe40})
    else:
        rules.update({0x31130:0x31134,0x31154:0x31158,0x3119a:0x3119e,
                      0x311a8:0x311aa,0x311b0:0x311b4,0x311be:0x311c0,0x311ce:0x311d0,
                      0x1fdfe:0x1fe02,0x1fe08:0x1fe0a,0x1fe3e:0x1fe40,0x283f6:0x283f8})
    graph=h.x.view(g,rules)
    assert nx.is_directed_acyclic_graph(graph)
    points={u[0] for u in graph}
    assert not points&{0x2d5c0,0x2ee38,0x31480,0x2d972,0xe818,0x2d236,0x2cbaa,
                       0xddf8,0x2cb2a,0x2cb58,0x2aad0,0x2ca5c,0x2ee88,0x310f2}
    assert {0x31300,0x3130e,0x31128,0x2dd98,0xe802,0xe8f8}<=points
    assert (0x2d450 in points)==(0x2ee72 in points)==booking
    assert (0x2ee6a in points)==kind.endswith('New')
    assert (0x31132 in points)==wait
    for pc in (0x311e8,0x3127a,0x31298):
        assert (pc in points)==(not wait)
        if not wait:
            step=h.p.one(graph,pc)
            assert not nx.has_path(nx.restricted_view(graph,[step],[]),h.w.START,h.w.END)
    return graph


def label(kind,z):
    if z is False:
        return kind
    if z is not True and z!='wait':
        raise ValueError('Expected no correction, a pulse, or deferral')
    return ('z' if z is True else 'wait')+kind[0].upper()+kind[1:]


class Full(Ramp):
    def groups(self,g,cuts,op,cost):
        paths=super().groups(g,cuts,op,cost)
        for z in (True,'wait'):
            for kind in ('round','keepOld','keepNew'):
                key=label(kind,z)
                graph=zgraph(g,key)
                if z=='wait' and key.endswith(('Old','New')):
                    curve=h.level.fast.measure(graph,op,cost,key)
                    # All timed paths in the correction window have a long TOP.
                    assert all(curve['anchor'][0]+self.period(k)-4>=3000 for k in ZSTEPS)
                    long=h.x.view(graph,{0xe8f4:0xe8f6})
                    probe=h.p.one(long,0x2ee12)
                    curve['minAfterRead']=nx.shortest_path_length(
                        long,probe,h.w.END,weight='weight')+h.w.RETI-1
                    curve['beforeRound']=h.level.gate(graph,op)
                    h.level.pulse.interior(curve)
                    opening=h.p.one(graph,0x2d5c2)
                    curve['afterOpen']=nx.dag_longest_path_length(
                        graph.subgraph(nx.descendants(graph,opening)|{opening}))+h.w.RETI
                else:
                    curve=h.level.measure(graph,op,cost,key)
                curve['minFull']=turn.prior.minimum(graph,op)
                paths[key]=graph,curve
        return paths

    def trials(self,packet):
        if packet!=185:
            yield None,None
            return
        stop=self.windows[185][1]
        yield None,None
        for post in range(self.windows[185][0],stop):
            yield post,post
            # A pending timer would carry a different TOP state. Do not
            # continue a synthetic ordinary trajectory beyond that event.
            yield post,stop

    def check_wait(self,cpu,k,offset,row):
        n,repeat=self.locate(k)
        a=self.cadence(n,repeat,k)
        pcs={pc:t for pc,t,_ in cpu.trace}
        target=offset+pcs[0x2d694]+1+self.period(k)
        assert target>=3000
        limit=offset+pcs[0xe83c]+129
        assert cpu.get(0x88,2)==max(target,limit)
        assert cpu.get(0x4ff,4)==cpu.get(0x88,2)+1 and cpu.get(0x20c)==1
        assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
        assert cpu.get(0x168b,2)==self.slot(n) and cpu.get(0x168f)==row['queue'][-1]
        assert cpu.get(self.slot(n)+60,4)==a['remaining'] and cpu.get(0x694,4)==a['phase']
        assert cpu.get(0x6a3,4)==a['energy'] and cpu.get(0x6ab,2)==a['rate']
        assert cpu.get(0x221,4)==self.period(k) and cpu.state()[0:2]==(0,a['lead'])
        assert (0x2ee72 in pcs)==(k in self.base) and 0x31132 in pcs

    def probes(self,img,mem,rows,paths,cost):
        seen,tops=set(),set()
        cases=0
        for row in rows:
            packet=row['packet']
            for post,pulse in self.trials(packet):
                for i in range(3):
                    for d in (0,1,2,255):
                        offset=1600*(d%2)
                        cpu=turn.seed(img,mem,row,i,d,offset)
                        cpu.mem[0x45e:0x472]=struct.pack('<iiiii',*row['z'])
                        if packet==185:
                            cpu.put(0x208,(51017,1600000,0x7fff0000)[i],4)
                            cpu.put(0x20d,(15,142,128)[i])
                            cpu.put(0x109,255 if i else 0)
                        if cpu.state()[-1]==7 and not i:
                            turn.service(cpu)
                        for k in range(*self.windows[packet]):
                            z=False
                            if post is not None and k>=post:
                                if k==post:
                                    cpu.put(0x46a,0xfffffffc,4)
                                z='wait' if k<pulse else k==pulse
                            cpu.put(0x36,2*int(z=='wait'))
                            cpu.put(0x35,2*int(d%2==0))
                            if k in self.base:
                                assert cpu.state()[-1]==5
                                cpu.put(0x46,255)
                                cpu.put(0x47,(255+d)%256)
                                with patch.object(h.r,'service',turn.service),h.old.lead.pulse(cpu) as events:
                                    cpu.vector(17)
                                assert events==[231]
                            else:
                                cpu.vector(17)
                            if z=='wait':
                                self.check_wait(cpu,k,offset,row)
                            else:
                                tops.add(turn.check(cpu,mem,k,d,offset,row))
                            target=row['z'][3]-int(post is not None and k>=post)
                            applied=row['z'][4]-int(pulse is not None and k>=pulse)
                            assert struct.unpack_from('<iiiii',cpu.mem,0x45e)==(256+applied,256,0,target,applied)
                            pcs={pc:t for pc,t,_ in cpu.trace}
                            assert (0x31132 in pcs)==(z=='wait')
                            assert (0x311ea in pcs)==(0x3129a in pcs)==(z is True)
                            if z is True:
                                assert pcs[0x3129a]-pcs[0x311ea]==84
                            kind=label(self.name(k,d),z)
                            graph,curve=paths[kind]
                            h.p.verify(cpu,graph,curve,cost)
                            assert cpu.cy>=curve['minFull']
                            assert self.period(k)+curve['anchor'][0]-4>=3000
                            seen.add(kind)
                            cases+=1
                            if cpu.state()[-1]==7 and not (i and k in self.base):
                                turn.service(cpu)
                            if z=='wait':
                                break
                        if cpu.state()[-1]==7:
                            turn.service(cpu)
                        assert cpu.state()==(0,row['lead'],70,0,1,0,5)
        assert seen==set(paths) and tops=={(True,False)}
        return cases


section=Full(RING,4878,DX,DE,RATES,4896,prior.credit(4896),WINDOWS,((176,-3),(186,-4)))
BASE,JOIN,CANCEL,STEPS=section.base,section.join,(),section.steps
slot,descriptor,plan=section.slot,section.descriptor,section.plan
locate,energy,credit=section.locate,section.energy,section.credit
cadence,initial,validate_slot=section.cadence,section.initial,section.validate_slot
period,rounded=section.period,section.rounded
position,trajectory,bind=section.position,section.trajectory,section.bind
synthetic=section.synthetic


def name(k,distance,z=False):
    if z is not False and k not in ZSTEPS:
        raise ValueError('Correction outside N185')
    return label(section.name(k,distance),z)


ENTRY=17615258
ENTRY_PIN='648557471a64ac5b195a696611aa75ab913464525ce8814bbcc6843fdd365f5c'


def zguard(raw,at,pin,section,packet):
    if len(raw)!=8736 or sha256(raw).hexdigest()!=pin:
        raise ValueError('Different correction cut')
    step=section.windows[packet][0]-1
    assert list(struct.unpack_from('<iiiii',raw,0x45e))==section.position(packet,step)['z']
    assert struct.unpack_from('<i',raw,0xa46)[0]+1372==step
    age=struct.unpack_from('<i',raw,0x208)[0]
    assert raw[0x20d]==15 and raw[0x487]==1 and raw[0x673]&4
    assert struct.unpack_from('<H',raw,0x482)[0]==1664 and raw[0x109]==255
    # r28 <= 15, with 3001*r28 + 6002 clocks required before the step.
    threshold=3001*15+6002
    assert threshold<=age<=0x7fff0000
    return dict(at=at,step=step,age=age,threshold=threshold,memory=pin)


def snapshots(args,at,entry,previous,current,stop):
    if len(args)==2:
        return [f.read_bytes() for f in args]
    if len(args)!=6:
        raise ValueError('Expected source and correction cuts or six simulation inputs')
    raw={}
    def save(t,data):
        if t in (at,entry):
            raw[t]=data
    capture.observe(args,save,{at:previous,entry:current},stop)
    return raw[at],raw[entry]


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    motion,state=[h.x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:2],strict=True)]
    assert motion['motion']==[prior.bind(row) for row in state['cuts']]
    source,entry=snapshots(inputs[2:],AT,ENTRY,prior,sys.modules[__name__],17858918)
    mem=section.image(source,TABLE,AT,state['cuts'][-1])
    guard=zguard(entry,ENTRY,ENTRY_PIN,section,185)
    assert all(plan(n)==prior.plan(n) for n in range(129,133))
    assert credit(5226)==(13,0,456,True) and 5226 not in STEPS
    assert energy(5058)-energy(5059)==151860
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    paths=section.groups(g,cuts,op,cost)
    for k in paths.keys()&motion['paths'].keys():
        assert paths[k][1]==motion['paths'][k]
    rows=[synthetic(mem,p,s) for p in WINDOWS for s in (3,30,40)]
    assert all(bind(row)==trajectory(row['packet']) for row in rows)
    cases=section.validate(img,mem,rows,paths,cost)
    assert cases==36*(len(STEPS)+len(ZSTEPS)**2+sum(range(1,len(ZSTEPS)+1)))
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,table=TABLE,at=AT,motion=[trajectory(k) for k in WINDOWS],
                cases=cases,guard=guard,paths={k:q for k,(_,q) in paths.items()})


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXFULLX',json.dumps(run(*args),sort_keys=True))
