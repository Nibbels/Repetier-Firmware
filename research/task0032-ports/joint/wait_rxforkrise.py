"""X44 #2995. Linked acceleration paths around the two stationary starts at 275 ms."""
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkmodes as modes, wait_rxforkidleup as up

m,n,rank=up.m,up.n,up.rank
PINS={'FORKFGSPAN':up.PINS['FORKFGSPAN'],
      'FORKMODES':'2dfcb2e65dd7f16e2ce16574ee2c98201b8c006732d3a348c95fc8824a8e0d87'}
# Slot, origin before X1, length, gain, maximum, reserve, horizon.
PLAN={236:(8168,31,147,2533,0,15),237:(8199,30,152,2455,2455**2,14)}
SPANS={251:(236,(4,)),252:(236,(9,10)),258:(237,(3,4)),259:(237,(8,9))}


def step(slot,k):
    if (type(k) is not int or not any(a==slot and k in steps for a,steps in SPANS.values())):
        raise ValueError('Different acceleration step')
    origin,dx,gain,maximum,reserve,horizon=PLAN[slot]
    before,rate,after=(isqrt(i*m.D) for i in (k-1,k,k+1))
    phase=(-4*(k-1))%dx
    base=phase<4
    old=before*gain//65536
    lead,rest=divmod(rate*gain,65536)
    assert 0<before<rate<after<maximum and (k+1)*m.D<maximum**2<2**24
    assert horizon==1+(maximum**2-1)//m.D and dx-k>horizon
    assert (maximum**2<=reserve)==(slot==237)
    assert rest and lead-old in (0,1) and not (base and lead>old)
    assert 2048<=rate+after<8192
    action='base' if base else 'lead' if lead>old else None
    labels=[action+t for t in ('Old','New')] if action else ['plain']
    return dict(x=origin+k,k=k,lead=lead,priorLead=old,phase=(phase-4)%dx,
                remaining=dx-k,rate=rate,period=31999999//(rate+after)+1,
                kinds=labels,action=action)


def initial(row,raw,packet,projection):
    slot,ks=SPANS[packet]
    begin=m.slot(slot)
    origin,dx,gain,maximum,reserve,horizon=PLAN[slot]
    k=ks[0]
    item=raw[begin:begin+65]
    if (len(raw)!=8736 or sha256(raw).hexdigest()!=row['memory']
            or row['queue'][0]!=begin or row['minimum']<3 or row['queue'][3]<row['minimum']
            or row['descriptorNow']!=item.hex()):
        raise ValueError('Unverified slot or RAM')
    assert item[:4]==bytes.fromhex('8f00009f' if slot==236 else 'cf00009f')
    assert struct.unpack_from('<IIII',item,4)==(dx,0,0,4)
    if slot==237:
        assert int.from_bytes(item[40:44],'little')==reserve
    assert struct.unpack_from('<IHHHHIB',item,48)==(m.D//2,maximum,0,maximum if slot==237 else 0,
                                                  gain,dx-k+1,0)
    current=origin+k-1
    prev=isqrt((k-1)*m.D)
    carry=[['B',28574426]] if packet==259 else []
    m.cut.tc.same(row,dict(packet=packet,n=slot,braking=0,horizon=horizon,remaining=dx-k+1,
                 primary=dx,step=current,lead=prev*gain//65536,pending=0,neutral=True,
                 rate=isqrt(k*m.D),completed=prev,entryRate=maximum,energy=k*m.D,
                 reserve=reserve,drive=m.turn.DRIVE,phase=(-4*(k-1))%dx,
                 posts=[],active0=carry,curve='narrow',mask=517,nextA=None,
                 **m.cut.tc.settled(current,-5,-5)))
    m.cut.tc.timer(row)
    m.cut.retire(row,raw)
    lo,hi=current-1372,origin+ks[-1]-1372
    job=m.fork.job
    assert list(job.heights(job.profile(),(lo,hi)))==[-5]*(hi-lo+1)
    records=[step(slot,i) for i in ks]
    assert projection['kind']=='variable' and projection['at']==row['at']
    for rec,mode in zip(records,projection['steps'],strict=True):
        assert all(rec[key]==mode[key] for key in ('x','rate','lead','period'))
        assert (rec['action'] or 'none')==('lead' if mode['action']=='advance' else mode['action'])
    return records


def path(graph,slot,kind,cuts,op,cost):
    if slot==236:
        return up.path(graph,kind,cuts,op,cost)
    if slot!=237 or kind not in ('plain','leadOld','leadNew','baseOld','baseNew'):
        raise ValueError('Different acceleration graph')
    dag=n.restrict(graph,kind,cuts)
    return dag,n.measure(dag,op,cost,kind)


def probe(cpu,raw,row,record,d,offset):
    k=record['k']
    begin=m.slot(row['n'])
    desc=bytearray(raw[begin:begin+65])
    desc[60:64]=record['remaining'].to_bytes(4,'little')
    assert cpu.mem[begin:begin+65]==desc
    assert cpu.mem[0x168b:0x1690]==raw[0x168b:0x1690]
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==record['x']-1372
    assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
    assert cpu.get(0x688,4)==row['primary']//2 and cpu.get(0x694,4)==record['phase']
    assert cpu.get(0x792,4)==row['reserve'] and cpu.get(0x6a7,4)==row['horizon']
    assert not cpu.get(0x78f) and cpu.get(0x6a3,4)==(k+1)*m.D
    assert cpu.get(0x6ab,2)==isqrt((k+1)*m.D) and cpu.get(0x78c,2)==record['rate']
    assert cpu.get(0x221,4)==record['period']
    pcs={pc:t for pc,t,_ in cpu.trace}
    assert not cpu.get(0x4ff,4) and cpu.get(0x88,2)==offset+pcs[0x2d694]+1+record['period']
    assert (0x2cdb4 in pcs)==(row['n']==236) and 0x2cde2 in pcs
    assert (0x2d450 in pcs)==(record['action']=='base')
    assert (0x2ee88 in pcs)==(record['action']=='lead')
    armed=bool(record['action'])
    assert (0x2ee72 in pcs)==armed
    if armed:
        assert cpu.samples==[pcs[0x2ee12]+1] and cpu.get(0x47)==(255+min(d,2))%256
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if d<2 else 27)
    assert cpu.state()==(int(armed),record['lead'],70,0,1,0,7 if armed else 5)


def linked(img,groups,cost,row,raw,steps):
    trials=0
    for phase in range(3):
        for d in (0,1,2,255):
            for offset in (0,1600):
                cpu=n.seed(img,phase,d,offset)
                cpu.mem[0x200:0x1690]=raw[0x200:0x1690]
                cpu.put(0x6e,5)
                cpu.put(0x88,row['top'],2)
                for record in steps:
                    cpu.put(0x35,2*int(d%2==0))
                    cpu.put(0x46,255)
                    cpu.put(0x47,(255+d)%256)
                    kind=record['kinds'][0 if d<2 else -1]
                    dag,q=groups[row['n']][kind]
                    assert cpu.state()==(0,record['priorLead'],70,0,1,0,5)
                    cpu.vector(17)
                    n.p.verify(cpu,dag,q,cost)
                    probe(cpu,raw,row,record,d,offset)
                    if cpu.state()[-1]==7:
                        m.charge(cpu,231)
                        m.charge(cpu,145)
                    assert cpu.state()==(0,record['lead'],70,0,1,0,5)
                    trials+=1
    return trials


def run(root,archive,sources,directory,*reports):
    if not __debug__ or len(reports)!=len(PINS):
        raise ValueError('Expected FORKFGSPAN and FORKMODES')
    fg,projection=rank.prior.load(PINS,reports)
    packets=fg['branches']['275']['cuts']
    inputs={}
    for packet in SPANS:
        row=packets[str(packet)]
        raw=(directory/f"275-{row['at']}").read_bytes()
        steps=initial(row,raw,packet,projection['branches']['275']['packets'][str(packet)])
        inputs[packet]=(row,raw,steps)
    img,g,cuts,op,cost=m.h.r.prepare(root,archive,sources)
    assert op(0x2cdb2)==('brcc','.+46') and op(0x2cdde)==('brcs','.+2')
    assert op(0x2cdb4)==('lds','r24, 0x06a7')
    groups={}
    for slot in PLAN:
        kinds={kind for row,_,steps in inputs.values() if row['n']==slot
               for r in steps for kind in r['kinds']}
        groups[slot]={k:path(g,slot,k,cuts,op,cost) for k in sorted(kinds)}
    trials=sum(linked(img,groups,cost,*a) for a in inputs.values())
    assert trials==168
    curves={slot:{k:q for k,(_,q) in group.items()} for slot,group in groups.items()}
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,cases=trials,steps={p:a[2] for p,a in inputs.items()},paths=curves)


if __name__=='__main__':
    print('WAIT_RXFORKRISE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
