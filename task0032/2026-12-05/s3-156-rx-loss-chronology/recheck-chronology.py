#!/usr/bin/env python3
"""Compare S3.156 to #1950; decompose actual tagged RX delay without double counting."""
import bisect
import json
import re
import sys
import zipfile


def subtract(start,end,children):
    """Half-open pieces of [start,end) outside sorted disjoint child spans."""
    at=start
    for a,b in children:
        if b<=at:continue
        if a>=end:break
        if at<a:yield at,min(a,end)
        at=max(at,b)
        if at>=end:return
    if at<end:yield at,end


def own_timeline(v):
    """Actual T1 boundary intervals, with nested hardware entry/body removed."""
    start,end=v['start'],v['end']
    t=v['timer1Timeline']
    spans=[(s['start'],s['end']) for s in v['services']]
    assert all(start<=a<b<=end for a,b in spans)
    assert all(a[1]<=b[0] for a,b in zip(spans,spans[1:]))
    assert t and start<=t[0][0]<=t[-1][0]<=end
    assert all(a[0]<=b[0] for a,b in zip(t,t[1:]))
    rows=[(start,t[0][0],None,0)]
    rows.extend((row[0],nxt[0],row[1],row[2]) for row,nxt in zip(t,t[1:]))
    if t[-1][0]<end:rows.append((t[-1][0],end,t[-1][1],t[-1][2]))
    result=[(a,b,pc,i) for lo,hi,pc,i in rows for a,b in subtract(lo,hi,spans) if a<b]
    assert sum(b-a for a,b,_,_ in result)==v['ownCycles']
    assert v['ownCycles']+sum(b-a for a,b in spans)==end-start
    return result


def control():
    assert list(subtract(10,30,[(5,12),(15,18),(22,26),(30,40)]))==[(12,15),(18,22),(26,30)]
    v=dict(start=0,end=20,ownCycles=12,services=[dict(start=8,end=16)],
           timer1Timeline=[[5,100,0,0,3,1],[7,102,1,0,3,1],[16,104,1,0,3,1],[20,0x3fffe,1,1,0,0]])
    assert own_timeline(v)==[(0,5,None,0),(5,7,100,0),(7,8,102,1),(16,20,104,1)]


def decode(z,board):
    dump=z.read(board+'/disassembly.txt').decode()
    labels={int(a,16):n for a,n in re.findall(r'^([0-9a-f]+) <(.*)>:$',dump,re.M)}
    addresses=sorted(labels)
    ops={int(a,16):op for a,op in re.findall(r'^\s*([0-9a-f]+):\s+(?:[0-9a-f]{2} )+\s+([.a-z][a-z0-9.]*)',dump,re.M)}
    def name(pc):
        if pc is None:return 'hardware entry'
        j=bisect.bisect_right(addresses,pc)-1
        return labels[addresses[j]] if j>=0 else 'vector table'
    return name,ops


def case_witness(case,name,ops):
    w=case['rxVectorWitness'];rx=case['actualRx'];lo,hi=w['windowCycles']
    assert lo==248432 and hi==253553
    bad=rx['fifo2Certificate']['firstFailedConstraint']
    tag=bad['requiredReadId'] if bad is not None else 14
    read,=[r for r in rx['byteReads'] if r['id']==tag]
    start,end=read['complete'],read['readComplete']
    if not lo<=start<end<=hi:
        return dict(taggedByte=tag,complete=start,readComplete=end,windowCoversDelay=False,releaseProof=False)
    spans=[];nested_returns=[];read_service=None
    def add(a,b,vector,owner,i=None,pc=None):
        a,b=max(a,start),min(b,end)
        if a<b:spans.append(dict(start=a,end=b,vector=vector,owner=owner,rawI=i,firstPc=pc,lastPc=pc))
    for v in w['vectors']:
        if v['vector']==17:
            for a,b,pc,i in own_timeline(v):add(a,b,17,name(pc),i,pc)
            for s in v['services']:
                rows=v['timer1Timeline']
                before=[r for r in rows if r[0]<s['start']]
                after=[r for r in rows if r[0]>=s['end'] and r[0]<v['end']]
                if start<s['end'] and s['start']<end:
                    def describe(r):return dict(cycle=r[0],pc=hex(r[1]),op=ops.get(r[1]),owner=name(r[1]),rawI=r[2])
                    nested_returns.append(dict(vector=s['vector'],start=s['start'],end=s['end'],
                        previousT1=describe(before[-1]) if before else None,
                        resumedT1=describe(after[0]) if after else None,linkedWork=v['linkedWork'],otherReason=v['otherReason']))
        for s in v['services']:
            if s['vector']==25 and s['byteId']==tag:
                assert read_service is None and s['start']<=end<s['end']
                read_service=s
            add(s['start'],s['end'],s['vector'],'IRQ service')
    assert read_service is not None
    spans.sort(key=lambda r:r['start']);at=start;merged=[]
    for row in spans:
        assert at<=row['start']
        if at<row['start']:
            merged.append(dict(start=at,end=row['start'],vector=0,owner='outside recorded vectors',rawI=None,firstPc=None,lastPc=None))
        if merged and merged[-1]['end']==row['start'] and all(merged[-1][k]==row[k] for k in ('vector','owner','rawI')):
            merged[-1]['end']=row['end'];merged[-1]['lastPc']=row['lastPc']
        else:merged.append(row.copy())
        at=row['end']
    if at<end:merged.append(dict(start=at,end=end,vector=0,owner='outside recorded vectors',rawI=None,firstPc=None,lastPc=None))
    totals={}
    for row in merged:
        row['cycles']=row['end']-row['start']
        v=str(row['vector']);totals[v]=totals.get(v,0)+row['cycles']
        for key in ('firstPc','lastPc'):
            if row[key] is not None:row[key]=hex(row[key])
    assert sum(totals.values())==end-start
    return dict(taggedByte=tag,complete=start,readComplete=end,windowCoversDelay=True,cycles=end-start,
                lostIds=rx['lostByteIds'],modeledDrops=w['modeledDrops'],exclusiveCyclesByVector=totals,
                chronologicalSpans=merged,nestedReturns=nested_returns,releaseProof=False)


def main():
    control()
    with zipfile.ZipFile(sys.argv[1]) as old,zipfile.ZipFile(sys.argv[2]) as new:
        def load(z,n):return json.loads(z.read(n))
        files=sorted(n for n in old.namelist() if n.endswith(('.elf','.hex','.eep','.bin')))
        assert len(files)==24 and files==sorted(n for n in new.namelist() if n.endswith(('.elf','.hex','.eep','.bin')))
        assert all(old.read(n)==new.read(n) for n in files)
        for name in ('irq-cpu.json','slow-e-overflow.json','advance-service.json'):
            assert load(old,'task0032/'+name)['boards']==load(new,'task0032/'+name)['boards']
        a,b=(load(z,'task0032/linked-advance-debt.json')['boards'] for z in (old,new))
        out={}
        for board,before in a.items():
            after=b[board];name,ops=decode(new,board);rows=[];key='jointPeripheralCases'
            assert set(before)==set(after) and all(before[k]==after[k] for k in before if k!=key)
            assert len(before[key])==len(after[key])
            for x,y in zip(before[key],after[key]):
                assert x=={k:v for k,v in y.items() if k!='rxVectorWitness'}
                if 'rxDuringAdcAndWrap' in y:
                    assert 'rxVectorWitness' in y
                    rows.append(case_witness(y,name,ops))
                else:assert 'rxVectorWitness' not in y
            assert rows and all(r==rows[0] for r in rows)
            out[board]=dict(cases=len(rows),**rows[0])
        print(json.dumps(dict(oldSha=load(old,'summary.json')['sha'],newSha=load(new,'summary.json')['sha'],identicalBinaryMembers=24,unchangedPriorReports=True,boards=out,releaseProof=False),indent=2))

if __name__=='__main__':main()
