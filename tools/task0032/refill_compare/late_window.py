"""Host-only expiry experiments. First run run.py on the frozen PR 288 source.
Copy this script into the resulting scratch directory and run with python3 -B.
The ms8, ms16 and shallow inputs and summaries must stay immutable. No serial
or interrupt simulation. Rates, clock and physical steps are the host model.
"""
from pathlib import Path
import json,shutil,subprocess,sys
import compare as base
import shallow
from compare import ROOT,HERE,FIELDS,h

MODELS=('last_interval','keep_rate')

def setup(model):
    original=ROOT/'ms8'
    source=(original/base.MOTION).read_text()
    assert h(source.encode())=='b7fb442fc6f4b2cfa3fd29ac7fcf211cf5811f32775b46ea51b13f5b033b4be8'
    # Both use the old 8 ms planning check and forbid the extension on an axis change
    # or in a deep queue. Neither extends a window with fewer than seven intervals.
    if model=='last_interval':
        before='if (!supply.continues(motor,n,now)) {'
        after="""const bool finishWindow=supply.count==8 && supply.rate &&
        queued<MoveQueue::capacity-8 && supply.axis==motor && uint32_t(now-supply.last)<=16;
    if (!finishWindow && !supply.continues(motor,n,now)) {"""
    else:
        assert model=='keep_rate'
        before='supply.rate=supply.steps=supply.elapsed=0;'
        after="""if (supply.count!=8 || queued>=MoveQueue::capacity-8 ||
            supply.axis!=motor || uint32_t(now-supply.last)>16)
            supply.rate=0;
        supply.steps=supply.elapsed=0;"""
    assert source.count(before)==1
    revised=source.replace(before,after)
    if model=='last_interval':
        revised=revised.replace('elapsed <=64 ms.', 'elapsed <=72 ms.')
    name=model
    model=ROOT/name
    if not model.exists():
        shutil.copytree(original,model)
        (model/base.MOTION).write_text(revised)
    def manifest(p):
        return {str(f.relative_to(p)):base.h(f.read_bytes()) for f in sorted(p.rglob('*')) if f.is_file()}
    a,b=manifest(original),manifest(model)
    assert list(a)==list(b) and [k for k in a if a[k]!=b[k]]==[base.MOTION]
    assert b[base.MOTION]==base.h(revised.encode())
    print(name,b[base.MOTION],flush=True)

def score(model):
    reference,trial={},{}
    for cap in (40,24,32):
        a,b=[json.loads((ROOT/f'{m}-{cap}.json').read_bytes()) for m in ['ms8',model]]
        assert a['inputSHA256']==b['inputSHA256'] and a['data'].keys()==b['data'].keys()
        assert a['status']==b['status'] and set(a['status'].values())=={'passed'}
        assert not reference.keys() & a['data'].keys()
        reference.update(a['data'])
        trial.update(b['data'])
    assert len(trial)==len(reference)==468
    for k,a in reference.items():
        b=trial[k]
        assert all(a[f]==b[f] for f in ('capacity','L','us','burst','pause','samples','X','E'))
        assert a['E']==a['forward']-a['reverse']==b['forward']-b['reverse']
    changed=[k for k in reference if reference[k]!=trial[k]]
    print('changed, including stock',len(changed),sum(k.startswith('stock/') for k in changed))
    for f in ('retire','valleys','stops','empty','reverse','variation','idle'):
        diffs=[(trial[k][f]-reference[k][f],k) for k in changed]
        if diffs:
            print(f,'decrease',sum(d<0 for d,_ in diffs),'increase',sum(d>0 for d,_ in diffs),'min',min(diffs),'max',max(diffs))
    slower=[(100*(trial[k]['retire']/reference[k]['retire']-1),k) for k in changed]
    if slower:print('time percent',min(slower),max(slower))

def cases():
    for dx,feed in ((24,75),(16,60)):
        line=' '.join(f'{(1524+i*dx)/152.38:.8f} 10 {i*dx/2048} {feed*60}' for i in range(1,1001))
        for us in (3500,4750,6000):
            for delay in (9000,11000,16000,17000):
                for burst in range(25,33):
                    yield (dx,us,delay,burst), f'1 1000 0 20 10 10 0 {us} {burst} {delay-us} {line}\n'

def run(model):
    sys.path.insert(0,str(ROOT/model/HERE))
    import refill_replay as ref
    target=ROOT/model/HERE/'trace_replay.inc'
    orig=Path.read_text
    def instrument(path,*args,**kwargs):
        src=orig(path,*args,**kwargs)
        if path!=target:return src
        pre='        const unsigned calls=timer1Calls;'
        post='        assert(calls==timer1Calls);'
        assert src.count(pre)==src.count(post)==1
        return src.replace(pre,pre+"""
        const unsigned priorCount=supply.count, priorRate=supply.rate;
        const unsigned gap=uint32_t(clockMs-supply.last), priorAxis=supply.axis;
        const unsigned priorElapsed=supply.elapsed, priorSteps=supply.steps;""").replace(post,post+"""
        if (priorCount==8 && priorRate && priorAxis==X_AXIS && gap>8 && gap<=16 &&
            ring.count() && ring.count()<MoveQueue::capacity-8)
           std::printf("late %u %u %u %u %u %u %u %u\\n", i+1, gap, priorRate, priorElapsed,
                 priorSteps, unsigned(supply.count), unsigned(supply.rate), unsigned(ring.count()));""")
    keys,inputs=zip(*cases())
    Path.read_text=instrument
    try:out=ref.replay((),capacity=40,schedules=inputs)
    finally:Path.read_text=orig
    rows=[];obs=[]
    for line in out.splitlines():
        if line.startswith('late '):obs.append(list(map(int,line.split()[1:])))
        if not line.startswith('pace '):continue
        row=dict(zip(FIELDS,map(int,line.split()[1:]),strict=True))
        dx,us,delay,burst=keys[len(rows)]
        assert row['capacity']==40 and row['L']==20 and row['samples']==6096
        assert (row['us'],row['burst'],row['pause'])==(us,burst,delay-us)
        assert row['X']==1000*dx and row['E']==row['forward']-row['reverse']==125*dx
        for i,gap,rate,elapsed,steps,count,new,q in obs:
            assert steps==7*dx and count==1 and 0<q<32
            sample=8*dx*1000//(elapsed+gap)
            assert new==(rate+int((sample-rate)/4) if model==MODELS[0] else rate if model==MODELS[1] else 0)
        rows.append((row,obs))
        obs=[]
    assert not obs and len(rows)==len(inputs)==192
    print(json.dumps([h(''.join(inputs).encode()),rows]))

def replay(model):
    return json.loads(subprocess.check_output([sys.executable,'-B',__file__,'targeted',model],text=True))

def compare_cases(reference,model):
    (ha,old),(hb,new)=reference,replay(model)
    assert ha==hb=='37d5d802f6d2e11c269b76fd6b510b119f250809bb34e0d7cd1429bc8f1e6866'
    diffs=[]
    for (key,_),(a,olda),(b,newa) in zip(cases(),old,new,strict=True):
        assert bool(olda)==bool(newa)
        if olda:
            assert olda[0][:6]==newa[0][:6] and olda[0][7]==newa[0][7]
        else:
            assert a==b
        if a!=b:diffs.append((key,a,b))
    print(ha,'affected inputs',sum(bool(obs) for _,obs in old),'changed output',len(diffs))
    assert sum(bool(obs) for _,obs in old)==18 and diffs
    for f in ('retire','valleys','stops','empty','reverse','variation','idle'):
        work=[(b[f]-a[f],k,a[f],b[f]) for k,a,b in diffs]
        print(f,sum(d<0 for d,*_ in work),sum(d>0 for d,*_ in work),min(work),max(work))
    pct=[(round(100*(b['retire']/a['retire']-1),3),k) for k,a,b in diffs]
    print('retire %',min(pct),max(pct))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    if sys.argv[1:2]==['worker']:
        base.worker(sys.argv[2],int(sys.argv[3]))
    elif sys.argv[1:2]==['targeted']:
        run(sys.argv[2])
    else:
        saved=shallow.baseline()
        reference=replay('ms8')
        for model in MODELS:
            setup(model)
            for cap in (40,24,32):
                subprocess.run([sys.executable,'-B',__file__,'worker',model,str(cap)],check=True)
            score(model)
            compare_cases(reference,model)
            assert shallow.baseline()==saved
