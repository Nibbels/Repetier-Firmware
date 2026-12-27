"""Reconcile immutable #2995 Solo traces with the added foreground observations."""
from bisect import bisect_right
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from solo_joint_cpu import PINS,partition
from solo_queue_reserve import queue
from solo_rate_check import reconcile,position


def history(d):
    # The additional observations must not change any original trace field.
    original={k:v for k,v in d.items() if k not in ('admissions','samples','rateTrace')}
    raw=(json.dumps(original,separators=(',',':'))+'\n').encode()
    assert sha256(raw).hexdigest()==PINS[d['ms']*16000]
    _,pubs,_,empty=queue(d)
    reconcile(d,dict(repeated=[n for n,lines in pubs.items() if not lines],empty=empty))
    depth=d['depths']
    times=[x[0] for x in depth]
    ticks=[x[-1] for x in d['rows']['23']]
    def level(t):
        j=bisect_right(times,t)
        return depth[j-1][2] if j else 0
    def clock(t):
        # AvrClock's overflow ISR adds one millisecond plus 3/125 carry.
        # All observed instructions run outside the interrupt handlers.
        return bisect_right(ticks,t)*128//125
    # Prefix of cycles outside all interrupts. Timer1 may be preempted.
    pieces=list(partition(d['rows'],d['commands'][7],d['commands'][-1]))
    stamps=[a for a,b,v in pieces]
    cumulative=[0]
    for a,b,v in pieces:
        cumulative.append(cumulative[-1]+(b-a if v==0 else 0))
    def own(t):
        j=bisect_right(stamps,t)-1
        a,b,v=pieces[j]
        assert a<=t<b
        return cumulative[j]+(t-a if v==0 else 0)
    return level,clock,times,own


def check(d,level,clock,times,own):
    cmd=d['commands']
    admitted=[]
    popped=[]
    depth=0
    for t,pc,old,new,q in d['admissions']:
        assert 0<=old<=2 and old==depth and 0<=new<=2 and level(t)==q
        if new>old:
            assert pc==0x102a0 and new==1 and old==0
            admitted.append(t)
        else:
            assert pc==0xf3e4 and new==old-1
            popped.append(t)
        depth=new
    assert len(admitted)==len(popped)==259 and depth==0
    groups=defaultdict(list)
    last=0
    for row in d['samples']:
        n,t,pc,q,ms=row[:5]
        assert 15<=n<=270 and last<t and cmd[n-8]<t<cmd[n-7]
        assert level(t)==q and clock(t)==ms
        last=t
        groups[n].append(row)
    assert list(groups)==list(range(15,271))
    out={}
    for i,n in enumerate(range(15,271)):
        rows=groups[n]
        ids=[r[2] for r in rows]
        probes=rows[1:ids.index(0x22228):3]
        assert ids==([0x344ae]+[0x22212,0x22216,0x2221e]*(len(probes)-1)+
            [0x22212,0x22216,0x22228,0x344b2,0x2308e]+
            ([0x230dc,0x232b4,0x232b8] if n!=15 else [])+[0x23108]),(n,ids)
        assert all(p[3]==rows[2+3*j][5] for j,p in enumerate(probes))
        assert all(p[3]==40 for p in probes[:-1]) and probes[-1][3]<40
        at=rows[ids.index(0x344b2)]
        assert at[5]==1
        rec=rows[ids.index(0x2308e)]
        planner=d['rateTrace']['pre'][i]
        assert rec[8:]==planner[5:]
        wire=d['packets'][i][2]
        assert rows[-1][1]<popped[i]
        assert wire<admitted[i]<cmd[n-8]<rows[0][1]<at[1]<planner[0]<rec[1]<popped[i]<cmd[n-7]
        if n>15:
            assert rec[3]==rows[-4][6]
            assert rows[-3][4]<=rows[-2][7]<=rows[-2][4]
            now=rows[-2][7]
            end=rows[-2][1]
            assert rows[-1][8:]==(d['rateTrace']['pre'][i+1][5:] if n<270 else d['rateTrace']['pub'][-1][-3:])
            if rows[-1][9]==1:
                assert now==rows[-1][10]
        else:
            now=end=None
        first,seen=probes[0][1],probes[-1][1]
        # CALL + fault checks + commandsBlocked including its RET, then
        # two clocks for LDS, one for CPI, taken branch, LDI and RET.
        assert own(first)-own(rows[0][1])==32
        assert own(at[1])-own(seen)==11
        for j,p in enumerate(probes):
            assert own(rows[2+3*j][1])-own(p[1])==2
            if j<len(probes)-1:
                assert own(rows[3+3*j][1])-own(p[1])==6
        release=first
        if len(probes)>1:
            release,a,b,pc=d['depths'][bisect_right(times,first)]
            assert a==40 and b==39 and pc==0x28484 and first<release<seen
        out[n]=dict(n=n,wire=wire,decoded=admitted[i],dispatch=cmd[n-8],first=first,
                    attempts=len(probes)-1,drop=release,seen=seen,planner=planner[0],
                    record=rec[1],recordDepth=rec[3],end=end,now=now,depth=planner[4],pre=level(cmd[n-8]),
                    blocked=release-first,tail=seen-release,span=seen-first,
                    foreground=own(seen)-own(first),after=own(seen)-own(release),
                    ms=probes[-1][4]-probes[0][4])
    return out


def controls(d,args):
    probes=d['samples']
    bad=[(d['admissions'][0],1),(d['admissions'][0],3)]
    for site,field in [(0x22212,3),(0x22212,1),(0x22216,5),(0x2221e,2),(0x344b2,5),
                       (0x230dc,6),(0x232b8,7),(0x23108,9),(0x2308e,4)]:
        bad.append((next(r for r in probes if r[2]==site and r[0]>=56),field))
    for row,j in bad:
        row[j]^=8
        try:
            check(d,*args)
        except (AssertionError,ValueError):
            pass
        else:
            raise AssertionError(('accepted damaged trace',row,j))
        finally:
            row[j]^=8
    return len(bad)


def update(old,q,steps,elapsed):
    # All measured windows here close after 7 moves at the step-sum cap.
    assert 1<q<=39 and steps in (213,214) and 4<=elapsed<=1000
    sample=min(31250,steps*1000//elapsed)
    if not old:
        assert q<14
        return sample
    if sample>old:
        return old+(sample-old)//8
    return old if q>=32 else old-(old-sample)//4


def report(d,rows):
    blocked=[r for r in rows.values() if r['attempts']]
    def sums(group):
        return {k:sum(r[k] for r in group) for k in ('attempts','blocked','tail','span','foreground','after','ms')}
    ms=d['ms']
    assert len(blocked)==(65 if ms else 91)
    assert sum(r['n']<=237 for r in blocked)==65
    assert [r['n'] for r in rows.values() if r['pre']==40 and not r['attempts']]==[192,229,231]+([] if ms else [262])
    assert [r['n'] for r in blocked if not r['ms']]==([232] if ms else [232,249,259])
    assert rows[232]['span']==11800
    assert max((r['decoded']-r['wire'],r['n']) for r in rows.values())==(1494525,44)
    assert rows[44]['attempts']==0
    assert all(r['depth']==39 for r in blocked)
    assert sum(r['depth']==39 for r in rows.values())==(89 if ms else 117)
    print('pause',ms,'full at dispatch',sum(r['pre']==40 for r in rows.values()),
          'wait',len(blocked),'queue=39 at planner',sum(r['depth']==39 for r in rows.values()),
          'both',sum(r['depth']==39 for r in blocked),sums(blocked))
    print('longest',max(blocked,key=lambda r:r['span']))
    print('tail',max(blocked,key=lambda r:r['tail']))
    print('N238 / N239',rows[238],rows[239])
    assert not ms or not (rows[238]['attempts'] or rows[239]['attempts'])
    windows=[]
    writes={n:rate for t,n,q,rate in d['rateTrace']['writes']}
    for n in range(23,271,7):
        a,b=rows[n-7],rows[n]
        part=[rows[i] for i in range(n-6,n+1)]
        total=b['end']-a['end']
        steps=position(n)-position(n-7)
        age=b['now']-a['now']
        w=sums(part)
        assert total>w['span']>=0 and age>0
        # Predict only one update from the exact observed prior state.
        # Do not feed that prediction into the next window or its motion.
        previous=writes[n-7]
        q=b['recordDepth']
        assert update(previous,q,steps,age)==writes[n]
        short=age-w['ms']
        shadow=update(previous,q,steps,short)
        # The sender is paced by a five-packet credit limit. Its observed
        # wire rate is neither a maximum nor a guarantee for future moves.
        rate=lambda dt:steps*16000000//dt
        stages={key:rate(b[key]-a[key]) for key in ('wire','decoded','dispatch','end')}
        windows.append(dict(n=n,ticks=total,elapsed=age,steps=steps,raw=1000*steps//age,
                            trimmed=1000*steps//short,observed=writes[n],shadow=shadow,
                            depth=q,prior=previous,stages=stages,
                            noFull=rate(total-w['blocked']),noWait=rate(total-w['span']),**w))
    assert len(windows)==36
    changed=[w for w in windows if w['observed']!=w['shadow']]
    affected=[w for w in windows if w['span']]
    assert (len(affected),len(changed))==((13,9) if ms else (17,12))
    assert all(w['shadow']>w['observed'] for w in changed)
    print('affected',len(affected),'sensitivity',len(changed))
    table={w['n']:w for w in windows}
    case=table[177]
    assert (case['raw'],case['trimmed'],case['observed'],case['shadow'])==(3962,6903,5405,5592)
    assert (case['stages']['wire'],case['noFull'],case['noWait'])==(4006,6099,6625)
    for n in ((240,) if ms else (44,65,177,240)):
        print('window',table[n])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply completed observer directory')
    digest=sha256()
    for ms in (0,200,275,500):
        f=Path(sys.argv[1])/(f'pause{ms}.json' if ms else 'wet.json')
        raw=f.read_bytes()
        digest.update(sha256(raw).digest())
        d=json.loads(raw)
        assert ms==d['ms']
        args=history(d)
        rows=check(d,*args)
        report(d,rows)
        assert controls(d,args)==11
    assert digest.hexdigest()=='b4b69a4ac604706ea9af6fabdd4482833422e083521b82b413865f9294493ace'
    print('1024 G1, 144 windows, 44 negative controls, releaseProof=False')
