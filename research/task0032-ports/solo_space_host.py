"""Instrument the wait for space inside the one-tool G1 path, with an ideal timer."""
from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
import solo_pacing as solo

replace=solo.study.replace

WAIT=r"""
static void (*pumpAdmission)();
static void* admissionContext;
static unsigned insidePumps;
static bool waitingForCapacity;
static void runAdmissionTick() {
    assert(pumpAdmission && PrintLine::queue.count()==MoveQueue::capacity);
    waitingForCapacity=true;
    ++insidePumps;
    pumpAdmission();
}
"""
OFFER=r"""
        const uint64_t offered=elapsedCpu;
        const unsigned requestedDepth=ring.count();
        const unsigned retired=slots;
        const unsigned repeated=packed;
        insidePumps=0;
        waitingForCapacity=false;
        pumpAdmission=[] { (*static_cast<decltype(tick)*>(admissionContext))(); };
        admissionContext=&tick;
"""
ACCEPT=r"""
        pumpAdmission=nullptr;
        admissionContext=nullptr;
        assert(calls+insidePumps==timer1Calls);
        assert(waitingForCapacity==(requestedDepth==MoveQueue::capacity));
        assert((elapsedCpu>offered)==waitingForCapacity);
        if (waitingForCapacity) assert(slots-retired==1);
        if (admitDetail) {
            const unsigned last=(ring.writeIndex()+MoveQueue::capacity-1)%MoveQueue::capacity;
            const auto& tail=ring.slot(last);
            std::printf("offer %u %llu %llu %u %u %u %u %u %u %u %u\n",i+1,
                (unsigned long long)offered,(unsigned long long)elapsedCpu,
                requestedDepth,unsigned(ring.count()),unsigned(tail.flags & FLAG_REPEAT ? 1:0),
                slots,packed,insidePumps,slots-retired,packed-repeated);
        }
"""
WINDOW=r"""
    if (admitDetail)
        std::printf("window %u %u %u %u %u %u %u %u\n",
            unsigned(HAL::timeInMilliseconds()), unsigned(n), unsigned(move.stepProfile.vMax),
            unsigned(queued), unsigned(supply.rate), unsigned(supply.count),
            unsigned(HAL::timeInMilliseconds()-supply.windowStart), unsigned(supply.steps));
"""


def instrument(tmp,source,target,fixture=None):
    tests=tmp/'tests'
    p=tests/'start-line-motion-case.inc'
    s=p.read_text()
    start=s.index('bool primeWaitForSpace() {')
    end=s.index('\n}',start)+2
    motion=(source/'Repetier/Motion.cpp').read_text()
    wait=motion.split('bool PrintLine::waitForFreeLine() {',1)[1].split('} // waitForFreeLine',1)[0]
    wait=replace(wait,'queue.count()','PrintLine::queue.count()')
    wait=replace(wait,'Commands::checkForPeriodicalActions(Processing);','runAdmissionTick();')
    s=s[:start]+WAIT+'\nbool primeWaitForSpace() {'+wait+'}'+s[end:]
    p.write_text(s)
    p=tmp/'trace_replay.inc'
    s=replace(p.read_text(),'        while (ring.count()==MoveQueue::capacity) tick();',OFFER)
    s=replace(s,'        assert(calls==timer1Calls);',ACCEPT)
    p.write_text(s)
    p=tests/'start-line-motion.py'
    s=p.read_text()
    marker='bool primeMotionFixture = false;'
    s=replace(s,marker,marker+'\nbool admitDetail = std::getenv("SOLO_DETAIL")!=nullptr;')
    line='        for scenario in ("prime-motion-complete"'
    s=replace(s,line,'        import shutil\n        shutil.copy(executable,'+repr(str(target))+')\n'+line)
    p.write_text(s)
    if fixture:
        fixture(tmp)


@contextmanager
def build(root,archive,variant=None,fixture=None):
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    import trace_replay as trace
    replay=trace.replay
    def observe(*args,**kw):
        instrument(trace.ROOT,root,binary,fixture)
        return replay(*args,**kw)
    def change(text,policy):
        assert policy=='reference'
        if variant:
            text=variant(text)
        mark='    const uint8_t queued=PrintLine::queue.count();'
        return replace(text,mark,mark+WINDOW)
    with tempfile.TemporaryDirectory(prefix='solo-admission-') as work:
        binary=Path(work)/'host'
        with patch.object(trace,'replay',observe),patch.object(solo.study,'variant',change):
            solo.scenarios(root,'reference',True)
        assert binary.is_file()
        yield binary


def run(binary,job,detail=True,env=None):
    import os
    environ=dict(os.environ)
    environ.pop('SOLO_DETAIL',None)
    if detail:
        environ['SOLO_DETAIL']='1'
    if env:
        environ.update(env)
    lines=subprocess.check_output([binary,'trace'],input=job,text=True,env=environ,timeout=45).splitlines()
    def data(prefix):
        return [tuple(map(int,x.split()[1:])) for x in lines if x.startswith(prefix+' ')]
    total,=data('timed')
    if not detail:
        return total
    rows=list(zip(data('offer'),data('window'),strict=True))
    assert len(rows)==int(job.split()[1])
    return rows,total


def validate(rows,job):
    words=job.split()
    assert len(rows)==int(words[1]) and len(words)==9+len(rows)*5
    previous=retired=packed=0
    for i,(event,window) in enumerate(rows):
        line,due,ready,before,after,pair,slots,repeats,pumps,freed,doubled=event
        now,n,v,q,rate,count,age,steps=window
        assert line==i+1 and due==previous+(int(words[14+5*(i-1)])*16 if i else 0)
        assert ready>=due and now==27+ready//16000 and 0<=before<=40
        assert (ready>due)==(before==40)==bool(pumps)
        assert 0<=q<40 and q+1-pair==after and pair in (0,1)
        assert freed==int(before==40) and doubled<=freed
        assert slots>=retired+freed and repeats>=packed+doubled
        if before==40:
            assert q==39 and slots==retired+1 and repeats==packed+doubled
        previous,retired,packed=ready,slots,repeats


def exchange(rows,last):
    subset=rows[last-8:last]
    begin=rows[last-9][0]
    end=rows[last-1][0]
    blocked=sum(event[2]-event[1] for event,_ in subset)
    total=end[2]-begin[2]
    return (end[6]-begin[6],end[7]-begin[7],sum(event[5] for event,_ in subset),
            sum(event[3]==40 for event,_ in subset),blocked,total-blocked,rows[last-1][1][6])


def main(root,archive):
    from solo_rise_host import command,sample
    from solo_low_host import XE,extrusion
    jobs=[command(ramp,extrude=e) for e in (False,True) for ramp in (73000,73300)]
    jobs.append(command(101394,count=3500,seed=123648))
    for delay in (212544,212545):
        words=jobs[4].split()
        words[14+5*(953-2)]=str(delay)
        jobs.append(' '.join(words)+'\n')
    jobs.extend(extrusion(*k) for k in XE)
    with build(root,archive) as binary:
        observed=[run(binary,job) for job in jobs]
    baseline=sample(root,jobs,False)
    for job,(rows,total),(old,ref) in zip(jobs,observed,baseline,strict=True):
        assert [x for _,x in rows]==old and total==ref
        validate(rows,job)
    print(len(jobs),'routes',sum(len(r) for r,t in observed),'identical admissions and summaries')
    rows=observed[0][0]
    for last in range(961,5000,8):
        retired,paired,combined,full,blocked,other,age=exchange(rows,last)
        assert (retired,paired,combined,full)==(4,4,4,4)
        assert other==8*16000 and age in (592,593)
    print('full ring',exchange(rows,961))
    for index in (4,5,6):
        rows=observed[index][0]
        print('history',index,'953',exchange(rows,953),'961',exchange(rows,961))
        if index==4:
            assert rows[952][1][2:5]==(36,39,32) and rows[952][0][5]==0
            assert rows[953][1][2:5]==(37,39,33) and rows[953][0][5]==0
            assert exchange(rows,961)[:4]==(5,5,3,5) and rows[960][1][6]==1110
    for field in (1,2,3,5,8,9,10):
        bad=observed[0][0].copy()
        event,window=bad[960]
        bad[960]=(tuple(v if j!=field else (0 if j==8 else v+1) for j,v in enumerate(event)),window)
        try:
            validate(bad,jobs[0])
        except AssertionError:
            continue
        raise AssertionError(('undetected edit',field))
    print('seven negative controls, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
