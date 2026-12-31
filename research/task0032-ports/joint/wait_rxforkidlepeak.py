"""X44 #2995. First acceleration, simultaneous base and advance, first brake at 500 ms."""
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkidleup as up

m,n,rank=up.m,up.n,up.rank
SPANS={256:(16,17),257:(27,28,29)}
PINS=up.PINS
MAX=3037**2
EXIT=2947**2


def energy(k):
    if type(k) is not int or not 15<=k<=30:
        raise ValueError('Different interior step')
    return min(MAX,k*m.D,EXIT+(31-k)*m.D)


def step(k):
    if k not in SPANS[256]+SPANS[257]:
        raise ValueError('Different step')
    prev,e,end=(energy(i) for i in (k-1,k,k+1))
    v,r,w=map(isqrt,(prev,e,end))
    cap=EXIT+(30-k)*m.D
    assert 0<31-k<=21 and cap<2**32 and EXIT<MAX<2**24
    assert e<=MAX and end==min(e+m.D,MAX,cap) and end>e-m.D
    assert v!=r or r!=3037 or e>EXIT
    assert (end==cap)==(k==29) and 4096<=r+w<8192
    phase=(-4*(k-1))%31
    before,lead=(speed*147//65536 for speed in (v,r))
    assert lead==6 and before==6-int(k==16) and (phase<4)==(k==16)
    return dict(x=up.FIRST+k,k=k,lead=lead,phase=(phase-4)%31,remaining=31-k,
                rate=r,period=31999999//(r+w)+1,after=end,brake=end==cap,
                kinds=['bothOld','bothNew'] if k==16 else ['plain'])


def initial(row,raw,packet):
    k=SPANS[packet][0]
    if (len(raw)!=8736 or sha256(raw).hexdigest()!=row['memory']
            or row['queue'][0]!=up.SLOT or row['minimum']<3 or row['queue'][3]<row['minimum']
            or row['descriptorNow']!=raw[up.SLOT:up.SLOT+65].hex()):
        raise ValueError('Unbound active raster slot')
    item=bytes.fromhex(row['descriptorNow'])
    assert item[:4]==bytes.fromhex('cf00009f') and struct.unpack_from('<IIII',item,4)==(31,0,0,4)
    assert struct.unpack_from('<IIIHHHHIB',item,40)==(EXIT,13714200,m.D//2,3037,0,2947,147,32-k,0)
    current=up.FIRST+k-1
    prev=isqrt(energy(k-1))
    m.cut.tc.same(row,dict(packet=packet,n=240,braking=0,horizon=21,remaining=32-k,
                 primary=31,step=current,lead=prev*147//65536,pending=0,neutral=True,
                 rate=isqrt(energy(k)),completed=prev,entryRate=3037,energy=energy(k),
                 reserve=EXIT,drive='46240000000000000001000100',phase=(-4*(k-1))%31,
                 posts=[],active0=[],curve='narrow',mask=517,nextA=None,
                 **m.cut.tc.settled(current,-5,-5)))
    m.cut.tc.timer(row)
    m.cut.retire(row,raw)
    lo,hi=current-1372,up.FIRST+SPANS[packet][-1]-1372
    job=m.fork.job
    assert list(job.heights(job.profile(),(lo,hi)))==[-5]*(hi-lo+1)
    return [step(i) for i in SPANS[packet]]


def path(graph,kind,cuts,op,cost):
    if kind not in ('plain','bothOld','bothNew'):
        raise ValueError('Different peak path')
    both=kind!='plain'
    rules=n.x.gates(both,True)
    rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31312,
                  0x2ee86:0x2ee88 if both else 0x2eeae,0x2eea8:0x2eeae,
                  0x2cdb2:0x2cdb4,0x2cdde:0x2cde0,0x2ca5a:0x2ca5c,0xddb8:0xddca,
                  0x2dcfa:0x2dcfe,0x2dd1e:0x2dd20,0x2dd48:0x2dd4a})
    if both:
        rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                      0x2ee36:0x2ee68})
    else:
        del rules[0xe7ae]
    for pc in (0x2dcea,0xe8f4,0x2ce02,0x2ce20,0x2ce8c):
        del rules[pc]
    dag=n.x.unfold(m.h.x.view(graph,rules),cuts)
    dag=m.h.x.view(dag,{0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    assert nx.is_directed_acyclic_graph(dag)
    pcs={u[0] for u in dag}
    assert not pcs&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                    0x2d236,0x2ca5e,0xd2c0,0x2cbaa,0x2cb2a,0x2cb58,
                    0x2dd98,0x2d1ac,0x2cde2}
    assert (0x2d450 in pcs)==(0x2ee88 in pcs)==(0x2ee72 in pcs)==both
    assert (0x2ee6a in pcs)==kind.endswith('New')
    for pc in (0x2d65e,0x2d694,0x2d960,0x2cdb4,0x2cdde,0x2cde0,0x31314,0x2aad0):
        n.p.one(dag,pc)
    return dag,m.h.level.fast.measure(dag,op,cost,kind)


def probe(cpu,raw,row,record,d,offset):
    k=record['k']
    slot=bytearray(raw[up.SLOT:up.SLOT+65])
    slot[60:64]=record['remaining'].to_bytes(4,'little')
    assert cpu.mem[up.SLOT:up.SLOT+65]==slot
    assert cpu.mem[0x168b:0x1690]==raw[0x168b:0x1690]
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==record['x']-1372
    assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
    assert cpu.get(0x688,4)==15 and cpu.get(0x694,4)==record['phase']
    assert cpu.get(0x792,4)==row['reserve'] and cpu.get(0x6a7,4)==21
    assert cpu.get(0x78f)==int(record['brake']) and cpu.get(0x6a3,4)==record['after']
    assert cpu.get(0x6ab,2)==isqrt(record['after']) and cpu.get(0x78c,2)==record['rate']
    assert cpu.get(0x221,4)==record['period']
    pcs={pc:t for pc,t,_ in cpu.trace}
    assert not cpu.get(0x4ff,4) and cpu.get(0x88,2)==offset+pcs[0x2d694]+1+record['period']
    assert (0x2ee72 in pcs)==(k==16)
    if k==16:
        assert cpu.samples==[pcs[0x2ee12]+1]
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if d<2 else 27)


def finish(cpu,count):
    for _ in range(count):
        pending=cpu.state()[0]
        assert cpu.state()[-1]==7
        cpu.vector(21)
        assert cpu.cy-2==(231 if pending else 145)
        assert cpu.state()==(max(pending-1,0),6,70,0,1,0,7 if pending else 5)


def linked(img,groups,cost,row,raw,steps):
    trials=0
    for phase in range(3):
        for d in (0,1,2,255):
            # Also run with an interior pulse and every pending state at the next X.
            for progress in (range(5) if row['packet']==256 else (0,)):
                offset=1600*(d%2)
                cpu=n.seed(img,phase,d,offset)
                cpu.mem[0x200:0x1690]=raw[0x200:0x1690]
                cpu.put(0x6e,5)
                cpu.put(0x88,row['top'],2)
                assert cpu.state()==(0,row['lead'],70,0,1,0,5)
                for record in steps:
                    cpu.put(0x35,2*int(d%2==0))
                    cpu.put(0x46,255)
                    cpu.put(0x47,(255+d)%256)
                    kind=record['kinds'][0 if d<2 else -1]
                    dag,q=groups[kind]
                    before=cpu.state()
                    nested=progress==4 and record['k']==16
                    if nested:
                        with patch.object(m.h.r,'service',m.turn.service),m.h.old.lead.pulse(cpu) as events:
                            cpu.vector(17)
                        assert events==[231]
                    else:
                        cpu.vector(17)
                    n.p.verify(cpu,dag,q,cost)
                    probe(cpu,raw,row,record,d,offset)
                    if record['k']==16:
                        assert cpu.state()==(2-int(nested),6,70,0,1,0,7)
                        finish(cpu,0 if nested else progress)
                    else:
                        assert cpu.state()==before
                    trials+=1
                if cpu.state()[-1]==7:
                    finish(cpu,cpu.state()[0]+1)
                assert cpu.state()==(0,6,70,0,1,0,5)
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
    assert trials==156
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,cases=trials,steps=flight,paths={k:q for k,(_,q) in groups.items()})


if __name__=='__main__':
    print('WAIT_RXFORKIDLEPEAK',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
