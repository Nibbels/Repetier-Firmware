"""X44 #2995. Reduce N238..273 to conditional opening budgets over UART runs."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkgrid as grid, wait_rxlastspan as last

prior,full,v=last.prior,last.full,last.v
prev,rx,s=prior.prev,prior.rx,prior.s
PINS={
    'LASTSPAN':'8e3471b64eb27ba553ca875001645222cf21016290d27dbfce87409b9c66b99c',
    'FORKGRID':'b4cb76969b7548b6634bcd0f35631cd9524a2a1d64f53ae70003378bad6d1521',
    'FLOWX':'a4ee846bf80f89b9903d6a50d8194bc3d1c7d3dc72d61acec46aa194c0855545',
    'FLOWFG':'9478ad242a383ae646a6dbfa9d6f369df08a8cedbf7101c703e73cb1736153d2',
    'BRAKETX':prior.PINS['BRAKETX'],
}
SERVICE=(1917,2109)


def profiles(graph,foreground,tx):
    paths=graph['paths']
    wide=rx.costs(paths,foreground['narrow'],True)
    owners={name:q for name,q in paths.items() if 'arm' in q}
    inside=prior.step.pulse.inside(owners)
    assert (s.TX,v.FRAME,v.RX,v.READ)==(84,640,82,33) and tx['graph']['prices']==[61,74,78,84]
    assert (prev.pulse.OFF,prev.pulse.PULSE)==(145,231)
    assert wide==[555,557,558,734,791,793] and inside==[240,242,244,349,406,408]
    assert [prev.rank(k) for k in range(3)]==[1279,1919,1919]
    assert rx.p.horizon(dict(zip(('compb','overflow'),SERVICE)))==(2109,3995)
    assert rx.p.TAIL-v.READ+prev.pulse.PULSE<rx.GAP
    return wide,inside


def budget(t,k,calendar,wide):
    """For each A class, maximum available opening cost until rank k.

    Stop admitting future flags once the current services already
    guarantee selection strictly before the next flag, even with A.
    Use the unrestricted curve for that exclusion.
    """
    deadline=prev.rank(k)
    base=s.TX+v.READ+k*v.RX
    until=t+deadline-v.READ
    flags=[]
    for group,response in zip(calendar,SERVICE,strict=True):
        known=[(f,c) for i,f,c in group if f<=until and f+response>=t]
        if len(known)>1:
            raise ValueError('Two eligible flags from one source')
        flags.extend(known)
    n=fee=0
    for f,c in sorted(flags):
        latest=t+base-v.READ+231+fee+wide[k+1+n]
        if latest<f:
            break
        fee+=c
        n+=1
    if n>2 or fee>(578 if n==2 else 498):
        raise ValueError('Different Timer0 envelope')
    headroom=deadline-base-fee
    return n,fee,headroom


def stream(first,last_byte,calendar,wide,inside):
    if last_byte<first or (last_byte-first)%v.FRAME:
        raise ValueError('Expected consecutive byte ends')
    length=(last_byte-first)//v.FRAME+1
    limits=[None]*6
    restricted=[]
    peaks=[0]*3
    for i in range(length):
        t=first+i*v.FRAME
        for k in range(min(3,length-i)):
            n,fee,left=budget(t,k,calendar,wide)
            m=k+n
            for index,cost in ((m,left),(m+1,left-231)):
                if limits[index] is None or limits[index]>cost:
                    limits[index]=cost
            plain=prev.rank(k)-left+wide[m]
            any_a=prev.rank(k)-left+231+wide[m+1]
            if plain>prev.rank(k) or k and any_a>prev.rank(k):
                raise ValueError('No A or later rank exceeds profile',i,k)
            if k==0:
                if inside[m+1]>left-231:
                    raise ValueError('Interior pulse exceeds profile')
                if any_a>prev.rank(k):
                    # Inclusive range of A selections to consider. Carry-in
                    # from t-231 is kept even when its RETI coincides with t.
                    restricted.append([i,t,n,fee,left-145,left-231])
                peaks[0]=max(peaks[0],plain,prev.rank(k)-left+231+inside[m+1])
            else:
                peaks[k]=max(peaks[k],any_a)
    return dict(count=length,limits=limits,peaks=peaks,restricted=restricted)


def observed(t,count,data,offset):
    """Check all ranks across packet boundaries, never an input to budget()."""
    previous=None
    joined=peak=cross=0
    for i in range(count):
        j=offset+i
        end,byte=data['received'][j]
        flag,select,ret=data['rows']['25'][j]
        arrival,read,value=data['reads'][j]
        if (end!=v.C+t+i*v.FRAME or not flag==arrival==end or select<end or
                read!=select+v.READ or ret!=select+v.RX or byte!=value or
                i and data['rows']['25'][j-1][2]>select):
            raise ValueError('Different received character or vector')
        if previous is None or previous<end:
            start,rank=end,0
        else:
            rank+=1
            joined+=1
            cross+=int(i%22==0)
        if rank>=3 or read-start>prev.rank(rank):
            raise ValueError('Late observed read')
        peak=max(peak,read-end)
        previous=read
    return [peak,joined,cross]


def branch(data,windows,wide,inside):
    index=4974
    firsts=Counter()
    peak=[0]*3
    measured=[]
    groups=[]
    hits=[]
    # This projection ranks the remaining obligations only. Never discard
    # a proof obligation on the basis of an observed COMPA schedule.
    a=[(start-v.C,end-start) for _,start,end in data['rows']['21']]
    for first_packet,z,first,last_byte,_,_ in windows:
        calendar=grid.calendar(first-max(SERVICE),last_byte+prev.rank(0)-v.READ)
        result=stream(first,last_byte,calendar,wide,inside)
        count=result['count']
        assert count==sum(22 if n<=270 else 10 if n<=272 else 14 for n in range(first_packet,z+1))
        assert index==68+22*(min(first_packet,271)-15)+10*max(first_packet-271,0)
        peak=list(map(max,zip(peak,result['peaks'])))
        measured.append(observed(first,count,data,index))
        index+=count
        groups.append([first_packet,z,result['limits'],result['restricted']])
        for i,t,n,fee,off,_ in result['restricted']:
            firsts['all']+=1
            firsts['off']+=int(off<wide[n+1])
            overlap=[(s,c) for s,c in a if s<=t+1246 and s+231>=t]
            if len(overlap)>1 or any(not 0<c<=231 for s,c in overlap):
                raise ValueError('Observed A outside assumed envelope')
            if overlap:
                selected,cost=overlap[0]
                hits.append([first_packet+i//22,i%22,t,selected-t,cost,fee])
    assert index==len(data['received'])==len(data['reads'])==5734
    return dict(count=index-4974,conditionalPeak=peak,groups=groups,
                anyA=firsts['all'],off=firsts['off'],observedA=hits,
                observedRX=[max(t[0] for t in measured),sum(t[1] for t in measured),sum(t[2] for t in measured)])


def run(traces,*inputs):
    prefix,clock,graph,foreground,tx=prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and prefix['observed']==[4906,23071175]
    assert prefix['commonThrough']==grid.old.END and clock['through']==grid.END
    wide,inside=profiles(graph,foreground,tx)
    results={}
    for ms,start,arrival in prefix['next238']:
        pin,_=v.host.actual.PINS[ms]
        data=v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times=clock['branches'][str(ms)]['windows']
        assert times[0][2]==arrival==start+v.FRAME
        assert json.loads(json.dumps(grid.windows(data,ms,start)))==times
        results[ms]=branch(data,times,wide,inside)
    assert set(results)=={0,200,275,500} and sum(len(r['groups']) for r in results.values())==128
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,wide=wide,inside=inside,branches=results)


if __name__=='__main__':
    print('WAIT_RXFORKRANK',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
