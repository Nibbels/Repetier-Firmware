"""Controller prefix at the first positive grant after V1 N58, model clocks.

Run in CPython with assertions and NumPy. Supply the output directory from
grant_open.py plus independent SHA-256 values of aligned and aligned.open.
No argument runs arithmetic controls. No hardware claim.
"""
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from solo_joint_cpu import partition
from joint.wait_ack import missed

FRAME=640


def project(rows,begin,end,points):
    """Charge each interrupt once. Ignore its interrupted foreground slot."""
    tick=begin
    cost=Counter()
    slots=[]
    for a,b,v in partition(rows,begin,end):
        assert tick==a<b
        left,right=bisect_left(points,a),bisect_left(points,b)
        if v:
            assert left==right
        else:
            slots.extend(cost[0]+p-a for p in points[left:right])
        cost[v]+=b-a
        tick=b
    assert tick==end and slots and sum(cost.values())==end-begin
    assert len(slots)==bisect_left(points,end)
    assert 0<slots[0]<=slots[-1]<cost[0]
    return cost,slots


def lower(work,slots,queued,k,write=74,rx=82,irq=10):
    """k RX reads finished, regular TX only. Ignore all PWM charges."""
    assert work>slots[-1] and queued>0 and k>=0
    assert min(write,rx)>=irq>0
    # Up to 640 initial clocks of unavailability. Then an arbitrary
    # closed interval of 640 foreground clocks per selection that writes.
    uncovered=missed([p for p in slots if p>FRAME],queued-1,span=FRAME)
    # A missing slot costs a higher vector. It can itself be one
    # of the RX calls, so never add these two bounds together.
    rows=[(work+write*n+max(irq*lost,rx*k),n,lost)
          for n,lost in enumerate(uncovered)]
    # Allow TX to be disabled for free after the last byte.
    rows.append((work+write*queued+rx*k,queued,0))
    return min(rows),uncovered


def assess(work,slots,queued,first,count,rx=82):
    assert 1<=first<=FRAME and count>=3
    # Increase k by one: elapsed lower bound increases by at most
    # rx, while the admissible latest start increases by 640.
    assert 0<rx<FRAME
    k=count-3
    (spent,n,lost),gaps=lower(work,slots,queued,k,rx=rx)
    limit=first+FRAME*k
    return dict(earliest=spent,thirdLast=limit,margin=spent-limit,
                minimizingWrites=n,uncovered=lost,byWrites=gaps)


def measure(d,observed):
    assert d['focus']=='aligned'
    t0,t1=d['commands'][50:52]
    row,=[r for r in observed if t0<r[0]<t1]
    begin,n,control,points,grants=row
    assert n>0 and control==0xb8 and [begin,n] in d['controllers']
    hot,bed=grants
    assert begin<hot<bed<t1
    assert all([t,0,6,0,5] in d['temperatures'] for t in grants)
    assert points==sorted(set(points))
    rows=d['rows']
    cost,slots=project(rows,begin,hot,points)
    events=[e for e in d['txevents'] if begin<=e[0]<t1]
    assert (events[0][4]-events[0][5])%64==n
    published=next(e[0] for e in events if e[2]==0x66a)
    assert bed<published<t1
    assert not any(e[2]==0xc1 and e[3]&32 for e in events if e[0]<hot)
    raw=bytes(e[3] for e in events if e[2]==0xc6 and e[0]<hot)
    assert raw==b'busy: processing\r\n'[-n:] and len(raw)==n
    tx=[b-a for _,a,b in rows['26'] if begin<=a<hot]
    assert tx==[74]*n+[61] and cost[26]==sum(tx)
    packets=d['packets']
    assert [r[0] for r in packets[43:50]]==list(range(58,65))
    assert all(a[2]==b[1] for a,b in zip(packets[43:48],packets[44:49]))
    assert packets[48][1]<=begin<packets[48][2]
    assert d['acks'][44]==[59,packets[49][1]-FRAME]
    assert packets[49][1]>=published+7*FRAME
    rx=[(due,a,b) for due,a,b in rows['25'] if begin<=due<published]
    first=rx[0][0]-begin
    assert [u for u,_,_ in rx]==list(range(begin+first,packets[48][2]+1,FRAME))
    assert not any(u<begin<b for u,_,b in rows['25'])
    assert all(b-a==82 and b<hot for u,a,b in rx)
    count=len(rx)
    assert cost[25]==count*82
    reference=assess(cost[0],slots,n,first,count)
    earlier=assess(cost[0],slots,min(n,17),170,16)
    return dict(begin=begin,first=first,remaining=count,n=n,own=cost[0],
                open=len(slots),cost=dict(cost),actual=reference,
                shifted16=earlier,releaseProof=False)


def controls():
    assert missed([1,641,642],1)==[3,1]
    assert lower(643,[1,640,641,642],1,1)[0]==(725,0,2)
    assert lower(643,[1,640,641,642],1,0)[0]==(663,0,2)
    dense=list(range(1,6698))
    assert assess(6698,dense,17,170,16)['margin']==14
    assert assess(6698,dense,17,184,16)['margin']==0
    assert assess(6698,dense,17,185,16)['margin']==-1
    assert assess(6698,dense,9,170,16)['margin']<0
    assert assess(6698,dense,17,170,16,rx=66)['margin']<0


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (1,4):
        raise SystemExit(__doc__)
    controls()
    if len(sys.argv)==4:
        root=Path(sys.argv[1])
        def load(name,pin):
            raw=(root/name).read_bytes()
            assert sha256(raw).hexdigest()==pin
            return json.loads(raw)
        print(json.dumps(measure(load('aligned',sys.argv[2]),
                                 load('aligned.open',sys.argv[3]))))
