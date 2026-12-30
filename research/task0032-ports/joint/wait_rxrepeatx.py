"""X44 #2995. Timer1 across the two uses of N56 and the N91..97 RX windows."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxhighx as h, wait_rxhighcut as cut

PERIOD,RATE=h.PERIOD,h.RATE
WINDOWS={91:(2636,2642),92:(2674,2680),93:(2706,2712),94:(2743,2749),
         95:(2775,2781),96:(2812,2819),97:(2845,2851)}
BASE=(2638,2675,2744,2775,2812)
JOIN=(2743,)
PINS={'HIGHX':'19124a9397fac9455bbf96bd92118dab9d0f1388ea4c8ea120cc18584f48324c',
      'HIGHCUT':'9d46e5db448d8dce71c334e4bf624fb49e789bfa43b0cdb2cfe92c824d6b81f8'}


def period(k):
    if type(k) is not int or not any(a<=k<b for a,b in WINDOWS.values()):
        raise ValueError('Expected an N91..97 step')
    return PERIOD


def name(k,distance):
    period(k)
    if type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected OCR0A distance')
    if k in JOIN:
        return 'join'
    return ('baseOld' if distance<2 else 'baseNew') if k in BASE else 'plain'


def actions(k):
    """Use the line before X for the E accumulator and the line after X for Advance."""
    n,repeat=cut.locate(k-1)
    a=cut.plan(n,repeat)
    phase=(-a['de']*(k-a['first']))%a['dx']
    end=k==a['last']
    b=cut.plan(*cut.locate(k))
    assert b['exitEnergy']==RATE**2==b['ceiling'] and b['vmax']==RATE
    amount,rest=divmod(RATE*b['advance'],65536)
    assert amount==17 and rest and PERIOD==2086
    if end:
        assert phase==a['de'] and b['first']==k+1
        assert b['dx']*cut.D//2>b['exitEnergy']>>5
    return phase<a['de'],end


def trajectory(packet):
    if type(packet) is not int or packet not in WINDOWS:
        raise ValueError('Expected N91..97')
    first,stop=WINDOWS[packet]
    booked,joins=[],[]
    for k in range(first,stop):
        base,end=actions(k)
        if base:
            booked.append(k)
        if end:
            assert cut.locate(k)[0]==cut.locate(k-1)[0]+1
            joins.append(k)
    assert booked==[k for k in BASE if first<=k<stop]
    assert joins==[k for k in JOIN if first<=k<stop]
    return dict(first=first,stop=stop,base=booked,joins=joins,period=PERIOD)


def validate_slot(raw,n,repeat,left):
    a=cut.plan(n,repeat)
    flags=32*int(n==56)+64*repeat
    if (len(raw)!=65 or raw[:4]!=bytes((207,flags,0,159))
            or struct.unpack_from('<IIII',raw,4)!=(a['dx'],0,0,a['de'])
            or struct.unpack_from('<IIIHHHHIB',raw,40)!=(RATE**2,a['gain'],cut.D//2,
                RATE,a['start'],a['end'],a['advance'],left,0)):
        raise ValueError('Different grid entry or repetition',n,repeat)


def bind(row):
    packet=row['packet']
    shape=trajectory(packet)
    step=shape['first']-1
    n,repeat=cut.locate(step)
    size=row['queue'][-1]
    expected=cut.cadence(n,repeat,step)|dict(step=step,n=n,repeat=repeat,mask=517,pending=0,
        drive='46240000000000000001000100',queue=[cut.slot(n),(n+5)%40,(n+5+size)%40,size])
    if not 3<=size<=40 or any(row[k]!=v for k,v in expected.items()):
        raise ValueError('Different queue, cadence or credit')
    validate_slot(bytes.fromhex(row['descriptorNow']),n,repeat,row['remaining'])
    for i,field in enumerate(('successor','following'),1):
        validate_slot(bytes.fromhex(row[field]),n+i,0,cut.plan(n+i)['dx'])
    return shape


def active(mem,n,repeat,left):
    raw=bytearray(cut.descriptor(mem,n))
    raw[1]|=64*repeat
    raw[60:64]=left.to_bytes(4,'little')
    return bytes(raw)


def seed(img,mem,row,i,d,offset):
    n=row['n']
    slots={t:cut.slot(t) for t in range(n,n+3)}
    with patch.multiple(h.z,slot=slots.__getitem__,plan=cut.plan,
                        descriptor=lambda data,t:data[slots[t]:slots[t]+65]):
        cpu=h.level.seed(img,mem,row|dict(top=3200),i,d,offset)
    a=slots[n]
    cpu.mem[a:a+65]=bytes.fromhex(row['descriptorNow'])
    cpu.mem[0xa39:0xa46]=bytes.fromhex(row['drive'])
    return cpu


def step(cpu,mem,k,d,offset,row):
    base,end=actions(k)
    cpu.put(0x35,2*int(d%2==0))
    if base:
        cpu.put(0x46,255)
        cpu.put(0x47,(255+d)%256)
        with patch.object(h.r,'service',h.service),h.old.lead.pulse(cpu) as events:
            cpu.vector(17)
        assert events==[231]
    else:
        cpu.vector(17)
    n,repeat=cut.locate(k)
    # The repeat and the ordinary join both initialize a new run at count zero.
    with patch.multiple(h,slot=cut.slot,segment=lambda t:cut.locate(t)[0],
                       plan=lambda t:cut.plan(t,repeat),BASE=(k,) if base else (),
                       JOIN=(k,) if end else ()):
        top=h.check(cpu,k,d,offset,row)
    left=cut.plan(n,repeat)['last']-k
    assert cut.descriptor(cpu.mem,n)==active(mem,n,repeat,left)
    assert cpu.get(0x168d)==(n+5)%40 and cpu.get(0x168e)==row['queue'][2]
    return top


def bridge(img,mem,rows):
    """State transfer only. Neither boundary is in an RX window."""
    a,b=rows[:2]
    assert cut.locate(a['step'])==(56,0) and cut.locate(b['step'])==(56,1)
    cpu=seed(img,mem,a,0,2,0)
    end=cut.plan(56,1)['last']
    changes=[]
    for k in range(a['step']+1,end+2):
        step(cpu,mem,k,2,0,a)
        if cpu.state()[-1]==7:
            h.service(cpu)
        if k==b['step']:
            assert cut.descriptor(cpu.mem,56).hex()==b['descriptorNow']
        if cut.locate(k-1)!=cut.locate(k):
            n,repeat=cut.locate(k)
            changes.append((k,n,repeat,cpu.get(0x168f),cpu.get(cut.slot(n)+1)))
    assert changes==[(2652,56,1,29,96),(2682,57,0,28,0)]
    return [list(q) for q in changes]


def validate(img,mem,rows,groups,cost):
    seen,tops=set(),set()
    for row in rows:
        window=WINDOWS[row['packet']]
        for i in range(3):
            for d in (0,1,2,255):
                offset=1600*(d%2)
                cpu=seed(img,mem,row,i,d,offset)
                for k in range(*window):
                    tops.add(step(cpu,mem,k,d,offset,row))
                    kind=name(k,d)
                    g,curve=groups[kind]
                    h.p.verify(cpu,g,curve,cost)
                    assert cpu.cy>=curve['minFull']
                    seen.add(kind)
                    if cpu.state()[-1]==7 and not (i and k in BASE):
                        h.service(cpu)
                if cpu.state()[-1]==7:
                    h.service(cpu)
                assert cpu.state()==(0,17,70,0,1,0,5)
    assert seen==set(groups) and tops=={(a,b) for a in (True,False) for b in (True,False)}


def minimum(graph,op):
    # edge_cycles keeps the upper cost when a conditional branch and
    # fallthrough coincide. Check every edge before using any lower span.
    for u,v,data in graph.edges(data=True):
        ins=op(u[0])[0]
        if ins.startswith('br'):
            lower=1 if v[0]==u[0]+2 else 2
        elif ins in ('cpse','sbrc','sbrs','sbic','sbis'):
            delta=v[0]-u[0]
            assert delta in (2,4,6)
            lower=delta//2
        else:
            continue
        if data['weight']!=lower:
            raise ValueError('Different minimum and maximum edge prices',u,v)
    w=h.w
    return w.ADMIT+nx.shortest_path_length(graph,w.START,w.END,weight='weight')+w.RETI


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    previous,state=[h.x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:2],strict=True)]
    assert previous['motion']==[h.bind(row) for row in state['cuts']]
    mem=h.snapshot(inputs[2:])
    assert sha256(mem[cut.slot(48):cut.slot(64)+65]).hexdigest()==state['table']==cut.TABLE
    rows=state['extra']
    assert [row['packet'] for row in rows]==list(WINDOWS)
    motion=[bind(row) for row in rows]
    for row in rows:
        n=row['n']
        assert row['descriptorNow']==active(mem,n,row['repeat'],row['remaining']).hex()
        assert row['successor']==cut.descriptor(mem,n+1).hex()
        assert row['following']==cut.descriptor(mem,n+2).hex()
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    h.x.prior.division(op)
    groups={}
    for kind in h.NAMES:
        graph=h.restrict(g,kind,cuts)
        curve=h.level.measure(graph,op,cost,kind)
        assert curve==previous['paths'][kind]
        groups[kind]=graph,curve|dict(minFull=minimum(graph,op))
    changes=bridge(img,mem,rows)
    validate(img,mem,rows,groups,cost)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,table=cut.TABLE,transitions=changes,motion=motion,
                cases=12*sum(b-a for a,b in WINDOWS.values()),
                paths={k:q for k,(_,q) in groups.items()})


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXREPEATX',json.dumps(run(*args),sort_keys=True))
