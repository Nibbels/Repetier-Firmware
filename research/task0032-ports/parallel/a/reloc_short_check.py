"""X44 pilot V2 four-pause timing. Supply pilot, avr-objdump, V2 dir, short dir."""
from bisect import bisect_right
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
import reloc_v2_check as v
import solo_build_check as builds
import solo_group_feed_check as feed

PINS={0:'841f065e670b05e34c3c74e3eb2919684817ecdeafd011a91b49e7fbf5213cac',
      200:'de80837e0d490d2745d4b4bfa7b57ed57502852ea3a8cb0f36069ec3f67a3c7b',
      275:v.PINS['275'],500:v.PINS['500']}


def coupled(d,gm,xs):
    # For 0/200 ms the two sides are quantized separately. Keep the exit
    # at both snapshots of the old line and the entry at both of the new.
    pub,ret={},{}
    puts=[]
    ticks=[]
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    for (t,a,b,pc),slot in zip(d['depths'],d['slots'],strict=True):
        assert slot[0]==t and slot[-1]==bisect_right(d['commands'],t)+7
        ticks.append(t)
        if b>a:
            puts.append(slot)
            pub[slot[-1]]=slot
        else:
            old=puts.pop(0)
            assert old[1]==slot[1] and old[0]<t
            ret[old[-1]]=slot
    assert not puts and tuple(d['guards'])==tuple(gm)
    result={}
    depth=39 if d['ms']==0 else 14
    for n,outgoing,incoming in ((238,3703,3704),(239,3704,3703)):
        checks=[[t,k,gm[pc],a,*other] for t,k,pc,a,*other in d['joins'] if k==n]
        assert v.planner.decision(checks,False)=='pair'
        assert d['commands'][n-8]<checks[0][0]<checks[-1][0]<pub[n][0]
        for t,_,pc,a,*other in checks:
            assert a==d['depths'][bisect_right(ticks,t)-1][2]==depth
        assert checks[-1][5]==v.fields(pub[n][2])[2]==v.fields(ret[n-1][3])[2]==outgoing
        assert v.fields(pub[n][3])[1]==v.fields(ret[n][3])[1]==incoming
        j=1402+xs[n-15]-30
        assert x[j-1]<ret[n-1][0]<x[j]
        result[n]=(depth,outgoing,incoming,x[j]-x[j-1])
    return result


def first_b(d):
    # First OCR0B match after W1C. Recover the shared prescaler phase from
    # the epoch and first observed counter wrap of timer 3.
    t=d['timer3']
    phase=t+(65536*256)-d['wrap']
    assert 0<=phase<256
    zero=d['zero']
    first=zero-(zero+phase-t)%64+65*64
    delta=d['w1c']-first
    assert delta>0 and delta%16384
    first+=(delta//16384+1)*16384
    assert first==10345984==d['rows']['22'][0][0]
    return first


def controls(d,gm,xs):
    # Acceptance and retirement must each preserve the correct endpoint.
    # Neither the pair's incoming rate nor its outgoing rate can be reused
    # for the opposite side.
    p,=[r for r,(t,a,b,_) in zip(d['slots'],d['depths'],strict=True) if r[-1]==238 and b>a]
    guard=next(r for r in d['joins'] if r[1]==238)
    def equalize(key,offset,value):
        data=bytearray.fromhex(p[key])
        data[offset:offset+2]=value.to_bytes(2,'little')
        return data.hex()
    for row,k,value in ((p,2,equalize(2,56,3704)),(p,3,equalize(3,54,3703)),
                        (guard,3,guard[3]-1)):
        saved=row[k]
        row[k]=value
        try:
            coupled(d,gm,xs)
        except AssertionError:
            pass
        else:
            raise AssertionError('bad endpoint or depth accepted')
        finally:
            row[k]=saved
    return 3


def audit(d,ref,depths,gm):
    ms=d['ms']
    assert d['case']==str(ms) and d['bank']==v.host.pair.bank.watch.BANK
    assert d['external']==v.EXTERNAL and d['before']==143644506
    assert v.prefix(ref,d,238)==143644506+640
    age=v.arrivals(d)
    signals=v.axes(d)
    xs=v.points.job.moves()
    assert depths=={0x151be:0x1707a,0x31eae:0x28484}
    with ExitStack() as stack:
        v.host.site.replace(stack,feed.printed.nested_tx,{10345920:first_b(d)})
        v.host.site.replace(stack,builds.bursts,{948:898})
        bursts=builds.bursts(d)
        assert [n for n,_ in bursts[0]]==[1,2] and bursts[1:]==(age,341)
        if ms==0:
            v.host.site.replace(stack,v.backlog,{82:109,68:95,43:56})
        flow=v.backlog(d,depths)
        short=feed.inspect(d,ms,ref,publish=0x151be,retire=0x31eae)
    assert short['rx']==age and short['reverse']==signals['eBack']
    assert short['repeated']==[57,223,265] and short['empty']==([237] if ms==500 else [])
    if ms in (0,200):
        joins=coupled(d,gm,xs)
        assert controls(d,gm,xs)==3
    else:
        locs=v.retirement(d,xs,gm,depths)[0]['joins']
        joins={n:(r['tests'][0][1],r['rate'],r['rate'],r['gap']) for n,r in locs.items()}
    assert short['gap']==joins[238][-1]
    total=feed.timeline(d,d['commands'][7],d['commands'][264])
    assert total['time']==short['dispatch']
    clocks=builds.account(d)
    assert clocks[:-1]==(short['dispatch'],total['own'],
                         *(total['services'][k] for k in builds.VECTORS[1:]),total['free'])
    for row in (short,total):
        assert row['time']==row['free']+row['own']+sum(row['services'].values())
    return dict(middle=short,dispatch=total,joins=joins,full=flow['full'],
                rx=bursts,nestedCycles=clocks[-1])


def main(app,objdump,folder,extra):
    depths,gm=v.placed(app,objdump)
    for ms,pin in PINS.items():
        raw=((extra if ms in (0,200) else folder)/(str(ms)+'.json')).read_bytes()
        assert sha256(raw).hexdigest()==pin
        d=json.loads(raw)
        assert d['ms']==ms and d['elf']==v.host.PILOT and d['releaseProof'] is False
        if ms==0:ref=d
        result=audit(d,ref,depths,gm)
        print(ms,json.dumps(result,sort_keys=True),flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:raise SystemExit(__doc__)
    main(*(Path(x).resolve() for x in sys.argv[1:]))
