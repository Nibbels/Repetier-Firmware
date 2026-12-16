"""Reproduce the two 16+1 late G1 DORs, then require a clean full trial.

The negative case ends immediately BEFORE the unsupported TIMSK0 write of
the linked transport stop. No peripheral access is admitted specially.
The fixed case runs the original full G1 stream, including motion drain.
Both use the exact same paused, credit-paced transmitter schedule for line 17.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import g1_stream_linked as stream
from late_frontier import CreditHost, TailFade, OFFSET, PERIOD, UDR, replay_store_orders
from nested_e_linked import OUTPUT
from warmup_observer import observe_warmups
from uart_fifo2 import certify_fifo2
from joint_windows import analyze
from verify_active_load import common

BAD_SHA='c8a4762856430d9c0c0c4257225ac11cefad6b9e'
BAD_ZIP='d87d2bd5032fff0d4c7720a4100b777c8d6f858ad94fc39a839ba5bb3ce0d5f1'
# First completion of line 17, FIFO2 slack, TIMSK0 write of terminal stop.
CASES={'RF2000': (5898082,-74,5900677), 'RF2000-X44': (5898026,-81,5900841)}
PAYLOAD='cf355bf53911afeee2eef1350bd52e80cbbaa427f340b1615b777100dc14e48e'
N=16
FIRST=N*18


class TransportStop(Exception):
    pass


def check_stack(c,pc):
    owner,=(a for name,a in c.img.symbols.items() if name.startswith('ExtrusionOutput::resetClock()'))
    assert pc==owner+0x50 and c.img.code[pc][:3]==(4,'sts',('0x006E','r18'))
    callers=('serviceTransportFailure()', 'Printer::stopForForegroundFault(',
             'Printer::revokeHeaterOutputsLocked()', 'ExtrusionOutput::inhibit(')
    assert len(c.return_stack)>=4
    callee=owner
    for name,ret in zip(reversed(callers),reversed(c.return_stack[-4:])):
        fn,=(n for n in c.img.symbols if n.startswith(name))
        assert c.img.symbols[fn]<ret<c.img.symbols[fn]+c.img.sizes[fn]
        assert c.img.code[ret-4][1]=='call' and int(c.img.code[ret-4][2][0],0)==callee
        callee=c.img.symbols[fn]


def check_loss(fade,host,board,pc,now):
    at,slack,stop=CASES[board]
    c,rx=fade.c,host.rx
    assert now==stop and not c.flag(7) and fade.clock.vector is None
    check_stack(c,pc)
    assert c.img.sizes['Printer::printJob']==6 and c.symget('Printer::printJob',1,5)==3
    assert c.img.sizes[OUTPUT]==17 and c.symget(OUTPUT,1,16)==16
    assert c.symget('UsbSerial::lossFlags_')==8 and not c.symget('UsbSerial::blockingTxFailed_')
    assert len(host.received)==len(fade.fg.commands.executed)==len(fade.fg.planner.publications)==N
    assert host.received[-1]['receivedAt']<at-OFFSET and host.peak==126 and host.outstanding==18
    assert len(host.scheduled)==N+1 and host.scheduled[-1]['wireStart']==at-OFFSET
    assert [r['complete'] for r in rx.frames[FIRST:]]==[at+PERIOD*i for i in range(18)]
    assert len(rx.frames)==FIRST+18 and bytes(r['value'] for r in rx.frames)==b''.join(host.frames)
    assert rx.dropped==[(at+1304,FIRST+2)]
    assert [r['id'] for r in rx.reads[:FIRST]]==list(range(FIRST))
    assert all(r['status']==0 for r in rx.reads[:FIRST])
    tail=rx.reads[FIRST:]
    ids=[FIRST,FIRST+1,FIRST+3]+([FIRST+4] if board=='RF2000-X44' else [])
    assert [r['id'] for r in tail]==ids
    assert [r['status'] for r in tail]==[8 if i==FIRST+3 else 0 for i in ids]
    assert [(i,v) for _,i,v in rx.status_reads[FIRST:]]==[(i,0xe8 if i==FIRST+3 else 0xe0) for i in ids]
    first,second,dor=tail[:3]
    assert dor['start']==at+1304 and dor['complete']==at+3*PERIOD
    assert at+2*PERIOD-first['readComplete']==slack<-24
    assert (at-1,first['readComplete']-UDR) in fade.clock.rx_slot.gaps
    assert dor['start']<first['readComplete']<second['readComplete']<dor['complete']<dor['readComplete']<now
    assert c.symget('UsbSerial::rx_',1,256)==(FIRST+2)%256
    cert=certify_fifo2([],[(r['complete'],r['id']) for r in rx.frames if r['complete']<=now],
                         [(r['readComplete'],r['id']) for r in rx.reads])
    assert not cert['sufficient'] and not cert['allOfferedIdsRead']
    assert cert['firstFailedConstraint']==dict(arrivalId=FIRST+2,arrivalCycle=at+2*PERIOD,
        requiredReadId=FIRST,readComplete=first['readComplete'],slackCycles=slack)
    return dict(firstRead=first['readComplete'],dropped=rx.dropped,slack=slack,
                untilNextStart=dor['start']-first['readComplete'],dorRead=dor['readComplete'],
                status=hex(rx.status_reads[FIRST+2][2]),lossFlags=8,transportStopBeforeWrite=now,
                pc=hex(pc),completedAcks=N,creditPeak=host.peak)


def check_fixed(row,board):
    at=CASES[board][0]
    assert row['inputFrameSha256']==PAYLOAD
    heat=common(row)
    stats=analyze(json.loads(json.dumps(row)),board,'late-frontier')
    rx,host,p,e=[row[k] for k in ('actualRx','hostCredit','actualPlanner','extrusion')]
    assert heat['rx']==FIRST+18 and heat['grants']==5
    assert len(host['acknowledgements'])==len(row['actualCommands']['executions'])==len(p['publications'])==N+1
    assert host['peakReservedBytes']==126 and host['commands'][-1]['wireStart']==at-OFFSET
    assert host['acknowledgements'][N-1]['receivedAt']<at-OFFSET
    assert e['finalLead']==e['finalPending']==p['countEvents'][-1]['count']==0
    assert p['signedNominalXYZ']==[704,0,0]
    assert p['signedPhysicalXYZ']==[704,0,row['slope']['finalTarget']-row['slope']['initialTarget']]
    reads=rx['byteReads']
    assert [r['id'] for r in reads]==list(range(FIRST+18)) and all(r['status']==0 for r in reads)
    assert [r['complete'] for r in reads[FIRST:]]==[at+PERIOD*i for i in range(18)]
    margins=[y['complete']-x['readComplete'] for x,y in zip(reads,reads[2:])]
    assert min(margins)==heat['slack']==stats['fifoSlack']>0
    return dict(firstRead=reads[FIRST]['readComplete'],slack=margins[FIRST],minimum=min(margins),
                untilNextStart=reads[FIRST+3]['start']-reads[FIRST]['readComplete'],
                lossFlags=rx['firmwareLossFlags'],dropped=rx['lostByteIds'],dorEvents=rx['dorEvents'],
                completedAcks=N+1,creditPeak=host['peakReservedBytes'],consumed=heat['rx'],
                finalPending=e['finalPending'],finalLead=e['finalLead'],lastRetired=p['generations'][-1]['retirementCycle'])


def check(source,archive,board,mode):
    assert board in CASES and mode in ('loss','fixed')
    target,digest=os.environ['TARGET_SHA'],os.environ['ZIP_SHA']
    if mode=='loss':
        assert (target,digest)==(BAD_SHA,BAD_ZIP)
    assert sha256(archive.read_bytes()).hexdigest()==digest
    with ZipFile(archive) as z:
        for path in ('summary.json','task0032/irq-cpu.json','task0032/linked-transport.json',
                     board+'/symbols.txt',board+'/disassembly.txt'):
            assert (source/path).read_bytes()==z.read(path)
    mod,img,summary,irq,transport,_=stream.load_inputs(source,archive,board)
    assert summary['sha']==target and irq['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
    assert transport['rx'] and all(x['first_read']==[UDR] and x['reads']==1 for x in transport['rx'])
    name='late-frontier'
    stream.CASES[name]=dict(count=N+1,xQuantum=16.,eQuantum=7.,prefixSlots=144,
        start=85*16000,finishMs=550,scopeMs=590,thermalPasses=5)
    at=CASES[board][0]

    def replay(tx):
        fade=TailFade(40,5)
        host=None
        class Late(CreditHost):
            def __init__(self,*args,**kw):
                super().__init__(*args,**kw,tail_release=(N,at-OFFSET))
                nonlocal host
                assert host is None and sha256(b''.join(self.frames)).hexdigest()==PAYLOAD
                host=self

        class LossWitness(stream.WarmPeripherals):
            def write(self,addr,value,now,pc=None):
                if self.foreground_active and addr==0x6e:
                    assert self.current is None and self.c.mem[addr]==value==5
                    raise TransportStop(check_loss(fade,host,board,pc,now))
                return super().write(addr,value,now,pc)

        adapter=LossWitness if mode=='loss' else stream.WarmPeripherals
        with patch.multiple(stream,CreditHost=Late,WarmPeripherals=adapter),observe_warmups():
            try:
                row=stream.trial(mod,img,irq,transport,name,tx,slope=fade)
            except TransportStop as found:
                assert mode=='loss'
                return found.args[0]
            assert mode=='fixed'
            return check_fixed(row,board)

    for result in replay_store_orders(replay):
        print('DOR' if mode=='loss' else 'FIXED',json.dumps(dict(board=board,commands=N+1,
            firstComplete=at,sha=target,inputSha256=PAYLOAD,releaseProof=False,**result),sort_keys=True),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,zipname,board,mode=sys.argv[1:]
    check(Path(source),Path(zipname),board,mode)
