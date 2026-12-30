"""X44 #2995, bounded forward bookings at variable flow and fixed I=36..40.

Use with the same clean sources and Arduino archive as step_capacity_clip.
"""
from fractions import Fraction
from itertools import product
from math import ceil
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_capacity_profiles as profiles
from advance import interval

clip = profiles.clip
hand = interval.hand
RHO = Fraction(profiles.RHO,profiles.UNIT)
PRICE = 42*64 + 4 - 48 + clip.GAP
H,C = clip.COST['X']
EMPTY = 672
K = 2958
# Upper millisteps per line, including error in addition of the carry.
CAP = {7:2626,8:2626,30:10501,31:10501,1402:10501,1524:525001,12191:2688001}


def x_floor(g,start,ins,irq):
    """Minimum clipped work through an X rise, without requiring E."""
    first, = (u for u in g if u[0]==clip.FIRST)
    end, = (u for u in g if not g[u])
    rise = {u for u in g if u[0]==0x2d65e}
    assert len(rise)==3 and clip.f.late.op(ins,0x2d65e)==('sbi','0x11, 0')
    assert not rise & nx.descendants(nx.restricted_view(g,[first],[]),start)
    assert all(not rise & nx.descendants(g,u) for u in rise)
    blocked = irq['admission_blocked_states'](g,ins)
    assert first not in blocked and end[0]==0xe6a2
    assert nx.shortest_path_length(g,start,first,
        weight=lambda u,v,_:clip.f.late.cycles(ins,irq,u,v))==clip.PREFIX
    # Keep every context after the first opening, including non-E slots.
    h = nx.DiGraph(g.subgraph(nx.descendants(g,first)|{first}))
    for u,v in h.edges:
        h[u][v]['cycles'] = clip.f.late.cycles(ins,irq,u,v)
    a = clip.layers(h,blocked,end)
    head = nx.single_source_dijkstra_path_length(a,(first,False),weight='cost')
    tail = nx.single_source_dijkstra_path_length(a.reverse(copy=False),'done',weight='cost')
    def through(u):
        return clip.PREFIX+min(head[q]+tail[q] for q in ((u,True),(u,False))
                               if q in head and q in tail)
    return min(map(through,rise))


def charge(n):
    """Milliwork remaining after charging K times the carry decrease."""
    return max(K*CAP[n]-1000*(H*n-clip.f.LAST),1000*(K-EMPTY*n))


def geometry(job):
    _,_,targets,rows = job
    gain = 0
    last = 0.
    weights = []
    for (_,e),(n,_,_) in zip(targets,rows,strict=True):
        # Same binary32 order as ExtrusionPlanner::prepareSteps. All
        # lower effective flow multipliers give no larger a request.
        f = profiles.f
        high = f(f(f(e-last)*3)*280)
        assert 0<high<n and 1000*(Fraction(high)+Fraction(1,1<<24))<=CAP[n]
        # A projected divisor differs by <1 and only applies up to
        # one requested step. Include the branch even on E-free slots.
        scale = f(20*f(65.536))
        gain = max(gain,int(f(f(high/n)*scale)),int(f(f(1/(n-1))*scale)))
        weights.append(charge(n))
        last = e
    # A full next profile starts with a line paying more than any
    # possible carry-free excess of a suffix of the previous profile.
    peak = clip.excess(weights,True)
    assert peak<=507000 and weights[0]<=-507000
    return peak,gain


def bounds():
    assert (profiles.FIRST,PRICE,clip.PARTIAL,H,C,clip.f.LAST)==(19585,2860,2190,1045,46,54)
    assert PRICE*(1+RHO)-C<K
    for i in interval.INTERVALS:
        assert (i+2)*64+4-48+clip.GAP<=PRICE
    jobs = list(profiles.inputs.inputs())
    limits = {job[0]:geometry(job) for job in jobs}
    assert limits==dict(short=(0,458),mixed=(506708,491),long=(0,289))
    debt = 1+ceil(1+RHO+Fraction(profiles.FIRST+clip.PARTIAL+K+507,PRICE))
    assert debt==11
    leads = {name:14939*gain//65536 for name,(_,gain) in limits.items()}
    assert leads==dict(short=104,mixed=111,long=65)
    windows = {}
    for i in interval.INTERVALS:
        follow = (i+2)*64+4234
        within = profiles.FIRST+(debt-2)*follow
        # drain() releases the lead, so only q in [-L,11] remains.
        drain = {name:18530+(max(lead,debt)-1)*follow for name,lead in leads.items()}
        windows[i] = within,within+follow,drain
    return jobs,leads,windows


def drains(img,limit):
    """Full drain chains from both lead extrema and both debt extrema."""
    assert img.find('ExtrusionOutput::drain(')==interval.DRAIN
    assert img.addr(profiles.book.OUTPUT)==hand.E
    chains = pulses = 0
    for i in interval.INTERVALS:
        for q,lead,direction,armed,delta in product(
                (-limit,-1,0,1,11),(0,limit),(-1,0,1),(False,True),(0,255)):
            c = hand.Cpu(img,q=q,lead=lead,direction=direction,delta=delta,armed=armed)
            c.put(hand.E+5,i,4)
            c.put(hand.E+9,40,4)
            c.execute(interval.DRAIN,masked=True)
            assert c.state()[:2]==(q,0) and c.state()[5]==int(q!=0)
            assert c.cy<=323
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


def run(root,archive):
    if not __debug__:
        raise ValueError('Require assertions')
    jobs,leads,windows = bounds()
    assert profiles.host(jobs,archive)==137484
    def verify(g,start,ins,irq,*_):
        clip.linked(g,start,ins,irq,archive)
        assert x_floor(g,start,ins,irq)==EMPTY
    clip.f.density.reserve.phase.run(root,archive,follow=verify)
    img = hand.cold_boot.linked.Image(archive,profiles.book.BOARD)
    assert interval.calibration(img)==144
    counts = drains(img,max(leads.values()))
    assert counts==(600,14880)
    print('BOOKINGS',leads,windows,'X',EMPTY,'drains',counts,'releaseProof=False')


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('bookings.py SOURCE ARDUINO_2995_ZIP')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
