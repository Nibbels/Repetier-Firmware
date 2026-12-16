"""Retain the two-byte sufficient test even when the shift register helps.

Append a normal checked Binary V2 line after a fixed transmitter pause.
The expected negative outcome is a failed FIFO2 condition, never a waiver
in the positive G1 suite. Stop at the last ACK or first sticky DOR, not physical completion.
"""
import json
from pathlib import Path
import sys
import g1_stream_linked as stream
from fade_2929 import Fade
from mesh_host_credit import CreditHost
from nested_e_linked import receiver_result
from usart_tx import replay_store_orders


class AtAck(Exception):
    pass


def probe(source,archive,board,n,completed,slack):
    assert n in (32,64)
    mod,img,_,irq,transport,_=stream.load_inputs(Path(source),Path(archive),board)
    grants=7 if n==64 else 5
    name='late-burst'
    stream.CASES[name]=dict(count=n+1,xQuantum=256/n,eQuantum=112/n,prefixSlots=144,
        start=85*16000,finishMs=100*grants+50,scopeMs=100*grants+90,thermalPasses=grants)
    def run(tx):
        fade=Fade(40,grants)

        class LateHost(CreditHost):
            def __init__(self,*args,**kw):
                super().__init__(*args,**kw,tail_release=(n,completed-616))

            def observe(self,now,tx):
                super().observe(now,tx)
                if self.rx.dropped and fade.c.symget('UsbSerial::lossFlags_')&8:
                    assert len(self.received)==n and self.peak<=127
                    assert self.scheduled[n]['wireStart']==completed-616
                    x=n*18
                    assert self.rx.dropped==[(completed+1304,x+2)]
                    a,b,d=self.rx.reads[x:x+3]
                    assert [q['id'] for q in (a,b,d)]==[x,x+1,x+3]
                    assert a['status']==b['status']==0 and d['status']==8
                    assert slack is not None,('unexpected loss',self.rx.dropped,completed,a['readComplete'])
                    assert completed+1280-a['readComplete']==slack<=-24
                    raise AtAck(dict(board=board,commands=n+1,creditPeak=self.peak,firstComplete=completed,
                        readComplete=a['readComplete'],lastAck=self.received[-1]['receivedAt'],
                        threeComplete=completed+1280,nextStart=d['start'],slack=slack,
                        untilNextStart=d['start']-a['readComplete'],fifo2=False,
                        lost=self.rx.dropped,lossFlags=fade.c.symget('UsbSerial::lossFlags_'),
                        releaseProof=False))
                if len(self.received)!=n+1:
                    return
                assert self.peak<=127 and self.outstanding==0
                assert self.received[n-1]['receivedAt']<completed-616
                assert self.scheduled[n]['wireStart']==completed-616
                r=receiver_result(fade.c,fade.clock)
                assert not r['lostByteIds'] and not r['dorEvents'] and r['firmwareLossFlags']==0
                assert bytes(x['value'] for x in r['byteReads'])==b''.join(self.frames)
                assert r['udrReads']==r['softwareRingConsumedBytes']==18*(n+1)
                a,b,c,d=r['byteReads'][n*18:n*18+4]
                assert [v['complete'] for v in (a,b,c,d)]==[completed+i*640 for i in range(4)]
                assert d['start']==completed+1304
                fifo=r['fifo2Certificate']
                assert fifo['allOfferedIdsRead'] and fifo['sequenceAndCausalityValid']
                actual=c['complete']-a['readComplete']
                # The original delayed command set the minimum. A fixed
                # candidate can have a smaller positive margin earlier.
                reads=r['byteReads']
                margins=[y['complete']-x['readComplete'] for x,y in zip(reads,reads[2:])]
                minimum=min(margins)
                assert minimum==fifo['minimumObservedPairSlackCycles']
                assert actual==margins[n*18]
                assert fifo['sufficient']==(minimum>0)
                assert r['maximumCompletedShiftHoldCycles']==max(0,-minimum)
                if slack is None:
                    assert all(v>0 for v in margins) and fifo['sufficient'],(board,n,completed,actual,minimum)
                else:
                    if actual<=0:
                        assert fifo['firstFailedConstraint']['requiredReadId']==18*n
                    assert actual==slack==minimum,(actual,slack,minimum)
                raise AtAck(dict(board=board,commands=n+1,creditPeak=self.peak,firstComplete=completed,
                    readComplete=a['readComplete'],lastAck=self.received[-1]['receivedAt'],
                    threeComplete=c['complete'],nextStart=d['start'],slack=actual,shift=r['maximumCompletedShiftHoldCycles'],
                    untilNextStart=d['start']-a['readComplete'],fifo2=fifo['sufficient'],
                    minimum=minimum,minimumIndex=margins.index(minimum),
                    allConsumed=r['softwareRingConsumedBytes'],lost=r['lostByteIds'],releaseProof=False))

        old=stream.CreditHost
        try:
            stream.CreditHost=LateHost
            stream.trial(mod,img,irq,transport,name,tx,slope=fade)
        except AtAck as stop:
            return stop.args[0]
        finally:
            stream.CreditHost=old
        raise AssertionError('missing probe')
    for row in replay_store_orders(run):
        print('PROBE',json.dumps(row,sort_keys=True),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    source,archive,board,n,completed,slack=sys.argv[1:]
    probe(source,archive,board,int(n),int(completed),int(slack))
