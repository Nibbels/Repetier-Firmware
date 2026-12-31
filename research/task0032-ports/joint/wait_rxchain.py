"""Join the UART decisions across all callers with the fixed five-credit host."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_endpoint_binary as binary
from joint import wait_actual as observed, wait_rxwindow as win, wait_rxshift as shift


PINS = {
    0:'109311082fb211e06138e637e88900f7304789e8d2d8af44147cf745a5f72c4e',
    200:'e8400b0cb0aee22c4782b7556290602e2892de0cd306da15adba9093117c7e66',
    275:'027689410497fdc2d2e3da6f139d6c6b7921e18af4b7769529e4aec289c97a6f',
    500:'47517ad0ad9ac2ab3ae369e419d2481ce30fab117a4a9af217582f4d4858d3e8',
}


def age(windows,i,depth):
    """Use at most depth preceding negative decisions, no host grants."""
    if type(depth) is not int or depth<0 or type(i) is not int or not 0<=i<len(windows):
        raise ValueError('Bad prefix')
    return windows[i][1]+33-max(windows[j][0]+640*(i-j) for j in range(max(0,i-depth),i+1))


def history(windows):
    peak = [max((age(windows,i,n),i) for i in range(len(windows))) for n in range(3)]
    wide = [i for i in range(len(windows)) if age(windows,i,0)>=1280]
    assert peak==[(1327,61),(957,2742),(948,47)] and wide==[61]
    assert age(windows,61,1)==687
    return dict(peak=peak,isolated=wide,afterPrevious=687)


def schedule(data):
    """Minimum wire times for later bytes under fixed answers and host delays."""
    ms = data['ms']
    assert ms in win.watch.DELAYS
    zones,steps,limits = [],[],[]
    reads = data['reads']
    def grant(begin,line,extra=0):
        i = len(steps)
        zones.append((i,i+len(line)))
        for j,c in enumerate(line):
            due,t,b = reads[i+j]
            assert c==b and due==begin+j*640 and due<=t-33
            assert data['received'][i+j]==[due,b]
            steps.append((640 if i+j else 0)+(extra if not j else 0))
            limits.append((due,t-33))
    for i,line in enumerate((b'G28\n',shift.LINE)):
        at,block = data['sender'][i]
        assert block.encode()==line and at==data['states'][i*2]['at']+10000
        grant(at,line)
    sent,ack = data['packets'],data['acknowledgements']
    assert len(sent)==len(ack)==259 and [n for n,_ in ack]==list(range(15,274))
    ready = data['states'][4]['at']+10000
    for j,(row,line) in enumerate(zip(sent,binary.packets(),strict=True)):
        n,begin,end = row
        assert n==j+15
        credit = data['states'][4]['at']+10000 if j<5 else ack[j-5][1]+640
        extra = 0
        if n==238:
            assert data['before']==max(ready,credit)
            extra = ms*16000
        assert begin==max(ready,credit)+extra and end==begin+640*len(line)
        grant(begin+640,line,extra)
        ready = end
    assert len(reads)==len(data['received'])==len(steps)==5734
    return steps,limits,zones


def relax(data,windows,zones):
    """Allow earlier grants after a loop mark, always respecting the ACK flight."""
    reads = data['reads']
    limits = []
    steps = [0]+[640]*(len(reads)-1)
    for k,(i,j) in enumerate(zones):
        if k<3:
            earliest = data['states'][2*k]['at']+640
        elif k<7:
            earliest = 0  # Remaining packets among the first five.
        else:
            earliest = data['acknowledgements'][k-7][1]+1280
        limits.extend((earliest+(m-i)*640,windows[m][1]) for m in range(i,j))
    return win.bounds(reads,windows,limits,steps)


def evaluate(data,windows):
    steps,limits,zones = schedule(data)
    reads = data['reads']
    assert len(reads)==len(windows)==len(data['rows']['25'])
    for (a,t,_),(b,s,e),(_,hi) in zip(reads,data['rows']['25'],windows,strict=True):
        assert a==b and s==hi and t==s+33 and e==s+82
    spans = win.bounds(reads,windows,limits,steps)
    free = relax(data,windows,zones)
    assert all(x<=a<=b==y for (a,b),(x,y) in zip(spans,free,strict=True))
    changes,whole = [],[]
    for k,(i,j) in enumerate(zones):
        if any(lo<hi for lo,hi in spans[i:j]):
            changes.append(k)
        if all(lo<hi for lo,hi in spans[i:j]):
            whole.append(k)
    def segment(i,j):
        return win.metrics(reads[i:j],spans[i:j])
    return dict(history=history(windows),ms=data['ms'],home=segment(0,4),ascii=segment(4,68),
                binary=segment(68,5734),all=segment(0,5734),
                movablePackets=len([k for k in changes if k>=2]),whole=whole,
                immediate=sum(a+33==t for a,t,_ in reads[68:]),
                earlier=sum(x<a for (x,y),(a,b) in zip(free,spans)),
                flexible=win.metrics(reads,free),
                chainsDigits=len(str(ways(spans,steps))))


def ways(spans,steps):
    """Count complete trajectories with minimum separations, including pauses."""
    assert len(spans)==len(steps)>0 and steps[0]==0
    base = 0
    offsets = []
    for (lo,hi),gap in zip(spans,steps):
        base += gap
        offsets.append((lo-base,hi-base))
    # A long inter-packet pause creates no intermediate candidate ticks.
    # Split at independent components to keep the state proportional to slack.
    start,total = 0,1
    for i in range(1,len(offsets)):
        if offsets[i-1][1]<=offsets[i][0]:
            total *= shift.count(offsets[start:i])
            start = i
    return total*shift.count(offsets[start:])


def run(traces,reference,current):
    if not __debug__:
        raise ValueError('Assertions required')
    for folder in (reference,current):
        observed.load(folder/'pause-0.json',observed.PINS[0][0])
    d = []
    for ms in win.watch.DELAYS:
        name = f'rx-{ms}.json'
        raw = (reference/name).read_bytes()
        assert sha256(raw).hexdigest()==PINS[ms]
        assert raw==(current/name).read_bytes()
        data = observed.load(traces/f'pause-{ms}.json',observed.PINS[ms][0])
        assert data['ms']==ms
        result = evaluate(data,json.loads(raw))
        d.append(result|dict(windows=sha256(raw).hexdigest()))
    return dict(runs=d,releaseProof=False,serverProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    for key in ('traces','reference','current'):
        parser.add_argument(key,type=Path)
    print(json.dumps(run(**vars(parser.parse_args())),sort_keys=True))
