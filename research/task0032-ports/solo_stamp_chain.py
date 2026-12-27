"""Feed each previous result into the following linked X44 admission at fixed input times."""
from collections import defaultdict
from pathlib import Path
import json
import sys
import solo_filter_check as baseline
from solo_filter_linked import linked,state,execute,QUEUE,CAP,DONE,START,STOP
from solo_rate_check import ceiling


WRAP=(1<<32)-7585
MASK=(1<<32)-1


def history(make,d,mode,shift=0):
    points=defaultdict(dict)
    for row in d['decisions']:
        points[row[0]][row[2]]=row
    cpu=make()
    changes=[]
    for n in range(15,271):
        sites=points[n]
        p,r=sites[CAP],sites[START]
        recorded=sites[STOP]
        slot=(p[5]-QUEUE)//65
        first=sites[0x21844][13] if 0x21844 in sites else p[4]
        last=sites[0x232b8][13] if n>15 else r[4]
        if mode=='paired' and 0x21844 in sites:
            last=first
        if mode=='early':
            last=first
        start,old,steps,axis,count=state(cpu)
        assert not count or ((first+shift-start)&MASK)<=1000
        vmax,_=ceiling(n,p[11],old,count)
        out=execute(cpu,first+shift,r[6],vmax,r[3],slot,*r[8:11],last-first,p[11])
        refill,newstart,rate,total,newaxis,intervals=out
        assert min(refill or 65535,ceiling(n,p[11],0,0)[0])==vmax
        origin=newstart if n==15 else (newstart-shift)&MASK
        if mode=='reference':
            assert vmax==r[7] and refill==sites[DONE][14]
            assert (origin,rate,total,newaxis,intervals)==tuple(recorded[15:])
            if n==30 and shift:
                assert (first+shift,last+shift,newstart)==(MASK,1<<32,0)
        if n>15:
            assert intervals==1+(n-16)%7
            if intervals==1:
                assert origin==last and not total
        changes.append((n,vmax,rate,last,old,origin,intervals))
    return changes


def main(root,archive,folder):
    baseline.main(root,archive,folder)
    make=linked(root,archive)
    for ms in (0,200,275,500):
        d=json.loads((folder/(f'pause{ms}.json' if ms else 'wet.json')).read_bytes())
        base=history(make,d,'reference')
        assert history(make,d,'reference',WRAP)==base
        for mode in ('paired','early'):
            other=history(make,d,mode)
            assert history(make,d,mode,WRAP)==other
            compare=list(zip(base,other,strict=True))
            changed=[x[0] for x,y in compare if x[1]!=y[1]]
            updates=[(x[0],x[2],y[2]) for x,y in compare if x[0]>=23 and (x[0]-23)%7==0 and x[2]!=y[2]]
            stable=sum(x[3]-base[i-7][3]==y[3]-other[i-7][3] for i,(x,y) in enumerate(compare) if i>=8 and (i-8)%7==0)
            assert all(x[6]==y[6] for x,y in compare)
            delta=[y[1]-x[1] for x,y in compare]
            score=(len(updates),len(changed),stable,min(delta),max(delta))
            pause=ms>0
            if mode=='paired':
                assert score==(35,{0:240,200:240,275:235,500:236}[ms],15+pause,-37 if ms==275 else -9,133)
                assert updates[:2]==[(30,9390,9452),(37,8522,8655)] and other[222][1:3]==(6098,5421)
            else:
                assert score==(34,{0:233,200:233,275:228,500:229}[ms],16+pause,-38 if ms==275 else -14,94)
                assert updates[:2]==[(37,8522,8609),(44,6821,6904)] and other[222][1:3]==(6096,5419)
            assert base[222][:3]==(237,6080,5405)
            print(ms,mode,score)
    print('6144 linked admissions including 3072 wrap controls, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip verified-trace-dir')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
