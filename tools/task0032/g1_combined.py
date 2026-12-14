#!/usr/bin/env python3
"""Replay real binary E / XY moves with a charged host and optional heater load.

All initialization precedes the timed main loop. The heater model uses
a fixed ADC input, never a serial bypass or physical heating experiment.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib

from g1_manifest import G1Manifest
from g1_stream_linked import f32,round_away,trial,load_inputs,OUTPUT
from g1_ratio_matrix import SHA,DIGEST,BOARDS
from mesh_host_credit import CreditHost
from mesh_powered import PoweredLease
from thermal_layout import HEATER,TUNE_START,TUNE_END
from usart_tx import replay_store_orders


class Cut(Exception):
    """Stop at a witnessed fault, before the unsupported TIMSK3 store."""


class BinaryCredit(CreditHost):
    def period_for(self,frame):
        return 800*len(frame)


def programme(kind):
    if kind in ('switch','rx'):
        return [(16,0,4),(16,0,4),(0,0,-12),(0,0,-8),(0,0,8),(0,0,12),
                (16,8,4),(16,8,4),(0,0,9),(0,0,-9),(16,0,0),(0,0,-1),
                (0,0,1),(8,16,4),(0,0,16),(0,0,-16),(16,0,4),(16,0,4)]
    if kind=='track':
        return [(512,0,64)]*6
    if kind=='pure':
        return [(0,0,256)]*6
    if kind=='load':
        return [(8,0,2)]*64
    raise ValueError(kind)


class Work:
    def __init__(self,args):
        self.name=args.kind
        self.moves=programme(args.kind)
        self.case=dict(count=len(self.moves),advanceMs=20. if args.advance=='on' else 0.,
                       prefixSlots=48,prefixMaximumRate=2000,prefixJoinRate=2000,
                       start=args.start,finishMs=args.finish,scopeMs=args.finish+48,
                       thermalPasses=args.finish//100,eQuantum=1,feed=args.feed,
                       powered=args.power,moves=self.moves)
        self.credit=args.credit

    def manifest(self,initial,c):
        assert c.symget('Printer::feedrate',4)==0x41200000
        feed=self.case['feed']
        assert 0<feed<=300
        c.symput('Printer::feedrate',int.from_bytes(struct.pack('<f',feed),'little'),4)
        scale=initial['stepsPerMm']
        xyz=list(initial['prefixEndpointXYZ'])
        target=list(initial['moveTargetFloats'])
        current,_,carry=initial['extrusionPlannerFloats']
        assert current==carry==0
        rows=[]
        expected=[]
        cumulative=0
        for line,(x,y,e) in enumerate(self.moves,1):
            delta=[x,y,0,e]
            fields={}
            for axis,key in enumerate('xy'):
                if delta[axis]:
                    xyz[axis]+=delta[axis]
                    v=f32(xyz[axis]/scale[axis])
                    assert round_away(f32(v*scale[axis]))==xyz[axis]
                    fields[key]=target[axis]=v
            cumulative+=e
            if e:
                fields['e']=target[3]=f32(cumulative/scale[3])
            goal=target[3]
            request=f32(f32(goal-current)*scale[3])
            carry=f32(f32(request-e)+carry)
            assert abs(carry)<.5 and round_away(request)==e
            current=goal
            primary=max((3,2,0,1),key=lambda a:abs(delta[a]))
            steps=abs(delta[primary])
            gain=(int(f32(f32(request/steps)*f32(self.case['advanceMs']*f32(65.536))))
                  if (x or y) and request>0 else 0)
            rows.append(dict(line=line,fields=fields))
            expected.append(dict(line=line,deltaSigned=delta,endpointXYZ=xyz[:],
                primaryAxis=primary,primarySteps=steps,leadGain=gain,requestedESteps=request,
                ePlannerHex=struct.pack('<fff',current,0.,carry).hex(),
                moveTargetHex=struct.pack('<11f4B',*target,0,0,0,0).hex(),maximumRateUpper=31250))
        return G1Manifest(rows),expected

    def host(self,rx,frames):
        host=BinaryCredit(rx,frames,credit=self.credit,start=self.case['start'])
        self.tail=b''
        if self.name=='rx':
            # A separate open-loop RX experiment begins after the last ACK.
            # No extra G1 credit is created by the comment-only traffic.
            self.tail=b';xxxxxx\n'*300
            host.transport_only=self.tail
            self.case['transportStart']=122*16000
            observe=host.observe
            def offer(now,tx):
                observe(now,tx)
                if len(host.received)==len(frames) and not hasattr(host,'extra'):
                    host.extra=True
                    start=self.case['transportStart']
                    assert now<start and host.scheduled[-1]['lastFrameComplete']<start
                    for i,b in enumerate(self.tail):
                        at=start+(i//4)*3200+(i%4)*640
                        n=len(rx.frames)
                        rx.frames.append(dict(id=n,start=at,complete=at+616,value=b,status=0))
                        rx.events.extend(((at,'start',n),(at+616,'complete',n)))
            host.observe=offer
        return host

    def setup(self,fg,spans,pulses,publications):
        if not self.case['powered']:
            return
        c=fg.c
        assert not fg.started and not fg.slices and not fg.interruptions
        per=fg.peripherals
        assert per.power is None
        ptr=c.get(c.img.addr('tempController'),2)
        assert tuple(c.mem[ptr+TUNE_START:ptr+TUNE_END])==(c.mem[ptr+HEATER['sensorType']],255)
        loc=ptr+HEATER['targetTemperatureC']
        assert c.get(loc,4)==0
        per.power=PoweredLease(per)
        per.power.required_passes=self.case['thermalPasses']
        old_write=per.write
        def monitor(addr,value,now,pc):
            if (addr==0x71 and value==0 and per.current is not None
                    and per.current['vector']==22 and per.get('heaterLeaseFailed')):
                assert c.mem[addr]==2 and not c.mem[0x25]&16 and c.mem[per.power.duty]==0
                p=fg.planner
                raise Cut(dict(clock=now,pc=hex(pc),vector=22,mask=c.mem[addr],attempt=value,
                    timer3=per.t3.counter,flag3=per.t3.flags,deadline3=per.t3.ocr[0],
                    timer5=per.t5.counter,flag5=per.t5.flags,deadline5=per.t5.ocr[0],
                    fault=per.get('heaterLeaseFailed'),duty=c.mem[per.power.duty],
                    grants=per.power.grants,watchdog=per.watchdog_resets,deadlines=per.deadline_writes,
                    heaterEdges=[(t,bool(new&16)) for t,a,old,new in per.gpio_writes
                                 if a==0x25 and (old^new)&16],
                    pending=c.symget(OUTPUT,2,signed=True),main=fg.rounds,
                    active=[fg.calls[r['function']]['name'] for r in fg.active],
                    foreground=fg.slices,irqSpans=spans,retirements=p.retirements,
                    activations=p.activations,xyzEdges=p.physical_edges,
                    pulses=pulses,publications=publications))
            return old_write(addr,value,now,pc)
        per.write=monitor
        c.mem[loc:loc+4]=struct.pack('<f',200.)
        store=fg.mesh_service.store
        def observe(addr,value):
            store(addr,value)
            per.power.store(addr,value,fg.clock)
        fg.mesh_service.store=observe


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--board',choices=BOARDS,required=True)
    parser.add_argument('--advance',choices=('off','on'),required=True)
    parser.add_argument('--kind',default='switch')
    parser.add_argument('--power',action='store_true')
    parser.add_argument('--feed',type=float,default=10)
    parser.add_argument('--start',type=int,default=65536)
    parser.add_argument('--credit',type=int,default=127)
    parser.add_argument('--finish',type=int,default=440)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    args.out.unlink(missing_ok=True)
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==DIGEST
    mod,image,summary,irq,link,_=load_inputs(args.evidence,args.archive,args.board)
    assert summary['sha']==SHA
    def identity():
        return {name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                for name in ('g1_combined.py','g1_stream_linked.py','mesh_host_credit.py','mesh_powered.py')}
    sources=identity()
    work=Work(args)
    def capture(tx):
        try:
            return dict(trial(mod,image,irq,link,work.name,tx,credit=args.credit,workload=work),
                        status='completed')
        except Cut as stop:
            return dict(status='progress-cut',cut=stop.args[0])
    rows=replay_store_orders(capture)
    assert sources==identity()
    doc=dict(sources=sources,work=work.case,kind=work.name,credit=args.credit,board=args.board,advance=args.advance,rows=rows,
             elf=summary['targets'][args.board]['elf_sha256'],testedMerge=SHA,
             archiveSha256=DIGEST,releaseProof=False)
    args.out.write_bytes(zlib.compress(json.dumps(doc,separators=(',',':')).encode(),2))
    for row in rows:
        if row['status']=='progress-cut':
            print(args.board,args.advance,args.kind,'progress-cut',row['cut']['clock'])
            continue
        print(args.board,args.advance,args.kind,row['inputBytes'],
              round(row['actualCreditPacedBytesPerSecondThroughLastAck'],2),
              row['extrusion']['signedPhysicalSteps'],row['elapsedCycles'])


if __name__=='__main__':
    main()
