"""X44. Classify the previous Timer1 from the heater comparison alone."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_junction as j

s,c,e = j.e.s,j.c,j.e
T = 40
M = T-e.PERIOD
START,STOP = s.START,s.STOP
GAP = e.GAP
TICK = e.TICK


def immediate():
    """No waiting compare between X and T. P may be the first A."""
    assert T==40 and (START,STOP)==(-1785,-1720)
    # D cannot be followed by P before T. The only possible
    # already-matching direction starts with just two reverse pulses.
    assert c.coarse()['matchBy']<2744
    assert [q for q,h,d in c.settle.STATES if d<0]==[-2]
    grid = e.z.grid()
    assert START-grid['overflow']>c.carry()['overflow']
    assert START-grid['pwm'][-1]>c.carry()['pwm']
    assert STOP<grid['pwm'][-1]+4096<T<grid['overflow']+16384
    # As in close.uart but now the initial service is P, not D.
    prefix = e.A+c.OPEN+e.B+5*c.R+3*e.TX
    sixth = min(4*c.FRAME,c.START+2*c.FRAME)
    fourth = e.A+2*c.FRAME
    assert prefix==1352<min(sixth,fourth)
    last = max(prefix-c.OPEN+c.TAIL+c.SAMPLE,1001-391)
    assert last==1686<T-STOP
    return dict(nextRx=sixth,nextTx=fourth,opening=prefix,by=last,margin=T-STOP-last)


def previous(rows):
    """A regular predecessor of +40 has no remainder and cannot be clamped high."""
    assert all(r['own']>=888 for r in rows.values())
    # Clamp controls OCR1A only when requested TOP is exceeded.
    # From the last read to RETI: 112 own cycles, IRQ closed.
    after = 128+1+e.clamp.SKEW-112
    assert after==21<T
    # A previous pulse, including a pure continuation, cannot provide
    # enough credit. Even ignoring the phase of a regular edge suffices.
    debt = j.debt.bounds()
    age = max(e.PERIOD,debt['credit16Max'])
    assert age+debt['latestProbe']<min(e.clamp.c.LEVELS)
    return dict(afterReti=after,required=T,match=M,ageWithEdgeMax=age,
                paths=sorted(set(rows)-{'wake','ready'}))


def target(rows):
    """Permit any old priority flags and a straddling lower-priority service."""
    visits = [rows[name] for name in previous(rows)['paths']]
    assert M==-2961 and M+e.clamp.bridge.A_SPACE>STOP
    assert STOP-M<2470 and min(r['last'] for r in visits)==430
    assert e.z.grid()['pwm'][-1]+4096>STOP and e.z.grid()['overflow']+16384>STOP
    # A previous pulse or direction cannot straddle M or be admitted
    # before the target in this short interval. B and O are the only
    # nonserial peers and have no fresh flag before the target.
    # If still pending before the target flag they use at most
    # the first two consecutive slots (A would already win otherwise).
    last_early = ((M+430-1)//TICK)*TICK
    first = M+e.B+GAP+max(r['first'] for r in visits)
    timers = last_early+e.B+1+1
    serial = last_early+e.TX+max(r['gap'] for r in visits)+1
    assert (last_early,first,timers,serial)==(-2560,-1989,-2135,-2059)
    assert max(first,timers,serial)<START
    flags = list(range(last_early+TICK,STOP+1,TICK))
    assert flags==list(s.targets().values())
    prior = {op:c.settle.release.older(flags,op) for op in ('D','P')}
    d_limit = c.settle.release.older([prior['P'][1]//TICK*TICK],'D')[1]
    matches = [r for r in c.settle.bounds()['paths'] if r['entry']==16]
    assert [(r['path'],r['pending']) for r in matches]==[('D',2),('DP',2),('D',3)]
    for r in matches:
        assert tuple(r['previous'])==prior[r['path'][-1]]
        assert r['directionBy']==(d_limit if r['path']=='DP' else prior['D'][1])
    return dict(first=first,timers=timers,serial=serial,earlyBy=last_early,
                flags=flags,prior=prior,directionBy=d_limit)


def reuse(rows):
    """Use only the shortest of the six paths at the derived last match."""
    shortest = min(r['own'] for r in rows.values())
    r = j.bounds()
    assert shortest==888
    # If M is the first regular match the last X exit bound still
    # applies. For one prior full wait use the shorter last visit
    # when charging foreground work in the wake-up case.
    assert j.EXCEPTION-shortest<r['one']['oldest']
    fg = -r['one']['earliest']['wake']-rows['wake']['own']-shortest-2*e.A
    assert fg==3337<3500 and fg-2*s.s.BMIN==2873<2961
    assert r['one']['lastProbe']==2852<2872
    # If the exceptional gap ends in f with D not selected yet,
    # both the intervening P and the target are still to come.
    end = j.EXCEPTION-3*shortest-2*e.A
    late = end+168+s.SAMPLE['D']+1+42*TICK+e.B+600+1
    assert (end,late)==(-9346,-5329) and late<r['several']['pulse']
    assert r['directionMargins'][16]==92
    assert (r['one']['margin'],r['several']['margin'])==(37,95)
    return dict(minimum=shortest,foreground=fg,afterPwm=fg-2*s.s.BMIN,
                longEnd=end,latePulse=late,one=r['one']['margin'],many=r['several']['margin'])


def bounds():
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    rows = j.pulse.bounds()
    return dict(immediate=immediate(),previous=previous(rows),target=target(rows),
                reuse=reuse(rows),conditional=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(bounds(),sort_keys=True))
