"""X44 #2995. First reads after zero or 200 ms without extra interior observations."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforktrain as tr, wait_rxforkmove as move

rank,rx,v=tr.rank,tr.rx,tr.v
PINS={'FORKMOVE':'f6cc1087b2e7b66e6a029605530ad5927f293387886bea7f2089bb4a81a8a51b',
      'FORKCUT':move.PINS['FORKCUT'],'FORKGRID':rank.PINS['FORKGRID'],
      'FORKFGQUIET':'59756aba792611dfbbef889660a255a6290f0b04210636a5876c1739ef5e1ae5',
      'BRAKETX':rank.PINS['BRAKETX']}


def intervals(row,shape,paths):
    """Lower bounds only. Validity of the compare programming and the
    full COMPA chain are checked separately in the timing proof."""
    x=shape['first']
    if (row['xyz'][0]+1373!=x or shape['nextT']!=row['nextT'] or
            row['nextT']<=row['at'] or shape['reverse'] is not None or
            row['nextA'] is not None or row['pending'] or row['mask']!=517):
        raise ValueError('Different Timer1 or E entry')
    at=row['nextT']
    pulses=[]
    owners=set()
    later=set()
    for step in shape['steps']:
        names=step['kinds']
        if (step['x']!=x or step['period']!=2632 or not names or
                set(names)!={move.name(x,d) for d in (0,2)}):
            raise ValueError('Different period or Timer1 path')
        if x in shape['positive']:
            owners.update(names)
            pulses.append([x,at+min(paths[q]['read'][0] for q in names)])
        if any(('arm' in paths[q])!=(x in shape['positive']) for q in names):
            raise ValueError('Unexpected COMPA owner')
        if pulses:
            later.update(names)
        at+=min(paths[q]['anchor'][0] for q in names)+step['period']-4
        x+=1
    if (x!=shape['stop'] or at<=shape['through'] or [r[0] for r in pulses]!=shape['base']
            or shape['base']!=shape['positive'] or
            pulses and any(k>=pulses[0][0] for k in shape['joins'])):
        raise ValueError('Coverage gap or late transition')
    return pulses,at,sorted(owners),sorted(later)


def calculate(graph,row,front,window):
    n,z,first,last=window[:4]
    count=22*(z-n+1)
    if n!=238 or last!=first+(count-1)*v.FRAME or row['firstByte']!=first:
        raise ValueError('Broken N238 burst')
    ms={22:'0',132:'200'}[count]
    shape=graph['motion'][ms]
    stop=last+rx.p.TAIL
    if shape['through']!=stop or tuple(front[:6])!=tr.tail.FRONT:
        raise ValueError('Wrong end or missing narrow foreground')
    paths={q:graph['paths'][q] for step in shape['steps'] for q in step['kinds']}
    calendar,clock=tr.window(row,stop,paths,front)
    bookings,later,owners,group=intervals(row,shape,paths)
    earliest=bookings[0][1] if bookings else stop+1
    clock.update(pulse=earliest,off=earliest+rx.GAP,stop=stop)
    proof=None
    if bookings:
        clock['inside']=tr.pulse.inside({q:paths[q] for q in owners})
        proof=tr.stop_pair(calendar,row['at'],clock,{q:paths[q] for q in group},owners,front)
    result=tr.reads(first,count,calendar,clock,proof)
    return dict(first=first,last=last,count=count,through=stop,following=later,
                bookings=bookings,clock=clock,proof=proof,**result)


def run(traces,*inputs):
    graph,cuts,calendar,fg,tx=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and tx['graph']['prices']==[61,74,78,84]
    assert (tr.s.TX,v.FRAME,v.RX,v.READ,rx.GAP)==(84,640,82,33,2470)
    rows={}
    for ms in ('0','200'):
        window=calendar['branches'][ms]['windows'][0]
        result=calculate(graph,cuts['cuts'][ms],fg['narrow'],window)
        assert result['count']==fg['bytes'][ms]
        data=v.host.actual.load(traces/f'pause-{ms}.json',v.host.actual.PINS[int(ms)][0])
        result['measured']=tr.review(data,result['first'],result['count'],result['byRun'])
        rows[ms]=result
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,curve='narrow',branches=rows)


if __name__=='__main__':
    print('WAIT_RXFORKLEVEL',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
