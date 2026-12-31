"""X44 #2995. Joint read deadlines for the last 44 motion windows."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkflat as flat, wait_rxforkmoremove as more

rank,v=flat.rank,flat.v
PINS={k:flat.PINS[k] for k in ('FORKGRID','FORKFGSPAN','FORKZ')}
PINS.update(FORKMOREMOVE='931788c59aaebf4405c455fa7f55788771f1861cdcbc16b074b82610e1025f42',
            FORKIDLEFLAT='f39fab245740843f38f54d9ea5ff0cfd013e0b5ef43df389e57b4539e8b22c12')
PACKETS={**more.PACKETS,500:list(range(258,274))}


def offset(n):
    flat.size(n)
    return 4974+sum(map(flat.size,range(238,n)))


def entry(row,previous,window):
    n,last,first,end=window[:4]
    k=offset(n)
    count=flat.size(n)
    if (n!=last or previous[1]+1!=n or row['packet']!=n or
            previous[3]+1919>=min(row['at'],first-v.FRAME) or
            row['reads']!=k or row['received']!=k or row['firstByte']!=first or
            end!=first+(count-1)*v.FRAME or row['through']!=end+1919):
        raise ValueError('Different packet boundary or outstanding previous byte')
    return k,count


def height(n,shape,event,change):
    """Match the machine trajectory to the independent Z pulse and both cuts."""
    if (event['owner']!=change['x'] or event['flag']!=change['flag'] or
            event['level']!=change['level'] or not event['flag']<=change['up']<change['down']<event['ret']):
        raise ValueError('Unbound physical Z correction')
    before=n<=change['packet']
    if (shape['level']!=event['level']-int(before) or
            (shape['through']>=event['flag'] if before else shape['at']<=event['ret'])):
        raise ValueError('Correction not separated from reads')
    if shape['needsZTiming']:
        gate=shape['zTiming']
        if (not before or gate['owner']!=event['owner'] or gate['threshold']!=event['first']
                or gate['flag']!=event['flag'] or gate['margin']!=event['flag']-shape['through']):
            raise ValueError('Different delayed correction')


def branch(ms,clock,fg,z,graph):
    key=str(ms)
    motion=graph['motion'+key]
    if set(motion)!=set(map(str,PACKETS[ms])):
        raise ValueError('Missing or additional motion window')
    change,=[c for c in z['branches'][key]['changes'] if c['level']==-4]
    event,=graph['transitions'][key]
    windows=clock['branches'][key]['windows']
    out={}
    for previous,window in zip(windows,windows[1:]):
        n=window[0]
        if n not in PACKETS[ms]:
            continue
        row=fg['branches'][key]['cuts'][str(n)]
        k,count=entry(row,previous,window)
        shape=motion[str(n)]
        height(n,shape,event,change)
        proof=flat.packet(row,shape,graph['paths'],fg[row['curve']],count)
        out[n]=dict(offset=k,**proof)
    if list(out)!=PACKETS[ms]:
        raise ValueError('Incomplete or repeated calendar')
    return out


def run(traces,*inputs):
    if not __debug__ or len(inputs)!=len(PINS):
        raise ValueError('Expected '+', '.join(PINS)+' with assertions enabled')
    clock,fg,z,moving,idle=rank.prior.load(PINS,inputs)
    assert fg['arbitraryExtra']==6 and (moving['cases'],idle['cases'])==(1044,576)
    assert (flat.tr.s.TX,v.FRAME,v.READ,v.RX,flat.rx.GAP)==(84,640,33,82,2470)
    assert [flat.tr.prev.rank(k) for k in range(3)]==flat.LIMITS==[1279,1919,1919]
    branches={ms:branch(ms,clock,fg,z,idle if ms==500 else moving) for ms in PACKETS}
    assert branches[500][258]['clock']['carried']==[[14,1261]]
    # The trace checks the bounds. It is not used to select the interfering services.
    total=ranks=0
    for ms,packets in branches.items():
        data=v.host.actual.load(traces/f'pause-{ms}.json',v.host.actual.PINS[ms][0])
        for r in packets.values():
            r['measured']=flat.tr.review(data,r['first'],r['count'],r['byRun'],r['offset'])
            total+=r['count']
            ranks+=3*r['count']-3
    assert (total,ranks)==(872,2484)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,branches=branches,bytes=total,ranks=ranks)


if __name__=='__main__':
    print('WAIT_RXFORKLATER',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
