"""X44 #2995. Joint service while the first X steps can fall in the receive window."""
from itertools import product
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfirstgrid as grid, wait_rxfirstx as x

s,v,fg = grid.s,grid.v,grid.fg
B,O,LIGHT = 498,85,379
TAIL = 3*v.FRAME-1
PINS = {
    'ENGAGE':'b30f3aca1e3355bbe9720845223becc23d86efa797d5deec70d127b32dd1305a',
    'FIRSTE':'8f298b26260ef859db1b00255e2dd092d440da79247962b37875c136c65dd1e3',
    'FIRSTFG':grid.FG,
    'FIRSTGRID':'f429e823d5f613f9672c4bf4dec8ee6e6d465d2164177b999621a7e746ea41b5',
    'FIRSTX':'51b71cd7e4b6ba702f359cd3cda2c26fd3b55abab52ffbf27d29216fc4d4d7fd',
}


def costs(paths,curve,both=True):
    # Maximize over all ways to place a pending service relative to the old RETI.
    pairs = [(a,b) for a,b in product([None,*paths],repeat=2) if both or not (a and b)]
    return [max(s.charge(j,curve,a,b) for a,b in pairs) for j in range(5)]


def raster(prices):
    b = max(s.TX,v.RX,O)+prices[0]+B
    o = s.TX+max(prices[0]+O,prices[1]+B+O)
    span = max(b,o)+TAIL-v.READ
    assert b<=s.cal.B_MAX and o<=s.cal.O_MAX
    assert span<s.poll.GRID-64 and s.poll.WRAP==4*s.poll.GRID
    return dict(compb=b,overflow=o,span=span)


def wall(own,cap):
    if type(cap) is not int or type(own) is not int or own<1 or cap<=0:
        raise ValueError('Expected positive integer clocks')
    work = (own+(4+cap//v.FRAME)*(s.TX+v.RX)
            +(2+cap//s.poll.GRID)*B+(2+cap//s.poll.WRAP)*O)
    if work>=cap:
        raise ValueError('Not a strict Timer1 completion bound')
    return work


def movement(first,paths,curve,end):
    lag = B+curve[0]+6
    full = wall(max(p['full'] for p in paths),8192)
    assert lag+full+max(x.period(1),160)<32768<61000
    assert max(p['afterProbe'] for p in paths)<128
    lower = [first]
    top = 47338
    for k in range(1,x.LIMIT+1):
        p = paths[int(k>1)]
        assert lag+p['head']<top
        # Drop the +1 and also allow four clocks at the counter read.
        top = p['anchor'][0]-4+x.period(k)
        assert 3000<=top<32768
        lower.append(lower[-1]+top)
        if lower[-1]>end:
            return dict(lag=lag,wall=full,count=k,excluded=lower[-1]),lower
    raise ValueError('Needs the second E booking')


def separation(cap,period,post,front,timing):
    """From the old masked anchor through the first RX or new Timer1 selection."""
    if type(cap) is not int or not 0<cap<period:
        raise ValueError('A following compare is not excluded')
    if cap+timing['compb']>=2*s.poll.GRID or cap+timing['overflow']>=s.poll.WRAP:
        raise ValueError('Too many Timer0 flags')
    # Of two consecutive B flags at most one can publish the ADC sum.
    work = post+front+(4+cap//v.FRAME)*(s.TX+v.RX)+B+LIGHT+O
    if work>=cap:
        raise ValueError('Not a strict separation bound')
    return work


def deadlines(prices,single):
    reads = []
    for k in range(3):
        work = max(prices[k],prices[k+1]+B,prices[k+2]+LIGHT+O,
                   (single[2] if k==0 else prices[k+2])+B+O)
        q = s.TX+work+k*v.RX+v.READ
        assert q<=min(s.poll.LIMIT+k*v.FRAME,TAIL),q
        reads.append(q)
    return reads


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    prior,credit,front,calendar,graph = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert prior['lastEnd']>grid.BEGIN+TAIL and prior['timer']['returned']<grid.BEGIN
    assert prior['timer']['firstX'][0]>grid.BEGIN
    for group,key in zip(s.cal.calendar(end=grid.BEGIN),('compb','overflow')):
        assert group[-1][1]+prior['window'][key]<grid.BEGIN
    assert graph['motion']==x.trajectory() and credit['credits'][:2]==graph['motion']['bookings']
    curve = tuple(t for t,_ in front['queued'])
    assert curve==fg.CURVE and calendar['through']==grid.END==front['nextFeature']-1
    assert calendar['start']==grid.BEGIN
    b,o = grid.coverage()
    heavy = [(i,f) for i,f,t in b if t>LIGHT]
    assert [i for i,f in heavy]==[27136,27168]
    assert max(t for _,_,t in b)==B and max(t for _,_,t in o)==O
    paths = [graph['paths'][key] for key in ('first','long')]
    prices,single = costs(paths,curve),costs(paths,curve,False)
    window = raster(prices)
    timer,flags = movement(prior['timer']['firstX'][0],paths,curve,grid.END)
    assert timer['count']==30<x.LIMIT
    # If a heavy B can still intervene, the first byte ended no later
    # than its completion. Even the whole first read budget ends before X26.
    until = heavy[-1][1]+window['compb']+s.poll.LIMIT
    assert until<flags[25]
    minimum = min(x.period(k) for k in range(1,26))
    sep = separation(4600,minimum,max(p['afterAnchor'] for p in paths),curve[3],window)
    window.update(prices=prices,single=single,byRun=deadlines(prices,single))
    last = grid.END-TAIL
    observed = s.packets(traces,last,39)
    assert observed==(550,1168568,1237160)
    return dict(build=2995,start=grid.BEGIN,through=grid.END,lastEnd=last,observed=observed,
                window=window,timer=timer,adc=dict(until=until,x26=flags[25],minimum=minimum,work=sep),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXFIRSTSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
