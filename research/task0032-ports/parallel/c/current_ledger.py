"""Partial V1 histories. Reconcile both UARTs through the last observed store."""
from bisect import bisect_right as count
from collections import defaultdict
from itertools import accumulate

from . import transport
from joint import solo_focus_tx as uart

FRAME=640


def bind(d,placed):
    """Only addresses are normalized. No values, event times or input bytes."""
    ram,stores,depths,guards,txpcs,observer=placed
    rxmap={ram[k]:k for k in (transport.RX,transport.TAIL,transport.CMD)}
    txmap={ram[k]:k for k in (uart.HEAD,uart.TAIL)}
    txmap.update({observer[k]:k for k in (uart.REGULATE,uart.GRANT)})
    events=[[t,txpcs[pc],txmap.get(tag,tag),*more] for t,pc,tag,*more in d['txevents']]
    return dict(d,storage=[[t,rxmap[a],u,v,stores[pc],q] for t,a,u,v,pc,q in d['storage']],
                txevents=events,depths=[[t,q,depths[pc],n] for t,q,pc,n in d['depths']],
                guards=[[t,n,guards[pc],*more] for t,n,pc,*more in d['guards']])


def motion(d):
    level=0
    stamps,levels,releases=[],[],[]
    pubs=defaultdict(list)
    for t,q,pc,n in d['depths']:
        assert 0<=q<=40 and n==7+count(d['commands'],t)
        if pc==0x1707a:
            assert q==level+1
            pubs[n].append((t,q))
        else:
            assert pc==0x28484 and q==level-1
            releases.append([t,q])
        stamps.append(t)
        levels.append(q)
        level=q
    assert releases==[r[:2] for r in d['retired']]
    transport.ordered(stamps)
    def depth(t):
        k=count(stamps,t)
        return levels[k-1] if k else 0
    return depth,pubs


def send(d,depth):
    """The cut can leave published bytes in the ring and a final IRQ unfinished."""
    first=d['states'][4]
    origin=first['at']
    raw=d['tx'][first['tx']:].encode('latin1')
    irqs=[r for r in d['rows']['26'] if r[1]>origin]
    selected=[r for r in d['txSelections'] if r[0]>origin]
    assert [r[1] for r in irqs]==[r[0] for r in selected]
    pubs,writes,ends,tails,services=[],[],[],[],[]
    regs,temps=[],[]
    h=b=first['tx']%64
    ctrl,last=0x98,origin
    for t,pc,tag,v,head,tail,mask,q,en,n in d['txevents']:
        assert t>last and pc in uart.PCS[tag] and (head,tail,mask)==(h,b,ctrl)
        assert q==depth(t) and en in (5,7)
        last=t
        used=(h-b)%64
        assert used==len(pubs)-len(tails)
        if len(tails)<len(writes):
            assert tag==uart.TAIL and v==(b+1)%64
            b=v
            tails.append(t)
        elif tag==uart.HEAD:
            number=(v-h)%64
            assert 0<number<=63-used
            if pc==0x2a0a2:
                assert number==1
            pubs.extend([t]*number)
            h=v
        elif tag==uart.CTRL and v==0xb8:
            assert ctrl==0x98 and used and pc!=0x29f1c
            ctrl=v
        elif tag in (uart.CTRL,uart.DATA):
            k=len(services)
            irq=irqs[k]
            assert ctrl==0xb8 and irq[1]<t and (len(irq)==2 or t<irq[2])
            if tag==uart.CTRL:
                assert not used and v==0x98 and pc==0x29f1c
                ctrl=v
            else:
                assert used and v==raw[len(writes)]
                prev=ends[-1] if ends else 0
                assert t>=prev-FRAME
                writes.append(t)
                ends.append(max(prev,t)+FRAME)
            services.append([*selected[k],irq[2] if len(irq)==3 else None,t,
                             v if tag==uart.DATA else None,used])
        elif tag==uart.REGULATE:
            regs.append([t,used])
        else:
            assert tag==uart.GRANT
            temps.append([t,used,q,en])
    assert len(services)==len(irqs) or (len(services)+1==len(irqs) and len(irqs[-1])==2)
    assert regs==[r for r in d['controllers'] if r[0]>origin]
    assert temps==[[t,x,q,en] for t,x,_,q,en in d['temperatures'] if t>origin]
    assert len(raw)==len(writes) and len(pubs)-len(tails)==(h-b)%64
    lines,acks=[],[]
    i=0
    while (j:=raw.find(b'\n',i))>=0:
        assert j>i and raw[j-1]==13
        label=raw[i:j-1].decode('ascii')
        lines.append([label,pubs[i],pubs[j],writes[j],ends[j]])
        if label.startswith('ok '):
            assert len(set(pubs[i:j+1]))==1
            acks.append([int(label[3:]),ends[j]])
        i=j+1
    assert acks==d['acks'] and len(acks)>=47
    return dict(raw=raw,pubs=pubs,writes=writes,ends=ends,tails=tails,lines=lines,services=services)


def receive(d,depth):
    frames=transport.profile()
    origin=d['states'][4]['at']
    packets=d['packets']
    assert len(packets)==min(len(frames),len(d['acks'])+5)
    assert d['acks'][38][1]+FRAME==d['hold']<d['start']
    wire,loc=[],[]
    last=origin
    for i,(n,s,e) in enumerate(packets):
        assert n==i+15 and e-s==FRAME*len(frames[n])
        earliest=max(last,origin+10000 if i<5 else d['acks'][i-5][1]+FRAME)
        assert s==(d['start'] if n==58 else earliest)
        assert s>=earliest and sum(len(frames[j]) for j in range(max(n-4,15),n+1))<=127
        last=e
        for j,value in enumerate(frames[n],1):
            wire.append((s+j*FRAME,value))
            loc.append((n,j))
    reads=[r for r in d['reads'] if r[0]>origin]
    irq=[r for r in d['rows']['25'] if r[1]>origin]
    assert [(t,b) for t,u,b in reads]==wire[:len(reads)]
    assert len(irq) in (len(reads),len(reads)+1)
    assert all(t<=s and s+33==u and 0<u-t<1280 and t==a
               for (t,u,v),(a,s,*_) in zip(reads,irq))
    head,tail,enter,pop=[],[],[],[]
    calls=d['commands'][7:]
    sizes=list(accumulate(len(frames[n]) for n,s,e in packets))
    prev=origin
    start_index=d['storage'][0][2]
    for t,a,old,new,pc,q in d['storage']:
        assert prev<t and depth(t)==q
        prev=t
        if a==transport.CMD:
            assert old==len(enter)-len(pop) and 0<=new<=2
            if pc==0x102a0:
                assert new==old+1 and len(tail)==sizes[len(enter)]
                enter.append(t)
            else:
                assert pc==0xf3e4 and new==old-1 and calls[len(pop)]<t
                pop.append(t)
        else:
            target=head if a==transport.RX else tail
            assert old==(start_index+len(target))%256 and new==(old+1)%256
            if a==transport.RX:
                k=len(head)
                assert pc==0x29fd0 and reads[k][1]<t
                assert len(irq[k])==2 or t<irq[k][2]
            else:
                assert a==transport.TAIL and pc==0xf662 and len(tail)<len(head)
            target.append(t)
            assert 0<=len(head)-len(tail)<=255
    assert len(head)<=len(reads)<=len(head)+1 and len(pop)>=47
    assert len(pop)<=len(calls)<=len(enter)
    assert all(t<c for t,c in zip(enter,calls))
    stamps=[t for t,_ in wire]
    assert count(stamps,d['stop'])<=len(reads)+2
    for i,(t,u,_) in enumerate(reads):
        if i+2<len(stamps):
            assert u<stamps[i+2]
    return dict(wire=wire,loc=loc,ends=stamps,raw=bytes(v for t,v in wire),reads=reads,irq=irq,
                head=head,tail=tail,enter=enter,pop=pop,udr=[u for t,u,v in reads])


def ports(d,rx,tx):
    def at(t):
        i,j=count(rx['tail'],t),count(rx['head'],t)
        k,m=count(rx['udr'],t),count(rx['ends'],t)
        b,h=count(tx['tails'],t),count(tx['pubs'],t)
        x,y=count(tx['ends'],t),count(tx['writes'],t)
        assert i<=j<=k<=m and m-k<=2 and b<=y<=h and x<=y<=x+2
        return dict(rx=rx['raw'][i:j].hex(),fifo=rx['wire'][k:m],rxEnd=m,
                    lines=count(rx['enter'],t)-count(rx['pop'],t),
                    tx=tx['raw'][b:h].hex(),pending=h-b,hardware=tx['raw'][x:y].hex())
    return at


def ledger(d):
    depth,pubs=motion(d)
    tx=send(d,depth)
    rx=receive(d,depth)
    k=len(rx['pop'])
    assert len(d['acks'])>=k or len(d['acks'])==k-1
    k=min(k,len(d['acks']))
    lines=[line for line in tx['lines'] if line[0].startswith('ok ')]
    marks=transport.credits(d['packets'][:k],d['acks'][:k],rx['enter'][:k],
                            d['commands'][7:7+k],rx['pop'][:k],lines[:k])
    return depth,pubs,tx,rx,ports(d,rx,tx),marks
