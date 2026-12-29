"""X44. Cover both ordinary planner admission and a wait with all 40 slots occupied."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_arrival as arrival

w,slots = arrival.wire,arrival.slots
FRAME,SPAN = w.FRAME,w.SPAN
PREVIOUS = 'b5896d65e07bb896d031fabac9f06a8a6f42e69530f34e1e1111319ec6d439d4'


def backlog(n,count,*,depth=63):
    """X index strictly after the requested wire tail from an armed ACK n."""
    if (any(type(x) is not int for x in (n,count,depth)) or not 17<=n<=269
            or not 1<=count<=5 or n+count>w.flow.STOP or not 1<=depth<=63):
        raise ValueError('Need a valid host suffix and depth through the last LF')
    window = w.flow.drain.windows(depth)-1
    clocks = 3*FRAME+sum(w.flow.CLOCK[i] for i in range(n+1,n+1+count))
    intervals = (clocks+SPAN)//666+1
    edge = window+intervals
    # Charge all possible warmups plus one already started slot. Further
    # retirements each require >=30 X, ignoring repeat and E pulses.
    removed = slots.WARM+1+(edge-1)//30
    margin = intervals*666-SPAN-clocks
    assert 0<margin<=666
    return dict(count=count,window=window,clocks=clocks,edge=edge,margin=margin,
                removed=removed,minimumSlots=removed+1,retained=slots.CAP-removed)


def stronger(row):
    """Tighten the old LF bound by assigning an occupied UDR to its own bytes."""
    if not 16<=row['line']<=268 or row['window']!=row['depth']+1:
        raise ValueError('Expected a previously checked interior movement')
    # In the previous row the packet released by the preceding LF began
    # before its last X. No byte through that LF can still be in UDR.
    # A byte remaining there counts against the current LF's depth, or
    # that LF has already left the ring too.
    depth,edges = row['depth'],row['edges']
    window = w.flow.drain.windows(depth,initial=False)-1
    assert window==depth<edges
    prior = row['handoff']+(edges-1)*w.GAP
    release = (edges-window)*w.GAP-SPAN-3*FRAME
    start = min(prior,release)
    assert start>=row['start']
    done,reads = arrival.cutoff(start,len(w.flow.PACKETS[row['packet']]))
    return dict(ack=row['line']+1,packet=row['packet'],start=start,
                complete=done,cleanReads=reads,window=window)


def proof():
    sizes = w.flow.geometry()
    assert min(sizes.values())==30 and (slots.WARM,slots.CAP)==(4,40)
    assert w.flow.drain.separation(666,SPAN)['priorBusy']==644
    assert FRAME==640 and SPAN==22
    # The weaker wire proof is sufficient for the premise at every hop.
    old = w.chain(18)
    improved,occupied = [],[]
    for prev,row in zip(old[:-1],old[1:],strict=True):
        assert prev['line']+1==row['line'] and prev['start']>=2768
        assert row['handoff']==prev['end']
        bound = stronger(row)
        n = bound['ack']
        assert bound['packet']==n+4 and bound['complete']>=6
        improved.append(bound)
        # If the queue is full, this heater can run before the preceding
        # G1 is admitted. Price the already queued moves instead.
        four = backlog(n,4)
        maximum = backlog(n,min(5,w.flow.STOP-n))
        assert four['retained']>=30 and maximum['retained']>=30
        occupied.append((n,four,maximum))
    assert len(occupied)==len(improved)==253
    assert max(r['edge'] for _,r,_ in occupied)==152
    assert max(r['edge'] for _,_,r in occupied)==173
    assert min(r['start'] for r in improved)==4338
    assert min(r['cleanReads'] for r in improved)==4
    first = improved[0]
    assert (first['ack'],first['packet'],first['start'],first['complete'],first['cleanReads'])==(
        17,21,7478,11,9)
    assert arrival.cutoff(7478,22)==(11,9)
    assert all(r['packet']==n+4 for r,(n,_,_) in zip(improved,occupied,strict=True))
    return dict(lines=len(improved),perLine=w.digest([improved,occupied]),
                first=first,minimumWire=6,minimumStart=4338,fifthMargin=4338-5*FRAME,
                minimumCleanReads=4,four=backlog(51,4),five=backlog(51,5),last=backlog(269,4))


def run(source,observer,progress,images,cache,fresh=False):
    if not __debug__:
        raise ValueError('Active assertions required')
    parent = arrival.run(source,observer,progress,images,cache,fresh)
    if w.digest(parent)!=PREVIOUS:
        raise ValueError('Different ACK17 arrival report')
    result = proof()
    assert result['lines']==parent['extension']['lines']
    assert parent['extension']['maximumWithNotice']==58
    assert parent['occupiedPair']==['0xec26','0xe438'] and parent['firstReturn']==568
    return dict(source=parent['source'],builds=parent['builds'],arrival=PREVIOUS,
                bounds=result,conditional=True,prepared=True,firstGapOnly=True,
                unconditionalPairReduction=0,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('observer')
    parser.add_argument('progress')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--cache',required=True)
    parser.add_argument('--fresh',action='store_true')
    print(json.dumps(run(**vars(parser.parse_args())),sort_keys=True))
