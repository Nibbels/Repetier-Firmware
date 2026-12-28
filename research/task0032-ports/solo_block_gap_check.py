"""Reconcile each of the 44 continuations against its two complete X44 controls."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys
from solo_block_serial_check import serial,check,config,BASED
from solo_block_gap import GAPS

PIN='c61da86293bac18e6f5148dc08cb6d26c3f4752f872fd137476a595394ffb9d3'


def window(d,*,shift=None):
    ms=d['ms']
    assert d['split']<d['start']==d['prefix'][0][1]+40000+16000*ms+(shift or 0)
    assert [r[0] for r in d['prefix']]==list(range(175,181))
    packets=serial.commands(5880)[0]
    wire=[]
    for i,(_,a,b) in enumerate(d['prefix'][1:]):
        assert a==d['start']+40000*i and b==a+14080
        wire.extend((a+(j+1)*640,v) for j,v in enumerate(packets[161+i]))
    # Stop at X 4938. The end may precede the fifth packet.
    x=d['x']
    assert len(x)==63 and all(a<b for a,b in zip(x,x[1:]))
    assert len(d['reads'])==sum(t<=x[-1] for t,v in wire)
    for (done,read,value),(t,v) in zip(d['reads'],wire):
        assert (done,value)==(t,v) and done+33<=read<done+1280
    assert len(d['bases'])==8
    for t,pos in zip(d['bases'],BASED[560:568],strict=True):
        assert bisect_right(x,t)+4875==pos
    assert [row[1] for row in d['pre'][:3]]==[174,175,176]
    assert d['start']+14080<d['commands'][2]<d['pre'][2][0]<x[-1]
    observed=d['pre'][2]
    if ms in (330,350):
        assert observed[3:5]==[4,0]
        warm=[(a,b) for t,a,b,_ in d['depths'] if t>observed[0]][:4]
        assert warm==[(0,1),(1,2),(2,3),(3,4)]
    elif shift is None:
        assert observed[3]==observed[4]
    else:
        # A slot can retire between the queuedEntries snapshot and the
        # call. Require a matching retirement within the current command.
        chosen,at_call=observed[3:5]
        pending=[(a,b) for t,a,b,_ in d['depths'] if d['commands'][2]<t<observed[0]]
        assert chosen==at_call or (chosen==at_call+1 and (chosen,at_call) in pending)
    # The attached records begin just after X 4876. Both images start
    # this part with the same signed balance, base count and lead.
    payments={t+4:s for t,s,high,_ in d['edges'] if high}
    assert d['locked'][0][1:]==[0,10]
    carry=q=0
    lead=10
    states={x[0]:(q,lead)}
    words=[r for r in d['writes'] if 0xa35<=r[2]<=0xa38]
    for hi,lo in zip(words[::2],words[1::2],strict=True):
        t,pc,address,low,mask,irq=lo
        assert hi[0]+2==t and hi[2]==address+1 and not mask and hi[4:]==lo[4:]
        value=int.from_bytes(bytes([low,hi[3]]),'little',signed=True)
        if address==0xa37:
            assert irq==17 and pc==0x2ee90 and not carry and value!=lead
            carry=value-lead
            lead=value
            changed=t
        elif irq==21:
            assert pc==0xda4a and q*payments[t]>0 and value==q-payments.pop(t)
            q=value
        elif carry:
            assert irq==17 and pc==0x2eea4 and t==changed+10 and value==q+carry
            carry=0
            q=value
        else:
            assert irq==17 and pc==0x2d454 and t in d['bases'] and value==q+1
            q=value
        states[t]=(q,lead)
    assert not carry and not payments
    stamps=sorted(states)
    def state(t):
        return states[stamps[bisect_right(stamps,t)-1]]
    calls=[r for r in d['entries'] if r[1]==0x2ee78 and r[-1]==17]
    for rate,lock,call in zip(d['rates'],d['locked'],calls,strict=True):
        t,v,ptr,gain=rate
        u,p,l=lock
        a,pc,target,mask,irq=call
        assert t<u<a and not mask
        p=p-65536 if p>=32768 else p
        assert state(u)==state(a)==(p,l)
        floor,rem=divmod(v*gain,65536)
        expected=floor+int(bool(rem) and p<=0 and floor<l)
        assert target==expected
        if l!=target:
            assert states[a+12]==(p,target) and states[a+22]==(p+target-l,target)
    base=d['bases'][3]
    t,speed,ptr,gain=d['rates'][23]
    u,p,lead=d['locked'][23]
    target=calls[23][2]
    assert gain==152 and not p and base<x[23]<t<u<x[24]
    paid=[r for r in d['edges'] if base<r[0]<u and r[2]]
    assert state(base)==(int(bool(paid)),lead) and state(base-1)==(int(bool(paid))-1,lead)
    if paid:
        edge,sign,_,n=paid[0]
        assert len(paid)==1 and sign==1 and lead==11
        assert state(edge+4)==(0,lead)
        assert any(base<s<edge<e<t for due,s,e in (r for r in d['comp'] if len(r)==3) if e>edge)
        prior=0
    else:
        last,next_=stamps[bisect_right(stamps,base)-3:bisect_right(stamps,base)-1]
        assert state(last)==(0,10) and state(next_)==(-1,10) and last+10==next_
        assert lead==target==10
        prior=base-next_
    zeros=[bisect_right(x,r[0])+4875 for r in d['rates'] if r[1]==0]
    assert zeros in ([],[4937,4937])
    empty=any(new==0 for t,old,new,pc in d['depths'] if x[0]<t<x[-1])
    return speed,lead,target,(edge-base if paid else -prior),observed[4],int(bool(zeros)),int(empty),x[-1]-x[-2]


def controls(raw):
    for key,index,field in (('reads',0,2),('prefix',1,1),('bases',3,None),('locked',23,2),
                            ('rates',23,3),('commands',2,None),('pre',2,1),('x',23,None)):
        d=json.loads(raw)
        if field is None:
            d[key][index]=0
        else:
            d[key][index][field]+=1
        try:
            window(d)
        except AssertionError:
            continue
        raise AssertionError((d['ms'],key))


def same_prefix(d,full):
    all_x=[t for t,a,sign,rise,*_ in full['pulses'] if t>full['commands'][7] and a==0 and sign and rise]
    x=d['x']
    assert all_x[4875:4938]==x
    assert d['prefix']==full['packets'][160:166]
    assert d['reads']==full['reads'][71+161*22:71+166*22]
    assert d['pre']==full['rateTrace']['pre'][159:163]
    assert d['commands']==full['commands'][166:170]
    for key,source in (('edges',full['extruder']),('writes',full['eLog']['writes']),
                       ('entries',full['eLog']['entries']),('rates',full['rates']),
                       ('locked',full['locked'])):
        # Some captures also contain a few cycles after the last X edge.
        assert [r for r in d[key] if r[0]<=x[-1]]==[r for r in source if x[0]<=r[0]<=x[-1]],key


def sweep(folder,reference,timing):
    digest=sha256()
    rows={}
    for ms in (*GAPS,400):
        raw=(folder/f'wait{ms}.json').read_bytes()
        digest.update(sha256(raw).digest())
        d=json.loads(raw)
        if ms==400:
            report=check(d,5880,timing,(150,150,400,150))
            assert report['cuts']==[176] and report['drains']==1
            assert report['near']==[4916,4916,4927,4934,4936,4937,4937]
            assert report['deep']==0
            print('complete',report)
            continue
        assert d['ms']==ms
        if ms==150:
            same_prefix(d,json.loads((reference/'f5880.json').read_bytes()))
        result=rows[ms]=window(d)
        speed,lead,goal,clock,q,halt,empty,gap=result
        assert (lead,goal)==((11,11) if ms<=260 else (11,10) if ms<=270 else (10,10))
        assert (clock>0)==(ms<=270)
        assert bool(halt)==(ms>=290) and bool(empty)==(ms>=320)
        controls(raw)
        print(ms,*result)
    assert digest.hexdigest()==PIN
    return rows


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply OBJDUMP original-build half-build original-runs half-runs original-gap half-gap booking.json')
    objdump,original,half,ref,candidate,left,right,booking=(Path(x).resolve() for x in sys.argv[1:])
    a=sweep(left,ref,config(objdump,original,'reference',booking)[-1])
    b=sweep(right,candidate,config(objdump,half,'half',booking)[-1])
    assert a==b
    print('44 continuations, 352 changes rejected, two full 400 ms prints, releaseProof=False')
