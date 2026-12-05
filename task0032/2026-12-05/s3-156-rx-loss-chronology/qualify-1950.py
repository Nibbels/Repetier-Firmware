#!/usr/bin/env python3
"""Exact-image comparison and finite UART/ADC replay disposition."""
import hashlib,json,sys,zipfile
from pathlib import Path

oldpath,newpath=map(Path,sys.argv[1:3])
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
with zipfile.ZipFile(oldpath) as old,zipfile.ZipFile(newpath) as new:
    def load(z,n):return json.loads(z.read(n))
    prev,cur=(load(z,'summary.json') for z in (old,new))
    assert prev['sha']=='081c0422d16bba5119c3ca2b09a934d7e8b7cd8a'
    assert cur['sha']=='69cfd0908e7cef870f4c5d36960b38db72ad66d6'
    assert not prev['failures'] and not cur['failures']
    binaries=sorted(n for n in old.namelist() if n.endswith(('.elf','.hex','.eep','.bin')))
    assert len(binaries)==24 and binaries==sorted(n for n in new.namelist() if n.endswith(('.elf','.hex','.eep','.bin')))
    assert all(old.read(n)==new.read(n) for n in binaries)
    for name in ('irq-cpu.json','slow-e-overflow.json','advance-service.json'):
        assert load(old,'task0032/'+name)['boards']==load(new,'task0032/'+name)['boards']
    a,b=(load(z,'task0032/linked-advance-debt.json')['boards'] for z in (old,new))
    boards={}
    for board,before in a.items():
        after=b[board];key='jointPeripheralCases'
        assert set(before)==set(after)
        assert all(before[k]==after[k] for k in before if k!=key)
        assert before[key]==after[key][:len(before[key])]
        rows=[]
        for case in after[key][len(before[key]):]:
            rx=case['actualRx'];o=case['rxDuringAdcAndWrap'];f=rx['fifo2Certificate']
            assert rx['offeredFrames']==96==rx['udrReads']+len(rx['lostByteIds'])
            assert o['adcHighReadCycle']<=o['timer3ClearCycle']<o['pwmEnd']
            r=dict(read=rx['udrReads'],lost=rx['lostByteIds'],lossFlags=rx['firmwareLossFlags'],
                maximumCompletionToUdrCycles=rx['maximumFrameCompleteToUdrCycles'],
                minimumPairSlackCycles=f['minimumObservedPairSlackCycles'],fifo2=f['sufficient'],
                actualBatchAndWrap=o,firstFailedConstraint=f['firstFailedConstraint'])
            if rx['lostByteIds']:
                failure=f['firstFailedConstraint'];bad=failure['requiredReadId']
                read,=[v for v in rx['byteReads'] if v['id']==bad]
                r['delayedByte']=read
                r['pwmIntersectingDelayedByte']=[v for v in case['actualPeripherals']['actualPwmServices']
                    if v['start']<read['readComplete'] and v['end']>read['complete']]
                assert read['readComplete']<o['pwmStart']
                assert rx['firmwareLossFlags']&8
            rows.append(r)
        assert rows and all(row==rows[0] for row in rows)
        boards[board]=dict(oldPeripheralCases=len(before[key]),newPeripheralCases=len(rows),**rows[0])
    result=dict(oldSha=prev['sha'],newSha=cur['sha'],oldArtifactSha256=digest(oldpath),newArtifactSha256=digest(newpath),
        identicalBinaryMembers=len(binaries),identicalPriorBoardReports=True,boards=boards,releaseProof=False)
    print(json.dumps(result,indent=2))
