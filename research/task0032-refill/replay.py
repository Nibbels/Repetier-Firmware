"""Paired decoded-G1 experiment. Requires b56a493d in Git, no old firmware."""
import argparse
import concurrent.futures
import csv
import math
from functools import lru_cache
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

import numpy as np
from policies import ROOT, HERE, POLICIES, planner, sub

REF = 'b56a493da29d5e0a5c67f026e3ed65b8dc15d40e'


def previous(name):
    return sp.check_output(['git', 'show', REF+':research/task0044-lookahead/'+name],
                           text=True, cwd=ROOT)


# Only the earlier input generator and host observer. No diagonal projection.
inputs = {}
source = previous('diagonal_control.py')
exec(source[source.index('def cases('):source.index('def compare(')], {'math': math}, inputs)


def fixture():
    body = previous('trace_replay.inc')
    body = sub(body, "XAXIS_STEPS_PER_MM,YAXIS_STEPS_PER_MM", "XYAXIS_STEPS_PER_MM,XYAXIS_STEPS_PER_MM")
    body = sub(body, '    unsigned limit,n,advance;', '''
    assert(std::scanf("%llu%u%u%u%u%u",&epochUs,&lateOvf,&lateStep,&lateE,&hold,&initial)==6);
    unsigned limit,n,advance;''')
    body = sub(body, 'i>=20)))', 'i>=initial)))')
    body = sub(body, 'if (paced && i>=20)', 'if (paced && i>=initial)')
    body = sub(body, 'phase=(i-20)%23', 'phase=(i-initial)%23')
    # A queue stall never shifts future due times. A scripted service
    # blackout delays the foreground only, with catch-up on return.
    body = sub(body, '    uint64_t due=0;', '    uint64_t due=0, blockedUntil=0;')
    body = sub(body, '            if (due>=elapsedCpu) {', '''
            const auto deadline=due;
            if (hold && i%67==33) blockedUntil=due+hold*16ULL;
            due=std::max(due,blockedUntil);
            if (due>=elapsedCpu) {''')
    body = sub(body, '                nextTimer1-=partial;\n            }',
               '                nextTimer1-=partial;\n            }\n            due=deadline;')
    body = sub(body, '        if (!Printer::queueGCodeCoordinates(&c)) ++omitted;', '''
        current=i;
        assert(i<1000);
        rec[i].due=due;
        rec[i].accepted=elapsedCpu;
        if (!Printer::queueGCodeCoordinates(&c)) ++omitted;''')
    body = sub(body, '                chordX+=dx;', '''
                assert(retired<n && pulses<32000 && elapsedCpu>lastEdge);
                edges[pulses++]={uint32_t(elapsedCpu-lastEdge),uint32_t(dx+2*dy),
                                  uint32_t(armedRate),uint32_t(armedPeriod)};
                lastEdge=elapsedCpu;
                chordX+=dx;''')
    body = sub(body, '        primeTimerTick();', '''
        const auto armedRate=StepExecutor::stepClocks[FOR_QUEUE].peak;
        const auto armedPeriod=StepExecutor::stepIntervalTicks;
        primeTimerTick();''')
    body = sub(body, '                    windowLength[retired%8]=length;', '''
                    rec[retired].x=chordX;
                    rec[retired].y=chordY;
                    rec[retired].duration=duration;
                    rec[retired].reverse=reverse;
                    windowLength[retired%8]=length;''')
    body = sub(body, '        std::printf("diag ', '''
        assert(lastEdge==previousTick && !omitted && pulses);
        std::fwrite(rec,sizeof(rec[0]),n,stdout);
        std::fwrite(edges,sizeof(edges[0]),pulses,stdout);
        std::printf(" %llu %llu %llu %u %u ",(unsigned long long)idleTicks,
          (unsigned long long)elapsedCpu,(unsigned long long)lastEdge,warmups,pulses);
        std::printf("diag ''')
    return body


def build(policy, dest):
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        (tmp/'research').symlink_to(ROOT/'research')
        for d in ('tests', 'Repetier'):
            (tmp/d).mkdir()
            for src in (ROOT/d).iterdir():
                dst = tmp/d/src.name
                if src.name == 'MotionPlanner.cpp':
                    body = planner(policy).replace('HAL::timeInMilliseconds()', 'supplyMillis()')
                    body = sub(body, 'namespace {\nstruct ShortRun', (HERE/'observe.inc').read_text()+
                               '\nnamespace {\nstruct ShortRun')
                    m = '    if (refill && refill<stepProfile.vMax) stepProfile.vMax=refill;'
                    body = sub(body, m, m+'''
    if (ordinaryHost) {
        auto& row=rec[current];
        row.depth=queuedEntries;
        row.vmax=stepProfile.vMax;
        row.refill=refill;
        row.motor=move.primaryAxis;
        row.e=move.delta[E_AXIS];
    }''')
                    body = sub(body, '            if (sample>31250) sample=31250;',
                               '''            if (sample>31250) sample=31250;
            rec[current].sample=sample;
            rec[current].steps=supply.steps;
            rec[current].elapsed=supply.elapsed;''')
                    dst.write_text(body)
                elif src.name == 'start-line-motion-case.inc':
                    body = src.read_text()
                    # Timer1 delay after arming. Compare A latency includes
                    # pending carry across partial services and re-anchors.
                    body = sub(body, 'nextTimer1 = uint32_t(delay);',
                               'nextTimer1 = uint32_t(delay)+(timer1Calls%17==0 ? lateStep : 0);')
                    body = sub(body, '        if (ticks < distance) {', '''
        if (lateE) {
            if (!pendingTicks) pendingTicks=distance+lateE;
            distance=pendingTicks;
            pendingTicks-=std::min(pendingTicks,ticks);
        }
        if (ticks < distance) {''')
                    body = sub(body, '        assert(fireAdvanceCompare());', '''
        assert(uint8_t(TCNT0+distance)==uint8_t(EXTRUDER_OCR+lateE));
        assert(fireAdvanceCompare(lateE));''')
                    dst.write_text(body+'\n'+fixture())
                elif src.name == 'start-line-motion.py':
                    body = src.read_text()
                    key = '    if (!std::strcmp(argv[1],"prime-motion-complete")'
                    body = sub(body, key, '    if (!std::strcmp(argv[1],"trace")) { trace(false,true); return 0; }\n'+key)
                    start = body.index('        for scenario in ("prime-motion-complete"')
                    end = body.index("''' + py[end:]", start)
                    dst.write_text(body[:start]+'''        import shutil
        shutil.copy(executable, os.environ["RFX_DEST"])
''' + body[end:])
                else:
                    dst.symlink_to(src)
        sp.run([sys.executable, '-B', tmp/'tests/start-line-motion.py'], cwd=tmp,
               env=dict(os.environ, RFX_DEST=str(dest)), check=True)


def matrix():
    from itertools import product
    old = [t for t in inputs['cases']() if t[5] and t[3]]
    extra = [(shape,.05,off,L,.375,us,0)
             for shape,us,off,L in product(('exact','abs3','tilt15'),
             (1450,1675,2000,2225,2400,2800,3200,3550,4200,5000),
             (.0005,.002,.004),(20,32,40))]
    assert len(old)==162 and len(extra)==270
    for n in (95,273,500):
        yield 'prefix','absolute',old[12],n,0,20
    # 128 ms = 125 overflows. Epoch 0 explicitly requests the ideal
    # prior host clock for the three historical controls above.
    for profile in ('absolute','jitter','irregular','burst','foreground','overflow','timer'):
        for t in old+extra:
            yield 'diag',profile,t,500,128000,20
        # Controls that keep the same primary motor long enough to sample.
        for shape,us,L in product(('angle-0','3:4','angle-90'),
                (1100,1450,1850,2225,2600,3200,3800,5000,6250),(0,20,40)):
            yield 'axis',profile,(shape,.05,0,L,.375,us,0),500,128000,20
    for us,pause,L in product((1100,1850,3200,7900,8100),(0,32000,120000),(0,20,40)):
        for start in (0,20):
            yield 'shallow','irregular',('angle-0',.05,0,L,.375,us,pause),300,128000,start
    for phase,us,shape in product((0,256,512,768),(1100,1850,2600,3800),
                                  ('angle-0','exact','tilt15')):
        yield 'phase','irregular',(shape,.05,0,20,.375,us,0),500,128000+phase,20


@lru_cache(maxsize=600)
def line(t,n):
    return inputs['line'](0,t,n)


def stimulus(case):
    group,profile,t,n,epoch,initial=case
    ovf,step,e,hold = {'overflow':(640,0,0,0), 'timer':(0,1280,8,0),
                       'foreground':(0,0,0,12000)}.get(profile,(0,0,0,0))
    mode=profile if not (ovf or step or hold) else 'irregular'
    env={k:v for k,v in os.environ.items() if not k.startswith('RFX_DIAG_')}
    env['RFX_DIAG_ARRIVALS']=mode
    return (f'{epoch} {ovf} {step} {e} {hold} {initial} '+line(t,n)).encode(),env


def decode(raw,n,p):
    c=np.frombuffer(raw,'=u4',n*14).reshape(n,14).astype('int64')
    k=int(c[:,9:11].max(axis=1).sum())
    edges=np.frombuffer(raw,'=u4',4*k,56*n).reshape(k,4).astype('int64')
    row=raw[56*n+16*k:].decode().split()
    assert row.pop(5)=='diag'
    keys='idle drained xyEnd warm pulses tag level us omitted packed grid pair empty low high dips mid fwd rev net ticks xy1min xy1max xy8min xy8max'.split()
    r=dict(zip(keys,map(int,row),strict=True))
    assert k==r['pulses'] and not r['omitted'] and r['fwd']-r['rev']==r['net']
    assert np.all(c[:,1]>=c[:,0]) and np.all(c[:,3]>0)
    assert c[:,11].sum()==r['xyEnd']==edges[:,0].sum()
    assert np.all(edges[:,3]>0) and np.all(edges[:,0]>=edges[:,3])
    assert np.all(edges[:,2]<=np.repeat(c[:,3],c[:,9:11].max(axis=1)))
    r['tail']=r['rev']-int(c[-1,12])
    assert 0<=r['tail']<=r['rev']-r['mid']
    r['uses']=int(np.count_nonzero(c[:,4]))
    r['windows']=int(np.count_nonzero(c[:,7]))
    r['q0']=int((c[:,2]==0).sum())
    r['q1']=int((c[:,2]==1).sum())
    r['q01']=r['q0']+r['q1']
    assert c[:,13].sum()==r['net']
    r['waiting']=int((c[:,1]-c[:,0]).max())
    r['spread']=100*(r['xy8max']-r['xy8min'])/(r['xy8max']+r['xy8min'])
    # Rate error against elapsed ticks of *that arm's own accepted*
    # sample, not the commanded feed or the scheduled arrival rate.
    idx=np.flatnonzero(c[:,6])
    start=idx-(16 if p=='wide' else 8)
    d=c[idx,1]-c[start,1]
    assert np.all(start>=0) and np.all(d>0)
    primary=np.maximum(c[:,9],c[:,10]).cumsum()
    assert np.array_equal(primary[idx]-primary[start],c[idx,7])
    r['short']=int((c[idx,7]<=65).sum())
    oracle=np.minimum(31250,16000000*c[idx,7]//d)
    r['samples']=len(idx)
    r['absErr']=int(abs(oracle-c[idx,6]).sum())
    r['maxErr']=int(abs(oracle-c[idx,6]).max(initial=0))
    return c,edges,r


def compare(a,b):
    ca,ea,ra=a
    cb,eb,rb=b
    assert np.array_equal(ca[:,[0,5,9,10,13]],cb[:,[0,5,9,10,13]])
    assert np.array_equal(ea[:,1],eb[:,1]) and ra['net']==rb['net']
    result={}
    def signed(key,x,y):
        delta=y-x
        result[key+'Plus']=float(delta.max(initial=0))
        result[key+'Minus']=float(delta.min(initial=0))
        ratio=100*delta[x>0]/x[x>0]
        result[key+'Up']=float(ratio.max(initial=0))
        result[key+'Down']=float(ratio.min(initial=0))
    signed('vmax',ca[:,3],cb[:,3])
    low=(ca[:,2]<=1) & (cb[:,2]<=1)
    signed('v01',ca[low,3],cb[low,3])
    for q in (0,1):
        m=(ca[:,2]==q)&(cb[:,2]==q)
        signed('v'+str(q),ca[m,3],cb[m,3])
    signed('rate',ea[:,2],eb[:,2])
    for name,predicate in [('accel',np.greater),('brake',np.less)]:
        m=predicate(np.diff(ea[:,2],prepend=0),0)
        signed(name,ea[m,2],eb[m,2])
    signed('period',ea[:,3],eb[:,3])
    signed('gap',ea[1:,0],eb[1:,0])
    x,y=ca[:,9],ca[:,10]
    for axis,length in [('path',np.hypot(x,y)),('X',x),('Y',y)]:
        mm=length/float(np.float32(152.38))
        signed(axis,16000000*mm/ca[:,11],16000000*mm/cb[:,11])
    result['speed']=100*(ra['ticks']/rb['ticks']-1)
    result['spreadDelta']=rb['spread']-ra['spread']
    result['rateDiff']=int(np.count_nonzero(ea[:,2]!=eb[:,2]))
    result['admDiff']=int(np.count_nonzero(ca[:,1]!=cb[:,1]))
    for key in ('rev','mid','tail','empty','idle','uses','samples','absErr','spread','ticks','q01','q0','q1','windows','short','warm','waiting','drained'):
        result[key+'Base']=ra[key]
    return result


def run(arg):
    directory,policies,case=arg
    group,profile,t,n,epoch,initial=case
    data,env=stimulus(case)
    out=[]
    for p in ('stock',*policies):
        try:
            raw=sp.check_output([directory/(p+'.elf'),'trace'],input=data,env=env)
            if p=='stock':
                reference=raw
                a=decode(raw,n,p)
                if group=='prefix':
                    assert (a[2]['ticks'],a[2]['windows'])==({95:4974889,273:14069583,500:25664794}[n],0)
                continue
            if group=='prefix':
                assert raw==reference
            if p in ('fast','exact'):
                assert raw==reference
                continue
            b=decode(raw,n,p)
            r=dict(group=group,arrival=profile,shape=t[0],offset=t[2],L=t[3],interval=t[5],
                   pause=t[6],n=n,epoch=epoch,initial=initial,variant=p)
            r.update(b[2])
            r.update(compare(a,b))
            out.append(r)
        except Exception as exc:
            raise RuntimeError((p,case)) from exc
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--group')
    parser.add_argument('--build',type=Path,help='reuse local host executables for diagnostics')
    parser.add_argument('--policies',nargs='+',choices=POLICIES[1:],default=POLICIES[1:])
    args=parser.parse_args()
    tree=sp.check_output(['git','rev-parse','HEAD:Repetier'],cwd=ROOT,text=True).strip()
    assert tree=='46256b1307111771cbbe15219a37e6c65ff0d18d'
    sp.run(['git','diff','--exit-code','HEAD','--','Repetier','tests'],cwd=ROOT,check=True)
    cases=[c for c in matrix() if not args.group or c[0]==args.group]
    assert cases and len(set(cases))==len(cases)
    with tempfile.TemporaryDirectory() as work, concurrent.futures.ProcessPoolExecutor(args.jobs) as pool:
        directory=args.build.resolve() if args.build else Path(work)
        if not args.build:
            pending=[pool.submit(build,p,directory/(p+'.elf')) for p in ('stock',*args.policies)]
            for f in pending:
                f.result()
        if set(args.policies)==set(POLICIES[1:]):
            from controls import arithmetic, wraps
            from witnesses import witnesses
            from contextlib import redirect_stdout
            with redirect_stdout(sys.stderr):
                arithmetic()
                wraps(directory)
                witnesses(directory)
        writer=None
        for rows in pool.map(run,((directory,args.policies,c) for c in cases),chunksize=12):
            for row in rows:
                if writer is None:
                    writer=csv.DictWriter(sys.stdout,list(row))
                    writer.writeheader()
                writer.writerow(row)
    print(len(cases),'cases passed for stock and',*args.policies,file=sys.stderr)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    main()
