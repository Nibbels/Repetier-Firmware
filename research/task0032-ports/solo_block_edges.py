"""Reproduce the 52 mixed block controls and observe ordered E events on Solo."""
from pathlib import Path
import os
import subprocess
import sys
from unittest.mock import patch
import solo_space_host as space
from solo_reserve_host import FEEDS, variant

replace=space.replace
CASE,caps=space.solo.MIXED[1]
assert CASE==('blocks',4000,2500,31)


def stimulus(f):
    from mixed_refill import timed_path
    words=timed_path(*CASE).split()
    assert len(words)==1289 and words[13::5]==['6000']*256
    words[13::5]=[str(f)]*256
    return words


def job(f):
    words=stimulus(f)
    words[0]='2'
    words[12::5]=[str(float(v)*256/280) for v in words[12::5]]
    return ' '.join(words)+'\n'


def unobserved(root,mode):
    import mixed_refill as replay
    original=replay.timed_path

    def timed(*args):
        *case,f=args
        assert tuple(case)==CASE
        words=original(*case).split()
        words[13::5]=[str(f)]*256
        return ' '.join(words)+'\n'

    subset=tuple(((*CASE,f),caps) for f in FEEDS)
    with patch.object(space.solo,'CASES',()),patch.object(space.solo,'MIXED',subset), \
         patch.object(replay,'timed_path',timed),patch.object(space.solo.study,'variant',variant):
        result=space.solo.scenarios(root,mode,True)
    return {f:row[1:] for f,row in zip(FEEDS,result,strict=True)}


# Keep the time of each E compare, including in the partial interval
# before admission. elapsedCpu already refers to the end of that interval.
WATCH=r"""
static void observeE(int tag, int delta, uint64_t now) {
    if (!admitDetail) return;
    auto& out=Printer::extrusionOutput;
    std::printf("edge %d %llu %u %d %d %d %d %d %d\n",tag,
        (unsigned long long)now,unsigned(xyPulseRise[X_AXIS]),delta,
        int(out.pendingSteps()),int(out.leadSteps_),int(out.direction_),
        int(out.draining_),int(Extruder::current->deliveredSteps));
}
static void addE(int tag,int delta) { observeE(tag,delta,elapsedCpu); }
"""


def instrument(tmp):
    # Replace only a temporary link created by solo_pacing.scenarios.
    p=tmp/'Repetier/ExtrusionOutput.h'
    assert p.is_symlink()
    s=p.read_text()
    p.unlink()
    s='static void addE(int,int);\n'+s
    for tag,line,expr in ((1,'pendingSteps_ = pending;','steps'),(2,'draining_ = pending != 0;','0')):
        s=replace(s,line,line+f' addE({tag},{expr});')
    p.write_text(s)
    p=tmp/'tests/start-line-motion-case.inc'
    s=replace(p.read_text(),'static int peakLead = 0;','static int peakLead = 0;\n'+WATCH)
    line='        assert(fireAdvanceCompare());'
    s=replace(s,line,line+'\n        observeE(3,0,elapsedCpu-timer0Phase-uint64_t(ticks)*64);')
    p.write_text(s)
    p=tmp/'trace_replay.inc'
    line='        x=std::lround(c.X*scale[X_AXIS]);'
    s=replace(p.read_text(),line,line+r'''
        if (admitDetail) std::printf("endX %u %d\n",i+1,int(x-x0step));''')
    line='        primeTimerTick();'
    s=replace(s,line,line+'\n        observeE(4,0,elapsedCpu);')
    p.write_text(s)


def read(binary,f):
    data=job(f)
    lines=subprocess.check_output([binary,'trace'],input=data,text=True,
        env=dict(os.environ,SOLO_DETAIL='1'),timeout=30).splitlines()
    def rows(tag):
        return [tuple(map(int,line.split()[1:])) for line in lines if line.startswith(tag+' ')]
    total,=rows('timed')
    ends=rows('endX')
    pairs=list(zip(rows('offer'),rows('window'),strict=True))
    space.validate(pairs,data)
    assert len(ends)==256 and [i for i,x in ends]==list(range(1,257))
    assert ends[-1][1]==total[0]==6392 and total[1]==734
    return total,[x for i,x in ends],rows('edge'),pairs


def compare(root,archive):
    by_mode={}
    for mode in ('reference','half'):
        runs=by_mode[mode]={}
        with space.build(root,archive,lambda s:variant(s,mode),instrument) as binary:
            for f in FEEDS:
                runs[f]=read(binary,f)
        expected=unobserved(root,mode)
        assert all(runs[f][0]==expected[f] for f in FEEDS)
        print(mode,len(runs),'matched summaries',sum(len(v[2]) for v in runs.values()),'events',flush=True)
    ref,half=by_mode.values()
    worse=[f for f in FEEDS if half[f][0][2]>ref[f][0][2]]
    assert worse==[5880,6000,6060,6120]
    for f in worse:
        print(f,ref[f][0],half[f][0])
    return ref,half,worse


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply checkout-1b16d032 and 2995.zip with assertions enabled')
    compare(Path(sys.argv[1]).resolve(),Path(sys.argv[2]))
