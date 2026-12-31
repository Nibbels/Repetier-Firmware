"""X44 #2995. Early acceleration steps X8171, X8175 and X8176 after a 500 ms pause."""
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import struct
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkmove as m

n,rank=m.h.r.n,m.cut.rank
PINS={'FORKFGSPAN':'c1980a6550cdfdea3092e18a186d4c36cd67390ef9e377ee308d0281317fa296'}
SPANS={254:(3,),255:(7,8)}
FIRST=8168
SLOT=m.slot(240)


def rate(step):
    if type(step) is not int or not 1<=step<=9:
        raise ValueError('Different acceleration step')
    return isqrt(step*m.D)


def step(k):
    if k not in SPANS[254]+SPANS[255]:
        raise ValueError('Different acceleration window')
    phase=(-4*(k-1))%31
    base=phase<4
    before=rate(k-1)*147//65536
    lead,rem=divmod(rate(k)*147,65536)
    assert rem and lead-before in (0,1) and not (base and lead>before)
    assert (k+1)*m.D<2947**2<3037**2<2**24
    assert 31-k>21 and rate(k-1)<rate(k)<rate(k+1)
    total=rate(k)+rate(k+1)
    assert 2048<=total<4096
    label='base' if base else 'lead' if lead>before else None
    return dict(x=FIRST+k,k=k,lead=lead,phase=(phase-4)%31,remaining=31-k,
                rate=rate(k),period=31999999//total+1,
                kinds=[label+t for t in ('Old','New')] if label else ['plain'])


def initial(row,raw,packet):
    k=SPANS[packet][0]
    if (len(raw)!=8736 or sha256(raw).hexdigest()!=row['memory']
            or row['queue'][0]!=SLOT or row['queue'][3]<3 or row['minimum']<3
            or row['descriptorNow']!=raw[SLOT:SLOT+65].hex()):
        raise ValueError('Unbound active raster slot')
    item=raw[SLOT:SLOT+65]
    assert item[:4]==bytes.fromhex('cf00009f') and struct.unpack_from('<IIII',item,4)==(31,0,0,4)
    assert struct.unpack_from('<IIIHHHHIB',item,40)==(2947**2,13714200,m.D//2,3037,0,2947,147,32-k,0)
    assert row['queue'][1:]==[5,5+row['minimum'],row['minimum']]
    current=FIRST+k-1
    m.cut.tc.same(row,dict(packet=packet,n=240,braking=0,horizon=21,remaining=32-k,
                 primary=31,step=current,lead=rate(k-1)*147//65536,pending=0,neutral=True,
                 rate=rate(k),completed=rate(k-1),entryRate=3037,energy=k*m.D,
                 reserve=2947**2,drive='46240000000000000001000100',phase=(-4*(k-1))%31,
                 posts=[],active0=[],curve='narrow',mask=519 if packet==254 else 517,
                 nextA=31676890 if packet==254 else None,**m.cut.tc.settled(current,-5,-5)))
    m.cut.tc.timer(row)
    m.cut.retire(row,raw)
    lo,hi=current-1372,FIRST+SPANS[packet][-1]-1372
    job=m.fork.job
    assert list(job.heights(job.profile(),(lo,hi)))==[-5]*(hi-lo+1)
    return [step(i) for i in SPANS[packet]]


def path(graph,kind,cuts,op,cost):
    """N16 interior with reserve below the peak. Keep the horizon comparison."""
    if kind not in ('plain','leadOld','leadNew','baseOld','baseNew'):
        raise ValueError('Unknown early path')
    booking=kind!='plain'
    rules=n.x.gates(kind.startswith('base'),True)
    rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31312,
                  0x2ee86:0x2ee88 if kind.startswith('lead') else 0x2eeae,0x2eea8:0x2eeaa,
                  0x2cdb2:0x2cdb4,0x2ca5a:0x2ca5c,0xddb8:0xddca})
    assert rules[0x2cdde]==0x2cde2
    if booking:
        rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                      0x2ee36:0x2ee68})
    else:
        del rules[0xe7ae]
    dag=n.x.unfold(m.h.x.view(graph,rules),cuts)
    dag=m.h.x.view(dag,{0x2cb1e:0x2cb4a})
    assert nx.is_directed_acyclic_graph(dag)
    pcs={u[0] for u in dag}
    assert not pcs&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                    0x2d236,0x2ca5e,0xd2c0,0x2cbaa,0x2aad0,0x2cb2a,0x2dc04,
                    0x2dd98,0x2d1ac,0x2cde0}
    assert (0x2d450 in pcs)==kind.startswith('base')
    assert (0x2ee88 in pcs)==kind.startswith('lead')
    assert (0x2ee6a in pcs)==kind.endswith('New') and (0x2ee72 in pcs)==booking
    for pc in (0x2d65e,0x2d694,0x2d960,0x2cdb4,0x2cdde,0x2cde2,0x31314,0xe802):
        n.p.one(dag,pc)
    return dag,n.measure(dag,op,cost,kind)


def probe(cpu,raw,row,record,d,offset):
    k=record['k']
    slot=bytearray(raw[SLOT:SLOT+65])
    slot[60:64]=record['remaining'].to_bytes(4,'little')
    assert cpu.mem[SLOT:SLOT+65]==slot
    assert cpu.mem[0x168b:0x1690]==raw[0x168b:0x1690]
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==record['x']-1372
    assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
    assert cpu.get(0x688,4)==15 and cpu.get(0x694,4)==record['phase']
    assert cpu.get(0x792,4)==row['reserve'] and cpu.get(0x6a7,4)==21 and not cpu.get(0x78f)
    assert cpu.get(0x6a3,4)==(k+1)*m.D and cpu.get(0x6ab,2)==rate(k+1)
    assert cpu.get(0x78c,2)==rate(k) and cpu.get(0x221,4)==record['period']
    pcs={pc:t for pc,t,_ in cpu.trace}
    assert not cpu.get(0x4ff,4) and cpu.get(0x88,2)==offset+pcs[0x2d694]+1+record['period']
    assert (0x2ee72 in pcs)==(k!=3)
    if k!=3:
        assert cpu.samples==[pcs[0x2ee12]+1] and cpu.get(0x47)==(255+min(d,2))%256
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if d<2 else 27)
    assert cpu.state()==(int(k!=3),record['lead'],70,0,1,0,5 if k==3 else 7)


def linked(img,groups,cost,row,raw,steps):
    trials=0
    for phase in range(3):
        for d in (0,1,2,255):
            for offset in (0,1600):
                cpu=n.seed(img,phase,d,offset)
                cpu.mem[0x200:0x1690]=raw[0x200:0x1690]
                cpu.put(0x6e,row['mask']&255)
                cpu.put(0x88,row['top'],2)
                if row['nextA'] is not None:
                    m.charge(cpu,145)
                for record in steps:
                    cpu.put(0x35,2*int(d%2==0))
                    cpu.put(0x46,255)
                    cpu.put(0x47,(255+d)%256)
                    kind=record['kinds'][0 if d<2 else -1]
                    dag,q=groups[kind]
                    assert cpu.state()==(0,rate(record['k']-1)*147//65536,70,0,1,0,5)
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
    assert len(reports)==len(PINS)
    fg,=rank.prior.load(PINS,reports)
    packets=fg['branches']['500']['cuts']
    img,g,cuts,op,cost=m.h.r.prepare(root,archive,sources)
    assert op(0x2cdb2)==('brcc','.+46') and op(0x2cdde)==('brcs','.+2')
    assert op(0x2cdb4)==('lds','r24, 0x06a7')
    kinds={name for ks in SPANS.values() for k in ks for name in step(k)['kinds']}
    groups={name:path(g,name,cuts,op,cost) for name in sorted(kinds)}
    flight={}
    trials=0
    for packet in SPANS:
        row=packets[str(packet)]
        raw=(directory/f"500-{row['at']}").read_bytes()
        steps=initial(row,raw,packet)
        trials+=linked(img,groups,cost,row,raw,steps)
        flight[packet]=steps
    assert trials==72
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,cases=trials,steps=flight,paths={k:q for k,(_,q) in groups.items()})


if __name__=='__main__':
    print('WAIT_RXFORKIDLEUP',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
