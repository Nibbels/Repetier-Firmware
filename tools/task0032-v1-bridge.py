"""Warm AVR witness for the buffered X/E/F server fixture.

Only the G1 wire payload and numbered ACKs are shared. Prior commands,
firmware initialization, host timing and USB are not being simulated.
"""
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch
import struct
from hashlib import sha256
import sys
import os
import json
from types import MappingProxyType
from dataclasses import dataclass

import g1_stream_linked as stream
from planner_foreground import initialize_planner
from late_frontier import SHA, DIGEST as ARCHIVE
from g1_manifest import (G1Entry, expected_motion, expected_feed_sequence, G1ActivityWitness,
    GCODE_SLOT_BYTES, ManifestCommandForeground)
from command_foreground import CommandForeground, acknowledgements
from mesh_host_credit import CreditHost
from usart_tx import replay_store_orders
from slope_load import Slope
from joint_windows import analyze
from verify_active_load import common

# 49903666669, checked Repetier-Server 1.4.18 payloads.
# First includes a reversal from the declared travel. Steady and short
# begin at the rounded X of the previous wire point, with declared logical
# E, no fractional carry, no outstanding credit and no pending command.
MODE=sys.argv[-1]
FULL=MODE in ('all60','all75')
SHORT=MODE in ('short','all75')
if FULL:
    SHA,ARCHIVE=os.environ['TARGET_SHA'],os.environ['ZIP_SHA']
OFFSET=0 if FULL else {'first':0,'steady':39,'short':151}[MODE]
PREFIX=144 if FULL else {'first':144,'steady':162,'short':146}[MODE]
FIRST=15+OFFSET
WIRE_FEED=4500 if SHORT else 3600
DEN=16 if SHORT else 4
TRACE=('5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7' if SHORT
    else '9d072a33053b7c2fe8f17deab1badb2fe18c2944cf847e1f47ecc596a6f81fd2')
DIGEST=TRACE if FULL else {
    'first':'45e73ab8196e33dde0e5ccb5036f3a17318a0c92cad40ef9c293106fdd37f733',
    'steady':'1fc7025dfcfb2b36602b1f18daef44db47b119a3534094d78756ad1cf75b46ee',
    'short':'a03163be31afbd4469a8920d487386328d2c4c8e4ee8c030d7331a491cc8f4ed',
}[MODE]
COUNT=256 if FULL else 48
MASK=0x1cd


def frame(i):
    payload=struct.pack('<HHBfff',MASK,14+i,1,i/DEN,i/(DEN*16),WIRE_FEED)
    a=b=0
    for v in payload:
        a=(a+v)%255
        b=(b+a)%255
    return payload+bytes([a,b])


@dataclass(frozen=True)
class V1:
    entries: tuple
    lines: tuple
    frames: tuple

    def entry(self,line):
        assert self.lines[0]<=line<=self.lines[-1]
        entry=self.entries[line-FIRST]
        assert entry.line==line
        return entry


def seed(c,mod,**kw):
    assert kw['prefix_e_steps']==0
    e_scale=256 if c.img.board=='RF2000v2' else 280
    kw['prefix_e_steps']=OFFSET*e_scale/(DEN*16)
    return initialize_planner(c,mod,**kw)


def manifest(initial,case):
    f32=stream.f32
    x,y,z,e=initial['stepsPerMm']
    origin=initial['prefixEndpointXYZ']
    assert origin==[1000+3*PREFIX,1000,1000]
    if OFFSET:
        assert origin[0]==int(stream.round_away(f32(x*OFFSET/DEN)))
    assert x==f32(152.38) and e in (256.,280.)
    current_e=OFFSET/(DEN*16)
    assert initial['extrusionPlannerFloats']==[current_e,0.,0.]
    target=list(initial['moveTargetFloats'])
    previous=origin[0]
    before=10.
    feed=f32(WIRE_FEED*100*f32(.00016666666))
    entries,expected=[],[]
    carry=0.
    for i in range(1,case['count']+1):
        wire=frame(OFFSET+i)
        line=FIRST+i-1
        fx,fe=(OFFSET+i)/DEN,(OFFSET+i)/(DEN*16)
        target[0],target[3]=fx,fe
        endpoint=int(stream.round_away(f32(fx*x)))
        delta=endpoint-previous
        steps=abs(delta)
        request=f32((fe-current_e)*e)
        amount=int(stream.round_away(request))
        carry=f32(f32(request-amount)+carry)
        if carry>=.5:
            amount+=1
            carry=f32(carry-1.)
        if carry<-.5:
            amount-=1
            carry=f32(carry+1.)
        assert -.5<=carry<.5 and 0<amount<steps
        gain=int(f32(f32(request/steps)*f32(20.*f32(65.536))))
        spec=dict(line=line,deltaSigned=[delta,0,0,amount],endpointXYZ=[endpoint,*origin[1:]],
            primaryAxis=0,primarySteps=steps,leadGain=gain,requestedESteps=request,
            ePlannerHex=struct.pack('<fff',fe,0.,carry).hex(),
            moveTargetHex=struct.pack('<11f4B',*target,0,0,0,0).hex(),maximumRateUpper=31250,
            feedrateBeforeHex=struct.pack('<f',before).hex(),feedrateAfterHex=struct.pack('<f',feed).hex())
        before,previous,current_e=feed,endpoint,fe
        expected.append(spec)
        entries.append(G1Entry(line,MappingProxyType(dict(x=fx,e=fe,f=WIRE_FEED)),wire))
    wire=tuple(entry.frame for entry in entries)
    assert sha256(b''.join(wire)).hexdigest()==DIGEST
    return V1(tuple(entries),tuple(e.line for e in entries),wire),expected


class V1Commands(ManifestCommandForeground):
    def __init__(self,fg,manifest,expected):
        self.manifest=manifest
        self.expected_motion=expected_motion(manifest.lines,expected)
        self.expected_feeds=expected_feed_sequence(manifest,expected)
        # Shared observer labels both binary-mode booleans 'binary-v2'.
        # It never encodes actual incoming bytes, decoded mask checked here.
        CommandForeground.__init__(self,fg,range(1,len(manifest.lines)+1),'binary-v2',motion_x=0.)
        self.lines=manifest.lines
        self.input_frames=manifest.frames
        self.activity=G1ActivityWitness(self)
        assert self.initial_modal==self._modal_expectation(FIRST,False)
        # Declared healthy checked binary history. No measured firmware
        # operation has started, no queued RX data or pending ACK.
        self.c.put(self.session,FIRST-1,4)
        self.c.put(self.session+4,FIRST-1,4)
        self.c.put(self.session+17,1)
        self.c.put(self.checked,2)

    def command(self,ptr):
        c=self.c
        assert ptr in (self.queue,self.queue+GCODE_SLOT_BYTES)
        line=c.get(ptr+4,4)
        entry=self.manifest.entry(line)
        assert (c.get(ptr,2),c.get(ptr+2,2),c.get(ptr+8,2))==(MASK,0,1)
        for key,offset in (('x',10),('e',22),('f',26)):
            assert bytes(c.mem[ptr+offset:ptr+offset+4])==struct.pack('<f',entry.fields[key])
        return dict(address=hex(ptr),origin='host-fifo',fifoSlot=(ptr-self.queue)//GCODE_SLOT_BYTES,
                    params=MASK,params2=0,line=line,g=1,**entry.fields)

    def report(self,tx_report):
        row=super().report(tx_report)
        row.update(mode='binary-v1',scope=__doc__)
        return row


class V1Host(CreditHost):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.ack_frames=tuple(acknowledgements((FIRST+i,)) for i in range(len(self.frames)))


def run(evidence,archive,board):
    frames=[frame(i) for i in range(1,257)]
    assert sha256(b''.join(frames)).hexdigest()==TRACE
    assert sha256(archive.read_bytes()).hexdigest()==ARCHIVE
    with ZipFile(archive) as z:
        for path in ('summary.json','task0032/irq-cpu.json','task0032/linked-transport.json',
                     board+'/symbols.txt',board+'/disassembly.txt'):
            assert (evidence/path).read_bytes()==z.read(path)
    mod,img,summary,irq,transport,_=stream.load_inputs(evidence,archive,board)
    assert summary['sha']==SHA and irq['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
    name='server-xef'
    grants=(23 if SHORT else 29) if FULL else (6 if SHORT else 8)
    stream.CASES[name]=dict(count=COUNT,eQuantum=1,prefixSlots=PREFIX,start=85*16000,
        finishMs=100*grants+50,scopeMs=100*grants+90,thermalPasses=grants)

    def replay(tx):
        row=stream.trial(mod,img,irq,transport,name,tx,slope=Slope(9,grants))
        stats=analyze(json.loads(json.dumps(row)),board,name)
        heat=common(row)
        e,p,h,c=(row[key] for key in ('extrusion','actualPlanner','hostCredit','actualCommands'))
        assert row['inputFrameSha256']==DIGEST and c['mode']=='binary-v1'
        assert c['lines']==list(range(FIRST,FIRST+COUNT))
        assert bytes.fromhex(c['inputHex'])==b''.join(frames[OFFSET:OFFSET+COUNT])
        assert heat['rx']==19*COUNT and heat['grants']==grants
        assert h['limit']==127 and h['peakReservedBytes']==114
        assert h['minimumFrameStartPeriodCycles']==19*800
        assert len(h['acknowledgements'])==len(c['executions'])==len(p['publications'])==COUNT
        assert e['finalLead']==e['finalPending']==p['countEvents'][-1]['count']==0
        assert e['signedPhysicalSteps']==e['nominalSteps']==p['nominalESteps']
        assert p['signedPhysicalXYZ']==p['signedNominalXYZ']
        g=p['generations'][-COUNT:]
        assert [x['generation'] for x in g]==c['lines']
        assert all(x['nominal'][0]>0 for x in g[int(not OFFSET):])
        assert (g[0]['nominal'][0]<0)==(OFFSET==0)
        # Exclude travel and the first line (reversal in the first case).
        # Distinguish edge span on actual quantized X from offered wire load.
        edges=[v for v in p['physicalXYZEdges'] if v['axis']=='X' and v['value'] and v['generation']>FIRST]
        assert len(edges)==sum(x['nominal'][0] for x in g[1:])>1
        span=edges[-1]['cycle']-edges[0]['cycle']
        speed=(len(edges)-1)*16000000/(row['initialPlanner']['stepsPerMm'][0]*span)
        costs=row['observedCostPartition']['exclusiveObservedCycles']
        out=dict(board=board,mode=MODE,firstN=FIRST,lastN=FIRST+COUNT-1,
            sha256=DIGEST,bytes=heat['rx'],creditPeak=h['peakReservedBytes'],
            ackBps=round(row['actualCreditPacedBytesPerSecondThroughLastAck'],2),
            dispatchBps=round(row['actualBytesPerSecondThroughLastDispatch'],2),
            nominalWireBps=19*WIRE_FEED*DEN//60,xMmPerSecondLines2To48=round(speed,3),
            xEdgesLines2To48=len(edges),xEdgeSpanCycles=span,
            budget20k=heat['rx']*800,g1ThroughAck=costs['g1Execution'],
            irqThroughAck=costs['irq'],peakQueue=p['coverage']['maximumCount'],
            peakE=e['maximumObservedPending'],netE=e['signedPhysicalSteps'],
            fifoSlack=stats['fifoSlack'],udr=stats['udr'],pwm=stats['pwmRearm'],
            ovf=stats['ovfAck'],lastAck=h['acknowledgements'][-1]['receivedAt'],
            retired=g[-1]['retirementCycle'],releaseProof=False)
        if FULL:
            assert FIRST==15 and COUNT==256 and len(edges)==(2438-10 if SHORT else 9752-38)
            signs=bytes(v['sign'] & 255 for v in e['pulses'])
            assert set(signs)<={255,1} and signs.count(1)-signs.count(255)==e['nominalSteps']
            assert all(f['cycle']<s['cycle'] for f,s in zip(e['pulses'],e['pulses'][1:]))
            out.update(sha=SHA, grants=grants, reverse=signs.count(255), forward=signs.count(1),
                directionChanges=sum(a!=b for a,b in zip(signs,signs[1:])), directions=sha256(signs).hexdigest(),
                xEdgesLines2To256=out.pop('xEdgesLines2To48'),
                xMmPerSecondLines2To256=out.pop('xMmPerSecondLines2To48'),
                lastPulse=e['pulses'][-1]['cycle'], xStart=edges[0]['cycle'], xEnd=edges[-1]['cycle'])
        print('V1',json.dumps(out,sort_keys=True),flush=True)
        return out

    with patch.multiple(stream,CreditHost=V1Host,ManifestCommandForeground=V1Commands,
                        initialize_planner=seed,make_manifest=manifest):
        replay_store_orders(replay)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,zipname,board,mode=sys.argv[1:]
    run(Path(source),Path(zipname),board)
