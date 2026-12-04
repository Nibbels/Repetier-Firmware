"""Check receive-buffer deadlines at both handoffs using actual linked read/tail endpoints."""
from bisect import bisect_left
from itertools import accumulate
import json
from pathlib import Path
import sys


def account(data, fifo2):
    credit = data['creditReport']
    start, read, tail = (credit[field] for field in
                         ('inputStarts','inputUdrReadCycles','inputForegroundReleaseCycles'))
    complete = [t + 616 for t in start]
    n = len(start)
    assert n == len(read) == len(tail) == data['rxRead'] == credit['wireBytes']
    assert complete[-1] == credit['inputLastObservedComplete']
    assert all(a < b for series in (start, read, tail) for a, b in zip(series, series[1:]))
    assert all(a <= b <= c for a,b,c in zip(complete,read,tail))
    assert all(b-a >= credit['offeredStride'] >= 640 for a,b in zip(start,start[1:]))
    ids=range(n)
    cert=fifo2([],list(zip(complete,ids)),list(zip(read,ids)))
    assert cert['sufficient'] and cert['allOfferedIdsRead']
    assert cert['deadlineConstraints']==n-2 and cert['minimumObservedPairSlackCycles']>0
    max_read=max(b-a for a,b in zip(complete,read))
    assert max_read==data['uartMax']
    # For byte i beyond capacity C, the byte C positions earlier must have
    # left before the i-th UDR release. Using the UDR endpoint (before the
    # RX ISR can publish its new head) conservatively charges the ring early.
    capacity=127
    space=[later-earlier for later,earlier in zip(read[capacity:],tail)]
    assert space and min(space)>0
    occupancy=max(i+1-bisect_left(tail,t) for i,t in enumerate(read))
    assert occupancy<=capacity
    ends=list(accumulate(credit['frameWireLengths']))
    ack=credit['hostReceivedAckCycles']
    assert len(ack)==len(ends)==data['sourceCount'] and ends[-1]==n
    assert all(a<b for a,b in zip(ack,ack[1:]))
    assert all(tail[end-1]<t for end,t in zip(ends,ack))
    # Demand is charged at byte start; at a tie the new credit is unavailable.
    consumed=[0,*ends]
    outstanding=max(i+1-consumed[bisect_left(ack,t)] for i,t in enumerate(start))
    assert outstanding<=credit['credit']<=capacity
    return dict(bytes=n,frameCompleteToReadMax=max_read,
                fifoTwoByteConstraints=n-2,fifoTwoByteMinSlack=cert['minimumObservedPairSlackCycles'],
                ring127ByteConstraints=n-capacity,ring127ByteMinSlack=min(space),
                ringPeakIncludingCurrentRead=occupancy,maximumStartedUnacknowledged=outstanding,
                maximumInterTailGap=max(b-a for a,b in zip(tail,tail[1:])),
                minimumFrameTailToHostAck=min(t-tail[e-1] for e,t in zip(ends,ack)))


def main():
    fixture,private,out=map(Path,sys.argv[1:])
    sys.path.insert(0,str(fixture/'tools/task0032'))
    from uart_fifo2 import certify_fifo2
    rows={}
    for f in sorted(private.glob('*.json')):
        d=json.loads(f.read_bytes())
        if 'creditReport' not in d: continue
        rows[f.stem]=account(d,certify_fifo2)
    assert rows
    out.write_text(json.dumps(dict(timestampUnit='16MHz CPU clocks',cases=rows,releaseProof=False),indent=2)+'\n')


if __name__=='__main__':
    main()
