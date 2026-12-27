"""Reconcile per-line Advance gain, integer root, lead target and signed output."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from math import isqrt
from pathlib import Path
import json
import struct
import sys
from solo_feed_debt_check import trace, controls, endpoint
from solo_gain_feedback import feed
from solo_rate_check import bind, read, sites, test, inspect

PINS={
    'pause200.json':'520def6fbf02b2919db65bcfe48290a9adee4c763295638dae1e6fbe1355f541',
    'pause275.json':'de4fc562b8955c5b554c6cc52e54dd209019d0f31052f6dce887137ff8d0356e',
    'pause500.json':'61a99370fa7b67b0e9679a68e78a64ad1b69ea8fcee5073ffb48430b483b55ef',
    'wet.json':'12a10eb86199483ed653bfa8a159e8c279b97ff19b3163f4b06d43a11a6f6bfb',
}

ENTER,MUL,SET,CALL=0x312a8,0x312e6,0x31314,0x2ee78


def parameters(d):
    # Binary V2 coordinates of the confirmed feed. Absolute E before
    # quantizing step carry. No <=1-step projection on any line.
    f=endpoint.book.f32
    last,e,count=1432,0,0
    x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
    assert len(x)==9174
    # Warmup rows precede a published movement. A repeated row is
    # already represented by the preceding physical slot.
    rows={n:(t,k) for t,n,k,*_ in d['rateTrace']['pub']}
    for i in range(1,257):
        n=i+14
        pub,slot=rows[n] if n in rows else rows[n-1]
        assert n==i+14 and 0<=slot<40
        end=int(f(f(i/5)*f(152.38))+.5)
        size=abs(last-end)
        target=f(i/80)
        requested=f(f(target-e)*280)
        assert requested>1
        gain=int(f(f(requested/size)*f(20*f(65.536))))
        yield n,slot,pub,size,gain,x[count:count+size]
        count+=size
        last,e=end,target
    assert count==len(x)


def decode(raw):
    b=bytes.fromhex(raw)
    assert len(b)==22
    return struct.unpack('<IIHB',b[11:])


def align(d,args):
    # There must be a lead call before the first X and for each X.
    # An additional zero at a cut belongs to the old slot, before the
    # zero at activation of the new slot. Match both addresses.
    x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
    calls=[[] for _ in range(len(x)+1)]
    for row in args:
        if row[1]==ENTER:
            calls[bisect_right(x,row[0])].append(row)
    assert all(calls)
    last=None
    index=0
    stops=[]
    for n,slot,pub,size,gain,segment in parameters(d):
        assert len(segment)==size and gain in (3,147,152)
        if d['ms']==275 and n in (237,238,239):
            profile=bytes.fromhex(calls[index][-1][6])
            assert struct.unpack_from('<HHH',profile,4)=={
                237:(6080,3703,0),238:(2533,0,0),239:(2455,0,2455)}[n]
        if d['ms']==275 and n in (238,239):
            pre=next(r for r in d['rateTrace']['pre'] if r[1]==n)
            assert pre[3:5]==[3,3]
            assert [(t-pre[0],q,b) for t,q,b,p in d['depths'] if pre[0]<t<=pub]=={
                238:[(6757,3,2),(32620,2,3)],239:[(3537,3,2),(20219,2,3)]}[n]
        for offset,t in enumerate(segment):
            rows=calls[index]
            entry=rows[-1]
            assert pub<entry[0]<t and entry[3:5]==[0xc63+65*slot,gain]
            if len(rows)>1:
                assert not offset and index and len(rows)==2
                assert rows[0][3:5]==last[3:5] and not rows[0][2] and not entry[2]
                before=x[index-1]
                retires=[(q,b) for u,q,b,p in d['depths'] if before<u<t and q>b]
                assert all(q==b+1 for q,b in retires)
                if d['ms']==500:
                    # Retire N237 and later consume the four warmup slots.
                    assert retires==[(1,0),(5,4),(6,5),(7,6),(8,7)]
                else:
                    assert len(retires)==1
                back=[u-before for u,s,r,k in d['extruder'] if before<u<t and r and s==-1]
                positive=next(u-t for u,s,r,k in d['extruder'] if t<u and r and s==1)
                stops.append((n,t-before,retires[0][1],back,positive))
            else:
                assert bool(entry[2])==bool(index)
            last=entry
            index+=1
    assert index==9174 and len(calls[index])==1
    assert calls[index][0][2]==0 and calls[index][0][3:5]==last[3:5]
    assert stops=={0:[],200:[],275:[(238,49214,6,[1217,3777],3779),
                                  (239,49214,12,[1218,3822],3845)],
                   500:[(238,3618019,0,[962,3540],3443)]}[d['ms']],stops
    return stops


def corrupt(d,args):
    chosen=[next(r for r in args if r[1]==pc and r[2]>0)
            for pc in (ENTER,MUL,SET,CALL)]
    count=0
    for row,field in [(chosen[0],2),(chosen[0],3),(chosen[0],4),
                      (chosen[1],2),(chosen[1],3),(chosen[1],4),(chosen[1],5),
                      (chosen[2],2),(chosen[3],2)]:
        row[field]^=1
        try:
            align(d,args)
            follow(d,args)
        except AssertionError:
            count+=1
        else:
            raise AssertionError((row,field))
        finally:
            row[field]^=1
    return count


def follow(d,args):
    timer=d['rows']['17']
    starts=[s for _,s,e in timer]
    def visit(t):
        j=bisect_right(starts,t)-1
        assert j>=0 and t<timer[j][2]
        return j
    calls=[]
    for row in args:
        if row[1]==ENTER:
            calls.append([row])
        elif row[1]==CALL and row[-1]==0:
            assert row[2]==0
        else:
            calls[-1].append(row)
    events=d['eLog']['writes']
    words=[w for w in events if 0xa35<=w[2]<0xa39]
    def reconstruct(address):
        times=[0]
        values=[0]
        for hi,lo in zip(words[::2],words[1::2],strict=True):
            if lo[2]==address:
                times.append(lo[0])
                values.append(int.from_bytes(bytes([lo[3],hi[3]]),'little',signed=True))
        return times,values
    at,observed=reconstruct(0xa37)
    pays,pending=reconstruct(0xa35)
    changes=0
    lead=0
    stats=Counter()
    for block in calls:
        entry,product,settle,actual=block
        t,pc,speed,ptr,gain,clock,profile,irq=entry
        assert [r[1] for r in block]==[ENTER,MUL,SET,CALL] and irq==17
        assert t<product[0]<settle[0]<actual[0] and visit(t)==visit(actual[0])
        assert all(r[-2:]==[0,17] for r in block[1:])
        assert int.from_bytes(bytes.fromhex(profile)[10:12],'little')==gain
        energy,_,peak,_=decode(clock)
        assert speed==peak==isqrt(energy),(speed,peak,energy,entry)
        floor,fraction=divmod(gain*speed,1<<16)
        assert product[2:4]==[floor,fraction]
        debt=pending[bisect_right(pays,product[0])-1]
        assert all(row[4:6]==[lead,debt&65535] for row in block[1:])
        # Preserve a fractional release only while it would otherwise
        # subtract a step without positive nominal work available.
        upper=floor+int(bool(fraction))
        goal=floor if debt>0 else min(upper,max(lead,floor))
        assert settle[2]==actual[2]==goal
        if goal!=lead:
            changes+=1
            assert changes<len(at) and actual[0]<at[changes]<timer[visit(t)][2]
            assert observed[changes]==goal
        stats['held']+=goal!=floor
        stats['absorbed']+=int(debt>0 and lead>floor and fraction!=0)
        stats['integral']+=not fraction
        stats['maximum']=max(stats['maximum'],goal)
        lead=goal
    assert not lead and changes==len(at)-1
    stats.update(changes=changes,calls=len(calls))
    return stats


def validate(objdump,root,baseline,booking,folder,prior):
    from solo_e_check import replay
    endpoint.terms(booking)
    timing=json.loads(booking.read_bytes())['timing']
    linked=sites(objdump,root,'1a')
    bind('1a',[baseline])
    ref=read(baseline)
    for ms,old in zip((0,200,275,500),prior,strict=True):
        case='pause'+str(ms) if ms else 'wet'
        assert sha256((folder/(case+'.json')).read_bytes()).hexdigest()==PINS[case+'.json']
        d=read(folder,case)
        arguments=d.pop('arguments')
        log=d['eLog']
        compare=json.loads(old.read_bytes())
        witness=compare['eLog']
        assert not log['entries']
        assert [row for row in witness['entries'] if row[1]==CALL]==[
            [r[0],CALL,r[2],r[6],r[7]] for r in arguments if r[1]==CALL]
        log['entries']=witness['entries']
        assert {k:v for k,v in d.items() if k!='rateTrace'}==compare
        log['entries']=[]
        assert {k:v for k,v in d.items() if k!='eLog'}==read(baseline,case)
        summary=inspect(d,ms,ref,**linked)
        test(d,summary)
        stops=align(d,arguments)
        stats=follow(d,arguments)
        mutations=corrupt(d,arguments)
        assert mutations==9
        out=trace(d,log,0x2eed0,timing)
        ordinary=controls(d,log,0x2eed0,timing)
        owner=replay(d,witness,timing)
        assert out['paid']==owner['paid']==896+2*summary['reverse']
        envelope=feed(dict(d,arguments=arguments),timing,owner["drains"][0])
        assert envelope['pending']==[-2,4] and envelope['physicalMinusBase']==[-2,22]
        assert envelope['maxKeys']==6 and envelope['unmerged']==19
        assert envelope['residual']==([-2,-1,0] if ms in (0,275) else [-2,-1])
        assert envelope['drainToLast']==25196 and envelope['actualMinSlack']==3988
        age,nx,amb={0:(90912,28,3528),200:(90763,28,3474),
                    275:(158403,37,3278),500:(155584,37,3158)}[ms]
        assert envelope['age']==[1107545,age] and envelope['ambiguous']==amb
        assert envelope['xCount']==[360,nx]
        assert owner['longestPaid'][0]<=1107545
        assert owner['longestSubsequent'][0]<=age and owner['longestCancelled'][0]<=age
        assert owner['xRises']['initial']<=360
        assert max(owner['xRises']['subsequent'],owner['xRises']['withdrawn'])<=nx
        # Sensitivity to incorrectly granting F afresh at every demand edit.
        relaxed=feed(dict(d,arguments=arguments),timing,owner['drains'][0],continuous=False)
        assert relaxed['pending']==[-2,24] and relaxed['maxKeys']==27
        assert relaxed['xCount']==[360,228] and relaxed['age']==[1107545,590837]
        print(ms,envelope,'relaxed',relaxed,flush=True)
        print(ms,dict(stats),out['peak'],out['paid'],ordinary,mutations,stops,flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:
        raise SystemExit('Supply OBJDUMP build-dir reference-full booking.json new-runs watch-{0,200,275,500}.json')
    files=list(map(Path,sys.argv[1:]))
    validate(*files[:5],files[5:])
