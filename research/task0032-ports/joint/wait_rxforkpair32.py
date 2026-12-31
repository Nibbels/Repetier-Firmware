"""X44 #2995. B33632/O9037 and the first reverse A for shifted N238."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkwide as w

FIRST = w.FIRST
SHIFTS = range(-320,320)
INDICES = range(115,124)
# Absolute offsets from the nominal first byte end, independent of UART phase.
FLAG3,RETI6,FLAG8 = 59495,75271,80926


def earliest(delta,lows,opening,b,minimum,flag=FLAG3):
    """Apply the mandatory pre-anchor openings in shifted byte coordinates."""
    if type(delta) is not int or delta not in SHIFTS or len(lows)!=4:
        raise ValueError('Different phase or Timer1 chain')
    # Only for wide.advance: keep RX on multiples of 640 and translate
    # every fixed B deadline and the starting flag by the same amount.
    translated=[(n,t-delta,p) for n,t,p in b]
    t=flag-delta
    for low in lows:
        t=w.advance(t,low,opening,translated,minimum)
    return t+delta


def eligible(start,k,calendar,service):
    end=start+w.tr.prev.rank(k)-w.v.READ
    if k==0:
        calendar=tuple([r for r in seq if r[1]>=FIRST+start-w.v.FRAME] for seq in calendar)
    return end,w.tr.eligible(FIRST+start,FIRST+end,calendar,service)


def price(calendar,clock,single,turn,flags,read,rearm,reti6=RETI6,flag8=FLAG8):
    """A later A cannot delay a selection that must precede it even without A."""
    if set(flags)!=set(SHIFTS):
        raise ValueError('Missing phase')
    costs={kind:[0,0,0] for kind in ('plain','turn','after')}
    turn_fee=w.f.mt.COST['turn']
    pulse=w.f.mt.COST['pulse']
    assert (w.tr.s.TX,w.v.RX,w.v.READ,turn_fee,pulse)==(84,82,33,183,231)
    assert w.tr.prev.rank(2)-w.v.READ+pulse<w.f.edge.rx.GAP
    skipped=[]
    pair=[]
    for delta in SHIFTS:
        direction=flags[delta]+read
        after=direction+rearm
        for i in INDICES:
            start=i*w.v.FRAME+delta
            for k in range(3):
                end,jobs=eligible(start,k,calendar,clock['service'])
                j=k+len(jobs)
                fixed=w.tr.s.TX+k*w.v.RX+w.v.READ+sum(p for _,p in jobs)
                ordinary=single if reti6<=start and end<flag8 else clock['wide']
                plain=fixed+ordinary[j]
                options={'plain':plain}
                if direction<=end:
                    options['turn']=fixed+turn_fee+turn[j+1]
                if not k and len(jobs)==2:
                    assert jobs==[(33632,495),(9037,80)]
                    pair.append((after-end,delta,i))
                if after<=end:
                    # In this class no other A can intersect the wait.
                    # If the first possible A is strictly too late even
                    # for the no-A selection, the plain bound applies.
                    select=start+plain-w.v.READ
                    if after>select and not k and jobs==[(33632,495)]:
                        skipped.append((after-select,delta,i,after-end))
                    else:
                        options['after']=fixed+pulse+ordinary[j+1]
                for kind,cost in options.items():
                    if cost>w.tr.prev.rank(k):
                        raise ValueError('Late selection',kind,delta,i,k,cost,jobs)
                    costs[kind][k]=max(costs[kind][k],cost)
    return dict(byRun=list(map(max,zip(*costs.values()))),classes=costs,
                pairCases=len(pair),pairMargin=min(pair),earlyCases=len(skipped),
                earlyMargin=min(skipped) if skipped else None)


def prove(cut,shape,paths,prefix,minimum):
    front=w.q.front.CURVES['bedOff']
    calendar,clock=w.tr.window(cut,w.END,paths,front)
    single=w.f.edge.rx.costs(paths,front,False)
    gate=w.f.mt.bounds(275,shape,paths,cut,clock['service']['compa'],front[0])
    lows=[gate['times'][i]['low'] for i in range(8103,8107)]
    read=min(paths[w.m.name(8107,d)]['read'][0] for d in (0,2))
    rearm=gate['limits']['rearm']['turn'][0]
    assert (lows,read,rearm,prefix['down'])==([3515,3539,3562,3587],1683,2761,556)
    assert w.v.FRAME==640 and len(INDICES)==9 and shape['reverse']==8107
    assert shape['positive']==[8093,8100] and minimum['rx']==66
    # X8100 samples A before the next flag. X8101..8105 separate
    # that flag from X8106. Earlier positive work cannot carry in.
    last=RETI6-paths['down']['minFull']-sum(gate['times'][x]['low'] for x in range(8101,8106))
    held=last+gate['limits']['held']
    assert held<min(INDICES)*w.v.FRAME+min(SHIFTS)
    assert max(INDICES)*w.v.FRAME+max(SHIFTS)+w.tr.prev.rank(2)<=w.END-FIRST
    flags={d:earliest(d,lows,prefix['down'],calendar[0],minimum) for d in SHIFTS}
    turn=gate['bookings'][8107]['inside']
    fees=price(calendar,clock,single,turn,flags,read,rearm)
    return dict(indices=[min(INDICES),max(INDICES)],phases=len(flags),heldThrough=held,
                constraints=[FLAG3,RETI6,FLAG8],after=[min(flags.values())+read+rearm,
                max(flags.values())+read+rearm],**fees)


def run(root,archive,traces,directory):
    if not __debug__:
        raise ValueError('Enable assertions')
    with redirect_stdout(sys.stderr):
        cut,raw,_,_=w.start(root,traces,directory)
        shape,paths,prefix,n=w.motion(root,archive,cut,raw)
        minimum=w.linked(root,archive)
        assert w.tx.linked(root,archive)['prices']==[61,74,78,84]
        w.grid.linked(root,archive)
    return dict(build=2995,conditional=True,releaseProof=False,rxProof=False,
                physicalAcceptance=False,cases=n,**prove(cut,shape,paths,prefix,minimum))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('SOURCE ARDUINO_2995_ZIP OBSERVE4 SNAPFG30C with assertions')
    print('WAIT_RXFORKPAIR32',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
