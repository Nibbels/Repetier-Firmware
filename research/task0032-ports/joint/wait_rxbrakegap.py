"""X44 #2995. Account joint work from the X986 dispatcher through the fourth E pulse."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbrakespan as prefix

t,p,s,v = prefix.timer,prefix.prev,prefix.s,prefix.v
CAP = 1800
PINS = {
    'BRAKESPAN':'103f88083b95811a15e189fd559858082bfc8297685c1de75e51a8a00b0b29b6',
    **{k:prefix.PINS[k] for k in ('BRAKETIMER','LATERCUTS','CRUISEFG','CRUISEGRID','BRAKEX')},
    'BRAKELATE':t.PINS['BRAKELATE'],
}


def step(k,paths):
    if not 987<=k<=1051 or set(paths)!={'long','short'}:
        raise ValueError('Expected the two interior paths before X1052')
    return max(max(q['anchor'][1]+t.cadence(k),q['probe']+guard)+5
               for q,guard in ((paths['long'],128),(paths['short'],160)))


def bound(begin,until,first,steps,read,front,service,finish,tx):
    if type(tx) is not int or tx<0 or len(steps)!=65 or min(steps)<=0:
        raise ValueError('Missing X intervals or invalid TX count')
    flags = p.grid.calendar(begin-p.horizon(service)[0],until-1)
    timer0 = sum(cost for group in flags for _,_,cost in group)
    own = first+sum(steps)+66*front+read
    external = timer0+22*v.RX+tx*s.TX
    probe = begin+own+external
    off = probe+finish
    if off>=until:
        raise ValueError('COMPA completion before the temperature post is not proved')
    return dict(begin=begin,until=until,tx=tx,own=own,timer0=timer0,external=external,
                probe=probe,off=off,margin=until-off)


def run(*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,clock,cuts,fg,grid,early,late = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    begin = cuts['brake']['at']
    until = grid['through']+1
    assert fg['throughFeature']==until-1 and fg['cut']['samples']==0
    assert cuts['brake']['off'] and cuts['brake']['steps']==986
    assert clock['earliest']['1052']>begin and clock['through']>until
    assert pre['cruise']['lastEnd']+p.TAIL<begin<pre['brake']['first']
    assert pre['observed']==[770,3278213,3622829] and pre['brake']['first']+21*v.FRAME==3278213
    assert 3278213+p.TAIL<until<pre['observed'][-1]
    first = clock['lag']+clock['wall']+t.cadence(986)+5
    steps = [step(k,early['paths']) for k in range(987,1052)]
    read = max(q['read'][1] for q in late['paths'].values() if 'read' in q)
    front = fg['queued'][0][0]+6
    assert (first,read,front)==(12086,577,176)
    assert clock['fourth']['off']==6096
    limits = bound(begin,until,first,steps,read,front,clock['service'],clock['fourth']['off'],CAP)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,limits=limits,nextEnd=pre['observed'][-1])


if __name__=='__main__':
    print('WAIT_RXBRAKEGAP',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
