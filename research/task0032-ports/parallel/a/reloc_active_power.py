"""X44 V1 active N88 to job end. Track each heater through its own shutdown."""
from bisect import bisect_right
from reloc_thermal_check import PINS,seam
from reloc_cover import cc


def leases(d):
    _,state=cc.warm.bed.power(d)
    end=d['finish']['t']
    assert d['timer3']==10324339 and state(end)==(0,0)
    assert all(state(t)[0]==6 for _,t,_ in d['reads'][72:])
    hot,bed=d['commands'][-2:]
    r=[t for t,_ in d['controllers']]
    assert len(r)==63 and r[-2]<hot<bed
    between=hot<r[-1]<bed
    assert between==(d['start']==148070422)
    assert between or bed<r[-1]
    # The final controller is either after both explicit shutdowns or
    # after M104 S0 alone. Distinguish the controller and command offers.
    events=[]
    for t in r[:-1]:
        events.extend([(t,0,0,250),(t,0,1,255)])
    events.append((hot,1,0,0))
    if not between:events.append((bed,1,1,0))
    events.extend([(r[-1],0,0,0),(r[-1],0,1,255 if between else 0)])
    if between:events.append((bed,1,1,0))
    assert len(d['offers'])==len(events)==128
    masks=[v for v in d['leaseMask'] if v[0]>d['offers'][0][0]]
    grants=[d['grants'],d['bedGrants']]
    used=[0,0]
    temps=iter(d['temperatures'])
    mask=0
    off=[]
    for i,((start,source,ch,value),(offer,*parts),(renew,bits)) in enumerate(
            zip(events,d['offers'],masks,strict=True)):
        assert parts==[source,ch,value]
        limit=events[i+1][0] if i+1<len(events) else end
        if start==limit:limit=d['offers'][i+1][0]
        assert start<offer<renew<limit
        bit=2<<ch
        if value:
            cli,_,prior,_,_=next(temps)
            when,top=grants[ch][used[ch]]
            used[ch]+=1
            assert offer<cli<when<renew and state(cli)[0]==prior==mask
            # The sampled TCNT3 plateau overlaps this transaction, even
            # across a wrap. Match each channel to its own OC register.
            tick=when//256-d['timer3']//256
            sample=tick-(tick-top+12500)%65536
            wall=(sample+d['timer3']//256)*256
            assert sample>=0 and 0<=top<=65535 and wall<=when and cli<wall+256
            mask|=bit
        else:
            assert source or not mask&bit
            if source:
                assert mask&bit
                off.append(renew)
            mask&=~bit
        assert bits==mask
    assert next(temps,None) is None and not mask and used==[62,62+int(between)]==list(map(len,grants))
    assert hot<off[0]<bed<off[1]<end
    pwm=d['rows']['22']
    starts=[v[1] for v in pwm]
    margins=[]
    for ch,k in enumerate(('x4','x10')):
        bit=2<<ch
        out=d[k]
        assert not out[-1][1] and out[-1][0]<end
        assert all(not bits&bit for t,bits in masks if t>=off[ch])
        for t,on in out:
            if on:
                j=bisect_right(starts,t)-1
                assert j>=0 and t<pwm[j][-1] and state(t)[0]&bit and t<off[ch]
        stops=[t for t,_ in grants[ch][1:]]+[max(off[ch],out[-1][0])]
        margin=min(seam.age.deadline(d['timer3'],a)-b for a,b in zip(grants[ch],stops,strict=True))
        assert margin>0
        margins.append(margin)
    return used,margins,off


def consumption(d):
    seam.age.batches(d)
    start,epoch,due=d['init']
    stop=d['finish']['t']
    assert start['t']==147980137 and epoch==10332090 and due==149732608
    r=[t for t,_ in d['controllers'] if t>start['t']]
    marks=[v for v in d['ports'] if v['pc'] in PINS]
    assert [v['t'] for v in marks if v['pc']==PINS[0]]==r
    assert len(r)==len(d['feed'])==43
    requests=[v for v in d['offers'] if v[0]>start['t'] and not v[1]]
    assert len(requests)==2*len(r)
    samples=iter(d['samples32'])
    written=iter(sorted((t,ch) for ch,k in enumerate(('grants','bedGrants')) for t,w in d[k] if t>start['t']))
    margins=[]
    ages=[]
    changed=0
    for i,(begin,(t,pc,top)) in enumerate(zip(r,d['feed'],strict=True)):
        next_r=r[i+1] if i+1<len(r) else stop
        points=[s for s in marks if begin<=s['t']<next_r]
        offers=requests[2*i:2*i+2]
        channels=[o[2] for o in offers if o[3]]
        assert [x['pc'] for x in points]==PINS[:1]+[PINS[1]]*len(channels)+PINS[3:]
        assert all(not v['loss'] for v in points)
        w,l,f,e=[p['t'] for p in points[-4:]]
        assert pc==0x2c846 and w<l==t-2<t<f<e<next_r
        assert top==((t-22)//256-epoch//256+12500)%65536
        margins.append(due-5*256-t)
        due=((t-22)//256+12501)*256
        prior=begin
        for ch,(offer,_,channel,value) in enumerate(offers):
            a,b=next(samples),next(samples)
            assert channel==ch and prior<a[0]<b[0]<offer<w
            assert [a[1],b[1]]==[0x1db26,0x1dbb4] and a[2:4]==b[2:4]==[ch,a[3]]
            last=[v for v in d['published'] if v[2]==ch and v[1]<a[0]][-1]
            assert a[4:7]==[255,0,3] and last[3]==a[8]
            stamp=a[7]
            assert b[4:]==[ch,stamp,31,stamp,a[8],a[8],stamp]
            prior=offer
            if not value:continue
            cli=points[1+channels.index(ch)]['t']
            c,z=next(samples),next(samples)
            g,who=next(written)
            assert who==ch and offer<cli<c[0]<z[0]<g<w
            assert [c[1],z[1]]==[0x2bd14,0x2bd3a] and c[2:6]==z[2:6]==[ch,a[3],ch,stamp]
            assert c[9]==z[9]==stamp
            newer=any(k==ch and last[1]<u<cli for n,u,k,m in d['published'])
            assert (c[6],z[6])==((15,7) if newer else (31,5))
            changed+=newer
            age=(c[10]-stamp)%65536
            base=d['timer3']//256
            assert (c[10]-(cli//256-base))%65536<=c[0]//256-cli//256
            assert age<=6250
            ages.append(age)
            prior=g
    assert next(samples,None) is next(written,None) is None
    margins.append(due-5*256-stop)
    assert min(margins)>0 and d['clock']==due
    return [len(ages),changed,max(ages),min(margins)]
