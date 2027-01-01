"""X44 f37aed6b. From a COMPB temperature tick to the next eligible reservation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

GRID=4096
TICK=391
PHASE=256
WRAP=16384
CONVERSION=14*128
AGE=6250*PHASE
PERMIT=(12500-4-1)*PHASE
# The previous pass starts no earlier than the flag of its posting COMPB.
RENEW=PERMIT-TICK*GRID


def millis_max(cycles):
    """The pending prior OVF contributes one extra credit."""
    if type(cycles) is not int or cycles<0:
        raise ValueError('bad interval')
    completions=(cycles+WRAP-1)//WRAP+1
    return (completions*128+124)//125


def sense_max(batch,*,pending=1,remainder=124):
    """Sufficient time to check the previous converted result for SenseOffset."""
    # The pass may first run just after its posting B, which may itself publish.
    # Its most recent publication is at most 3N-1 flags before that B.
    validate(batch,0)
    if pending not in (0,1) or type(remainder) is not int or not 0<=remainder<=124:
        raise ValueError('bad overflow history')
    last_cycles=((151*125-1-remainder)//128-pending)*WRAP
    return last_cycles-(TICK+3*batch-1)*GRID


def validate(batch,selection):
    if (type(batch) is not int or not 32<=batch<=64 or
            type(selection) is not int or not 0<=selection<GRID):
        raise ValueError('bad batch or selection')


def window(batch,selection,posting=0):
    """Return sufficient deadlines in elapsed CPU cycles from the posting B flag."""
    validate(batch,selection)
    if type(posting) is not int or not 0<=posting<TICK*GRID:
        raise ValueError('bad posting')
    # The foreground cannot read during B. Before the next publication for
    # a channel the foreground has at most until selection of that B.
    stamp=4*batch*GRID+selection
    sample=3*batch*GRID+selection
    use=AGE-stamp
    fresh=(TICK-3*batch+1)*GRID-1
    assert use>0 and millis_max(sample+use)<=100
    assert 0<RENEW<TICK*GRID
    return dict(batch=batch,stampAge=stamp,publicationAge=sample,consumeAfterRead=use,
                controlMs=millis_max(sample+use),readBy=fresh,renewBy=RENEW,
                senseBy=sense_max(batch),senseClear=sense_max(batch,pending=0),
                senseEarly=sense_max(batch,remainder=58),readAfterStore=fresh-posting,
                renewAfterStore=RENEW-posting)


def enter(bounds,to_read,to_consume,to_finish,*,to_sense=None):
    """Latest controller entry for supplied wall-time upper bounds after entry."""
    if any(type(x) is not int or x<0 for x in (to_read,to_consume,to_finish)):
        raise ValueError('bad work bound')
    if not to_read<=to_consume<=to_finish:
        raise ValueError('inconsistent work bounds')
    if to_consume>bounds['consumeAfterRead']:
        return None
    caps=[bounds['readBy']-to_read,bounds['renewBy']-to_finish]
    if to_sense is not None:
        if type(to_sense) is not int or not 0<=to_sense<=to_finish:
            raise ValueError('bad prior-observation bound')
        caps.append(bounds['senseBy']-to_sense)
    return min(caps) if min(caps)>=0 else None


def advance(gaps,first,last,samples):
    """Advance the latest possible success, first after publication then ordinary."""
    i=0
    for j in range(samples):
        i+=1+int(gaps[i]<=(last if j else first))
    return i


def inferred_batch(latencies,selection,heavy,ordinary):
    """A local certificate for each putative publication with 64 following Bs."""
    validate(32,selection)
    if (type(heavy) is not int or type(ordinary) is not int or
            not 0<ordinary<=heavy or selection+heavy+CONVERSION>=2*GRID):
        raise ValueError('no two-step ADC guarantee')
    if len(latencies)<65 or any(type(x) is not int or not 0<=x<=selection for x in latencies):
        raise ValueError('need consecutive B selections with bounded flag latency')
    gaps=[GRID+y-x for x,y in zip(latencies,latencies[1:])]
    h=heavy+CONVERSION
    l=ordinary+CONVERSION
    n=max(advance(gaps[i:i+64],h,l,32) for i in range(len(gaps)-63))
    return dict(batch=n,certifiedStarts=len(gaps)-63,minimumGapFirst=h+1,
                minimumGapOrdinary=l+1,pairs=len(gaps))


def derive(proof,paths,latencies=None):
    if (proof['ticks']!=16 or not 0<proof['ack']<WRAP or
            not paths['ocr']<=proof['tail']<=proof['ocr']+1 or
            not proof['tail']<=proof['ocr']<GRID-64):
        raise ValueError('Timer0 proof mismatch')
    selection=proof['ocr']-proof['tail']
    heavy,ordinary=proof['heavy'],proof['ordinary']
    if not 0<ordinary<=heavy or selection+heavy+CONVERSION>=2*GRID:
        raise ValueError('ADC not assured by the second B')
    posting=selection+paths['tick']
    result=dict(selection=selection,posting=posting,
                timer3Low=PHASE+GRID+selection+paths['timer3'],
                timer5Low=PHASE+128*GRID+selection+paths['timer5'],
                tickPeriod=TICK*GRID,controlSeparation=PERMIT,
                classes=[window(n,selection,posting) for n in (32,33,48,63,64)])
    if latencies is not None:
        result['finite']=inferred_batch(latencies,selection,min(heavy,paths['restart']),ordinary)
    return result


LINKED='0be17dd9adc65db41ce65f255024c1b77ca59f3902c50472c33c4a57bea1d57c'


def run(timer,linked,trace=None):
    from parallel.d import solo6
    data=solo6.load(timer)
    raw=Path(linked).read_bytes()
    if sha256(raw).hexdigest()!=LINKED:
        raise ValueError('wrong linked prefix report')
    report=json.loads(raw)
    if report['sha']!=data['sha']:
        raise ValueError('different programs')
    latencies=None if trace is None else json.loads(Path(trace).read_bytes())
    paths=report['cycles']
    result=derive(data,paths,latencies)
    for name in ('ticks15','ticks18','wide'):
        direct,prior,ack=data[name]
        assert max(direct,prior)==data['ocr'] and 0<ack<WRAP
    assert data['ordinary']<=data['base'] and data['heavy']<=data['coarse']
    assert result['selection']+data['coarse']+CONVERSION<2*GRID
    if latencies is not None:
        result['finiteWide']=inferred_batch(latencies,result['selection'],
                                            min(data['coarse'],paths['restart']),data['base'])
    return dict(sha=data['sha'],conditional=True,releaseProof=False,runHistory=False,
                cycles=result)


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,4):
        raise SystemExit('supply solo6.json heat_age_linked.json [B latencies JSON array]')
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
