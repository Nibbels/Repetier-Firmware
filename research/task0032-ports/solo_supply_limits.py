"""Locate estimate expiry, last join and queue drain on the same admission clock."""
import os
from pathlib import Path
import subprocess
import sys
import solo_burst
import solo_phase_build
from solo_burst_check import schedule, OBSERVE
from solo_space_host import build, replace

# Every offer is in us except the probe. Do not change timer tie priority.
def instrument(tmp):
    file=tmp/'trace_replay.inc'
    retire=r"""
        if (ring.count()<old && n==5799)
            std::printf("retire %u %llu\n",unsigned(ring.count()),(unsigned long long)(elapsedCpu-cut));
"""
    observer=replace(OBSERVE,'        tick();','        tick();'+retire)
    text=replace(file.read_text(),'    while (ring.count()) tick();',observer)
    text=replace(text,'elapsedCpu+uint64_t(delay)*(F_CPU/1000000)',
                 'elapsedCpu+uint64_t(delay)*(i==5799 ? 1 : F_CPU/1000000)')
    mark='        assert(Printer::moveTarget.machineMM(E_AXIS)==lastE);'
    file.write_text(replace(text,mark,mark+r"""
        if (i==5799) {
            uint8_t idx=ring.writeIndex();
            MoveQueue::previousIndex(idx);
            std::printf("profile %u %u %u %u\n",requestedDepth,unsigned(xyPulseRise[X_AXIS]),
                unsigned(ring.slot(idx).stepProfile.vStart),unsigned(ring.slot(idx).stepProfile.vMax));
        }"""))


def replay(binary,delay=None,full=True):
    count=5799 if delay is None else 6000
    data=schedule(4,0,5800,delay,count,1000)
    env=os.environ.copy()
    env.pop('SOLO_DETAIL',None)
    if full:
        env['SOLO_DETAIL']='1'
    lines=subprocess.check_output([binary,'trace'],input=data,text=True,timeout=30,env=env).splitlines()
    def read(label):
        return [tuple(map(int,l.split()[1:])) for l in lines if l.startswith(label+' ')]
    if not full:
        profile,=read('profile')
        return profile
    rows=list(zip(read('offer'),read('window'),strict=True))
    cut,=read('cut')
    total,=read('timed')
    assert len(rows)==count and total[:3]==(4*count,0,0) and total[-1]==cut[0]+cut[-1]
    return rows,read('profile'),cut,total,read('retire')


def test(binary,name,expected):
    prefix,profiles,cut,end,retired=replay(binary)
    now,depth,limit,left,locked,empty=cut
    ev,win=prefix[-1]
    assert not profiles and ev[2]==now and ev[4]==depth==39 and limit==win[2]
    assert ev[6]+ev[7]+2*depth==5799 and left==8*depth and end[3:5]==(9,13)
    # The next command would be interval seven. Use the actual fractional
    # remainder of the model's millisecond clock, not a rounded-up delay.
    assert win[0]==27+now//16000 and win[5]==6
    expired=(1001-win[6])*16000-now%16000
    assert (expired,locked,empty)==expected
    print(name,limit,'expiry',expired,'lock',locked,'empty',empty,flush=True)
    # For q>0 the incoming pure X profile depends only on q and freshness.
    # Check both ends of each such interval against the prepared entry.
    assert [q for q,t in retired]==list(range(38,-1,-1))
    assert retired[-3]==(2,locked) and retired[-1]==(0,empty)
    edges=[0]+[t for q,t in retired]
    assert edges==sorted(set(edges))
    positive=0
    intervals=0
    for retired_count,(lo,hi) in enumerate(zip(edges,edges[1:])):
        points=[lo,expired,hi] if lo<expired<hi else [lo,hi]
        for a,b in zip(points,points[1:]):
            rates=[]
            for t in (a,b-1):
                depth_at_input,_,entry,vmax=replay(binary,t,False)
                assert depth_at_input==39-retired_count and bool(entry)==(t<locked)
                rates.append((entry,vmax))
            assert rates[0]==rates[1]
            intervals+=1
            if rates[0][0]:
                positive+=b-a
    assert positive==locked and intervals==39+(expired<empty)
    print(intervals,'intervals, clocks with positive prepared entry',positive,flush=True)
    for t in (16000,expired-1,expired,locked-1,locked,empty-1,empty):
        rows,profiles,_,total,_=replay(binary,t)
        assert rows[:5799]==prefix
        (depth_at_input,rises,entry,vmax),=profiles
        event,w=rows[5799]
        assert event[3]==depth_at_input and event[1]==event[2]==now+t and w[2]==vmax and w[5]==7
        assert (w[6]>1000)==(t>=expired)
        if t==16000:
            assert entry==vmax==limit and total[3:5]==(9,13)
            regular=total[-1]
        elif t in (expired-1,expired):
            assert w[6]==1000+(t==expired)
            assert rows[5800][1][5]==(1 if t==expired else 8)
            if expired<locked:
                assert (event[3],w[3],entry)==(36,36,54)
                assert vmax==(14939 if t==expired else 54)
            else:
                assert expired>empty and (event[3],w[3],entry,vmax)==(0,4,0,421)
        elif t in (locked-1,locked):
            assert event[3]==w[3]==(3 if t<locked else 2)
            assert rises==23180-(t<locked)
            assert entry==(min(limit,339) if t<locked else 0)
            assert total[3:5]==(9,13+(t==locked))
        else:
            assert event[3]==w[3]==(1 if t<empty else 0)
            assert rises==23196-(t<empty) and entry==0
            assert total[3:5]==(9+(t==empty),16)
            assert total[-1]<regular
        print(t,'age',w[6],'depth',event[3],w[3],'X',rises,'entry',entry,'vMax',vmax,
              'drains, stops',total[3:5],'ticks',total[-1])


CASES={'reference':(None,(8894591,87703912,92740960)),
       'burst':(solo_burst.edit,(15395673,7281653,7687034)),
       'phase':(solo_phase_build.edit,(15585563,5113412,5414926))}


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip')
    root,archive=(Path(x).resolve() for x in sys.argv[1:])
    for name,(edit,expected) in CASES.items():
        with build(root,archive,edit,instrument) as binary:
            test(binary,name,expected)
    print('3 prefixes, 21 detailed and 236 endpoint replays, releaseProof=False')
