"""X44 #2995. Empty RX before the four N238 arrivals and a lower bound on warm-up."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkboot as boot, wait_rxforkrank as rank

tc,x,grid=boot.tc,boot.motion,rank.grid
PINS={
    'LASTSPAN':rank.PINS['LASTSPAN'],
    'FORKGRID':rank.PINS['FORKGRID'],
    'FORKX':'9ccb19a20715f5febf377f772c60481e4c8a60374195e99938c73855050b2013',
}
TARGETS={0:[7659,7667],200:[20104,20113],275:[20104,20113],500:[38828,38827]}


def retire(row,raw):
    """The earlier Timer1 has returned. No second match since that selection."""
    flag,selected,end=row['last17']
    top=int.from_bytes(raw[0x88:0x8a],'little')
    if (row['irq'] or not row['enabled'] or row['skip'] or row['last']!=flag or
            top!=row['top'] or raw[0x80:0x82]!=bytes((0,9)) or raw[0x6f]!=2
            or not flag<=selected<end<row['at']<row['nextT']==flag+top+1):
        raise ValueError('Unbound Timer1 entry')
    return row['nextT']


def warmup(row,end):
    """First possible compare after the cut, even before any RX or publication."""
    if (row['queue']!=[0,1,1,0] or row['lead'] or row['pending'] or row['nextA'] is not None
            or row['top']!=3000 or row['mask']!=517 or end!=row['firstByte']+153*640+x.TAIL):
        raise ValueError('Different idle interval')
    earliest=row['nextT']
    following=earliest+sum(x.chunks())
    if not row['at']<row['firstByte']<earliest<end<following:
        raise ValueError('Cannot exclude a second regular service after the first warm-up')
    return dict(firstFlag=earliest,secondWarmup=following,through=end,margin=following-end)


def previous(row,vector,distance,next_flag):
    flag,start,ret=row['last'+str(vector)]
    if not (flag<=start<ret<row['at']<next_flag==flag+distance):
        raise ValueError('Timer0 carry-in or wrong period')
    return ret


def plateau(ms,row,raw,motion):
    """Cover every possible monotone X between the two recorded endpoints."""
    height=rank.full.height
    job=height.old.old.job
    t=row['at']
    tick={0:32562,200:33375,275:33625,500:34500}[ms]
    count,mode=height.phase(raw,t,tick,0)
    if row['nextB']!=height.date(tick-count+1):
        raise ValueError('Different next B flag')
    lo,hi=motion['x']-1372,motion['lastX']-1372
    z=motion['z']-256
    height.zstate(row,z)
    if (row['xy']!=[lo,0,lo,0] or not 5333<=lo<=hi<=6856
            or list(job.heights(job.profile(),(lo,hi)))!=[z]*(hi-lo+1)):
        raise ValueError('Different interpolation or X extent')
    flag=height.date(tick)
    if not t<flag or height.date(tick+(62 if tick%125==0 else 63))<=motion['through']:
        raise ValueError('Unexpected compensation horizon')
    return dict(nominal=[lo,hi],level=z,compare=tick,at=flag,count=count,phase=mode,
                inWindow=flag<=motion['through'])


def entry(ms,data,row,raw,motion,branch):
    boot.checked(ms,row,raw)
    n,stop,first,last,*_=branch['windows'][0]
    assert n==238 and first==motion['first'] and stop==motion['lastPacket']
    assert last+x.TAIL==motion['through'] and motion['entry']==x.entry(ms,motion,raw)
    assert row['at']<first and row['at']==motion['entry']['at']
    assert row['queue'][-1]==motion['depth'] and motion['at']==row['last17'][-1]
    level=motion['z']-256
    tc.same(row,dict(reads=4974,received=4974,sticky=False,fifo=0,neutral=True,pending=0,
                     mask=517,nextA=None,lead=motion['entry']['lead'],netE=motion['netE'],
                     nextT=motion['nextT'],irq=0,enabled=1,skip=False,txenabled=0x98,
                     mask3=2,mask5=0,targets=TARGETS[ms],temperature=[190.,210.],ticks=0,
                     samples={0:0,200:1,275:2,500:1}[ms],tool=0x2a1,
                     bed=dict(channel=1,target=0,request=0),**tc.settled(motion['x'],level,level)))
    if row['flags']&row['mask'] or row['flags3']&3:
        raise ValueError('Active pending flag')
    tc.timer(row)
    next_t=retire(row,raw)
    b,o=grid.calendar(row['at'],last+x.TAIL)
    assert row['nextB']==b[0][1] and row['nextO']==o[0][1]
    assert row['counter']==(b[0][0]-1)%391
    previous(row,22,4096,row['nextB'])
    completed=previous(row,23,16384,row['nextO'])
    for vec in (17,22,23):
        vector=data['rows'][str(vec)]
        actual=max(r[:3] for r in vector if r[2]-x.C<=row['at'])
        assert row['last'+str(vec)]==[a-x.C for a in actual]
    assert data['received'][4973][0]-x.C+1919<row['at']<first==data['received'][4974][0]-x.C
    assert data['reads'][4973][1]-x.C<row['at']
    if ms==0:
        assert row['last23'][0]==grid.BEGIN and completed==23134955
    return dict(firstByte=first,nextTimer=next_t-first,priorOverflowDone=completed,
                plateau=plateau(ms,row,raw,motion),**row)


def run(traces,directory,*reports):
    if len(reports)!=len(PINS):
        raise ValueError('Expected the prefix, grid and four motion histories')
    prefix,clock,graph=rank.prior.load(PINS,reports)
    assert prefix['possibleOverflow'][0][:2]==[8763,grid.BEGIN]
    result={}
    for ms,start,first in prefix['next238']:
        pin,_=rank.v.host.actual.PINS[ms]
        data=rank.v.host.actual.load(traces/f'pause-{ms}.json',pin)
        at,_=x.CUTS[ms]
        raw=(directory/f'{ms}-{at}').read_bytes()
        row=json.loads((directory/f'{ms}.json').read_text())
        result[ms]=entry(ms,data,row,raw,graph['branches'][str(ms)],clock['branches'][str(ms)])
        assert start+640==first==result[ms]['firstByte']
    assert set(result)==set(TARGETS)
    proof=warmup(result[500],graph['branches']['500']['through'])
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,cuts=result,warmup=proof)


if __name__=='__main__':
    print('WAIT_RXFORKCUT',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
