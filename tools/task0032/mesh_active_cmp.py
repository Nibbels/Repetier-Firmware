"""Finite actual active-CMP live header writes under declared warm geometry.

Use a nonzero constant clamped mesh depth at the entire X/E path, below
fade start. No ECMP work is injected or expected. Observe the actual
four-byte target publication and every physical Z pulse independently.
The already-applied initial correction and retained SenseOffset are explicit
prehistory, not claims about boot or actual pressure learning.
"""
import struct
from mesh_live_linked import (MeshLiveWitness, ReadyAtAddressStart, PRESS,
    MAXIMUM_RATE, SEGMENT_SLOTS)
from mesh_profile_seed import ProfileSeed
from mesh_host_credit import CreditHost
from command_foreground import checked_frames
from nested_e_linked import MotionPathCharge, receiver_bounds, transmitter_bounds, trial
from usart_rx import UsartRx
from usart_tx import replay_store_orders


class ActiveCmpWitness(MeshLiveWitness):
    dynamic_cmp=True

    def prepare(self,c):
        super().prepare(c)
        scales=struct.unpack('<fff',bytes(c.mem[c.img.addr('Printer::axisStepsPerMM_'):c.img.addr('Printer::axisStepsPerMM_')+12]))
        self.z=c.img.addr('Printer::zMotion');self.xy=c.img.addr('Printer::xyMotion')
        self.digit=c.img.addr('Printer::digitCompensation')
        assert c.img.sizes['Printer::digitCompensation']==23
        # Digit-Z is retired. Verify the retained Flow factors at their exact
        # new offsets; the old byte13 switch write would corrupt a float.
        assert struct.unpack('<ffH',bytes(c.mem[self.digit+13:self.digit+23]))==(1.0,1.0,0)
        # Active DMS still executes its actual one-sample filter.
        self.layers=c.img.addr('Printer::layers')
        assert c.img.sizes['Printer::zMotion']==43 and c.img.sizes['Printer::layers']==24
        assert bytes(c.mem[self.layers+16:self.layers+24])==bytes(8)  # no prior fade crossing
        self.nominal=c.get(self.z+4,4,True)
        assert self.nominal==1000 and self.nominal<int(scales[2])
        # Coherent declared first confirmed near-bed layer, hence no fade
        # or extrusion ratio. The whole fixed path is before the first
        # coordinate on both axes, so the exact shape is -depth[0].
        self.x_limit=int(self.profile.xs[0]*scales[0]);self.y_limit=int(self.profile.ys[0]*scales[1])
        assert c.get(self.xy,4,True)+3*SEGMENT_SLOTS < self.x_limit
        assert c.get(self.xy+4,4,True)<self.y_limit
        c.put(self.layers+4,self.nominal,4);c.put(self.layers+8,0,4);c.put(self.layers+12,self.nominal,4)
        self.shape=-self.profile.depths[0]
        self.before=self.shape+struct.unpack('<iihi',self.profile.offset_bytes(self.scale))[3]
        self.after=self.shape+struct.unpack('<iihi',self.profile.offset_bytes(self.scale,True))[3]
        assert self.before>0 and self.after>0 and self.before!=self.after
        assert c.get(self.z+40)==0 and c.get(self.z+41)==1 and c.get(self.z+42)==0
        assert c.get(self.z+38,2)>=abs(self.after-self.before)
        c.put(self.z,self.nominal+self.before,4);c.put(self.z+12,self.before,4);c.put(self.z+16,self.before,4)
        c.put(self.z+42,1)
        c.img.foreground_initial=dict(c.img.foreground_initial,
            calibration='conditional verified measured slot with active CMP, retained SenseOffset, initially settled correction and first confirmed layer; force-following Z retired')
        self.target_writes=[];self.targets=[];self.partial=set();self.pulses=[]
        self.ratio=c.img.addr('Printer::extrusionCompensation')
        self.recalc=c.img.symbols['recalculateZCompensation()']
        self.recalc_end=self.recalc+c.img.sizes['recalculateZCompensation()']

    def cmp_before_vector(self):
        c=self.fg.c
        assert not self.partial, 'IRQ admitted during torn Z target publication'
        self.geometry(c)
        target=c.get(self.z+12,4,True);applied=c.get(self.z+16,4,True)
        assert target in (self.before,self.after)
        assert c.get(self.z,4,True)==self.nominal+applied
        return target,applied

    def geometry(self,c):
        assert c.get(self.xy,4,True)<self.x_limit and c.get(self.xy+4,4,True)<self.y_limit
        assert c.get(self.z+4,4,True)==self.nominal
        assert c.get(self.layers+12,4,True)==self.nominal
        assert c.get(self.z+42)==1 and c.get(self.z+41)==1
        assert c.get(self.ratio,4,True)==0
        assert struct.unpack('<ffH',bytes(c.mem[self.digit+13:self.digit+23]))==(1.0,1.0,0)

    def cmp_after_vector(self,before,z,vector,entry,now):
        c=self.fg.c;target,applied=before
        assert c.get(self.z+12,4,True)==target
        pending=target-applied
        if z:
            assert vector==17 and pending and [v for v,_ in z]==[1,0]
            sign=1 if pending>0 else -1
            assert bool(c.mem[0x10b]&2)==(sign>0)
            rise,fall=z[0][1],z[1][1]
            assert fall-rise>=31
            if self.pulses:
                assert rise-self.pulses[-1]['rise']>=6002 and rise-self.pulses[-1]['fall']>=31
            assert self.pulse_target_allowed(target) and self.targets and rise>self.targets[-1]['cycle']
            applied+=sign
            self.pulses.append(dict(rise=rise,fall=fall,sign=sign,target=target,applied=applied,
                vectorStart=entry,vectorEnd=now))
        assert c.get(self.z+16,4,True)==applied
        assert c.get(self.z,4,True)==self.nominal+applied
        self.geometry(c)

    def store(self,addr,value):
        super().store(addr,value)
        c=self.fg.c;clock=self.fg.clock
        if self.z+12<=addr<self.z+16:
            assert clock.vector is None and not c.flag(7)
            assert self.recalc<=clock.instruction_pc<self.recalc_end
            offset=addr-self.z-12
            assert offset not in self.partial
            self.partial.add(offset)
            self.target_writes.append(dict(cycle=clock.now(),pc=hex(clock.instruction_pc),offset=offset,value=value))
            if len(self.partial)==4:
                self.partial.clear();self.geometry(c)
                live=bytes(c.mem[self.offset:self.offset+14])
                assert live in self.allowed_live_offsets()
                expected=self.shape+struct.unpack('<iihi',live)[3]
                assert c.get(self.z+12,4,True)==expected,(c.get(self.z+12,4,True),expected,live.hex(),c.get(self.xy,4,True),c.get(self.xy+4,4,True),c.get(self.layers+12,4,True))
                self.targets.append(dict(cycle=clock.now(),target=expected,offsetHex=live.hex()))

    def pulse_target_allowed(self,target):
        return target==self.after

    def allowed_live_offsets(self):
        return (self.profile.offset_bytes(self.scale),self.profile.offset_bytes(self.scale,True))

    def can_finish(self):
        return super().can_finish() and self.fg.c.get(self.z+16,4,True)==self.after

    def report(self,result,x_rises,e_rises):
        out=super().report(result,x_rises,e_rises)
        assert not self.partial and self.targets and self.pulses
        assert self.targets[0]['target']==self.before and self.targets[-1]['target']==self.after
        first=next(t for t in self.targets if t['target']==self.after)
        assert all(t['target']==(self.before if t['cycle']<first['cycle'] else self.after) for t in self.targets)
        assert out['lastPublicationCycle']<first['cycle']<self.pulses[0]['rise']
        assert sum(p['sign'] for p in self.pulses)==self.after-self.before
        assert len(self.pulses)==abs(self.after-self.before)
        assert self.pulses[-1]['rise']<x_rises[-1]
        self.geometry(self.fg.c)
        assert self.fg.c.get(self.z+16,4,True)==self.after
        out['scope']='finite actual active CMP measured slot and retained SenseOffset transfer; constant nonzero clamped shape, no ECMP, zero heat; no physical hardware or arbitrary-load timing proof'
        out['activeCmp']=dict(initialTarget=self.before,finalTarget=self.after,nominalZ=self.nominal,shapeSteps=self.shape,
            xClampSteps=self.x_limit,yClampSteps=self.y_limit,targets=self.targets,targetWrites=self.target_writes,
            physicalZPulses=self.pulses,readbackBeforeOffsetBeforeTargetBeforePulse=True,
            observedPublishToTargetCycles=first['cycle']-out['lastPublicationCycle'],
            observedPublishToSettledCycles=self.pulses[-1]['rise']-out['lastPublicationCycle'])
        return out


def replay_active_cmp(mod,img,irq,transport,direction,control_order='early'):
    assert direction in ('down','partial-up')
    profile=ProfileSeed(slot=2,xs=(40,57,73),ys=(30,51),depths=(19,0,37,5,21,33),reference=16000,
        manual=10 if direction=='down' else 15,sense=15 if direction=='down' else 2,
        delta=5 if direction=='down' else -5)
    lines=tuple(range(1,21));frames=checked_frames(lines,'binary-v2')
    def run(tx):
        ee=ReadyAtAddressStart(profile.image());rx=UsartRx([],peripheral_first=True)
        host=CreditHost(rx,frames,credit=127,start=85*16000,frame_period=16000)
        witness=ActiveCmpWitness(ee,frames,[],host,profile)
        try:
            return trial(mod,img,MotionPathCharge(irq),((SEGMENT_SLOTS,SEGMENT_SLOTS,1,1310),)*3,MAXIMUM_RATE,0,True,
                40 if img.board=='RF2000v2' else 36,False,rx=rx,rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
                    timer_read_order='early-before-clock',panel_bed_down=PRESS if profile.delta>0 else None,
                    panel_bed_up=PRESS if profile.delta<0 else None,
                    twi_options=dict(eeprom=ee,sensor=dict(ready_cycle=2080000),control_read_order=control_order)),
                foreground=True,dms=True,tx=tx,tx_bounds=transmitter_bounds(transport),commands=lines,
                command_mode='binary-v2',mesh_service=witness)
        except AssertionError as error:
            witness.diagnose(error);raise
    rows=replay_store_orders(run)
    for r in rows:
        m=r['actualMeshLiveService'];a=m['activeCmp']
        print('Active CMP',img.board,direction,control_order,m['observedServiceCycles'],a['initialTarget'],a['finalTarget'],len(a['physicalZPulses']),flush=True)
    return rows
