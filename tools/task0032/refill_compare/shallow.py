"""Third host-only comparison. Run python3 -B shallow.py after compare.py.
Reuse immutable ms8/ms16 results. Re-run only the depth-gated candidate.
"""
import json,shutil,subprocess,sys
from pathlib import Path
import compare as base

ROOT=base.ROOT
MODEL='shallow'
def load(path): return json.loads((ROOT/path).read_text())
def baseline():
    names=['hashes.json','summary.json','compare.py','summary.py']
    names += [f'{m}-{c}.json' for m in base.MODELS for c in (40,24,32)]
    names += [f for f in ('observe.py','admission.json') if (ROOT/f).exists()]
    assert base.snapshot()==load('hashes.json')
    return {f:base.h((ROOT/f).read_bytes()) for f in names}
def setup():
    tree=ROOT/MODEL
    src=ROOT/'ms8'
    before=(src/base.MOTION).read_text()
    edits=[
        ('uint32_t n, uint32_t now) const {','uint32_t n, uint32_t now, uint8_t queued) const {'),
        ('uint32_t(now-last)<=8;', 'uint32_t(now-last)<=(queued>=MoveQueue::capacity-8 ? 8U : 16U);'),
        ('supply.continues(motor,n,now)', 'supply.continues(motor,n,now,queued)'),
        ('elapsed <=64 ms.', 'elapsed <=128 ms.'),
        ('supply.continues(move.primaryAxis,primarySteps,HAL::timeInMilliseconds())',
         'supply.continues(move.primaryAxis,primarySteps,HAL::timeInMilliseconds(),queuedEntries)')]
    after=before
    for old,new in edits:
        assert after.count(old)==1
        after=after.replace(old,new)
    if not tree.exists():
        shutil.copytree(src,tree)
        (tree/base.MOTION).write_text(after)
    assert (tree/base.MOTION).read_text()==after
    def manifest(p):
        return {str(f.relative_to(p)):base.h(f.read_bytes()) for f in sorted(p.rglob('*')) if f.is_file()}
    a,b=manifest(src),manifest(tree)
    assert list(a)==list(b) and [k for k in a if a[k]!=b[k]]==[base.MOTION]
    return dict(planner=b[base.MOTION],allSources=base.h(json.dumps(b,sort_keys=True).encode()))
def report():
    outputs=[{} for _ in range(3)]
    inputs={}
    for c in (40,24,32):
        group=[load(f'{m}-{c}.json') for m in (*base.MODELS,MODEL)]
        first=group[0]
        for output,part in zip(outputs,group):
            assert part['inputSHA256']==first['inputSHA256']
            assert part['data'].keys()==first['data'].keys()
            assert part['status']==first['status'] and set(part['status'].values())=={'passed'}
            assert not output.keys() & part['data'].keys()
            output.update(part['data'])
        inputs[c]=dict(pairs=len(first['data']),inputSHA256=first['inputSHA256'],stock=first['status'])
    a,b,d=outputs
    assert len(a)==468
    for key in a:
        for alt in (b,d):
            assert all(a[key][f]==alt[key][f] for f in ('capacity','L','us','burst','pause','samples','X','E'))
            assert alt[key]['E']==alt[key]['forward']-alt[key]['reverse']
    def scores(keys):
        return [len(keys),sum(a[k]!=d[k] for k in keys),sum(b[k]==d[k] for k in keys)]+[
            sum(d[k][f]>a[k][f] for k in keys) for f in ('retire','valleys','stops','empty','reverse','variation')]
    stats={'all':scores(a),'stockFixed':scores([k for k in a if k.startswith('stock/')]),
           'stockMixed':scores([k for k in a if k.startswith('mixed/stock')])}
    for name,*_ in base.CASES:
        stats['mixed/'+name]=scores([k for k in a if k.startswith('mixed/'+name+'/')])
    fields=['low','high','variation','valleys','stops','empty','reverse','retire']
    ex={k:[[o[k][f] for f in fields] for o in outputs] for k in load('summary.json')['sample']}
    worst=max(a,key=lambda k:d[k]['retire']/a[k]['retire'])
    out=dict(conditions='Identical host inputs and conventions to summary.json. Capacity 40, plus 24 and 32 controls. ShortRun::continues at prepare and record uses 16 ms only below capacity-8, else 8 ms.',
       releaseProof=False,model=setup(),inputs=inputs,
       counts=['pairs','changedVs8','identicalTo16','longerVs8','moreValleys','moreZeroRates','moreIntermediateEmpties','moreReverseE','higherVariation'],
       groups=stats,stockMixedChangedVs8=[k for k in a if k.startswith('mixed/stock') and a[k]!=d[k]],
       casesWithAddedZeroRates=[k for k in a if d[k]['stops']>a[k]['stops']],
       casesWithAddedReverseE=[k for k in a if d[k]['reverse']>a[k]['reverse']],
       slowestVs8={'case':worst,'percent':round(100*(d[worst]['retire']/a[worst]['retire']-1),4)},
       order=['8ms','16ms','16msBelowReserve'],columns=fields,sample=ex)
    (ROOT/'shallow-summary.json').write_text(json.dumps(out,separators=(',',':'))+'\n')
    print(stats['all'],stats['stockFixed'],stats['stockMixed'],out['slowestVs8'])
    for k in ['mixed/9000/13/50','mixed/stock1850/13/15','mixed/burst32/20/25']:
        print(k,ex[k])
def run():
    old=baseline()
    setup()
    for c in (40,24,32):
        subprocess.run([sys.executable,'-B',__file__,'worker',str(c)],check=True)
    report()
    assert baseline()==old
    print('Original sources and results unchanged.')
if __name__=='__main__':
    assert __debug__
    if sys.argv[1:2]==['worker']: base.worker(MODEL,int(sys.argv[2]))
    elif sys.argv[1:2]==['report']: report()
    else: run()
