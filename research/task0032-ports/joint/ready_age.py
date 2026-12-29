"""First TX pending at the first NOP, with a possible RX and Timer0 backlog.

Requires the same linked txready, booking, Timer0 and PWM checks as progress.
The residual rows here apply only to this entry history.
"""
from functools import partial
from itertools import product
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import later_lease, pwmprice, txforward as tx

ready,later,phase = tx.ready,tx.later,tx.pwm.phase
THIRD,STEP = ready.THIRD,ready.STEP
OWN = (0,1,2,203,1016,1027,1029,1030,1032,1034,1035)
DEEP = {0xe7f4:693,0xec24:690,0x31464:159}
R,A,O = 82,231,85
B = pwmprice.tighten(pwmprice.timer.B[0])
BYTE = later.BYTE
RX_AGE,BO_AGE = 691,1523
LONG_RX,SHORT_BO = 968,1206


def linked(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    view = nx.subgraph_view(g,filter_edge=lambda u,v:ready.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    first, = (u for u in h if u[0]==ready.ENTRY)
    own = [0]*len(OWN)
    sites = [{} for _ in OWN]
    seen = {}
    todo = [(first,0,0)]
    while todo:
        u,n,t = todo.pop()
        if seen.get((u,n),-1)>=t:
            continue
        seen[u,n] = t
        # Include optional openings as possible TX sites, but not
        # when bounding the minimum number of prior services.
        if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u]):
            own[n] = max(own[n],t)
            if u[0] in ready.PRIOR:
                sites[n][u[0]] = max(sites[n].get(u[0],0),t)
        if u not in blocked:
            n += 1
        if n<len(OWN):
            todo.extend((v,n,t+cost(u,v)) for v in h[u])
    assert tuple(own)==OWN
    assert sites[:9]==[{},{},{THIRD:2},{STEP:177},{STEP:179},{},{},{},DEEP]
    assert max(sites[9].values())==695 and max(sites[10].values())==947
    assert all(ready.PRIOR[p]==8 for p in DEEP)
    return dict(own=own,sites=[{hex(p):t for p,t in d.items()} for d in sites],
                standard=envelope(),longRX=envelope(LONG_RX,SHORT_BO,6))


def charge(b,o,r):
    assert b in (0,1) and o in (0,1) and 0<=r<=6
    return b*(B[0] if o else max(B))+o*O+r*R


def envelope(rx_age=RX_AGE,pwm_age=BO_AGE,count=5):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    assert count in (5,6) and 0<=rx_age<2*BYTE and pwm_age>=0
    assert B==(728,837,797,797) and (pwmprice.timer.A,pwmprice.timer.O,later.AFTER)==(A,O,2321)
    # Induct on the number of earlier services. A possible optional
    # opening cannot require a later bound (OWN is nondecreasing).
    bounds = []
    limit = count+3+int(count==6)
    for n,own in enumerate(OWN[:limit+1]):
        max_a = 2 if n>8 else 1
        states = [(a,b,o,r) for a,b,o,r in product(range(max_a+1),range(2),range(2),range(count+1))
                  if a+b+o+r==n]
        top = max(own+A*a+charge(b,o,r) for a,b,o,r in states)
        assert top<count*BYTE-rx_age and top+pwm_age<4032
        # The second A cannot be selected at positions 0..7.
        # With five R this remains true at position 8. With six R
        # it may be selected at 8, but a third A cannot follow.
        if n<8 or count==5:
            assert all(own+charge(b,o,r)<later.AFTER for a,b,o,r in states if a)
        else:
            assert top<2*ready.GAP
        bounds.append(top)
    assert states==[(count-4,1,1,count)]
    assert later.carry.overlaps(pwm_age,max(bounds))=={(64,0)}
    # At any still open site reached in 8..10 services, the longest
    # local prefix excludes the second A even in the six-R case.
    assert 947+max(B)+6*R<later.AFTER
    # Five earlier R require exactly eight earlier services in
    # this part of the graph. The target byte must still end in TX.
    end = max(DEEP.values())+A+charge(1,1,5)+84
    assert end<5*BYTE-rx_age and 947+A+max(B)+6*R+84<6*BYTE-rx_age
    return dict(latest=bounds,deepEnd=end,rxAge=rx_age,pwmAge=pwm_age)


def no_a(pc,age):
    """If A did not displace TX, bound the next B by counting backwards."""
    assert pc in (THIRD,STEP) and 0<=age<=BO_AGE
    n,own = (2,2) if pc==THIRD else (3,177)
    # e7ba would itself admit A. Without B and O only RX remains.
    # The target byte must also finish, after all preceding RX.
    assert own+n*R+84<n*BYTE-LONG_RX
    # O takes at least 67 clocks in its body. The paired B flag
    # must therefore have occurred by TX even if O was pending on
    # entry and this B was already serviced before the first NOP.
    longest = own+max(charge(b,o,n-b-o) for b,o in ((1,0),(1,1),(0,1)))
    # Last B flag >= -age at entry. Equality with this limit still
    # permits that past B. Remove strictly earlier next B only.
    return 4096-age-longest


def possible(limit):
    # The required B has returned before TX. From the visible flag
    # until TX it took at least its full ISR and one resumed clock.
    assert tx.pwm.order.B_MIN==232
    return phase.visible(2,4096-232-1) & ~phase.visible(2,limit-1)


def qualify(case,split,rows):
    assert case[2]==1
    # If A ran, STEP has <=2 later competitors. Any extra opening
    # at e7ba serves A itself. Retain the checked heater split.
    assert 179+A+max(B)+2*R+2560+1567+691<8192
    available = later.booking.previous(later.AFTER)
    grant = STEP,later.booking.GRANT
    assert case[10][STEP]=={0:386}
    common = later.recheck.cache.paths.chain.COMMON
    needs = [later_lease.needed(case,grant,split,386,common,sync=v) for v in (False,True)]
    assert all(x>=y for x,y in zip(available,needs,strict=True))
    admitted = []
    for s,t,n,points in rows:
        pc,p = int(s,16),int(t,16)
        if pc not in (THIRD,STEP):
            assert ready.PRIOR[pc]>=8
            continue
        assert n==case[3][pc,p].bit_count()
        if (pc,p)!=grant and not any(a<=ready.EARLIEST[pc] and v==1 for a,v in points):
            admitted.append([s,t])
    stop = [hex(STEP),hex(later.booking.STOP)]
    assert not admitted or (case[0]=='broad' and admitted==[stop])
    samples = []
    for age in (0,128,256,512,1024,SHORT_BO,1385,BO_AGE):
        limits = {pc:no_a(pc,age) for pc in (THIRD,STEP)}
        clear = common & ~possible(min(limits.values()))
        remains = []
        for s,t,*_ in rows:
            pc,p = int(s,16),int(t,16)
            if pc in limits:
                bits = case[3][pc,p]
                if [s,t] not in admitted:
                    bits &= possible(limits[pc])
                if bits:
                    remains.append(bits.bit_count())
        samples.append([age,limits[THIRD],limits[STEP],clear.bit_count(),len(remains),sum(remains)])
    return dict(grant=needs,withA=admitted,anyOrder=samples,firstReady=True,releaseProof=False)
