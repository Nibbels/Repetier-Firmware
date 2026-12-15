"""Optional admission trace for selected paired host cases. Run after compare.py.
Only the host fixture gains observation printfs, in memory. Assert exact output metrics.
"""
import contextlib, pathlib, sys, os, subprocess, json, tempfile
from pathlib import Path
from compare import ROOT, HERE, FIELDS, MODELS
paths=[('mixed/stock1850/13/15',1850,1000,0,13,15),('mixed/stock4100/5/30',4100,1000,0,5,30),
       ('mixed/burst32/20/25',1100,256,32000,20,25),('mixed/9000/13/50',9000,1000,0,13,50)]
def observe(m):
    sys.path.insert(0,str(ROOT/m/HERE))
    import mixed_refill as mix
    f=ROOT/m/HERE/'trace_replay.inc'
    orig=Path.read_text
    def instrument(path,*args,**kwargs):
        text=orig(path,*args,**kwargs)
        if path!=f:return text
        line='        while (ring.count()==MoveQueue::capacity) tick();'
        assert text.count(line)==1
        text=text.replace(line,'''        const unsigned queuedAtDue=ring.count();
        const uint64_t beforeWait=elapsedCpu;
'''+line+'''
        const unsigned beforePublish=ring.count();
        const unsigned prior=supply.last, rate=supply.rate, count=supply.count;
''')
        line='        assert(calls==timer1Calls);'
        assert text.count(line)==1
        return text.replace(line,line+'''
        std::printf("obs %u %u %u %u %u %u %u %u %u %u %u\\n",
             i+1,queuedAtDue,unsigned(elapsedCpu-beforeWait),beforePublish,
             unsigned(clockMs),unsigned(clockMs-prior),count,rate,
             unsigned(supply.count),unsigned(supply.rate),unsigned(supply.elapsed));''')
    Path.read_text=instrument
    try:
        cases=[f'1 1000 0 20 10 10 0 {us} {burst} {pause} {mix.path(p,l)[1]}\n' for k,us,burst,pause,p,l in paths]
        output=mix.replay((),capacity=40,schedules=cases)
    finally:
        Path.read_text=orig
    expected=json.loads((ROOT/(m+'-40.json')).read_text())['data']
    observed={};buf=[]
    for s in output.splitlines():
        if s.startswith('obs '):
            buf.append(list(map(int,s.split()[1:])))
        elif s.startswith('pace '):
            key=paths[len(observed)][0]
            assert dict(zip(FIELDS,map(int,s.split()[1:])))==expected[key]
            assert [r[0] for r in buf]==list(range(1,1001))
            observed[key]=buf
            buf=[]
    assert not buf and len(observed)==len(paths)
    print(json.dumps(observed))
def collect():
    pair=[json.loads(subprocess.check_output([sys.executable,'-B',__file__,m],text=True)) for m in MODELS]
    record={'fields':['line','queuedAtDue','waitTicks','queuedBeforePublish','clockMs','sinceLastRecordMs','countBefore','rateBefore','countAfter','rateAfter','elapsedAfter'],
            'originalMetricsMatch':True,'firstDivergence':{}}
    for k,*_ in paths:
        a,b=[d[k] for d in pair]
        idx=next(i for i in range(len(a)) if a[i]!=b[i])
        assert a[idx][:8]==b[idx][:8] and 8<a[idx][5]<=16
        record['firstDivergence'][k]=[a[idx],b[idx]]
        print(k,a[idx],b[idx])
    (ROOT/'admission.json').write_text(json.dumps(record,indent=2)+'\n')
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)>1:observe(sys.argv[1])
    else:collect()
