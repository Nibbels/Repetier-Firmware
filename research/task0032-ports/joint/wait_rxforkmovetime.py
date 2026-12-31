"""X44 #2995. Conditional Timer1 separation and COMPA service across moving N238 entries."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkmove as m

rank=m.cut.rank
timer=m.h.r.n.timer
pulse=m.h.level.pulse
e=m.h.r.c.e
PINS={'FORKMOVE':'f6cc1087b2e7b66e6a029605530ad5927f293387886bea7f2089bb4a81a8a51b',
      'FORKCUT':m.PINS['FORKCUT']}
GAP=rank.rx.GAP
DELAY=1251
FRONT=368
B=498
# From admission through the last clock of IN, OCR0A distance.
# DIR here is the negative transition with pending = -2 in FORKMOVE.
REARM={'pulse':(184,37),'turn':(136,41)}
COST={'pulse':231,'turn':183,'held':168,'off':145}


def distance(kind):
    if kind not in REARM:
        raise ValueError('Not a rearming compare')
    sample,d=REARM[kind]
    offsets=[]
    for phase in range(64):
        t=rank.v.OP+phase
        after=e.flag(t+sample,d)
        if kind=='pulse':
            assert after==e.next_flag(t,kind)
        offsets.append(after-t)
    return [min(offsets),max(offsets)]


def deadline(start,d,delay,chain):
    """From the initial counter sample through the last RETI.

    Use a monotone sequence of latest possible selections. A shorter
    reversal tail cannot postpone a later job beyond this envelope.
    """
    if type(delay) is not int or not 0<=delay<=DELAY or d not in (0,1,2):
        raise ValueError('Expected bounded response and effective start distance')
    ready=max(e.flag(start,d),start+(8 if d<2 else 26))
    for job in chain:
        selection=ready+delay
        if job in REARM:
            sample,d=REARM[job]
            ready=e.flag(selection+sample,d)
        else:
            return selection+COST[job]-start
    raise ValueError('Missing terminal compare')


def limit(chain,delay):
    return max(deadline(rank.v.OP+p,d,delay,chain) for d in (0,1,2) for p in range(64))


def charges(delay):
    assert set(e.chain(False,d)[0] for d in range(256))=={0,1,2}
    assert e.A['pulse']==(183,37,COST['pulse']) and e.A['off'][2]==COST['off']
    assert min(distance(job)[0] for job in REARM)>=GAP
    assert max(COST.values())==231
    off=limit(('pulse','off'),delay)
    assert off==max(row[-1] for row in m.h.r.n.a.limits(delay).values())
    held=limit(('pulse','held'),delay)
    assert held==off+COST['held']-COST['off']
    after=max(limit(('turn',)+('pulse',)*count+(end,),delay)
              for count in (1,2) for end in ('held','off'))
    return dict(off=off,held=held,afterTurn=after,
                rearm={job:distance(job) for job in REARM},delay=delay)


def separated(rows,steps,owners,limit):
    """Independent of any observed Timer1 phase after the entry.

    Count only complete intervals strictly between owner steps. Even
    granting a pending compare immediately at the old sample is safe.
    """
    out=[]
    for a,b in zip(owners,owners[1:]):
        gap=sum(rows[k]['low'] for k in range(a+1,b))
        finish=limit['held' if a==8100 else 'off']
        if gap<=finish+GAP or a not in steps or b not in steps:
            raise ValueError('Previous A can affect later booking')
        out.append(dict(first=a,next=b,gap=gap,finish=finish,afterReturn=gap-finish))
    return out


def bounds(ms,shape,curves,cut,delay=DELAY,front=FRONT):
    if type(front) is not int or not 0<front<=FRONT:
        raise ValueError('Missing first foreground opening')
    assert shape['nextT']==cut['nextT'] and cut['mask']==517 and cut['nextA'] is None
    assert cut['lead']==14 and not cut['pending'] and not cut['flags']&cut['mask']
    assert list(m.SCHEDULE[ms])==[shape['first'],shape['stop']]
    steps={step['x']:step for step in shape['steps']}
    assert list(steps)==list(range(*m.SCHEDULE[ms]))
    owners=shape['positive']+([shape['reverse']] if shape['reverse'] else [])
    paths={name:curves[name] for step in steps.values() for name in step['kinds']}
    if min(q['minimum'] for q in paths.values())<=5:
        raise ValueError('Too few Timer1 openings')
    lag=B+front+6
    wall=timer.service.service(max(q['full'] for q in paths.values()),14700,bool(owners))
    limits=charges(delay)
    flag=shape['nextT']
    times={}
    bookings={}
    for k,step in steps.items():
        names=step['kinds']
        assert set(names)=={m.name(k,d) for d in (0,2)} and m.period(k)==step['period']
        group=[paths[name] for name in names]
        assert all(('arm' in q)==(k in owners) for q in group)
        spans=[timer.interval(q,step['period'],lag,wall) for q in group]
        low=min(r[0] for r in spans)
        times[k]=dict(flag=flag,low=low,high=max(r[1] for r in spans))
        if k in owners:
            reverse=k==shape['reverse']
            read=flag+min(q['read'][0] for q in group)
            if cut['compa'][-1][-1]+GAP>=read:
                raise ValueError('Possible prior COMPA carry')
            inside=[pulse.interior(q) for q in group]
            assert min(r['exitMargin'] for r in inside)>0
            if reverse:
                # The DIR command must finish inside its owner even
                # with the full selection delay. Later pulses can cross.
                room=min(q['minAfterRead'] for q in group)-(192+delay+COST['turn'])
            else:
                # Selection is required before rounding, not merely
                # somewhere before the return. The linked gates are
                # verified independent of the suffix after the CLI.
                room=min(q['beforeRound'] for q in group)-(192+6)
            if room<=0:
                raise ValueError('Motion outcome not established',k)
            bookings[k]=dict(read=read,inside=pulse.inside({q:paths[q] for q in names}),
                             kind='turn' if reverse else 'pulse',room=room,
                             next=read+distance('turn' if reverse else 'pulse')[0])
        flag+=low
    if flag<=shape['through']:
        raise ValueError('Additional Timer1 possible')
    gaps=separated(times,steps,owners,limits)
    return dict(lag=lag,wall=wall,limits=limits,times=times,bookings=bookings,gaps=gaps,
                excluded=flag,margin=flag-shape['through'])


def run(*inputs):
    data,cuts=rank.prior.load(PINS,inputs)
    assert len(inputs)==2 and not data['rxProof'] and data['cases']==1584
    assert timer.service.q.PERIOD==(GAP,4096,16384,640) and GAP==2470
    assert timer.service.q.COST==(231,839,85,82) and timer.service.s.TX==84
    branches={ms:bounds(ms,data['motion'][str(ms)],data['paths'],cuts['cuts'][str(ms)]) for ms in m.SCHEDULE}
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,branches=branches)


if __name__=='__main__':
    print('WAIT_RXFORKMOVETIME',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
