"""X44 #2995. First waiting byte on each side of the ADC cut."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpair as pair

t,b,fg = pair.t,pair.b,pair.FG
STEP,LIMIT,RX,READ = t.STEP,t.LIMIT,t.RX,t.READ
BEFORE,AFTER = 55*STEP,57*STEP


def calendar():
    first = t.carry.flags(55,1,True)
    last = t.carry.flags(57,1,True)
    assert first==[(977,80),(1041,517)] and last==[(-303,80),(-239,517)]
    (o,overflow),(f,_) = last
    assert AFTER+o==36177 and AFTER+f==36241 and pair.publish.QUIET[8]==493
    return o,overflow,f,pair.publish.QUIET[8]


def carry(delta,jobs,idle,resume):
    """One running older Timer1 at the earliest unfinished Timer0 flag."""
    if (delta,jobs) not in ((-303,(80,493)),(-239,(493,))):
        raise ValueError('Require continuous blocking from O or B')
    m = len(jobs)
    # Allow every distribution by maximizing each component separately.
    # A previous RX, TX or overflow may still be running at the cut.
    prefix = delta+RX+sum(jobs)+fg[m]+READ
    return dict(idle=prefix+idle['ret'][m],
                resume=prefix+resume['ret'][m]+idle['fresh'][m])


def ages(curves):
    idle,resume = curves['idle'],curves['resume']
    o,overflow,f,adc = calendar()
    assert RX==82 and READ==33 and LIMIT==1279 and STEP==640
    assert min(idle['minimum'],resume['minimum'])>=10
    assert idle['fresh'][:3]==[170,171,172]
    assert idle['ret'][:3]==[601,602,603] and resume['ret'][:3]==[497,498,499]
    assert b.OLD[2]==455 and b.FRESH[2]==204 and fg[:3]==(208,210,212)
    assert all(row['old'][2]<=b.OLD[2] and row['fresh'][2]<=b.FRESH[2]
               for row in (idle,resume))
    # No Timer1 in progress or still enough openings for RX at the byte.
    both = 73+overflow+adc+READ
    shared = dict(foreground=both+6+fg[2]+b.FRESH[2],inside=both+b.OLD[2])
    # At byte 56 the old idle call has returned. A split can resume,
    # but neither its nominal successor nor Timer0 can beat selection.
    assert pair.before_idle()['probe']==34156
    prior = pair.F11+937+115+fg[0]+6+11*RX
    nominal = pair.F11+t.PERIOD
    pick = 73+resume['ret'][0]+fg[0]
    assert prior<BEFORE and BEFORE+pick<nominal<AFTER+o
    assert nominal+t.PERIOD>AFTER+LIMIT and 34834+6002>AFTER+LIMIT
    assert -7180+17*t.PERIOD>AFTER+LIMIT
    # At 58 distinguish by the earliest unfinished flag. Even if B
    # finishes before O, include both when O is still outstanding.
    later = dict(done=73+max(b.OLD[0],b.RET[0]+fg[0]+b.FRESH[0])+READ,
                 overflow=carry(o,(overflow,adc),idle,resume),
                 publication=carry(f,(adc,),idle,resume))
    bounds = [max(pick+READ,*shared.values()),max(later['done'],*shared.values(),
              *later['overflow'].values(),*later['publication'].values())]
    assert bounds==[1134,1268]
    return dict(shared=shared,prior=prior,at56=pick+READ,at58=later,bounds=bounds)


def run(root,archive,firmware):
    if not __debug__:
        raise ValueError('Active assertions required')
    with redirect_stdout(sys.stderr):
        report = t.w.run(root,archive,firmware)
    assert report['conditional'] and not report['releaseProof'] and report['admission']==8
    return dict(build=2995,ages=ages(report['origin']),firstExcluded=[56,58],
                requiresEmptyQueue=True,requiresFullCredit=True,conditional=True,
                earlierRxLossExcluded=False,serverProof=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXFLANK',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
