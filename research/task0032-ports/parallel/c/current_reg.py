"""One timeline for the regulator, TX selections, old contents and RX ends."""
from bisect import bisect_right as count

from . import credit_reg
from .current_join import cost
from .current_samples import decoded
from .current_ledger import FRAME as F


def wire(rx,start,stop):
    entries=[]
    for i in range(count(rx['ends'],start),count(rx['ends'],stop)):
        end,byte=rx['wire'][i]
        n,j=rx['loc'][i]
        assert rx['irq'][i][0]==end
        entries.append([n,j,byte,end,rx['irq'][i][1],rx['udr'][i],rx['head'][i],
                        rx['irq'][i][-1],rx['tail'][i] if i<len(rx['tail']) else None])
    return entries


def stream(rx,t,limit):
    k=count(rx['ends'],t)
    ends=rx['ends'][k:count(rx['ends'],limit)]
    if not ends:
        return dict(n=0,x=None,gaps=[],z=None)
    pauses=[[a,b-a-F] for a,b in zip(ends,ends[1:]) if b>a+F]
    x=ends[0]-t
    z=x+sum(g for _,g in pauses)
    assert (len(ends),z)==credit_reg.remaining(ends,t)
    return dict(n=len(ends),x=x,gaps=pauses,z=z)


def phase(d,rx,tx,at,win):
    # All R from the M105 start up to dispatch of the following G1.
    ack58,ack59=win['ack58'],win['ack59']
    rows=[]
    for r,used in d['controllers']:
        if not d['start']<=r<ack59[7]:
            continue
        a,= [p for p in d['samples'] if p['t']==r and p['event']=='regulator']
        heater=[v for v in d['temperatures'] if r<v[0]<r+100000]
        h=heater[0][0]
        assert h<d['stop'] and used==len(a['tx'])//2
        pay=cost(d,r,h)
        # Last credit for which LF has actually ended at R. A pre-admitted
        # N59 can move this by another complete G1. N63 is not a fixed cut.
        last=max(n for n,lf in d['acks'] if lf<=r)
        grant=last+5
        assert 57<=last<=60
        limit=d['packets'][grant-15][2]
        following=d['packets'][grant-14][1]
        part=stream(rx,r,limit)
        assert following>=limit and following>=d['acks'][last-14][1]+F
        if last>=58:
            lf=d['acks'][last-15][1]
            g=count(tx['ends'],r)-count(tx['ends'],lf)
            assert part['n']<=credit_reg.limits(credit_reg.profile(),last,g)['anyStart']
            if part['n']:
                assert part['z']<=F+max(0,lf+F-r)
        else:
            g=None
        services=[s for s in tx['services'] if r<=s[0]<h]
        assert sum(z[3]-z[0] for z in services)==pay.get(26,0)
        edges=wire(rx,r,max(heater[-1][0]+4084,limit))
        details=[]
        for t,q,mask,motion,en in heater:
            issued=at(t)
            assert issued['pending']==q
            details.append(dict(t=t,old=issued,fromR=stream(rx,r,t),
                                until4084=stream(rx,t,t+4084),
                                cost=cost(d,r,t)))
        assert all(t<=i and i+33==u and u<head<ret for _,_,_,t,i,u,head,ret,_ in edges)
        timers=[t for t in d['rows']['17'] if r<=t[1]<h]
        nested=[]
        for s,pc,v,ret,w,byte,q in services:
            if v!=17:
                continue
            before=at(s)
            timer,=[z for z in timers if z[1]<s<ret<z[-1]]
            # The next data credit has not been used merely by publishing a busy.
            over=stream(rx,s,s+4084)
            assert not before['fifo']
            if s<ack59[4]:
                assert win['start64']>=s+5120
            nested.append(dict(selection=s,pc=hex(pc),cycles=ret-s,byte=byte,timer=timer,
                               old=before,until4084=over))
        rows.append(dict(R=r,H=h,heater=heater,paid=pay,remaining=part,entry=at(r),
                         e=decoded(a),afterLF=g,adc=a['adc'],ends=edges,details=details,
                         lastLF=last,through=grant,nextStart=following,
                         tx=services,nested=nested,timer=timers,
                         sentBeforeH=count(tx['ends'],h)-count(tx['ends'],r)))
    if d['start']==144860601:
        first,=rows
        coincident(first,win)
    if d['start']==156008758:
        first,=rows
        shifted(first,win,rx)
    return rows


def coincident(first,win):
    """R equals the first start bit. The last byte of N60 hits H2+1."""
    r=first['R']
    assert first['lastLF']==57 and first['remaining']==dict(n=83,x=640,gaps=[],z=640)
    assert first['paid']=={0:6702,25:1968,17:5628,22:1194,23:80} and not first['tx']
    a,b=first['details']
    h=b['t']
    assert a['t']==r+15572 and h==r+28799
    assert a['fromR']['n']==24 and b['fromR']['n']==44
    assert first['e']['correction']==1 and first['e']['pending']==0
    assert b['old']['fifo']==[] and len(b['old']['rx'])==88
    assert b['until4084']['x']==1
    late,nextbyte=first['ends'][44:46]
    assert late[:2]==[60,19] and nextbyte[:2]==[61,1]
    assert [t-h for t in late[3:8]]==[1,390,423,445,472]
    assert nextbyte[3]-h==641 and nextbyte[3]-late[7]==169
    assert win['prefetched'] and win['start64']==r+65280


def shifted(phase,win,rx):
    """The pre-ACK also occurs inside a measured R..H1 interval, with g=64."""
    r=phase['R']
    old=phase['entry']
    assert win['prefetched'] and phase['lastLF']==59 and phase['through']==64
    assert (r,phase['afterLF'],phase['paid'][0])==(156079318,64,6698)
    assert r-win['start64']==5280 and phase['remaining']==dict(n=11,x=480,gaps=[],z=480)
    first=rx['loc'].index((60,1))
    assert old['rx']==rx['raw'][first:first+84].hex() and rx['loc'][first+83]==(64,8)
    assert not old['fifo'] and old['lines']==1
    assert bytes.fromhex(old['hardware'])==b'\r\n'
    assert bytes.fromhex(old['tx'])==b'busy: processing\r\n'
    assert phase['ends'][-1][7]==phase['H']-6177
    assert win['ack60'][3]==156115211 and win['ack60'][6]==156121172
    assert phase['nextStart']==156121812
    assert phase['nextStart']+F-phase['heater'][1][0]==20686
