"""X44 #2995. RX through the paired ADC at B27456 and the end of N46."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxcruisetimer as timer, wait_rxcruisegrid as grid, wait_rxcruisecut as cut

s,v,base = timer.s,timer.v,timer.prior.prev
TAIL = base.TAIL
PINS = {
    'NEXTSPAN':timer.service.PINS['NEXTSPAN'],
    'SECONDGAP':'520ebbaaf93f8e9b3f7bb30fb025fa7d4af75a6a9e8b1846bb48608bc0024c0b',
    'CRUISETIMER':'b63cd33da122955c5aa6dbd1dd31dd1a8d7290a75e6e0e40ef705ef1939db15c',
    'CRUISECUT':'201201c58ced979795de6481c4225fafee3a0a9774f0c2f6ca30926c110d7541',
    'CRUISEFG':'f07de5294ecc1241d1650ead34d694a894ab5f07b7503e632669c2c6553522ad',
    'CRUISEGRID':'19a3cc116ee7cec528b8afd4ab029b80eb2f6dca4039e0426e3d56e7e8c8b46d',
    **{k:timer.PINS[k] for k in ('FIRSTX','SECONDX','CRUISEX')},
}


def reads(prices,both,one):
    if not 0<one<=both or len(prices)!=5:
        raise ValueError('Expected positive one- and two-service bounds')
    result = []
    for k in range(3):
        work = max(prices[k],prices[k+1]+one,prices[k+2]+both)
        read = s.TX+work+v.READ+k*v.RX
        if read>min(s.poll.LIMIT+k*v.FRAME,TAIL):
            raise ValueError('Insufficient RX margin',k,read)
        result.append(read)
    return result


def horizon(service):
    carry = max(service['compb'],service['overflow'])
    span = carry+TAIL-v.READ
    if not 0<carry or span>=s.poll.GRID-64 or s.poll.WRAP!=4*s.poll.GRID:
        raise ValueError('May need an unpaired B and O, or more than one B')
    return carry,span


def bounds(flags,span):
    b,o = flags
    if not b or not o or span>=s.poll.GRID-64:
        raise ValueError('Expected coverage of both timers and a short horizon')
    one = max(t for group in flags for _,_,t in group)
    # Relative phase can be arbitrary. Price every B/O pair that can
    # jointly intersect a single service interval, including carry-in.
    pairs = [(i,f,j,t+u) for i,f,t in b for j,g,u in o if abs(g-f)<=span]
    if not pairs or any(f-g!=64 for _,f,_ in b for _,g,_ in o if abs(g-f)<=span):
        raise ValueError('Missing or inconsistent timer phase')
    return one,max(pairs,key=lambda r:r[-1])


def cover(first,last,off,following,timing,prices):
    carry,span = horizon(timing)
    if not off<first<=last or last+TAIL>=following:
        raise ValueError('COMPA or another step class can intersect the coverage')
    one,pair = bounds(grid.calendar(first-carry,last+TAIL-v.READ),span)
    return dict(first=first,lastEnd=last,through=last+TAIL,span=span,one=one,pair=pair,
                prices=prices,byRun=reads(prices,pair[-1],one))


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    prefix,gap,clock,state,fg,calendar,*graphs = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    count,old,first = prefix['observed']
    assert count==660 and old+TAIL<cut.AT<first==gap['nextEnd']
    assert state['cut']==fg['cut'] and state['cut']['at']==cut.AT and state['off']
    assert 362<=state['steps']==457<702 and state['previous']==27436
    assert fg['begin']==prefix['through']+1==cut.date(27370)
    assert fg['throughFeature']==calendar['through']==state['nextTemperature']-1
    assert calendar['start']<fg['begin'] and state['nextFeature']==fg['end']+1
    assert calendar['adc'][2]==[27456,2327258,7493,584]
    curve = tuple(t for t,_ in fg['queued'])
    paths = [p for row in graphs for p in row['paths'].values()]
    prices = base.costs(paths,curve)
    assert prices==[555,557,558,734,791]
    # Two sufficient ways of excluding an earlier A. Both require
    # the temperature/feature and foreground conditions after B27370.
    off = gap['limits']['off']
    assert cut.AT<off<first and gap['limits']['tx']==512
    limit = min(clock['earliest']['702'],clock['through']+1,fg['end']+1)
    last = limit-1-TAIL
    window = cover(first,last,off,limit,clock['service'],prices)
    assert list(window['pair'])==calendar['adc'][2] and window['one']==504
    end = first+21*v.FRAME
    assert first+5*v.FRAME<window['pair'][1]-64<window['pair'][1]<first+6*v.FRAME<end
    observed = s.packets(traces,last,46)
    assert observed==(704,2540784,2717326) and end==2337153
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                observed=observed,firstOff=[cut.AT,off],n45End=end,window=window)


if __name__=='__main__':
    print('WAIT_RXCRUISESPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
