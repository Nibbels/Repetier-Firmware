"""X44 #2995. Conditional Timer1 and COMPA continuation from X1555 to X1676."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpostx as x, wait_rxpostgrid as calendar

prior,timer,span = x.prior,x.r.n.timer,x.prior.span
PINS={
    'POSTX':'676b74a36544c5a995c3bd02e251db3350bd9f9c9f4a8e350823bf5dd547ad3b',
    'POSTGRID':'f7a6932e0deacc41832f39aada24e258a51877511be82e01dcc7089a0602f98e',
    'POSTFG':'302a3482380e69a14145796c0b02e624c1946208e7dbb09d50e51041cea547cc',
    **{k:x.PINS[k] for k in ('RASTERX','RASTERJOIN')},
}


def kinds(k):
    group={x.name(k,d) for d in (0,2)}
    if k in x.BASE and k-1 in x.LEAD:
        group.add(x.name(k,0,True))
    return sorted(group)


def separation(paths,delay):
    first=192+delay+231
    shortest=min(paths[k]['minAfterRead'] for k in x.RISE)
    if first>=shortest:
        raise ValueError('X1555 Advance could remain pending at X1556')
    sample,d,_=x.r.c.e.A['pulse']
    assert (sample,d)==(183,37)
    off=max(row[-1] for row in x.r.n.a.limits(delay).values())
    # A previous pulse may still be pending at X1654. Permit both pulses
    # and a stop after the second RETI, each with a whole waiting interval.
    double=3*(sample+1+64*(d+1)+delay)+145
    gaps,paired=[],[]
    bookings=sorted(x.BASE+x.LEAD)
    for k,target in zip(bookings,bookings[1:]+[x.LAST+1],strict=True):
        if target==k+1:
            assert k in x.LEAD and target in x.BASE
            continue
        target=min([target]+[m for m in x.JOIN if m>k])
        gap=sum(x.period(m)+572-4 for m in range(k+1,target))
        pair=k-1 in x.LEAD
        if gap<=(double if pair else off)+span.rx.GAP:
            raise ValueError('Previous COMPA could affect the next group')
        (paired if pair else gaps).append(gap)
    assert len(paired)==2 and len(gaps)==13
    return dict(pulse=first,minimum=shortest,off=off,nearest=min(gaps),
                pairedOff=double,pairedGap=min(paired))


def timing(paths,previous,front,lower):
    b,o=calendar.calendar()
    heavy=max(t for _,_,t in b)
    overflow=max(t for _,_,t in o)
    assert (heavy,overflow)==(498,85)
    curves=[*paths.values(),*previous]
    assert all(t['minimum']>5 and t['anchor'][0]>=572 for t in curves)
    service,prices=prior.response(curves,front,heavy,overflow)
    lag=heavy+front[0]+6
    wall=timer.service.service(max(t['full'] for t in curves),14700,True)
    flags={}
    for k in range(x.JOIN[0],x.LAST+1):
        if k in x.JOIN:
            flags[str(k)]=lower
        lower+=min(timer.interval(paths[q],x.period(k),lag,wall)[0] for q in kinds(k))
    return dict(earliest=flags,following=lower,lag=lag,wall=wall,prices=prices,
                service=service,separation=separation(paths,service['compa']))


def run(*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    graph,grid,fg,steps,join=[x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs,strict=True)]
    assert graph['motion']==x.trajectory() and steps['motion']==x.r.trajectory()
    assert fg['begin']==join['through']+1 and grid['start']<fg['begin']<join['excluded']
    assert grid['through']==fg['through']==calendar.END and fg['arbitraryExtra']==6
    assert join['excluded']==5226551 and x.r.BASE[-1]==1548
    previous=[*steps['paths'].values(),*join['paths'].values()]
    data={}
    for label in ('thermal','bedOff','narrow'):
        row=timing(graph['paths'],previous,fg[label],join['excluded'])
        assert join['separation']['nearest']>row['separation']['off']+span.rx.GAP
        assert row['following']<grid['through']
        data[label]=row
    assert {q['following'] for q in data.values()}=={5723766}
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,through=grid['through'],**data)


if __name__=='__main__':
    print('WAIT_RXPOSTJOIN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
