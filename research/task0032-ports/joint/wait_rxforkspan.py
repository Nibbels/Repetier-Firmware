"""X44 #2995. Join four uninterrupted restarts to N237 and carry 500 ms through N252."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkfg as fg, wait_rxforkedge as edge, wait_rxforkmovetime as mt
from joint import wait_rxforkidlewait as idle

rank,tr,v=edge.rank,edge.tr,edge.v
PINS={'LASTSPAN':rank.PINS['LASTSPAN'],
      'FORKGRID':rank.PINS['FORKGRID'],
      'FORKCUT':edge.PINS['FORKCUT'],
      'FORKMOVE':edge.PINS['FORKMOVE'],
      'FORKMOVETIME':'fc3925066265a1eaa457a1ac7a79793590c92d9b5ab390e9a36833bf92d9deb1',
      'FORKFG':'98141bc17f85c3d8e34e7e1e2d40e875f0b8eddd30e6c57a9a7a556b37962626',
      'FORKLEVEL':'60b87be299cde9cdece0d831402cd9e9c400bdb5ac69b20ba49c566760f0e5ca',
      'FORKEDGE':'4a1b7ff2a870e96679240cb2ce2f5840614e68876fe0221af721d0636aff5beb',
      'FORKIDLERX':idle.PINS['FORKIDLERX'],
      'FORKIDLEWAIT':'34e183018fa90164db15e1ef3be6534eb0cf8483552b0d845a063ab4583390f3'}


def anchors(rows,evidence):
    """Bind the phase inequalities independently to two enabled boundaries.
    No empty-FIFO requirement or observed UART read inside the burst."""
    times=[]
    for step,lead,debt,end in zip((8093,8102),(14,13),(0,65535),
                                  evidence['before'],strict=True):
        t=min(t for t,r in rows.items() if not r['irq'] and r['xyz'][0]+1372==step and r['mask']==517)
        row=rows[t]
        if (row['lead']!=lead or row['pending']!=debt or row['nextA'] is not None or
                row['compa'][-1][-1]>=t or t>=edge.FIRST+end or
                row['compa'][-1][-1]!=edge.FIRST+evidence['observed'][len(times)]):
            raise ValueError('Different positive E history')
        times.append(t)
    if (row['nextT']!=edge.FIRST+evidence['observed'][2] or
            row['nextT']<edge.FIRST+evidence['notBefore'] or row['last17'][2]>=t):
        raise ValueError('Missing X8103 phase')
    return times


def timing(ms,shape,curves,gate,row,entry,front):
    if (row['through']!=shape['through'] or row['first']!=shape['firstByte'] or
            gate['excluded']<=row['through'] or front[0]>mt.FRONT):
        raise ValueError('Insufficient trajectory or foreground')
    clock=row['clock']
    paths={q:curves[q] for r in shape['steps'] for q in r['kinds']}
    _,checked=tr.window(entry,row['through'],paths,front)
    if any(clock[k]!=p for k,p in checked.items()) or clock['service']['compa']>mt.DELAY:
        raise ValueError('Timer0 response exceeds prerequisite')
    # Recompute the timer proof using the assignment-specific prices.
    bound=mt.bounds(ms,shape,curves,entry,clock['service']['compa'],front[0])
    assert bound['excluded']==gate['excluded'] and bound['margin']==gate['margin']
    earliest={k:r['read'] for k,r in bound['bookings'].items()}
    assert all(r['room']>0 for r in bound['bookings'].values())
    if ms!=275:
        assert row['following']==gate['excluded'] and dict(row['bookings'])==earliest
    else:
        expected={int(k):t for k,t in row['earliest'].items()}
        assert earliest[8093]==expected[8093] and earliest[8100]==expected[8100]
        later=max(bound['times'][8103]['flag'],edge.FIRST+row['anchors']['notBefore'])
        flag=later+sum(bound['times'][k]['low'] for k in range(8103,8107))
        assert flag+1683==expected[8107]>=earliest[8107]
    return gate['margin']


def replay(data,windows,charges):
    """Check time, payload and read ranks over adjacent packets in one pass."""
    total=4906
    end=None
    peaks=[]
    for window,(first,through,limits) in zip(windows[:len(charges)],charges,strict=True):
        n,z,start,last=window[:4]
        if (n!=15+total//22 or start!=first or through!=last+1919 or
                end is not None and start-640<=end or not n<=z<=270):
            raise ValueError('Packet gap, overlap or incorrect tail')
        count=22*(z-n+1)
        if last!=start+(count-1)*640:
            raise ValueError('Noncontiguous burst')
        result=tr.review(data,start,count,limits,total+68)
        peaks.append(result['peak'])
        total+=count
        end=through
    next_packet,_,next_end=windows[len(charges)][:3]
    assert next_packet==z+1 and next_end-640>end
    return dict(through=z,bytes=total,remaining=5666-total,tail=end,nextByte=next_end,
                nextPacket=next_packet,measured=max(peaks),firstPrices=charges[0][2])


def run(traces,directory,*inputs):
    prefix,clock,cuts,graph,gates,front,levels,turn,wake,more=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and prefix['observed']==[4906,23071175]
    assert front['arbitraryExtra']==6 and front['narrow']==list(fg.quiet.rev.CURVE)
    assert levels['curve']==turn['curve']=='narrow'
    times=anchors(fg.boot.read(directory,275,fg.HISTORY[275]),turn['anchors'])
    results={}
    for ms,start,first in prefix['next238']:
        key=str(ms)
        windows=clock['branches'][key]['windows']
        entry=cuts['cuts'][key]
        profile=front['branches'][key]
        end=windows[0][3]+1919
        assert first==start+640==entry['firstByte']==profile['first']
        assert profile['phases']==[[entry['at'],end,'narrow']]
        assert min(profile['guards'])>end+rank.grid.t.B_MAX
        data=v.host.actual.load(traces/f'pause-{ms}.json',v.host.actual.PINS[ms][0])
        if ms==500:
            assert wake['first']==first and wake['through']==end and wake['bytes']==154
            assert wake['narrow']['foreground']==[p+6 for p in front['narrow']]
            assert more['bytes']==176 and more['narrow']['margin']>0
            assert min(more['guards'])>more['through']+rank.grid.t.B_MAX
            charges=[(first,end,wake['narrow']['byRun'])]
            for i,r in enumerate(more['narrow']['packets'],1):
                assert r['packet']==windows[i][0]
                charges.append((windows[i][2],r['through'],r['byRun']))
            assert len(charges)==9 and charges[-1][1]==more['through']
            slack=wake['narrow']['warmup']['margin']
        else:
            row=turn if ms==275 else levels['branches'][key]
            slack=timing(ms,graph['motion'][key],graph['paths'],gates['branches'][key],
                         row,entry,front['narrow'])
            charges=[(first,end,row['byRun'])]
        results[ms]=dict(replay(data,windows,charges),timerMargin=slack)
    assert set(results)=={0,200,275,500}
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                branches=results,anchors=times,additional=sum(r['bytes']-4906 for r in results.values()))


if __name__=='__main__':
    print('WAIT_RXFORKSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
