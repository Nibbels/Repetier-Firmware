"""X44 #2995. Check every receive deadline and handoff from N44 through N61."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxn16span as span, wait_rxbrakespan as middle

s,v,p = span.s,span.v,span.p
PINS = {
    'NEXTSPAN':p.PINS['NEXTSPAN'],
    'CRUISESPAN':middle.PINS['CRUISESPAN'],
    'BRAKESPAN':span.rx.hot.PINS['BRAKESPAN'],
    'BRAKEHOT':span.join.earlier.PINS['BRAKEHOT'],
    'BRAKEEND':span.join.PINS['BRAKEEND'],
    'N16SPAN':'b1abbf741c8afad6f6f495058bf4355416508855f1b6e7175292fef0ba7bd54e',
}


def bounds(reports):
    _,cruise,brake,hot,end,active = reports
    rules = [(45,46,cruise['window']),(47,48,brake['cruise']),(49,49,brake['brake']),
             (50,55,hot),(56,56,end['n56']),(57,57,end['n57']),(58,61,active)]
    limits = {}
    for first,last,row in rules:
        line = row['byRun']
        if len(line)!=3 or any(type(a) is not int or not 0<a<=min(p.TAIL,s.poll.LIMIT+k*v.FRAME)
                              for k,a in enumerate(line)):
            raise ValueError('Unsafe chain deadline')
        for n in range(first,last+1):
            if n in limits:
                raise ValueError('Duplicate packet')
            limits[n] = line
    assert list(limits)==list(range(45,62))
    return limits


def packet(received,reads,rows,limit):
    if not len(received)==len(reads)==len(rows)==22:
        raise ValueError('Expected a complete V2 packet')
    rank,peak,joined = 0,0,0
    start = previous = None
    for i,((at,b),(arrival,read,value),(flag,selected,returned)) in enumerate(
            zip(received,reads,rows,strict=True)):
        if (at!=received[0][0]+i*v.FRAME or at!=arrival or at!=flag or b!=value
                or read!=selected+v.READ or returned!=selected+v.RX or selected<at
                or i and selected<rows[i-1][2]):
            raise ValueError('Arrival, byte or vector mismatch')
        if previous is None or previous<at:
            start,rank = at,0
        else:
            rank += 1
            joined += 1
        if rank>=3 or read-start>limit[rank] or read-at>s.poll.LIMIT:
            raise ValueError('Read outside the checked window')
        previous = read
        peak = max(peak,read-at)
    return peak,joined


def check(data,reports,limits):
    received,reads,rows = data['received'],data['reads'],data['rows']['25']
    assert len(received)==len(reads)==len(rows)==5734
    for report,last in zip(reports,(44,46,49,55,57,61),strict=True):
        count,left,right = report['observed']
        assert count==22*(last-14)
        assert [left,right]==[received[i][0]-v.C for i in (67+count,68+count)]
    peaks = {}
    joined = 0
    for n,line in limits.items():
        i = 68+(n-15)*22
        f = received[i][0]
        if received[i-1][0]+p.TAIL>=f or reads[i-1][1]>=f:
            raise ValueError('A previous packet can carry in')
        number,first,last = data['packets'][n-15]
        assert number==n and first+v.FRAME==f and last==f+21*v.FRAME
        peaks[n],q = packet(received[i:i+22],reads[i:i+22],rows[i:i+22],line)
        joined += q
    return peaks,joined


def run(traces,*paths):
    if not __debug__:
        raise ValueError('Enable assertions')
    reports = [s.load(name,f.read_bytes(),pin) for (name,pin),f in zip(PINS.items(),paths,strict=True)]
    limits = bounds(reports)
    seen = [check(v.host.actual.load(traces/f'pause-{ms}.json',pin),reports,limits)
            for ms,(pin,_) in v.host.actual.PINS.items()]
    assert len(seen)==4 and all(row==seen[0] for row in seen)
    peaks,joined = seen[0]
    reserve = min(s.poll.LIMIT-line[0] for line in limits.values())
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                observed=reports[-1]['observed'],profiles=len(seen),added=len(limits)*22,
                firstReserve=reserve,measuredMax=peaks,joined=joined)


if __name__=='__main__':
    print('WAIT_RXN16REVIEW',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
