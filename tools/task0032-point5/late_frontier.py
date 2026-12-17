"""One late G1 after a heated X/E burst, including dispatch and queue drain.

Bound *only the first read* over all integer completion times in a window
on each unperturbed prefix. Execute the whole additional line separately
at the worst such instant. This is a finite warm simulation, not hardware,
a general arrival proof, a release gate or an executable server model.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import g1_stream_linked as stream
from held_reverse import EXPECTED, negative_trial
from fade_2929 import Fade, UNIT
from joint_windows import BOARDS, analyze
from mesh_host_credit import CreditHost
from slope_load import Slope
from usart_tx import replay_store_orders
from verify_active_load import common

SHA = '6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880'
DIGEST = 'a7d6488d5dd2bdac00bffd73adefd21d5c228613525b31022f20a1b4dd65d400'
GRANTS = {16:5, 24:5, 32:5, 48:6, 64:7, 96:8}
OFFSET, PERIOD, UDR = 616, 640, 33


def frontier(gaps, lo, hi):
    """For adjacent eligible slots p<q and p<c<=q, first read is q+33.

    In the model even a simultaneous frame completion precedes selection.
    Before that selection no other CPU path observes RX status or data
    (NestedE.read). TX priority is below RX. The original FIFO is empty.
    Slots records every gap >=80. A shorter one cannot win if at least
    one included wait is >=79. Clipping is needed at the interval edges.
    """
    assert lo <= hi
    wait, neg_c, q = max((b-max(lo,a+1), -max(lo,a+1), b)
        for a,b in gaps if a < hi and lo <= b)
    assert wait >= 79 and lo <= -neg_c <= hi
    return dict(firstEligible=lo, lastEligible=hi, phases=hi-lo+1,
                complete=-neg_c, selection=q, read=q+UDR,
                slack=2*PERIOD-wait-UDR)


def self_test():
    slots = [3, 5, 83, 163, 165, 190, 1438, 1517, 2800]
    gaps = [(a,b) for a,b in zip(slots,slots[1:]) if b-a>=80]
    for lo,hi in ((4,163), (84,84), (163,1510), (190,191), (192,1438), (1438,2800)):
        expected=min((2*PERIOD+c-next(t for t in slots if t>=c)-UDR,c)
                     for c in range(lo,hi+1))
        r=frontier(gaps,lo,hi)
        assert expected==(r['slack'],r['complete'])
    assert frontier(gaps,191,191)['slack']==0
    assert frontier(gaps,192,192)['slack']==1
    assert frontier(gaps,1518,2800)['slack']<0


def first_read(row, slots):
    # At ACK n-6, six prior 18-byte lines may still be outstanding.
    # Host accounting occurs in observe(), sometimes after receivedAt.
    h = row['hostCredit']
    commands=h['commands']
    n=len(commands)
    assert n in GRANTS and h['limit']==127 and h['minimumFrameStartPeriodCycles']==18*800
    assert all(c['bytes']==18 for c in commands)
    ack, = [r for r in h['ledger'] if r['kind']=='ackReceived' and r['line']==n-6]
    assert ack['outstanding']==108 and commands[-1]['queued'] <= ack['cycle']
    start=max(ack['cycle']+1, commands[-1]['wireStart']+18*800)
    assert row['actualRx']['byteReads'][-1]['readComplete'] < start
    # Slot coverage extends to the last observed selection boundary.
    lo,hi=start+OFFSET,slots.last[0]
    last=h['acknowledgements'][-1]['receivedAt']
    assert lo-OFFSET < last < hi-OFFSET
    r=frontier(slots.gaps,lo,hi)
    r.update(lastAck=last,startsThroughLastAck=last-start+1,creditAt=ack['cycle'])
    return r


class TailFade(Fade):
    """The original 112-step assertion belongs to the prefix only."""
    def report(self,row):
        data=Slope.report(self,row)
        e=row['extrusion']
        expected=sum(g['nominal'][3] for g in row['actualPlanner']['generations'])
        assert len(self.steps)==e['nominalSteps']==expected>112
        assert len(set(u for _,u,_ in self.steps))>=5
        assert any(b>a for a,b in zip(self.ratios,self.ratios[1:]))
        assert any(b<a for a,b in zip(self.ratios,self.ratios[1:]))
        extra,rem=divmod(sum(u for _,u,_ in self.steps),UNIT)
        assert extra==sum(q for _,_,q in self.steps)>0 and rem==self.remainder
        assert extra==sum(1 for x in e['publications'] if x['kind']=='ecmp')
        assert sum(p['sign'] for p in e['pulses'])==e['signedPhysicalSteps']==expected+extra-e['finalPending']
        data.update(extra=extra,remainder=rem)
        return data


def run(evidence,archive,board,n,*,fixed=None):
    assert board in BOARDS and n in GRANTS and sha256(archive.read_bytes()).hexdigest()==DIGEST
    with ZipFile(archive) as z:
        for path in ('summary.json','task0032/irq-cpu.json','task0032/linked-transport.json',
                     board+'/symbols.txt',board+'/disassembly.txt'):
            assert (evidence/path).read_bytes()==z.read(path)
    mod,img,summary,irq,transport,_=stream.load_inputs(evidence,archive,board)
    assert summary['sha']==SHA and irq['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
    assert transport['rx'] and all(x['first_read']==[UDR] and x['reads']==1 for x in transport['rx'])
    name='late-frontier'
    def replay(tx,at=None):
        tail=at is not None
        grants=GRANTS[n]+int(tail)
        count=n+int(tail)
        stream.CASES[name]=dict(count=count,xQuantum=256/n,eQuantum=112/n,prefixSlots=144,
            start=85*16000,finishMs=100*grants+50,scopeMs=100*grants+90,thermalPasses=grants)
        fade=(TailFade if tail else Fade)(40,grants)

        class Late(CreditHost):
            def __init__(self,*args,**kw):
                super().__init__(*args,**kw,tail_release=(n,at-OFFSET))

        assert stream.CreditHost is CreditHost
        try:
            if tail:
                stream.CreditHost=Late
            from warmup_observer import observe_warmups
            key=board,n,at
            trial=negative_trial(key) if key in EXPECTED else stream.trial
            with observe_warmups():
                row=trial(mod,img,irq,transport,name,tx,slope=fade)
        finally:
            stream.CreditHost=CreditHost
        # The joint witness consumes the serialized trace (lists, string keys).
        stats=analyze(json.loads(json.dumps(row)),board,name)
        heat=common(row)
        host=row['hostCredit']
        p,e,s=row['actualPlanner'],row['extrusion'],row['slope']
        assert len(host['acknowledgements'])==len(row['actualCommands']['executions'])==len(p['publications'])==count
        assert host['peakReservedBytes']==126 and heat['rx']==18*count and heat['grants']==grants
        assert e['finalLead']==p['countEvents'][-1]['count']==0
        assert e['finalPending']==(-1 if key in EXPECTED else 0)
        if tail and (board,n) in {k[:2] for k in EXPECTED}:
            assert key in EXPECTED
        assert p['signedNominalXYZ']==[688+round(256/n)*int(tail),0,0]
        assert p['signedPhysicalXYZ']==[p['signedNominalXYZ'][0],0,s['finalTarget']-s['initialTarget']]
        report=dict(board=board,n=n,bytes=heat['rx'],fifoSlack=stats['fifoSlack'],udr=stats['udr'],
            ovf=stats['ovfAck'],pwm=stats['pwmRearm'],peak=e['maximumObservedPending'],
            net=e['signedPhysicalSteps'],pending=e['finalPending'],extra=s['extra'],xyz=p['signedPhysicalXYZ'],
            ackRate=round(row['actualCreditPacedBytesPerSecondThroughLastAck'],2),
            lastAck=host['acknowledgements'][-1]['receivedAt'],
            retired=p['generations'][-1]['retirementCycle'],releaseProof=False)
        if not tail:
            report.update(first_read(row,fade.clock.rx_slot),prefixHash=row['inputFrameSha256'])
            print('PREFIX',json.dumps(report,sort_keys=True),flush=True)
            return report
        reads=row['actualRx']['byteReads']
        first=reads[n*18]
        assert host['commands'][n]['wireStart']==at-OFFSET
        earlier=sum(a['receivedAt']>at-OFFSET for a in host['acknowledgements'][:n])
        assert 0<=earlier<=6
        assert [x['complete'] for x in reads[n*18:]]==[at+PERIOD*i for i in range(18)]
        report.update(complete=at,read=first['readComplete'],earlierAcksOpen=earlier,
                      queuedAt=host['commands'][n]['queued'],prefixHash=sha256(bytes(
            x['value'] for x in reads[:n*18])).hexdigest())
        print('HELD_TAIL' if key in EXPECTED else 'DRAIN',json.dumps(report,sort_keys=True),flush=True)
        return report

    if fixed is not None:
        # Fixed-time comparisons use an independently measured arrival.
        # All full-tail checks above still apply, including wire start.
        assert type(fixed) is int and fixed>OFFSET
        return replay_store_orders(lambda tx:replay(tx,fixed))
    refs=replay_store_orders(replay)
    for at in sorted(set(r['complete'] for r in refs)):
        rows=replay_store_orders(lambda tx:replay(tx,at))
        for ref in refs:
            if ref['complete']==at:
                assert all(r['prefixHash']==ref['prefixHash'] for r in rows)
                assert ref['creditAt'] in {r['queuedAt'] for r in rows}
                assert ref['slack']>0 and ref['read'] in {r['read'] for r in rows}


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    self_test()
    source,zipname,board,count=sys.argv[1:]
    run(Path(source),Path(zipname),board,int(count))
