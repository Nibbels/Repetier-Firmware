"""X44 #2995. Fund the 500 ms wait from N245 without dating the first publication."""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforklater as later, wait_rxforkidlearm as arm

prefix,rank,prior=arm.prefix,arm.rank,arm.prior
PINS={k:later.PINS[k] for k in ('FORKFGSPAN','FORKGRID')}
PINS.update(FORKIDLE=prefix.PINS['FORKIDLE'])


def earliest(n,count,flag,top,rest):
    """The pending match, the saved continuation and any remaining warm-up slots."""
    waits=240-n
    if (not 0<=waits<=3 or not waits<count<=40 or
            (top,rest) not in ((32768,67232),(32768,34463),(34462,0)) or flag<=0):
        raise ValueError('Different warm-up or timer state')
    return flag+rest+waits*sum(arm.split.x.chunks())


def bound(row,raw):
    if (len(raw)!=8736 or sha256(raw).hexdigest()!=row['memory'] or row['ticks']
            or row['posts'] or row['active0'] or row['curve']!='narrow'
            or row['flags']&row['mask'] or row['flags3']&3 or row['mask3']!=2 or row['mask5']
            or min(row['guards'])<=prior.END+rank.grid.t.B_MAX):
        raise ValueError('Changed entry or unverified timer or heater')
    arm.split.tc.same(row,dict(lead=0,pending=0,netE=780,neutral=True,nextA=None,mask=517,
                     fifo=0,sticky=False,samples=1,**arm.split.tc.settled(8168,-5,-5)))
    arm.split.tc.timer(row)
    next_t=arm.split.retire(row,raw)
    n=row['n']
    count=row['queue'][-1]
    rest=unpack_from('<I',raw,0x4ff)[0]
    end=earliest(n,count,next_t,row['top'],rest)
    head=(n+5)%40
    if (row['queue']!=[0,head,(head+count)%40,count] or
            list(unpack_from('<HBBB',raw,0x168b))!=row['queue']):
        raise ValueError('Different queue')
    for j in range(n,241):
        p=later.more.m.slot(j)
        expected=bytes((7,1,239-j,0)) if j<240 else bytes((207,0,0,159))
        if raw[p:p+4]!=expected:
            raise ValueError('Missing warm-up or first movement')
    return end


def run(traces,snapshots,*inputs):
    if not __debug__ or len(inputs)!=len(PINS):
        raise ValueError('Expected FORKFGSPAN, FORKGRID and FORKIDLE with assertions')
    fg,grid,idle=rank.prior.load(PINS,inputs)
    windows=grid['branches']['500']['windows']
    rows=fg['branches']['500']['cuts']
    row=rows['245']
    assert row['n']==237 and row['at']==31271600 and row['nextT']==31305423
    assert row['top']==34462 and row['queue']==[0,2,7,5] and row['counter']==114
    # From here there are no new foreground ticks. Both possible correction
    # posts after N238 concern the same stationary X and Z.
    b,o=rank.grid.calendar(row['at'],prior.END)
    assert (b[0][1],o[0][1])==(row['nextB'],row['nextO'])
    assert all(i%391 not in (0,196) for i,_,_ in b)
    assert [i for i,_,_ in b if i%125 in (0,62)]==[34562]
    assert list(arm.split.x.job.heights(arm.split.x.job.profile(),(6796,6796)))==[-5]
    assert fg['narrow']==list(arm.quiet.rev.CURVE) and fg['arbitraryExtra']==6
    front=[p+6 for p in fg['narrow']]
    timer=prior.idle.compare(idle['paths'],496,249)
    assert not idle['compa'] and not idle['activeOnReturn'] and timer['lag']==751
    clock=prefix.service(idle['paths'],front,b,o)
    packets={}
    for i in range(1,9):
        n=244+i
        entry=rows[str(n)]
        k,size=later.entry(entry,windows[i-1],windows[i])
        end=bound(entry,(snapshots/f"500-{entry['at']}").read_bytes())
        if end!=31605426 or end<=prior.END:
            raise ValueError('Different first possible activation')
        # Price all eight packets from the same N245 calendar, not just
        # the flags remaining at each subsequent foreground sample.
        packets[n]=dict(offset=k,first=entry['firstByte'],**prefix.reads(entry['firstByte'],size,(b,o),clock))
    assert packets[252]['first']+21*640+1919==prior.END
    limits=list(map(max,zip(*(r['byRun'] for r in packets.values()))))
    assert sum(r['cases'] for r in packets.values())==504
    trace=later.v.host.actual.load(traces/'pause-500.json',later.v.host.actual.PINS[500][0])
    measured=[later.flat.tr.review(trace,r['first'],22,r['byRun'],r['offset']) for r in packets.values()]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,byRun=limits,packets=packets,margin=end-prior.END,
                observed=max(m['peak'] for m in measured),clock=clock)


if __name__=='__main__':
    print('WAIT_RXFORK252',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
