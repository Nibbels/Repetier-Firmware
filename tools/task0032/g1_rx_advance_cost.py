"""Finite exclusive IRQ costs on paired X/E traces.
Both traces must already have passed the combined motion and RX checker.
The default uses the 6-line 75 mm/s sweep. With --count 48 or 96, supply
the corresponding g1_rx_credit_check.py captures at 60 mm/s and offset 0.
Each comparison includes exactly 3,072 non-prefix Timer1 slot invocations
plus all true Timer0 E services. The activation-only Timer1 entry and any
idle Timer1 entries are outside this metric. No independent WCET claim.
"""
from bisect import bisect_right
from collections import Counter
import argparse,hashlib,json,zlib
from pathlib import Path


def trace(path,mode,n=6):
    data=path.read_bytes()
    doc=json.loads(zlib.decompress(data))
    row,=doc['rows']
    assert doc['advance']==mode and row['status']=='completed'
    w=doc['work']
    assert w['count']==n and w['moves']==[[3072//n,0,384//n]]*n and w['powered']
    if n==6:
        assert doc['board']=='RF2000' and w['feed']==75
    else:
        assert n in (48,96) and w['feed']==60 and w['start']==65536 and w['finishMs']==940
        assert doc['board']==row['board'] in ('RF1000','RF2000','RF2000v2','RF2000-X44')
        assert doc['kind']==f'credit-{n}' and doc['credit']==127 and not doc['releaseProof']
    assert w['advanceMs']==(20 if mode=='on' else 0)
    records=row['newGenerationEnergyBoundaries']['records']
    slots=[v for v in records if v['consumedSlots']]
    per=3072//n
    assert len(slots)==3072 and [v['consumedGeneration'] for v in slots]==[1+(i//per) for i in range(3072)]
    assert all(v['consumedSlots']==1 and v['before']['profile']['remaining']==per-i%per for i,v in enumerate(slots))
    full=[v for v in row['irqSpans'] if v['vector']==17]
    starts=[v['start'] for v in full]
    stops={v['start']:v['end'] for v in full}
    assert sorted(set(starts))==starts and all(not v['nested'] for v in full)
    nested=Counter()
    for v in row['irqSpans']:
        if not v['nested']:continue
        parent=starts[bisect_right(starts,v['start'])-1]
        assert parent<v['start']<v['end']<stops[parent]
        nested[parent]+=v['end']-v['start']
    assert all(stops[v['start']]==v['end'] for v in slots)
    cpu=[v['end']-v['start']-nested[v['start']] for v in slots]
    assert min(cpu)>0
    e=row['extrusion']
    assert e['finalLead']==e['finalPending']==0
    assert e['signedPhysicalSteps']==sum(v['sign'] for v in e['pulses'])==384
    spans=[v for v in row['irqSpans'] if v['vector']==21]
    assert [(v['start'],v['end']) for v in spans]==[(v['start'],v['end']) for v in e['timer0']]
    setters={v['start']:v['setters'] for v in e['timer1']}
    slot_setters=[setters[v['start']] for v in slots]
    assert all(len(s)==int(mode=='on') for s in slot_setters)
    updates=[s[0] for s in slot_setters if s]
    changes=dict(unchanged=sum(old==new for old,_,new in updates),
                 increasing=sum(old<new for old,_,new in updates),
                 decreasing=sum(old>new for old,_,new in updates))
    assert sum(changes.values())==len(updates)
    timer0=sum(v['end']-v['start'] for v in spans)
    result=dict(captureSha256=hashlib.sha256(data).hexdigest(),
        slotSetters=changes,timer1Slots=len(cpu),timer1Own=sum(cpu),minSlotCpu=min(cpu),meanSlotCpu=sum(cpu)/len(cpu),
        maxSlotCpu=max(cpu),eServices=len(spans),timer0EOwn=timer0,
        forward=sum(v['sign']==1 for v in e['pulses']),reverse=sum(v['sign']==-1 for v in e['pulses']),
        combined=sum(cpu)+timer0,totalElapsed=row['elapsedCycles'])
    spec=dict(sha=doc['testedMerge'],archive=doc['archiveSha256'],elf=doc['elf'],
        inputSha256=row['inputFrameSha256'],work={k:v for k,v in w.items() if k!='advanceMs'})
    if n != 6:
        spec['board']=doc['board']
    return result,spec

def main():
    if not __debug__:raise RuntimeError('Assertions required')
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--on',type=Path,required=True)
    arg.add_argument('--off',type=Path,required=True)
    arg.add_argument('--count',type=int,choices=(6,48,96),default=6)
    args=arg.parse_args()
    on,spec=trace(args.on,'on',args.count)
    off,control=trace(args.off,'off',args.count)
    assert spec==control
    changes={k:on[k]-off[k] for k in ('timer1Own','meanSlotCpu','timer0EOwn','eServices','combined')}
    print(json.dumps(dict(**spec,on=on,off=off,delta=changes,releaseProof=False),indent=2))

if __name__=='__main__':main()
