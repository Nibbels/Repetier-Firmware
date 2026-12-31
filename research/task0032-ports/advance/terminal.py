"""X44 #2995, signed E still missing after a regular stationary X exit.

Run after advance/bookings.py. Optional arguments repeat the linked
publication and service checks, plus isolated release/drain transitions.
"""
from contextlib import redirect_stdout
from itertools import product
import json
from math import isqrt
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from advance import bookings
from joint import wait_end

old = wait_end.end
ceil = old.ceil
LAST = ceil(2*old.CLOCK,isqrt(old.G))
PUBLICATION = 19551
DRAIN = 18530
LIMIT = 512
WIDTH = 7
DEBT = 11


def elapsed():
    """Minimum time in k complete X gaps counted from the stationary end."""
    times = [0]
    for k in range(1,LIMIT):
        gap = LAST if k==1 else ceil(old.CLOCK,wait_end.speed(k))
        # The j-th boundary can remove at most the price at j*WIDTH.
        times.append(times[-1]+(gap if k%WIDTH else 0))
    return times


def debit(slots):
    # Every suffix is part of the final G1. The phase starts at zero
    # and counts floor(slots * e / n) bookings, before ECMP.
    count = slots*3//WIDTH
    return count+ceil(count*old.AUTO,old.UNIT)


def forward(times,block):
    """Last continuous q >= 2 epoch, not the balance including lead."""
    # At the seventh-last X rise its booking is already in q.
    prior = DEBT+debit(WIDTH-1)-wait_end.due(times[WIDTH-1],block)
    # A later crossing must begin with a new positive base transaction.
    fresh = max(1+debit(d+1)-wait_end.due(times[d],block)
                for d in range(WIDTH-1) if debit(d+1))
    return prior,fresh


def reverse(times,block,gain,publication):
    """Last continuous pending <= -2 epoch. Ignore positive bookings."""
    if type(publication) is not int or not 0<publication<=LAST:
        raise ValueError('Bad final publication bound')
    cap = old.V_MAX*gain//old.Q
    if wait_end.due(times[-1],block)<cap:
        raise ValueError('Suffix does not cover the full previous lead')
    limits = []
    for d in range(LIMIT+1):
        # The prior lead can come from one step earlier. At d=0 the
        # penultimate rate has the tighter final inner-step bound.
        speed = isqrt(old.G) if d==0 else wait_end.speed(d+1)
        lead = min(cap,ceil(gain*speed,old.Q))
        duration = 0 if not d else LAST-publication if d==1 else times[d-1]
        limits.append(1+lead-wait_end.due(duration,block))
    return limits[0],limits[1],max(limits[2:])


def bounds():
    jobs,leads,windows = bookings.bounds()
    assert (old.G,LAST,wait_end.MAX_SLOPE,old.V_MAX)==(457140,47338,480000,14939)
    assert (old.AUTO,old.UNIT,wait_end.FIRST)==(419431,1<<23,bookings.profiles.FIRST)
    assert (old.AUTO,old.UNIT)==(bookings.RHO.numerator,bookings.RHO.denominator)
    times = elapsed()
    assert (times[6],times[-1])==(108328,899538)
    gains = {}
    for job in jobs:
        name = job[0]
        gains[name] = bookings.geometry(job)[1]
        for n,low,high in bookings.profiles.ranges(job,33,300):
            # Also charge the rounding allowance used in bookings.py.
            assert n>=WIDTH and 0<=low<=high<=ceil(bookings.CAP[n],1000)
            assert WIDTH*ceil(bookings.CAP[n],1000)<=3*n
    result = {}
    for i,(within,_,drains) in windows.items():
        block = wait_end.RESPONSE+(i+2)*64
        assert within==wait_end.FIRST+(DEBT-2)*block
        prior,fresh = forward(times,block)
        assert max(prior,fresh)<=1
        profiles = {}
        for name,gain in gains.items():
            assert drains[name]==DRAIN+(leads[name]-1)*block
            end,penultimate,earlier = reverse(times,block,gain,PUBLICATION)
            back = max(1,end,penultimate,earlier)
            profiles[name] = dict(gain=gain,release=end,penultimate=penultimate,
                                  earlier=earlier,pending=[-back,1],
                                  drainToLast=DRAIN+(back-1)*block)
        result[i] = dict(block=block,prior=prior,fresh=fresh,profiles=profiles)
    return result


def probes(img):
    """Exercise all integral residuals including the wrong-way singleton."""
    owner = bookings.hand
    interval = bookings.interval
    assert img.addr(bookings.profiles.book.OUTPUT)==owner.E
    assert img.find('ExtrusionOutput::drain(')==interval.DRAIN
    chains = pulses = 0
    for i,q,d,armed,delta in product(interval.INTERVALS,range(-7,2),(-1,0,1),
                                     (False,True),(0,1,2,255)):
        # Prepared cases only. Demand q is invariant under lead release.
        lead = max(0,-q-1)
        c = owner.Cpu(img,q=q,lead=lead,direction=d,delta=delta,armed=armed)
        c.put(owner.E+5,i,4)
        c.put(owner.E+9,40,4)
        interval.set_lead(c,0)
        assert c.state()[:2]==(q,0)
        c.execute(interval.DRAIN,masked=True)
        assert c.cy<=323 and c.state()[5]==int(q!=0)
        count = steps = 0
        while c.state()[-1]==7:
            step = interval.compare(c,i)
            assert step in (0,(q>0)-(q<0))
            count += 1
            steps += abs(step)
            assert count<=abs(q)+3
        assert c.state()[0]==0 and steps==abs(q)
        chains += 1
        pulses += steps
    return chains,pulses


def linked(root,archive):
    own = []
    def check(g,start,ins,irq,*_):
        own.append(old.publication(g,ins,irq['cost'],irq['target']))
    with redirect_stdout(sys.stderr):
        bookings.clip.f.density.reserve.phase.run(root,archive,follow=check)
    with ZipFile(archive) as z:
        irq,timing = old.timing(z)
        assert '65536 exact shared distance-energy period values PASS' in z.read(
            'host/energy-period-exact.txt').decode()
    assert own==[1284] and old.response(irq,own[0])==PUBLICATION
    assert (timing['first'],timing['drain'],timing['block'])==(
        wait_end.FIRST,DRAIN,38*64+wait_end.RESPONSE)
    img = bookings.hand.cold_boot.linked.Image(archive,bookings.interval.BOARD)
    chains,pulses = probes(img)
    assert (chains,pulses)==(1080,3480)
    return dict(own=own[0],publication=PUBLICATION,chains=chains,pulses=pulses)


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (1,3):
        raise SystemExit('terminal.py [SOURCE ARDUINO_2995_ZIP] with assertions')
    result = dict(intervals=bounds(),conditional=True,runHistory=False,
                  physicalAcceptance=False,releaseProof=False)
    if len(sys.argv)==3:
        result['linked'] = linked(*(Path(x).resolve() for x in sys.argv[1:]))
    print(json.dumps(result,sort_keys=True))
