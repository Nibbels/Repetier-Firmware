"""X44 #2995. Active X before the next temperature tick with a feature service."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfirstspan as prev, wait_rxnextgrid as grid

s,x,v = prev.s,prev.x,prev.v
BEGIN,END = 1162000,grid.END
B,O = prev.B,prev.O
PINS = {
    'FIRSTSPAN':'cb88f04e95390cd9da7abf03526bd0ec28c2f977ec975b0035cb21367afca3b8',
    'ENGAGE':prev.PINS['ENGAGE'],
    'FIRSTX':prev.PINS['FIRSTX'],
    'FIRSTSCALE':'bdb7dbb382844548713c85c0c95ae83ca5499334eeb78ee33303bcd9cb7b60c2',
    'NEXTFG':'30cb0852db9c64a7c9c9ce2fc20d84dc61329eba65d89d82d6df73d1069931b8',
    'NEXTGRID':'102578ffe8939aa52451a97b71112d4cf6abbff55f7fc0683b0f62c6cde5aafd',
    'FIRSTREVOKE':'85244af6f7848b712353038e71ad6eb4db709dab2996702f7799b547dcc84c16',
}


def movement(first,paths,curve,end):
    lag = B+max(curve[0],prev.fg.CURVE[0])+6
    all_paths = list(paths.values())
    wall = prev.wall(max(p['full'] for p in all_paths),8192)
    assert lag+wall+max(x.period(1),160)<32768<61000
    assert paths['short']['afterProbe']<160
    assert max(paths[k]['afterProbe'] for k in ('first','long'))<128
    flag,top = first,47338
    for k in range(1,x.LIMIT+1):
        possible = [paths['first']] if k==1 else [paths['long'],paths['short']]
        assert lag+max(p['head'] for p in possible)<top
        top = min(p['anchor'][0] for p in possible)-4+x.period(k)
        assert 0<top<32768
        if flag+top>end:
            return dict(lag=lag,wall=wall,count=k,lastLower=flag,excluded=flag+top)
        flag += top
    raise ValueError('Possible COMPA activation')


def schedule(prior):
    assert prior['lastEnd']>BEGIN+prev.TAIL
    for group,key in zip(prev.grid.calendar(),('compb','overflow')):
        assert max(f for _,f,t in group if f<BEGIN)+prior['window'][key]<BEGIN
    b,o = grid.calendar(BEGIN)
    assert max(t for _,_,t in b)==B and max(t for _,_,t in o)==O
    assert [f-64 for _,f,_ in b if f%s.poll.WRAP==v.BP]==[f for _,f,_ in o]
    assert max(t for i,_,t in b if i%32)==407
    adc = [f for i,f,t in b if i%32==0]
    assert len(adc)==6
    return adc


def deadlines(prices,ordinary_only):
    reads = []
    for k in range(3):
        both = (407 if ordinary_only and not k else B)+O
        own = max(prices[k],prices[k+1]+B,prices[k+2]+both)
        result = s.TX+own+v.READ+k*v.RX
        assert result<=min(s.poll.LIMIT+k*v.FRAME,prev.TAIL),result
        reads.append(result)
    return reads


def distance(traces,adc,last,window):
    """Sufficient condition for the first read even with the wider foreground."""
    margins = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times = [t-v.C for t,b in data['received'][68:] if BEGIN<=t-v.C<=last]
        margins.append(min((abs(t-f),t,f) for t in times for f in adc))
    assert len(margins)==4 and len(set(margins))==1
    assert margins[0][0]>max(window['compb'],s.poll.LIMIT-v.READ)
    return margins[0]


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    prior,activation,graph,scale,feature,calendar,revoke = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert scale['scale']==scale['cut']['scale']==0
    assert calendar['start']<=BEGIN and calendar['through']==END
    assert graph['motion']==x.trajectory() and x.LIMIT==350
    adc = schedule(prior)
    curve = tuple(t for t,_ in feature['queued'])
    assert feature['begin']==prev.grid.END+1 and feature['end']==END
    assert feature['cut']['samples']==1 and curve==prev.fg.CURVE
    paths = graph['paths']
    prices = prev.costs(list(paths.values()),curve)
    window = prev.raster(prices)
    timer = movement(activation['timer']['firstX'][0],paths,curve,END)
    assert timer['count']==345
    last = END-prev.TAIL
    window.update(prices=prices,byRun=deadlines(prices,True))
    assert revoke['begin']==feature['cut']['at'] and revoke['end']==END
    assert revoke['cut']==feature['cut']|dict(current=190,target=210)
    narrow = tuple(t for t,_ in revoke['queued'])
    assert all(0<a<=b for a,b in zip(narrow,curve,strict=True))
    reduced = prev.costs(list(paths.values()),narrow)
    any_phase = prev.raster(reduced)
    any_phase.update(prices=reduced,byRun=deadlines(reduced,False))
    nearest = distance(traces,adc,last,window)
    observed = s.packets(traces,last,44)
    assert observed==(660,1756465,2323713)
    return dict(build=2995,start=BEGIN,through=END,lastEnd=last,observed=observed,
                withGap=window,anyPhase=any_phase,timer=timer,adc=adc,nearest=nearest,
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXNEXTSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
