"""Compare verified 75 mm/s long captures against the same physical time.

Run g1_rx_full_period.py (or --verify-only) for both captures first. No
costs are assigned to a loss prefix whose IRQ intervals were not retained.
"""
import argparse
from bisect import bisect_left
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import zlib


MS=16_000
DUE=4096*391*39+64


def load(path,mode):
    raw=path.read_bytes()
    receipt=json.loads(path.with_suffix('.json').read_text())
    assert hashlib.sha256(raw).hexdigest()==receipt['checked']['captureSha256']
    doc=json.loads(zlib.decompress(raw))
    r,=doc['rows']
    assert doc['board']=='RF2000' and doc['advance']==mode and r['status']==receipt['checked']['status']
    w=doc['work']
    assert w['moves']==[[512,0,64]]*6 and w['powered'] and w['feed']==75
    assert w['advanceMs']==(20 if mode=='on' else 0)
    if r['status']=='rx-loss':
        p=r['loss']
        x=p['xyzEdges']
        e=p['pulses']
        rx=p['reads']
        committed=p['consumed']
        activations=p['activations']
    else:
        assert r['status']=='completed'
        x=r['actualPlanner']['physicalXYZEdges']
        e=r['extrusion']['pulses']
        rx=r['actualRx']['byteReads']
        committed=r['actualForeground']['rxCommittedReads']
        activations=r['actualPlanner']['activations']
    anchors=[dict(generation=v['generation'],at=v['cycle'],entry=v['startRate'],exit=v['endRate'])
             for v in activations]
    reads=[v['readComplete'] for v in rx]
    freed=[v['cycle'] for v in committed]
    levels=[i+1-bisect_left(freed,t) for i,t in enumerate(reads)]
    hi=levels.index(max(levels))
    lo=max(i for i in range(hi+1) if levels[i]==1)
    if r['status']=='rx-loss':
        assert max(levels)==256 and hi==len(levels)-1
    else:
        assert max(levels)==receipt['full']['peak']<=255
    return dict(raw=r,wire=[(v['start'],v['value']) for v in rx],
        start=reads[lo],end=reads[hi]+1,anchors=anchors,reads=reads,freed=freed,
        x=[v['cycle'] for v in x if v['generation']>0 and v['axis']=='X' and v['value']],
        e=[v['cycle'] for v in e],sha=receipt['checked']['captureSha256']),dict(
        archive=doc['archiveSha256'],sha=doc['testedMerge'],elf=doc['elf'],
        work={k:v for k,v in w.items() if k!='advanceMs'})


def interval(row,start,end,attribute_window):
    report=dict(start=start,endExclusive=end,cycles=end-start)
    for k in ('reads','freed','x','e'):
        series=row[k]
        i=bisect_left(series,start)
        j=bisect_left(series,end)
        report[k]=j-i
        if k=='freed':
            report['lastGap']=end-1-series[j-1]
            report['maxGap']=max(b-a for a,b in zip([start]+series[i:j],series[i:j]+[end-1]))
    report['backlogAtStart']=bisect_left(row['reads'],start)-bisect_left(row['freed'],start)
    report['backlogAtEnd']=report['backlogAtStart']+report['reads']-report['freed']
    r=row['raw']
    if r['status']=='completed':
        irq=Counter()
        for v in r['irqSpans']:
            dt=max(0,min(end,v['end'])-max(start,v['start']))
            if not dt: continue
            irq[v['vector']]+=dt
            if v['nested']:
                assert v['vector']!=17
                irq[17]-=dt
        report['costs']=costs=attribute_window(r['actualForeground'],r['actualCommands'],r['irqSpans'],start,end)['exclusiveObservedCycles']
        assert sum(costs.values())==end-start and min(irq.values(),default=0)>=0
        assert sum(irq.values())==costs.get('irq',0)
        report['irqOwnCycles']=dict(irq)
    return report


def main():
    if not __debug__: raise RuntimeError('Assertions required')
    arg=argparse.ArgumentParser(description=__doc__)
    for k in ('on','off','meter'):
        arg.add_argument('--'+k,type=Path,required=True)
    args=arg.parse_args()
    sys.path.insert(0,str(args.meter/'tools/task0032'))
    from g1_ratio_matrix import SHA,DIGEST
    from g1_stream_linked import attribute_window
    on,spec=load(args.on,'on')
    off,control=load(args.off,'off')
    assert spec==control and spec['sha']==SHA and spec['archive']==DIGEST
    n=min(len(on['wire']),len(off['wire']))
    assert on['wire'][:n]==off['wire'][:n]
    out=dict(sha=SHA,digest=DIGEST,elf=spec['elf'],sameInputBytes=n,releaseProof=False)
    for key,row in [('on',on),('off',off)]:
        critical=interval(row,row['start'],row['end'],attribute_window)
        assert not critical['backlogAtStart']
        result=out[key]=dict(capture=row['sha'],status=row['raw']['status'],critical=critical,
                            activations=row['anchors'])
        if row['raw']['status']=='completed':
            result['lookahead']=[v['lookahead']['outcome'] for v in row['raw']['actualPlanner']['completedCalls'] if 'lookahead' in v]
            result['atOnPeak']=interval(row,on['start'],on['end'],attribute_window)
            result['collision']=interval(row,DUE-5*MS,DUE+5*MS,attribute_window)
    print(json.dumps(out,indent=2))


if __name__=='__main__':main()
