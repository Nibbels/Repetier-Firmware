"""X44 #2995. Bracket every positive Z correction between the remaining RX windows."""
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkfg as fg

cut,rank=fg.cut,fg.cut.rank
v,height=rank.v,rank.full.height
job=height.old.old.job
PINS={'FORKCUT':fg.PINS['FORKCUT'],'FORKGRID':rank.PINS['FORKGRID'],
      'FORKFGSPAN':'c1980a6550cdfdea3092e18a186d4c36cd67390ef9e377ee308d0281317fa296'}
TURN={-7:7086,-6:7467,-5:7848,-4:8229,-3:8610}


def heights():
    p=job.profile()
    if p.reference or p.manual or job.Z!=256:
        raise ValueError('Different mesh or offsets')
    values=list(job.heights(p,(5420,7238)))
    expected=[-8+sum(k>=x for x in TURN.values()) for k in range(6792,8611)]
    if values!=expected:
        raise ValueError('Non-monotone interpolation or different threshold')
    return values


def state(row,image,z):
    x=row['xyz'][0]
    height.zstate(row,z)
    if (row['irq'] or not row['enabled'] or row['skip'] or row['xy']!=[x,0,x,0]
            or struct.unpack_from('<iiiii',image,0x45e)!=tuple(row['z'])
            or struct.unpack_from('<iiii',image,0xa46)!=tuple(row['xy'])):
        raise ValueError('Expected settled Z and a foreground boundary')
    return x+1372


def bracket(left,right,up,down,z,lo,hi):
    """The very next Timer1 owns the change, with no pending step at either cut."""
    height.zstate(left,z)
    height.zstate(right,z+1)
    flag,selected,end=right['last17']
    k=right['xyz'][0]+1372
    if (k!=left['xyz'][0]+1373 or not TURN[z+1]<=k<TURN[z+2] or
            not lo<left['at']<left['nextT']==flag<=selected<up<down<end<right['at']<hi):
        raise ValueError('Unbound Z transition or pulse overlaps the RX interval')
    return dict(x=k,level=z+1,up=up,down=down,left=left['at'],right=right['at'],
                flag=flag,margin=flag-lo,toNext=hi-end)


def branch(ms,history,images,data,windows,entry,starts,values):
    def raw(t):
        return (images/f'{ms}-{t}').read_bytes()
    level=entry['plateau']['level']
    x=state(entry,raw(entry['at']),level)
    assert values[x-6792]==level
    stop=windows[-1][3]+1919
    # The first window has its own plateau proof. Keep only the subsequent gaps.
    lo=windows[0][3]+1919
    pulses=[(t-v.C,sign,high) for t,axis,sign,high,*_ in data['pulses']
            if axis==2 and lo<t-v.C<=stop]
    xs=[t-v.C for t,axis,sign,high,*_ in data['pulses'] if axis==0 and sign and high and
        entry['at']<t-v.C<=stop]
    assert not any(axis==1 or (axis==0 and not sign) for t,axis,sign,high,*_ in data['pulses']
                   if entry['at']<t-v.C<=stop)
    if len(pulses)%2 or any(not sign or high!=(i%2==0) for i,(_,sign,high) in enumerate(pulses)):
        raise ValueError('Different Z pulse train')
    records=[]
    points=[t for t,r in history.items() if not r['irq']]
    for i in range(0,len(pulses),2):
        up,down=pulses[i][0],pulses[i+1][0]
        before=max(t for t in points if t<up)
        after=min(t for t in points if t>down)
        a,b=history[before],history[after]
        prior=max(j for j,w in enumerate(windows) if w[2]<up)
        packet=windows[prior][1]
        l=windows[prior][3]+1919
        r=starts[str(packet+1)]['at']
        record=bracket(a,b,up,down,level,l,r)
        assert state(a,raw(before),level)==record['x']-1
        assert state(b,raw(after),level+1)==record['x']==x+sum(t<=after for t in xs)
        level+=1
        records.append(dict(packet=packet,**record))
    for n,z,t,last,*_ in windows[1:]:
        row=starts[str(n)]
        assert n==z and row['at']<t==row['firstByte'] and row['through']==last+1919
        assert not any(row['at']<=p<=row['through'] for p,_,_ in pulses)
        h=entry['plateau']['level']+sum(n>r['packet'] for r in records)
        assert state(row,raw(row['at']),h)==row['step']==x+sum(s<=row['at'] for s in xs)
    # Use the next mesh step as an explicit ceiling for the last plateau.
    ceiling=TURN[level+1]
    assert x+len(xs)<ceiling and len(starts)==len(windows)-1
    return dict(changes=records,ceiling=ceiling,lastObservedX=x+len(xs),windows=len(starts))


def run(traces,directory,*inputs):
    entries,clock,starts=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS)
    values=heights()
    result={}
    for ms,pin in fg.HISTORY.items():
        key=str(ms)
        data=v.host.actual.load(traces/f'pause-{ms}.json',v.host.actual.PINS[ms][0])
        history=fg.boot.read(directory,ms,pin)
        result[ms]=branch(ms,history,directory,data,clock['branches'][key]['windows'],
                          entries['cuts'][key],starts['branches'][key]['cuts'],values)
    assert sum(r['windows'] for r in result.values())==124
    assert sum(len(r['changes']) for r in result.values())==7
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,branches=result)


if __name__=='__main__':
    print('WAIT_RXFORKZ',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
