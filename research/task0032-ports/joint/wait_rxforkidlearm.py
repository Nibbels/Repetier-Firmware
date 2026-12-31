"""X44 #2995. N253 after activation at 500 ms and before the first X edge."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkidlewait as prior, wait_rxforkfgboot as boot

prefix,rank,v,quiet=prior.prefix,prior.rank,prior.v,prior.quiet
idle,split=prefix.idle,prefix.idle.split
PINS={'FORKIDLEWAIT':'34e183018fa90164db15e1ef3be6534eb0cf8483552b0d845a063ab4583390f3',
      'FORKX':split.PINS['FORKX'],**idle.PINS,'FORKFGQUIET':prefix.PINS['FORKFGQUIET']}
CUTS='b3f6ac4eb297e38e9be7321ac516c6692c975b0b3c0129f512254e24fa1cd565'
HEADS=(31571785,31608883,31619189)
END=31646406


def service(front,b,o):
    """No T1 or A live. Include one partial UART job and both Timer0 jobs."""
    if len(front)!=7 or front!=sorted(front) or not 0<front[0]<=249:
        raise ValueError('Different foreground bounds')
    q=prefix.s
    heavy=max(p for _,_,p in b)
    overflow=max(p for _,_,p in o)
    compb=q.TX+front[0]+heavy
    wrap=q.TX+front[1]+heavy+overflow
    if (overflow>q.TX or q.TX<v.RX or compb>rank.SERVICE[0] or wrap>rank.SERVICE[1]
            or compb>=q.poll.WRITE or q.poll.GRID-compb<=q.poll.WARM
            or wrap+rank.rx.p.TAIL-v.READ>=q.poll.GRID-64):
        raise ValueError('Different Timer0 service or recurrence')
    return dict(compb=compb,overflow=wrap,wide=front)


def quiet_span(head,first,end,guards):
    if (head['pc']!=boot.HEAD or head['sp']!=8687 or head['ticks'] or head['fifo']
            or head['mask']!=517 or head['nextA'] is not None or not head['neutral']
            or head['pending'] or head['lead'] or head['flags']&head['mask']
            or head['flags3']&3 or head['mask3']!=2 or head['mask5']
            or not head['at']<first<end<head['nextT']
            or len(guards)!=2 or min(guards)<=end+rank.grid.t.B_MAX):
        raise ValueError('Different dispatcher or motion possible')
    b,o=rank.grid.calendar(head['at'],end)
    if (b[0][1]!=head['nextB'] or o[0][1]!=head['nextO']
            or head['counter']!=(b[0][0]-1)%391
            or any(i%391 in (0,196) or i%125 in (0,62) for i,_,_ in b)):
        raise ValueError('Different calendar or new post')
    return b,o


def crossing(rows,directory,targets):
    """Bind the intermediate cut after B34604 separately from the outer dispatcher."""
    prev,ret,head=(rows[t] for t in HEADS)
    for row in (prev,ret,head):
        split.tc.same(row,dict(irq=0,enabled=1,skip=False,sticky=False,fifo=0,netE=780,
                     lead=0,pending=0,neutral=True,nextA=None,mask=517,mask3=2,mask5=0,
                     temperature=[190.,210.],tool=0x2a1,targets=targets,unused=0,
                     bed=dict(channel=1,request=0,target=0),**split.tc.settled(8168,-5,-5)))
        raw=(directory/f"500-{row['at']}").read_bytes()
        split.retire(row,raw)
        split.tc.timer(row)
        split.previous(row,22,4096,row['nextB'])
        split.previous(row,23,16384,row['nextO'])
    split.tc.same(prev,dict(pc=boot.HEAD,sp=8687,queue=[0,5,14,9],samples=1,ticks=0))
    split.tc.same(ret,dict(queue=[3496,5,14,9],samples=1,ticks=256,counter=196,
                          received=5304,reads=5304,remaining=31))
    split.tc.same(head,dict(queue=[3496,5,15,10],samples=2,ticks=0,top=47338,
                           received=5304,reads=5304,remaining=31,descriptorNow=ret['descriptorNow']))
    flag,select,reti=ret['last17']
    b=rank.grid.calendar(prev['at'],head['at'])[0]
    ticks=[(i,t) for i,t,_ in b if i%391 in (0,196)]
    assert ticks==[(34604,ret['last22'][0])] and prev['nextT']==flag
    assert flag<ret['last22'][0]<select<ret['last22'][1]<ret['last22'][2]<reti<ret['at']
    assert ret['last17']==head['last17'] and ret['nextT']==head['nextT']
    return dict(activation=ret['last17'],feature=ret['last22'],cuts=list(HEADS),
                nextTimer=head['nextT'],margin=head['nextT']-END)


def run(directory,traces,*inputs):
    result,motion,cuts,grid,fg=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and result['through']==prior.END
    rows=boot.read(directory,500,CUTS)
    passage=crossing(rows,directory,cuts['cuts']['500']['targets'])
    assert motion['branches']['500']['frames'][15]==[253,240,10,8168,10,10]
    group=grid['branches']['500']['windows'][9]
    n,m,first,last,*_=group
    assert n==m==253 and first+21*v.FRAME==last==END-rank.rx.p.TAIL
    assert prior.END<HEADS[1] and passage['margin']==6359
    calendar=quiet_span(rows[HEADS[2]],first,END,result['guards'])
    clock=service([p+6 for p in fg['narrow']],*calendar)
    proof=prefix.reads(first,22,calendar,clock)
    trace=v.host.actual.load(traces/'pause-500.json',v.host.actual.PINS[500][0])
    assert quiet.commands(238,16,trace)==5326
    measured=prefix.observe(traces,first,22,proof['byRun'],5304)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                activationProof=False,packets=[253,253],first=first,through=END,bytes=22,
                observed=measured,clock=clock,passage=passage,**proof)


if __name__=='__main__':
    print('WAIT_RXFORKIDLEARM',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
