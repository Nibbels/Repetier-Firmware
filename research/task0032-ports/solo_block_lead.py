"""Look through the G1 160/161 reversal in Solo mixed blocks, with an ideal E timer."""
from bisect import bisect_left
from pathlib import Path
import os
import sys
from unittest.mock import patch
import solo_block_edges as blocks

edges=blocks.instrument


def instrument(tmp):
    edges(tmp)
    p=tmp/'Repetier/StepExecutor.cpp'
    assert p.is_symlink()
    s=p.read_text()
    p.unlink()
    line='        Printer::extrusionOutput.trackLead(lead);'
    s=blocks.replace(s,line,'''    {
        if (xyPulseRise[X_AXIS]>=4876 && xyPulseRise[X_AXIS]<=4937) {
            addE(5,int(speed));
            addE(6,int(move.stepProfile.advanceL));
            addE(7,int(lead));
        }
'''+line+'\n    }')
    p.write_text(s)


def collect(root,archive):
    with patch.object(blocks,'instrument',instrument):
        return blocks.compare(root,archive)


def verify(run):
    total,ends,events,pairs=run
    assert len(ends)==len(pairs)==256 and ends[158:161]==[4876,4906,4937]
    assert all(a<b for a,b in zip(ends,ends[1:]))
    base=prior=pos=q=lead=direction=draining=delivered=0
    steps=[]
    changes=[]
    starts=[]
    products=[]
    after=None
    for i,event in enumerate(events):
        tag,t,x,value,p,l,d,dr,y=event
        assert t>=prior and pos<=x<=pos+1
        if after is not None:
            # The exact unbroken sequence of service-only or STEP compares.
            assert t<=after
        if tag==1:
            if l!=lead:
                assert value==l-lead
            else:
                assert value==1
                base+=1
                starts.append(x)
            q+=value
            lead=l
        elif tag==2:
            assert x==6392 and not value
            draining=int(q!=0)
        elif tag==3:
            assert t%64==0 and not value and (after is None or t==after)
            after=None
            sign=(q>0)-(q<0)
            if sign and direction==sign:
                steps.append((i,t,x,sign,delivered))
                delivered+=sign
                q-=sign
                after=t+37*64
            elif sign and (abs(q)>=2 or draining):
                changes.append((i,t,x,direction,sign,q))
                direction=sign
                after=t+41*64
        elif tag==4:
            assert not value
        elif tag==5:
            gain,product=events[i+1:i+3]
            assert gain[0]==6 and product[0]==7
            assert all(v[1:3]==event[1:3] and v[4:]==event[4:] for v in (gain,product))
            raw=product[3]
            assert raw==value*gain[3] and 0<=raw<2**31
            target,part=divmod(raw,65536)
            target+=int(bool(part) and target<lead and q<=0)
            following=events[i+3]
            if target!=lead:
                assert tuple(following[:6])==(1,t,x,target-lead,q+target-lead,target)
            else:
                assert following[0]!=1 or following[1]!=t or following[5]==lead
            products.append((x,t,value,gain[3],raw,lead,q,target))
        else:
            assert tag in (6,7) and events[i-(tag-5)][0]==5
        assert (p,l,d,dr,y)==(q,lead,direction,draining,delivered)
        assert base+lead==delivered+q
        prior,pos=t,x
    assert base==delivered==734 and not (q or lead or draining or after)
    assert total[0]==pos==6392 and sum(s[3]<0 for s in steps)==total[2]
    assert max(r[1] for r in events if r[0]==4)==total[-1]
    return steps,changes,starts,products


def witness(run):
    steps,changes,starts,products=verify(run)
    total,ends,e,_=run
    assert len(changes)==12 and changes[0][3:5]==(0,1)
    assert all(c[3]==-c[4] for c in changes[1:])
    x,t,v,gain,raw,lead,q,target=next(p for p in products if p[0]==4899)
    assert sum(p[0]==x for p in products)==1 and bisect_left(ends,x)+1==160
    assert (gain,lead,q)==(152,10,1)
    assert 4311*gain<10*65536<=4312*gain
    extra=int(v>=4312)
    assert target==9+extra and total[2]==30+extra
    initial,=[r for r in e if r[0]==1 and r[1]==t and r[2]==4898]
    assert tuple(initial[3:])==(1,1,10,1,0,573)
    compare=next(r for r in e if r[0]==3 and r[1]>t)
    assert compare[2]==x and tuple(compare[4:])==(0,target,1,0,573+extra)
    back=[s[4] for s in steps if s[3]<0]
    assert back[15:18+extra]==([574] if extra else [])+[573,572,571]
    j,at,x0,old,direction,debt=next(c for c in changes if 4900<=c[2]<=4937)
    assert sum(4900<=c[2]<=4937 for c in changes)==1
    assert (old,direction,debt)==(1,-1,-2) and bisect_left(ends,x0)+1==161
    first,second=[r for r in e[:j] if r[0]==1][-2:]
    assert tuple(first[3:5])==(-1,-1) and tuple(second[3:5])==(-1,-2)
    assert ends[159]<first[2]<second[2]==x0<=ends[160]
    assert first[6:]==second[6:]==e[j-1][6:]
    assert not any(r[0]==3 for r in e if first[1]<=r[1]<at)
    i,step,x1,sign,before=next(s for s in steps if s[0]>j)
    assert (sign,before)==(-1,573+extra) and bisect_left(ends,x1)+1==161
    assert not any(r[0]==1 for r in e[j:i]) and step-at==41*64
    spans=(second[1]-first[1],at-second[1],step-at)
    assert min(spans)>0 and sum(spans)==step-first[1]
    return v,extra,spans,starts,back[:15]+back[15+extra:]


def natural(ref,half,worse):
    groups={0:[],1:[]}
    standard=None
    for f in blocks.FEEDS:
        for index,data in enumerate((ref,half)):
            v,extra,timing,base,reverse=witness(data[f])
            expected=(f in worse) if index else 6660<=f<=7200
            assert extra==expected
            if standard is None:
                standard=(base,reverse)
            assert standard==(base,reverse)
            groups[extra].append((v,*timing))
    for k,values in groups.items():
        assert len(values)==(90,14)[k]
        print('extra',k,'count',len(values),'rate, hold, DIR, STEP',
              [(min(col),max(col)) for col in zip(*values)])


def controls(run):
    events=run[2]
    targets=((1,3),(3,1),(3,6),(3,8),(5,3),(6,3),(7,3),(4,2))
    for tag,field in targets:
        i=next(i for i,r in enumerate(events) if r[0]==tag and r[2]>=4899)
        copy=list(events)
        copy[i]=list(events[i])
        copy[i][field]+=1
        try:
            witness((*run[:2],copy,run[3]))
        except AssertionError:
            continue
        raise AssertionError((tag,field))


def probe(tmp):
    # Diagnostic only. Change one argument local to updateAdvanceSteps.
    # No change to the prepared profile, executor rate or interval.
    instrument(tmp)
    p=tmp/'Repetier/StepExecutor.cpp'
    old='    const uint32_t lead = uint32_t(speed) * uint16_t(move.stepProfile.advanceL);'
    p.write_text(blocks.replace(p.read_text(),old,'''    if (admitDetail && xyPulseRise[X_AXIS]==4899 && std::getenv("SOLO_PROBE")) {
        speed=uint16_t(std::atoi(std::getenv("SOLO_PROBE")));
        assert(speed==4311 || speed==4312);
    }
'''+old))


def confirm(full,trial,speed):
    v,extra,_,starts,back=witness(trial)
    assert v==speed and extra==(speed==4312)
    assert witness(full)[3:]==(starts,back)
    assert full[0][:2]+full[0][3:]==trial[0][:2]+trial[0][3:]
    assert full[1]==trial[1] and full[3]==trial[3]
    def timeline(data):
        return [(t,x) for tag,t,x,*_ in data[2] if tag==4]
    assert timeline(full)==timeline(trial)
    def rates(data):
        return [(tag,t,x,v) for tag,t,x,v,*_ in data[2] if tag in (5,6,7)
                and (x!=4899 or tag==6)]
    assert rates(full)==rates(trial)


def main(root,archive):
    ref,half,worse=collect(root,archive)
    natural(ref,half,worse)
    for mode,data in (('reference',ref),('half',half)):
        with blocks.space.build(root,archive,lambda s:blocks.variant(s,mode),probe) as binary:
            for f,full in data.items():
                controls(full)
                for speed in (4311,4312):
                    with patch.dict(os.environ,SOLO_PROBE=str(speed)):
                        confirm(full,blocks.read(binary,f),speed)
        print(mode,len(data)*2,'isolated rate checks',len(data)*8,'negative controls',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply checkout-1b16d032 and 2995.zip with assertions enabled')
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]))
