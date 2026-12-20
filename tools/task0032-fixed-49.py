"""Replay the RF2000 singleton at its original line-49 timestamp.

This observes a held step and its subsequent explicit serial drain.
It is not a proof of general liveness. Preserve separate exact outcomes
for the four post-Z candidates. An ACK is only admission evidence.
"""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import g1_stream_linked as stream
import held_reverse as hr
import late_frontier as lf
from warmup_observer import observe_warmups

source=Path(__file__).with_name('task0032-v2-49.py')
assert sha256(source.read_bytes()).hexdigest()=='82e4c43dc717441e852a8b3d4180684e91cec747c210c66c0829609e661a5051'
spec=importlib.util.spec_from_file_location('control49',source)
control=importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)

# UDR(49), previous retirement, publish 49, last lead, retire 49,
# align, rise, ACK received, drain confirmation and whole FIFO margin.
CASES={
    'post': (6684529,6632946,6732284,7640214,7640342,8011537,8014357,8014400,8045418,498),
    'unit': (6684486,6583967,6730965,7638634,7638762,8018701,8021650,8021632,8050091,573),
    'simple': (6684486,6620242,6735267,7645322,7645450,8014477,8017425,8018048,8048767,477),
    'fast': (6684490,6583961,6730922,7638645,7638773,8018702,8021505,8021568,8049946,642),
}


def check(evidence,archive,variant,mode):
    sha,digest=os.environ['TARGET_SHA'],os.environ['ZIP_SHA']
    assert sha256(archive.read_bytes()).hexdigest()==digest
    board,n,at=control.KEY
    assert (board,n,at)==('RF2000',48,6684453)
    assert variant in CASES or variant == 'matched'
    with ZipFile(archive) as z:
        for path in ('summary.json','task0032/irq-cpu.json','task0032/linked-transport.json',
                     board+'/symbols.txt',board+'/disassembly.txt'):
            assert (evidence/path).read_bytes()==z.read(path)
    mod,img,summary,irq,transport,_=stream.load_inputs(evidence,archive,board)
    assert summary['sha']==sha and irq['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
    assert irq['17']['pendingAdvanceGate']['idleCorrectionReturnGate']
    assert transport['rx'] and all(x['first_read']==[33] and x['reads']==1 for x in transport['rx'])
    name='late-frontier'

    def validate(row,key):
        assert key==control.KEY
        p,e,h,c=[row[k] for k in ('actualPlanner','extrusion','hostCredit','actualCommands')]
        stats=lf.analyze(json.loads(json.dumps(row)),board,name)
        read=row['actualRx']['byteReads'][18*n]['readComplete']
        prior,retired=(q['cycle'] for q in p['retirements'][-2:])
        publish=p['publications'][-1]['cycle']
        lead=e['publications'][-1]['cycle']
        slack=stats['fifoSlack']
        if variant != 'matched':
            expected=CASES[variant]
            assert (read,prior,publish,lead,retired,slack)==expected[:5]+expected[-1:]
        assert at<read<at+1280 and slack>0 and e['maximumObservedPending']==7
        assert prior<at<publish<lead<retired<control.START
        x=p['publications'][-1]
        assert x['generation']==49
        assert (x['countBefore'],x['maximumRate'],x['leadGain'])==(0,124,611)
        assert x['deltaSigned']==[5,0,0,2] and x['startRate']==x['endRate']==0
        assert e['publications'][-1]==dict(kind='lead',cycle=lead,delta=-1)
        result=dict(image=sha,variant=variant,mode=mode,at=at,prior=prior,publish=publish,
            lead=lead,retirement=retired,rate=x['maximumRate'],occupancy=x['countBefore'],
            frameHash=control.FRAMES,read=read,slack=slack,releaseProof=False)
        if mode=='m400':
            assert h['commands'][49]['wireStart']==control.START==8000000
            assert h['acknowledgements'][48]['receivedAt']<control.START
            assert c['lines']==list(range(1,51)) and len(c['executions'])==50
            assert c['frameCalls'][-1]['rawFrameHex']==control.m400().hex()=='83100000320090015777'
            m=c['executions'][-1]
            assert m['decoded']['m']==400 and e['signedPhysicalSteps']==118
            first,last=c['drains']
            assert first['before']==(-1,0,1,0) and first['after']==(-1,0,1,1) and not first['result']
            assert last['before']==(0,0,-1,1) and last['after']==(0,0,-1,0) and last['result']==1
            assert sum(v['sign'] for v in e['pulses'] if v['cycle']<control.START)==119
            pulse,=[v for v in e['pulses'] if v['cycle']>=control.START]
            direction,=[v for v in e['alignments'] if v['cycle']>=control.START]
            assert pulse['sign']==direction['direction']==-1
            align,rise=direction['cycle'],pulse['cycle']
            ack=h['acknowledgements'][-1]['receivedAt']
            confirmation=last['end']
            if variant != 'matched':
                assert (align,rise,ack,confirmation)==expected[5:9]
            assert pulse['fall']==rise+31
            assert control.START<m['start']<first['start']<first['end']<align and rise-align>=2560
            irqs=[v['vector'] for v in row['irqSpans'] if m['start']<v['start']<m['end']]
            assert irqs.count(21)==3 and set(irqs)=={17,21,22,23,26}
            received=h['acknowledgements'][-1]
            assert received['wireComplete']==ack-640
            if variant=='matched':
                # Admission may precede the pulse. Only the drain confirms it.
                assert align<rise<pulse['fall']<last['start']<confirmation<m['end']
                assert control.START<ack-640<ack<m['end']
            elif variant=='unit':
                assert align<ack-640<ack<rise<pulse['fall']<last['start']<confirmation<m['end']
            else:
                assert align<ack-640<rise<pulse['fall']<ack<last['start']<confirmation<m['end']
            result.update(rise=rise,fall=rise+31,setup=rise-align,ack=ack,ackAfterRise=ack-rise,
                confirmed=confirmation,done=m['end'],drainCalls=2)
        else:
            assert e['finalPending']==-1 and e['signedPhysicalSteps']==119
            assert e['pulses'][-1]['cycle']<lead
            result.update(lastPulse=e['pulses'][-1]['cycle'],observedUntil=row['elapsedCycles'])
        print('FIXED49',json.dumps(result,sort_keys=True),flush=True)

    if mode=='m400':
        # Reuse the original host, timer, command and wire verifiers.
        # Check the observed ordering for each image. ACK by itself
        # cannot be used to assert that an E pulse was emitted.
        with patch.object(lf,'SHA',sha),patch.object(control,'verify',validate):
            control.check(evidence,archive,board,mode)
        return

    assert mode=='held'
    stream.CASES[name]=dict(count=49,xQuantum=256/n,eQuantum=112/n,prefixSlots=144,
        start=85*16000,finishMs=750,scopeMs=790,thermalPasses=7)
    class Late(lf.CreditHost):
        def __init__(self,*args,**kw):
            super().__init__(*args,**kw,tail_release=(n,at-lf.OFFSET))

    def replay(tx):
        with patch.object(stream,'CreditHost',Late),patch.object(hr,'EXPECTED',control.EXPECTED),observe_warmups():
            row=hr.negative_trial(control.KEY)(mod,img,irq,transport,name,tx,slope=lf.TailFade(40,7))
        control.compare(row,'frontier')
        validate(row,control.KEY)
    lf.replay_store_orders(replay)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,zipname,case=sys.argv[1:]
    variant,mode=case.split('-')
    check(Path(source),Path(zipname),variant,mode)
