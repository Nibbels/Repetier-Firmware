"""X44 #2995. RX from N47 through N49 on both sides of the feature service."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbraketimer as timer

prev,s,v = timer.prev,timer.s,timer.v
PINS = {
    'CRUISESPAN':'41cd27c8c45808cd3432f01841d81db43221ec40cabb94bb30ba1eb53f86faa0',
    'BRAKETIMER':'4224832601fcbdb582a95879045b723807a68dbd53c41c690faa4c9f3babbfb7',
    'LATERCUTS':timer.PINS['LATERCUTS'],
    'CRUISELEASE':'a1c6a63c2c6ac0254ce1f8d8a1d3d0d4a595858ec2040daeb3f41df3ccfed03e',
    'CRUISEFG':prev.PINS['CRUISEFG'],
    'CRUISEGRID':prev.PINS['CRUISEGRID'],
    'CRUISEX':timer.PINS['CRUISEX'],
    'BRAKEX':timer.PINS['BRAKEX'],
}


def band(cut,old,first,next_flag,clock,prices):
    if not (cut['off'] and old+prev.TAIL<cut['at']<first<=next_flag-prev.TAIL-1):
        raise ValueError('Missing gap, pending COMPA, or a new step class')
    span = prev.horizon(clock['service'])[1]
    flags = prev.grid.calendar(first-max(clock['service'].values()),next_flag-1)
    one,pair = prev.bounds(flags,span)
    return dict(first=first,lastEnd=next_flag-prev.TAIL-1,one=one,pair=pair,
                byRun=prev.reads(prices,max(one,pair[-1]),one))


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    prefix,clock,cuts,lease,fg,grid,cruise,brake = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert cuts['prior']==prev.PINS['CRUISECUT'] and fg['cut']['samples']==0
    assert fg['throughFeature']==grid['through']<lease['cuts'][1]['through']
    assert [r['at'] for r in lease['cuts']]==[455030,fg['cut']['at']]
    assert lease['cuts'][0]['through']>=grid['through']+s.cal.B_MAX
    assert clock['earliest']['1052']<fg['throughFeature']
    assert clock['exitRate']==987 and clock['through']>grid['through']
    curve = tuple(t for t,_ in fg['queued'])
    paths = [r['paths'][key] for r in (cruise,brake) for key in ('long','short')]
    prices = prev.base.costs(paths,curve)
    assert prices==prefix['window']['prices']
    count,old,first = prefix['observed']
    assert count==704 and cuts['cruise']['steps']==705 and cuts['brake']['steps']==986
    pre = band(cuts['cruise'],old,first,clock['earliest']['913'],clock,prices)
    post = band(cuts['brake'],2941651,3264773,clock['earliest']['1052'],clock,prices)
    assert pre['first']<fg['end']<2928211<2941651<=pre['lastEnd']<cuts['brake']['at']
    assert post['lastEnd']>=3278213
    # The same 35 packets fix the gap between the two separate intervals.
    observed = s.packets(traces,post['lastEnd'],49)
    assert observed==(770,3278213,3622829)
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        tail = [t-v.C for t,b in data['received'][68+count:68+observed[0]]]
        assert [tail[j] for j in (0,21,22,43,44,65)]==[
            first,2730766,2928211,2941651,post['first'],observed[1]]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                observed=observed,prices=prices,cruise=pre,brake=post)


if __name__=='__main__':
    print('WAIT_RXBRAKESPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
