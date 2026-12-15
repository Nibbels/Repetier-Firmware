"""Summarize already captured pairs. No compilation or replay."""
from pathlib import Path
import os,json,hashlib
root=Path(__file__).resolve().parent
os.chdir(root)
def load(path): return json.loads(Path(path).read_text())
def h(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
a,b={},{}
inputs={}
for c in [40,24,32]:
    x,y=[load('ms%d-%d.json'%(m,c)) for m in [8,16]]
    assert x['inputSHA256']==y['inputSHA256']
    assert x['data'].keys()==y['data'].keys()
    assert x['status']==y['status'] and set(x['status'].values())=={'passed'}
    assert not set(x['data']).intersection(a)
    a.update(x['data']);b.update(y['data'])
    inputs[c]={'inputSHA256':x['inputSHA256'],'pairs':len(x['data']),'stock':x['status']}
assert len(a)==468
for key,x in a.items():
    y=b[key]
    assert all(x[f]==y[f] for f in ('capacity','L','us','burst','pause','samples','X','E'))
    for z in [x,y]:
        assert z['E']==z['forward']-z['reverse'] and z['samples']==6096
def overview(keys):
    return [len(keys),sum(a[k]!=b[k] for k in keys)]+[sum(b[k][f]>a[k][f] for k in keys) for f in ('retire','valleys','stops','empty','reverse','variation')]
def pair(k):
    return [[d[k][f] for f in ('low','high','variation','valleys','stops','empty','reverse','retire')] for d in (a,b)]
fixed=[k for k in a if k.startswith('fixed/') and k.endswith('/20')]
examples=['mixed/stock1850/13/15','mixed/stock4100/5/30','mixed/stock1850/8/25','mixed/9000/13/50',
          'mixed/16001/13/50','mixed/burst32/20/25','mixed/alt7_9/13/20','mixed/every8_16/13/20']
longest=max(a,key=lambda k:b[k]['retire']/a[k]['retire'])
stats={'all':overview(a),'stockFixed':overview([k for k in a if k.startswith('stock/')]),
       'stockMixed':overview([k for k in a if k.startswith('mixed/stock')])}
for k in fixed:
    name=k.split('/')[1]
    stats['mixed/'+name]=overview([j for j in a if j.startswith('mixed/'+name+'/')])
summary={
 'conditions':'Host only. No AVR timing, parser, UART, ISR load or DMS. 1000 G1, 20 staged. Interval after successful admission. Full queue may delay the next admission.',
 'change':'Repetier/MotionPlanner.cpp ShortRun::continues <=8 vs <=16 ms. Separate source trees differ only by this literal.',
 'raw':'ms{8,16}-{24,32,40}.json; inputSHA256 covers the ordered schedule, including every coordinate.',
 'snapshots':load('hashes.json'),'inputs':inputs,'allEndpointsAndEConserved':True,
 'extraCases':'60 mm/s, capacity 40. 0.05 mm normally. mixed/<timing>/<period>/<length in 0.01 mm>, L20. fixed/<timing>/<L>, L0 and L20. Stock cases follow the upstream suites.',
 'timing':'Numbers in us. alt7_9 and alt15_17 alternate ms. every8_N uses 6 ms and N ms every eighth interval. burst32 and drain120 use 1100 us plus 32/120 ms after admissions 256,512,768.',
 'counts':['pairs','changed','longer','moreValleys','moreZeroRates','moreIntermediateEmpties','moreReverseE','higherVariation'],
 'groups':stats,
 'rows':'[8ms,16ms] per case. Low, high, summed variation, valleys and zero-rate counts on 6096 X rises at 5..45 mm. Intermediate empties, E reversals and retirement ticks over the whole run.',
 'columns':['lowStepsPerS','highStepsPerS','variationStepsPerS','valleys','zeroRates','intermediateEmpties','reverseE','retireTicks16MHz'],
 'sample':{k:pair(k) for k in fixed+examples},
 'largestTimeIncrease':{'case':longest,'percent':round(100*(b[longest]['retire']/a[longest]['retire']-1),4)},
 'releaseProof':False,
}
Path('summary.json').write_text(json.dumps(summary,separators=(',',':'))+'\n')
print(summary['largestTimeIncrease'],stats['all'],stats['stockFixed'],stats['stockMixed'])
print('summary.json',Path('summary.json').stat().st_size,h('summary.json'))
