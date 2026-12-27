"""Detect lead releases inside a job without using a speed or gap threshold."""
import sys
from bisect import bisect_right
from hashlib import sha256
from pathlib import Path
from solo_rate_check import read
from solo_gain_check import PINS
from solo_due_check import RECORDS
from solo_rate_check import EXTRA


def section(d):
    x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
    cuts={1372+(7619*i+125)//250:i+15 for i in range(1,256)}
    assert len(x)==9174 and len(cuts)==255
    pending=[r for r in d['eLog']['writes'] if r[2] in (0xa35,0xa36)]
    states={0:0}
    for hi,lo in zip(pending[::2],pending[1::2],strict=True):
        assert hi[0]+2==lo[0] and hi[2]==0xa36 and lo[2]==0xa35
        states[lo[0]]=int.from_bytes(bytes([lo[3],hi[3]]),'little',signed=True)
    times=sorted(states)
    rows=[row for row in d['eLog']['writes'] if row[2] in (0xa37,0xa38)]
    transitions={}
    lead=0
    for hi,lo in zip(rows[::2],rows[1::2],strict=True):
        t=lo[0]
        assert hi[0]+2==t and hi[2]==0xa38 and lo[2]==0xa37
        assert lo[4:]==hi[4:]==[0,17]
        value=hi[3]*256+lo[3]
        assert value!=lead
        if not value:
            j=bisect_right(x,t)
            assert j==len(x) or j in cuts
            if j in cuts:
                a,b=x[j-1:j+1]
                rv=[u-a for u,s,r,n in d['extruder'] if a<u<b and r and s==-1]
                retire=[(u,k) for u,q,k,pc in d['depths'] if a<u<b and q>k]
                assert t<retire[0][0] and cuts[j] not in transitions
                debt=states[times[bisect_right(times,t)-1]]
                assert lead==2 and debt in (0,-1)
                assert a<t<t+10<a+rv[0] and states[t+10]==debt-lead==-len(rv)
                assert states[a+rv[-1]+4]==0
                transitions[cuts[j]]=[lead,b-a,len(rv),retire[0][1]]
        lead=value
    assert not lead
    other=max((x[j]-x[j-1],n) for j,n in cuts.items() if n not in transitions)
    return transitions,other


# Digest over the ordered pair of independently recorded E histories.
PAIRS={
    'cruise':'11711b192aadeb2a3484add9150abf2db354f209a9c54dc32a27bb5e1c1b01d4',
    'triple':'691c134675993813e1cdbbe77e8fc8d8b904af755317dd1cb10d0fe82c114b8f',
    'early':'3af523376c0de6b08d0fdf1db978a0dfba7cc62a24ab95d2a75ee4839887da67',
    'pair':'dc6ee2afd7e13e7c1fa56dacadddc47e2818b7abaf6ad801ad8fabb2a74f7363',
    'pairlead':'d32f868fb6a96ec0e320052e03763e8dce9e21a9316f31b58851b0faa6cfc486',
}


def check(g):
    count=0
    released=[]
    other=[]
    assert PAIRS.keys()==EXTRA.keys()
    for name in ['reference',*PAIRS,*RECORDS]:
        if name=='reference':
            root=g/'gain'
        elif name in PAIRS:
            root=g/(name+'-debt')
            assert sha256(b''.join(sha256((root/(f+'.json')).read_bytes()).digest()
                                   for f in ('wet','pause275'))).hexdigest()==PAIRS[name]
        else:
            root=g/(name+'-run')
            files=sorted(root.glob('*.json'))
            assert len(files)==6
            assert sha256(b''.join(sha256(f.read_bytes()).digest() for f in files)).hexdigest()==RECORDS[name]
        for ms in ((0,200,275,500) if name=='reference' else (0,275)):
            case='pause'+str(ms) if ms else ('feed' if name in RECORDS else 'wet')
            if name=='reference':
                assert sha256((root/(case+'.json')).read_bytes()).hexdigest()==PINS[case+'.json']
            d=read(root,case)
            changes,maximum=section(d)
            expected=([238] if ms==500 else [] if ms!=275 or name=='pairlead'
                      else [238] if name in ('cruise','pair') else [238,239])
            assert list(changes)==expected and maximum[1]==16
            assert all((v[3]==0)==(ms==500) for v in changes.values())
            other.append(maximum[0])
            released.extend(changes.values())
            count+=255
            print(name,ms,changes,maximum)
    assert count==6630 and len(released)==21 and max(other)==16184
    assert min(v[1] for v in released)==48887
    assert sum(v[2]==3 for v in released)==6
    print(count,'boundaries',len(released),'releases, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply directory with gain, *-debt and *-run traces')
    check(Path(sys.argv[1]))
