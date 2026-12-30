"""X44 #2995. Bounded queue sections and Timer1 for N139..158."""
from functools import lru_cache
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxslowx as prior, wait_rxslowcut as cut

turn,h,D=prior.prior,prior.h,prior.D
AT=cut.CUTS[-1]
TABLE='b7568986a53a4f5d22acc11ee1a2d2fb06c2c5fd5b3257c58b7dacac2fa1606d'
PINS={'SLOWX':'e9bbc923124bc84f9f64cd444b39a2a5f3cc5aa9800e7fb88e8843900250ff2f',
      'SLOWCUT':'0a4a649c80237395736fc7b3bb7b3dbdfb04e80093c9406ddba47543df6aa992'}
RING=range(102,127)
DE=(3,4,4,3,4,3,4,3,3,4,3,4,4,3,4,3,4,3,3,4,3,4,4,3,4)
DX=tuple(30+(n%2 if n<=118 else 1-n%2) for n in range(102,128))
RATES=(5420,)*5+(5175,)*7+(5196,)*7+(5229,)*7
WINDOWS={139:(4095,4099),140:(4123,4128),141:(4145,4150),142:(4168,4172),
         143:(4195,4200),144:(4218,4223),145:(4235,4240),146:(4256,4261),
         147:(4274,4279),148:(4291,4296),149:(4311,4316),150:(4331,4336),
         151:(4349,4354),152:(4367,4372),153:(4388,4392),154:(4406,4411),
         155:(4426,4430),156:(4446,4451),157:(4467,4471),158:(4485,4490)}


class Section:
    """A contiguous, non-repeating positive X raster with pre-priced Timer1 paths."""
    def __init__(self,ring,first,dx,de,rates,step,credit,windows,corrections):
        if len(ring)!=len(de) or len(dx)!=len(rates) or len(dx)!=len(ring)+1:
            raise ValueError('Missing line geometry or next rate')
        self.ring,self.windows,self.step=ring,windows,step
        self.corrections=corrections
        self.lines={}
        for i,n in enumerate(ring):
            length=dx[i]
            speed=3703+length%2
            cap=min(rates[i:i+2])**2
            assert length in (30,31) and de[i] in (3,4)
            self.lines[n]=dict(first=first,last=first+length-1,dx=length,de=de[i],
                vmax=rates[i],start=speed,end=speed,advance=152 if length==30 else 147,
                exitEnergy=cap,ceiling=cap,gain=D*dx[i+1],repeats=1)
            first+=length
        self.steps=tuple(k for window in windows.values() for k in range(*window))
        assert list(self.steps)==sorted(set(self.steps)) and min(self.steps)>step
        self.credits={step:credit}
        for k in range(step+1,max(self.steps)+1):
            a,b=self.plan(*self.locate(k-1)),self.plan(*self.locate(k))
            rate=isqrt(self.energy(k))
            self.credits[k]=turn.advance(k,a,b,rate,self.credits[k-1])
        self.base=tuple(k for k in self.steps if self.credit(k)[3])
        self.join=tuple(k for k in self.steps if self.locate(k-1)!=self.locate(k))

    def slot(self,n):
        if type(n) is not int or n not in self.ring:
            raise ValueError('Unknown slot')
        return 0xc63+65*((n+5)%40)

    def descriptor(self,mem,n):
        b=self.slot(n)
        return mem[b:b+65]

    def plan(self,n,repeat=0):
        if type(n) is not int or n not in self.ring or type(repeat) is not int or repeat:
            raise ValueError('Expected an unrepeated queue entry')
        return self.lines[n].copy()

    @lru_cache(None,typed=True)
    def locate(self,step):
        if type(step) is not int or not self.step-1<=step<self.lines[self.ring[-1]]['last']:
            raise ValueError('Step outside the queue section')
        return next((n,0) for n in self.ring if step<self.lines[n]['last'])

    def energy(self,k):
        a=self.plan(*self.locate(k-1))
        return min(a['vmax']**2,a['exitEnergy']+(a['last']-k)*D)

    def delay(self,k):
        return 31999999//(isqrt(self.energy(k))+isqrt(self.energy(k+1)))+1

    def credit(self,k):
        if type(k) is not int or k not in self.credits:
            raise ValueError('Step outside the credit calculation')
        return self.credits[k]

    def cadence(self,n,repeat,step):
        a=self.plan(n,repeat)
        if self.locate(step)!=(n,repeat):
            raise ValueError('Step outside the active line')
        done=step-a['first']+1
        lead,_,net,_=self.credit(step)
        return dict(remaining=a['dx']-done,phase=(-done*a['de'])%a['dx'],entryRate=a['vmax'],
                    primary=a['dx'],rate=isqrt(self.energy(step+1)),completed=isqrt(self.energy(step)),
                    delay=self.delay(step),reserve=a['exitEnergy'],energy=self.energy(step+1),
                    horizon=(a['vmax']**2-1)//D+1,braking=int(self.energy(step+1)<a['vmax']**2),
                    netE=net,lead=lead)

    def initial(self,packet,step,size):
        n,repeat=self.locate(step)
        if type(size) is not int or not 3<=size<=40:
            raise ValueError('Missing successors or impossible occupancy')
        _,pending,_,pulse=self.credit(step)
        return self.cadence(n,repeat,step)|dict(packet=packet,n=n,repeat=repeat,step=step,
            mask=519 if pulse else 517,pending=pending%65536,drive=turn.DRIVE,
            queue=[self.slot(n),(n+5)%40,(n+5+size)%40,size])

    def validate_slot(self,raw,n,left):
        a=self.plan(n)
        if (len(raw)!=65 or raw[:4]!=bytes((207,0,0,159))
                or struct.unpack_from('<IIII',raw,4)!=(a['dx'],0,0,a['de'])
                or struct.unpack_from('<IIIHHHHIB',raw,40)!=(a['exitEnergy'],a['gain'],D//2,
                    a['vmax'],a['start'],a['end'],a['advance'],left,0)):
            raise ValueError('Different published slot',n)



    def period(self,k):
        if type(k) is not int or k not in self.steps:
            raise ValueError('Expected an RX step')
        return self.delay(k)

    def rounded(self,k):
        amount,rest=divmod(isqrt(self.energy(k))*self.plan(*self.locate(k))['advance'],65536)
        lead=self.credit(k-1)[0]
        assert amount in (lead-1,lead) and rest
        return amount<lead

    def name(self,k,distance):
        self.period(k)
        if type(distance) is not int or not 0<=distance<256:
            raise ValueError('Expected OCR0A distance')
        b=self.plan(*self.locate(k))
        rounded=self.rounded(k)
        if k in self.join:
            assert b['exitEnergy']==b['vmax']**2==self.energy(k)==self.energy(k+1)
            if rounded and (self.locate(k-1)[0]+5)%40 in (38,39):
                return 'wrapJoin'
            return 'roundJoin' if rounded else 'join'
        if self.energy(k+1)<self.energy(k):
            assert k not in self.base and self.energy(k)-self.energy(k+1)==D
            return 'brake' if rounded else 'fall'
        assert self.energy(k)==self.energy(k+1)==b['vmax']**2
        cap=b['exitEnergy']<b['vmax']**2
        if cap:
            assert rounded
        if k in self.base:
            prefix='cap' if cap else 'keep' if rounded else 'base'
            return prefix+('Old' if distance<2 else 'New')
        if cap:
            return 'cap'
        return 'round' if rounded else 'plain'

    def trajectory(self,packet):
        if type(packet) is not int or packet not in self.windows:
            raise ValueError('Expected an RX packet in this section')
        first,stop=self.windows[packet]
        for k in range(first,stop):
            a,b=self.plan(*self.locate(k-1)),self.plan(*self.locate(k))
            assert (k==a['last'])==(k in self.join)
            base=(-a['de']*(k-a['first']))%a['dx']<a['de']
            assert base==(k in self.base)
            lead,pending,net,pulse=self.credit(k)
            assert not pending and lead==self.credit(k-1)[0] and net-self.credit(k-1)[2]==pulse
            assert 8192<=isqrt(self.energy(k))+isqrt(self.energy(k+1))<16384
            if k in self.join:
                assert b['first']==k+1 and a['exitEnergy']==b['vmax']**2
                assert b['dx']*D//2>b['exitEnergy']>>5
            self.name(k,0)
        def within(keys):
            return [k for k in keys if first<=k<stop]
        return dict(first=first,stop=stop,base=within(self.base),joins=within(self.join),
                    cancel=[],period=[self.period(k) for k in range(first,stop)])

    def position(self,packet,step):
        if packet not in self.windows or step!=self.windows[packet][0]-1:
            raise ValueError('Expected the step preceding an RX window')
        correction=next(c for p,c in reversed(self.corrections) if packet>=p)
        return dict(z=[256+correction,256,0,correction,correction],xyz=[step-1372,0,256+correction])

    def bind(self,row):
        packet=row['packet']
        shape=self.trajectory(packet)
        step=shape['first']-1
        expected=self.initial(packet,step,row['queue'][-1])|self.position(packet,step)
        if any(row[k]!=v for k,v in expected.items()):
            raise ValueError('Different queue, cadence, credit or Z correction')
        n=row['n']
        self.validate_slot(bytes.fromhex(row['descriptorNow']),n,row['remaining'])
        for i,field in enumerate(('successor','following'),1):
            self.validate_slot(bytes.fromhex(row[field]),n+i,self.plan(n+i)['dx'])
        return shape

    def synthetic(self,mem,packet,size):
        step=self.windows[packet][0]-1
        row=self.initial(packet,step,size)
        n=row['n']
        raw=bytearray(self.descriptor(mem,n))
        raw[60:64]=row['remaining'].to_bytes(4,'little')
        return row|self.position(packet,step)|dict(descriptorNow=raw.hex(),
            successor=self.descriptor(mem,n+1).hex(),following=self.descriptor(mem,n+2).hex())



    def snapshot(self,args,observation,table,at,row):
        if len(args)==1:
            raw=args[0].read_bytes()
        elif len(args)==6:
            found=[]
            def save(t,data):
                if t==at:
                    found.append(data)
            observation(args,save,{at},at+1)
            raw,=found
        else:
            raise ValueError('Expected the prior observation or six simulation inputs')
        if len(raw)!=8736 or sha256(raw).hexdigest()!=row['memory'] or row['at']!=at:
            raise ValueError('Different memory or registers')
        head=self.ring[0]
        assert row['step']==self.step and row['n']==head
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
                assert b['vmax']**2-a['vmax']**2<=D
        assert sha256(b''.join(entries)).hexdigest()==table
        return mem

    def groups(self,g,cuts,op,cost):
        h.x.prior.division(op)
        paths={}
        for kind in sorted({self.name(k,d) for k in self.steps for d in (0,2)}):
            if kind=='wrapJoin':
                # The two lookups span ring indices 39 and 0 in opposite branches.
                rules=h.r.j.gates('old')
                del rules[0x30de4],rules[0x2845c]
                with patch.object(h.r.j,'gates',return_value=rules):
                    graph=prior.restrict(g,'roundJoin',cuts)
                assert {0x30e50,0x30de6,0x28486,0x2845e}<={v[0] for v in graph}
            else:
                graph=prior.restrict(g,kind,cuts)
            measure='join' if kind in ('roundJoin','wrapJoin') else kind
            curve=h.level.measure(graph,op,cost,measure)|dict(minFull=turn.prior.minimum(graph,op))
            paths[kind]=graph,curve
        return paths

    def validate(self,img,mem,rows,paths,cost):
        with patch.multiple(turn,slot=self.slot,plan=self.plan,locate=self.locate,
                            cadence=self.cadence,credit=self.credit,rounded=self.rounded,
                            period=self.period,descriptor=self.descriptor,
                            BASE=self.base,JOIN=self.join,CANCEL=()):
            return self.probes(img,mem,rows,paths,cost)

    def probes(self,img,mem,rows,paths,cost):
        seen,tops=set(),set()
        cases=0
        for row in rows:
            window=self.windows[row['packet']]
            z=struct.pack('<iiiii',*row['z'])
            for i in range(3):
                for d in (0,1,2,255):
                    offset=1600*(d%2)
                    cpu=turn.seed(img,mem,row,i,d,offset)
                    cpu.mem[0x45e:0x472]=z
                    if cpu.state()[-1]==7 and not i:
                        turn.service(cpu)
                    for k in range(*window):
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
                        tops.add(turn.check(cpu,mem,k,d,offset,row))
                        if k in self.join:
                            head=(self.locate(k-1)[0]+5)%40
                            lookups=[pc for pc,_,_ in cpu.trace if pc in (0x30e50,0x30de6)]
                            assert lookups==[0x30e50 if j%40==39 else 0x30de6 for j in (head,head+1)]
                            assert any(pc==0x28486 for pc,_,_ in cpu.trace)==(head==39)
                        assert cpu.mem[0x45e:0x472]==z
                        kind=self.name(k,d)
                        graph,curve=paths[kind]
                        h.p.verify(cpu,graph,curve,cost)
                        assert cpu.cy>=curve['minFull']
                        assert self.period(k)+curve['anchor'][0]-4>=3000
                        seen.add(kind)
                        cases+=1
                        if cpu.state()[-1]==7 and not (i and k in self.base):
                            turn.service(cpu)
                    if cpu.state()[-1]==7:
                        turn.service(cpu)
                    assert cpu.state()==(0,row['lead'],70,0,1,0,5)
        assert seen==set(paths) and tops=={(True,False),(True,True)}
        return cases

    def run(self,root,archive,sources,inputs,pins,at,table,previous,observe):
        if not __debug__:
            raise ValueError('Enable assertions')
        motion,state=[h.x.s.load(k,f.read_bytes(),sha)
            for (k,sha),f in zip(pins.items(),inputs[:2],strict=True)]
        assert motion['motion']==[previous.bind(row) for row in state['cuts']]
        mem=self.snapshot(inputs[2:],observe,table,at,state['cuts'][-1])
        img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
        paths=self.groups(g,cuts,op,cost)
        for k in paths.keys()&motion['paths'].keys():
            assert paths[k][1]==motion['paths'][k]
        rows=[self.synthetic(mem,p,s) for p in self.windows for s in (3,30,40)]
        assert all(self.bind(row)==self.trajectory(row['packet']) for row in rows)
        cases=self.validate(img,mem,rows,paths,cost)
        assert cases==36*len(self.steps)
        return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                    rxProof=False,table=table,at=at,motion=[self.trajectory(k) for k in self.windows],
                    cases=cases,paths={k:q for k,(_,q) in paths.items()})


section=Section(RING,4055,DX,DE,RATES,4073,prior.credit(4073),WINDOWS,((139,-1),(156,-2)))
BASE,JOIN,CANCEL,STEPS=section.base,section.join,(),section.steps
slot,descriptor,plan=section.slot,section.descriptor,section.plan
locate,energy,credit=section.locate,section.energy,section.credit
cadence,initial,validate_slot=section.cadence,section.initial,section.validate_slot
period,name,rounded=section.period,section.name,section.rounded
position,trajectory,bind=section.position,section.trajectory,section.bind
synthetic=section.synthetic


def run(root,archive,sources,*inputs):
    assert all(plan(n)==prior.plan(n) for n in range(102,106))
    assert credit(4206)==(12,-1,339,False) and credit(4207)==(12,0,339,False)
    assert energy(4421)-energy(4420)==217791 and section.delay(4420)==3086
    return section.run(root,archive,sources,inputs,PINS,AT,TABLE,prior,cut.prior.observe)


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXTAILX',json.dumps(run(*args),sort_keys=True))
