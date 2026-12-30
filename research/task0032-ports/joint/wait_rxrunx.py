"""X44 #2995. Timer1 across receive windows N203..218."""
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrisex as prior, wait_rxfullx as full


h,D=full.h,full.D
AT=19486723
TABLE='f8cbf527e874303065a0aedf1d312a78115628ddfbefa8882ed69e1fc03f53ca'
RING=range(156,176)
DE=(4,3,4,3,3,4,3,4,4,3,4,3,4,3,3,4,3,4,4,3)
DX=(30,31,30,30,31,30,31,30,31,30,31,30,31,30,31,30,31,30,31,30,31)
RATES=(5999,5999,5999,5999,5999,5999,5999,6080,6080,6080,6080,6080,6080,6080,6080,6080,6080,6080,6080,6080,6080)
WINDOWS={203:(5757,5762),204:(5798,5804),205:(5822,5828),206:(5847,5852),
         207:(5881,5886),208:(5908,5914),209:(5941,5947),210:(5972,5977),
         211:(6001,6007),212:(6032,6038),213:(6061,6066),214:(6095,6101),
         215:(6122,6127),216:(6153,6159),217:(6182,6187),218:(6214,6219)}


PINS={'RISEX':'eb9e56110de025426f3e50a2eca02e75d5950dae1509e730008cf7980a9f077a',
      'RISECUT':'e3f71d374514eca5c7018b9469b6fe75dd4e9714699f55f4cdad82e273a39617'}
ENTRY=20429838
ENTRY_PIN='76dc4a840cc27d34b84a0772ef1ba0352f8baa6a9dcf97c9706314330df075c2'
ZSTEPS=range(*WINDOWS[211])
turn=full.turn


def extra(g,kind,cuts):
    join=kind.endswith('Join')
    rise=kind=='riseJoin'
    wait=kind.startswith('wait')
    if join:
        rules=h.r.j.gates('old')
        del rules[0x317be],rules[0xddb8],rules[0x30de4],rules[0x2ca5a]
        for pc in (0x2ce02,0x2ce20,0x2ce8c):
            del rules[pc]
        rules.update({0x2d12e:0x2d130,0x2cb4c:0x2cb7c,0x2ee86:0x2eeae,
                      0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x31680,
                      0x3168c:0x3168e if rise else 0x31692,0x316aa:0x316ae,0x316d4:0x316d6})
        if not rise:
            rules.update({0x312f0:0x312f2,0x312fe:0x31300,0x3130c:0x3130e})
    else:
        rules=h.r.x.gates(False,True)
        del rules[0xe7ae]
        rules.update({0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd48:0x2dd4c,0x2dd50:0x2dd54,
                      0x2dd68:0x2dd6c,0x2dd70:0x2dd74,0x2dd94:0x2dd98,
                      0x312f0:0x312f2,0x312fe:0x31312})
    del rules[0xe8f4]
    rules[0x2d5be]=0x2d5c2
    if not rise:
        rules[0x310f0]=0x31128
        rules.update({0x1fdfe:0x1fe02,0x1fe08:0x1fe0a,0x1fe3e:0x1fe40})
        if wait:
            rules.update({0x31130:0x31132,0x30f8e:0x30fb0,0x30fbe:0x30fc0,
                          0x30fc4:0x30fc8,0x30ff0:0x30ff2,0x30ffc:0x30ffe,
                          0x31004:0x31008,0x31010:0x31012})
        else:
            rules.update({0x31130:0x31134,0x31154:0x31158,0x3119a:0x3119e,
                          0x311a8:0x311aa,0x311b0:0x311b4,0x311be:0x311c0,
                          0x311ce:0x311d0,0x283f6:0x283f8})
    graph=h.x.view(g,rules)
    if join:
        graph=h.x.prior.expand(graph,cuts)
        graph=h.x.view(graph,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    assert nx.is_directed_acyclic_graph(graph)
    points={u[0] for u in graph}
    assert not points&{0x2d5c0,0x2ee38,0x31480,0x2d972,0xe818,0x2d236,0x2cbaa,
                       0xddf8,0x2cb2a,0x2cb58,0x2aad0,0x2ca5c,0x2ee88,0x2ee72}
    assert (0x2d1ac in points)==join and (0x2dd98 in points)==(not join)
    assert (0x3168e in points)==rise and (0x3130e in points)==(join and not rise)
    assert (0x31132 in points)==wait and (0x311e8 in points)==(not wait and not rise)
    required=[0x2d1ac if join else 0x2dd98]
    if not rise:
        required.extend([0x31132] if wait else [0x311e8,0x3127a,0x31298])
    for pc in required:
        step=h.p.one(graph,pc)
        assert not nx.has_path(nx.restricted_view(graph,[step],[]),h.w.START,h.w.END)
    return graph


class Run(full.Full):
    def name(self,k,distance):
        if k!=5913:
            return super().name(k,distance)
        self.period(k)
        if type(distance) is not int or not 0<=distance<256:
            raise ValueError('Expected OCR0A distance')
        assert k in self.join and not self.rounded(k)
        assert self.energy(k)==5999**2 and self.energy(k+1)==5999**2+D
        return 'riseJoin'

    def trajectory(self,packet):
        if type(packet) is not int or packet!=208:
            return super().trajectory(packet)
        first,stop=self.windows[packet]
        assert (first,stop)==(5908,5914)
        for k in range(first,stop):
            a=self.plan(*self.locate(k-1))
            assert (k==a['last'])==(k in self.join)==(k==5913)
            assert (-a['de']*(k-a['first']))%a['dx']>=a['de']
            assert k not in self.base and self.credit(k)==(13,0,534,False)
            assert self.energy(k)==5999**2
            assert self.name(k,0)==('riseJoin' if k==5913 else 'plain')
        b=self.plan(163)
        assert b['first']==5914 and b['dx']*D//2>b['exitEnergy']>>5
        assert self.plan(162)['exitEnergy']==5999**2<b['exitEnergy']==6080**2
        return dict(first=first,stop=stop,base=[],joins=[5913],cancel=[],
                    period=[self.period(k) for k in range(first,stop)])

    def groups(self,g,cuts,op,cost):
        h.x.prior.division(op)
        # Reuse the rounded Z classes and their long-TOP lower spans.
        keys={self.name(k,d) for k in self.steps for d in (0,2)}
        keys.update(full.label(self.name(k,d),z) for k in ZSTEPS for d in (0,2) for z in (True,'wait'))
        paths={}
        for key in sorted(keys):
            if key in ('riseJoin','zPlain','waitPlain','zRoundJoin','waitRoundJoin'):
                graph=extra(g,key,cuts)
            elif key.startswith(('z','wait')):
                graph=full.zgraph(g,key)
            else:
                graph=full.base.prior.restrict(g,key,cuts)
            if key.startswith('wait') and key.endswith(('Old','New')):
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
                curve=h.level.measure(graph,op,cost,'join' if key.endswith('Join') else key)
            curve['minFull']=turn.prior.minimum(graph,op)
            paths[key]=graph,curve
        return paths

    def cadence(self,n,repeat,step):
        data=super().cadence(n,repeat,step)
        data['braking']=int(self.energy(step+1)<self.energy(step))
        return data

    def trials(self,packet):
        if packet!=211:
            yield None,None
            return
        stop=self.windows[211][1]
        yield None,None
        for post in range(self.windows[211][0],stop):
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
        # Deferral records the original target before the late TOP guard.
        assert cpu.get(0x4ff,4)==target+1 and cpu.get(0x20c)==1
        assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
        assert cpu.get(0x168b,2)==self.slot(n) and cpu.get(0x168f)==row['queue'][-1]-(n-row['n'])
        assert cpu.get(0x168d)==(n+5)%40 and cpu.get(0x168e)==row['queue'][2]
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
                        if packet==211:
                            cpu.put(0x208,(51017,1600000,0x7fff0000)[i],4)
                            cpu.put(0x20d,(15,142,128)[i])
                            cpu.put(0x109,255 if i else 0)
                        if cpu.state()[-1]==7 and not i:
                            turn.service(cpu)
                        for k in range(*self.windows[packet]):
                            z=False
                            if post is not None and k>=post:
                                if k==post:
                                    cpu.put(0x46a,0xfffffffa,4)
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
                            if k in self.join:
                                head=(self.locate(k-1)[0]+5)%40
                                lookups=[pc for pc,_,_ in cpu.trace if pc in (0x30e50,0x30de6)]
                                assert lookups==[0x30e50 if j%40==39 else 0x30de6 for j in (head,head+1)]
                            target=row['z'][3]-int(post is not None and k>=post)
                            applied=row['z'][4]-int(pulse is not None and k>=pulse)
                            assert struct.unpack_from('<iiiii',cpu.mem,0x45e)==(256+applied,256,0,target,applied)
                            pcs={pc:t for pc,t,_ in cpu.trace}
                            assert (0x31132 in pcs)==(z=='wait')
                            assert (0x311ea in pcs)==(0x3129a in pcs)==(z is True)
                            if z is True:
                                assert pcs[0x3129a]-pcs[0x311ea]==84
                            kind=full.label(self.name(k,d),z)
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
        assert seen==set(paths) and tops=={(True,False),(True,True)}
        return cases


section=Run(RING,5701,DX,DE,RATES,5727,prior.credit(5727),WINDOWS,((203,-5),(212,-6)))
BASE,JOIN,CANCEL,STEPS=section.base,section.join,(),section.steps
slot,descriptor,plan=section.slot,section.descriptor,section.plan
locate,energy,credit=section.locate,section.energy,section.credit
cadence,initial,validate_slot=section.cadence,section.initial,section.validate_slot
period,rounded=section.period,section.rounded
position,trajectory,bind=section.position,section.trajectory,section.bind
synthetic=section.synthetic


def name(k,distance,z=False):
    if z is not False and k not in ZSTEPS:
        raise ValueError('Correction outside N211')
    return full.label(section.name(k,distance),z)


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    motion,state=[h.x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:2],strict=True)]
    assert motion['motion']==[prior.bind(row) for row in state['cuts']]
    source,entry=full.snapshots(inputs[2:],AT,ENTRY,prior,sys.modules[__name__],21160147)
    mem=section.image(source,TABLE,AT,state['cuts'][-1])
    guard=full.zguard(entry,ENTRY,ENTRY_PIN,section,211)
    assert all(plan(n)==prior.plan(n) for n in range(156,160))
    assert credit(5915)==(14,0,536,True) and 5915 not in STEPS
    assert energy(5914)-energy(5913)==D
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
    print('WAIT_RXRUNX',json.dumps(run(*args),sort_keys=True))
