"""X44 #2995. Bind foreground prices for the first four uninterrupted streams."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkcut as cut, wait_rxforkfgboot as boot, wait_rxforkfgquiet as quiet

grid,tc=boot.grid,boot.tc
PINS={
    'LASTFG':grid.PINS['LASTFG'],
    'LASTCUT':'25a1a4da963f3f58d28786cb1d1fa21d999346b2950adadbf30d294b95309b67',
    'FORKGRID':cut.PINS['FORKGRID'],
    'FORKX':cut.PINS['FORKX'],
    'FORKCUT':'4d292e8816c38bd1e65571e871ccd0e3bc6bd2830a42ae02de38c8fd793b6a35',
    'FORKFGQUIET':'59756aba792611dfbbef889660a255a6290f0b04210636a5876c1739ef5e1ae5',
}
HEADS={0:22859835,200:26345994,275:27544678,500:31144776}
SAMPLES={0:0,200:1,275:2,500:1}
HISTORY={
    0:'6d539c0c415f50d95f2808e5206ab521cc711ba08569490074cfbcd1a61a0374',
    200:'4e5b62685120769e545c516144c6b01f9eaa60a6bb2742255ef1274a64ae8ced',
    275:'c412941a7c7b9f6b958d3c09c622bcbe2da2c663da35da03930c10882f7d0df2',
    500:'b3f6ac4eb297e38e9be7321ac516c6692c975b0b3c0129f512254e24fa1cd565',
}
DATE=tc.DATE


def state(row):
    """Use only the actual dispatcher return, not the tick bits alone."""
    if (row['pc']!=boot.HEAD or row['sp']!=8687 or row['irq'] or not row['enabled']
            or row['skip'] or row['ticks'] or row['unused'] or row['high']!=128
            or row['temperature']!=[190.,210.] or row['tool']!=0x2a1
            or row['bed']!=dict(channel=1,target=0,request=0)
            or row['drive'][-2:]!='00' or not 0<=row['samples']<=2):
        raise ValueError('Missing settled outer loop or pressure/temperature assumptions')
    k=32453+(row['at']-DATE(32453))//4096
    if row['counter']!=k%391 or row['nextB']!=DATE(k+1) or row['last22'][0]!=DATE(k):
        raise ValueError('Unverified B phase at dispatcher')
    return k


def gates(head,lo,hi,branches):
    """Bound the previously programmed targets even if no renewal is credited."""
    if not head['cleared']>=head['wrap'] or not head['at']<=lo<=hi<head['wrap']+grid.t.poll.T3:
        raise ValueError('Timer3 synchronization may intervene')
    if head['flags3']&3 or head['mask3']!=2 or head['mask5']!=0:
        raise ValueError('Unexpected compare state')
    limits=[]
    for group,word in zip(branches['guards'],head['targets'],strict=True):
        when,value,next_write,margin=max(item for item in group if item[0]<head['at'])
        limit=next_write+margin
        if word!=value or not margin>0 or limit<=hi+grid.t.B_MAX:
            raise ValueError('Uncovered compare')
        limits.append(limit)
    return limits


def pending(head,post,through,after):
    """One joint post and both flags still set at a subsequent observation."""
    k=state(head)
    if (post%391 or not k<post or post-k>195 or not DATE(post)<=through<after['at']<DATE(post+196)
            or after['ticks']!=257 or after['samples']!=head['samples'] or after['irq']
            or after['temperature']!=head['temperature'] or after['targets']!=head['targets']):
        raise ValueError('Missing single unconsumed joint post')
    last=post+(after['at']-DATE(post))//4096
    if (after['counter']!=last-post or after['last22'][0]!=DATE(last)
            or not after['last22'][-1]<after['at']<after['nextB']==DATE(last+1)):
        raise ValueError('Missing completed B service at later cut')
    return after['at']


def branch(ms,history,start,head,motion,clock,prices):
    key=str(ms)
    n,z,first,last=clock['windows'][0][:4]
    at=start['at']
    end=last+1919
    assert n==238 and first==start['firstByte']==motion['first'] and end==motion['through']
    assert z==motion['lastPacket'] and prices['bytes'][key]==22*(z-237)==motion['bytes']
    assert head['at']==HEADS[ms]<=at<first and head['samples']==SAMPLES[ms]==start['samples']
    assert head['targets']==start['targets']==cut.TARGETS[ms]
    assert head['cleared']==start['cleared'] and head['wrap']==start['wrap']
    assert not head['fifo'] and not start['ticks'] and start['reads']==4974
    assert history[at].items()<=start.items()
    if ms:
        # Seven earlier dispatcher commands plus N15..237 completed.
        assert head['commands']==start['commands']==7+(237-15+1)
        assert head['received']==head['reads']==4974
    k=state(head)
    dates=[i for i in range(k+1,k+392) if i%391 in (0,196) and DATE(i)<=end]
    assert dates==([33626] if ms==275 else []) and end<DATE(k+392)
    limits=gates(head,at,end,clock)
    if ms==500:
        assert start['queue']==head['queue']==[0,1,1,0] and not start['lead'] and not start['pending']
        assert prices['graph']['noWait']==['0x9f90','0x9fe0','0xb34e']
    else:
        assert min(head['queue'][-1],motion['low'])>0
    phases=[[at,end,'narrow']]
    after=None
    if ms==275:
        t=min(t for t,row in history.items() if t>end and not row['irq'])
        after=pending(head,33626,end,history[t])
    return dict(start=at,first=first,through=end,lastPacket=z,dispatcher=head['at'],
                counter=head['counter'],samples=head['samples'],ticks=dates,
                guards=limits,later=after,phases=phases,curve=phases[-1][2])


def run(directory,*inputs):
    prev,last,clocks,graph,cuts,prices=cut.rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and prev['arbitraryExtra']==6 and prev['eInhibit']==0
    assert prev['narrow']==prices['narrow']==list(quiet.rev.CURVE)
    assert prev['bedOff']==list(quiet.front.CURVES['bedOff']) and quiet.tick.EVERY==391
    assert prev['intervals']==[[HEADS[0],grid.old.END]] and last['dispatchers'][0]['at']==HEADS[0]
    assert clocks['through']==grid.END and not any(r['releaseProof'] for r in (prev,clocks,cuts,prices))
    result={}
    for ms,t in HEADS.items():
        key=str(ms)
        rows=boot.read(directory,ms,HISTORY[ms])
        head=rows[t] if ms else last['dispatchers'][0]
        result[ms]=branch(ms,rows,cuts['cuts'][key],head,graph['branches'][key],
                           clocks['branches'][key],prices)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,arbitraryExtra=6,branches=result,narrow=prices['narrow'],
                zeroE=prices['zeroE'],bedOff=prev['bedOff'])


if __name__=='__main__':
    print('WAIT_RXFORKFG',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
