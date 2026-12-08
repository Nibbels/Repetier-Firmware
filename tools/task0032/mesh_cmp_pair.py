"""One actual continuous DOWN/UP pair on settled active measured CMP.

The first key persists +5 um. The second consumes 5 um retained SenseOffset
without changing the persisted header. Do not synthesize a second warm start.
All shared healthy linked motion/DMS/USART/thermal checks still apply.
"""
import struct
from mesh_live_linked import MeshLiveWitness, ReadyAtAddressStart, PRESS, MAXIMUM_RATE, SEGMENT_SLOTS
from mesh_active_cmp import ActiveCmpWitness
from mesh_profile_seed import ProfileSeed
from mesh_host_credit import CreditHost
from command_foreground import checked_frames
from nested_e_linked import MotionPathCharge, receiver_bounds, transmitter_bounds, trial
from usart_rx import UsartRx
from usart_tx import replay_store_orders

UP=(132*16000,168*16000)


class PairWitness(ActiveCmpWitness):
    def prepare(self,c):
        super().prepare(c)
        p=self.profile
        assert p.delta==5 and p.sense>=5
        self.up=ProfileSeed(slot=p.slot,xs=p.xs,ys=p.ys,depths=p.depths,
                            reference=p.reference,manual=p.next_manual,sense=p.next_sense,delta=-5)
        assert self.up.header()==self.up.header(True)==p.header(True)
        assert self.up.offset_bytes(self.scale)==p.offset_bytes(self.scale,True)
        assert self.shape+struct.unpack('<iihi',self.up.offset_bytes(self.scale,True))[3]==self.before
        self.offset_groups=[];self.offset_part=[]

    def storage_stores(self):
        assert len(self.offset_groups)==2 and not self.offset_part
        return self.offset_groups[0]

    def final_offset_bytes(self):
        return self.up.offset_bytes(self.scale,True)

    def allowed_live_offsets(self):
        return (*super().allowed_live_offsets(),self.final_offset_bytes())

    def pulse_target_allowed(self,target):
        assert self.offset_groups
        return target==(self.after if len(self.offset_groups)==1 else self.before)

    def store(self,addr,value):
        super().store(addr,value)
        if self.offset<=addr<self.offset+14:
            row=self.stores[-1]
            assert row['vector'] is None and len(self.offset_groups)<2
            self.offset_part.append(row)
            if len(self.offset_part)==14:
                assert {r['offset'] for r in self.offset_part}==set(range(14))
                group=len(self.offset_groups)
                expected=(self.profile.offset_bytes(self.scale,True) if group==0 else self.final_offset_bytes())
                assert bytes(self.fg.c.mem[self.offset:self.offset+14])==expected
                assert self.offset_part[0]['cycle']>=(PRESS[0] if group==0 else UP[0])
                if group==1:
                    assert self.pulses and len(self.pulses)==self.after-self.before
                    assert all(p['sign']==1 for p in self.pulses)
                    assert self.pulses[-1]['rise']<self.offset_part[0]['cycle']
                self.offset_groups.append(self.offset_part);self.offset_part=[]

    def can_finish(self):
        return (MeshLiveWitness.can_finish(self) and len(self.offset_groups)==2
                and self.fg.c.get(self.z+16,4,True)==self.before)

    def report(self,result,x_rises,e_rises):
        out=MeshLiveWitness.report(self,result,x_rises,e_rises)
        assert not self.partial and self.targets and self.pulses
        first=next(t for t in self.targets if t['target']==self.after)
        second=next(t for t in self.targets if t['cycle']>first['cycle'] and t['target']==self.before)
        assert all(t['target']==(self.after if first['cycle']<=t['cycle']<second['cycle'] else self.before) for t in self.targets)
        up=self.offset_groups[1];up_first=up[0]['cycle'];up_last=up[-1]['cycle']
        assert out['lastPublicationCycle']<first['cycle']<self.pulses[0]['rise']
        n=self.after-self.before
        assert [p['sign'] for p in self.pulses]==[1]*n+[-1]*n
        assert self.pulses[n-1]['rise']<up_first<=up_last<second['cycle']<self.pulses[n]['rise']
        assert self.pulses[-1]['rise']<x_rises[-1]
        self.geometry(self.fg.c)
        assert self.fg.c.get(self.z+16,4,True)==self.before
        # All actual external transactions were already checked by the
        # single-write header witness; none may start during/after UP.
        assert all(t['startWrite']<up_first for t in self.fg.dms.external_frames)
        assert out['program']['committedCycle']<up_first and len(self.eeprom.programs)==1
        assert self.eeprom.memory==self.up.image(True)==self.profile.image(True)
        out['scope']=__doc__
        out['continuousPair']=dict(downPress=list(PRESS),upPress=list(UP),
            initialTarget=self.before,downTarget=self.after,finalTarget=self.before,
            initialOffsetHex=self.profile.offset_bytes(self.scale).hex(),
            downOffsetHex=self.profile.offset_bytes(self.scale,True).hex(),finalOffsetHex=self.final_offset_bytes().hex(),
            upOffsetStores=up,downTargetCycle=first['cycle'],upTargetCycle=second['cycle'],
            targets=self.targets,targetWrites=self.target_writes,physicalZPulses=self.pulses,
            eepromPrograms=1,additionalUpPrograms=0)
        return out


def replay_cmp_pair(mod,img,irq,transport,control_order='early'):
    profile=ProfileSeed(slot=2,xs=(40,57,73),ys=(30,51),depths=(19,0,37,5,21,33),reference=16000,
        manual=10,sense=15,delta=5)
    lines=tuple(range(1,21));frames=checked_frames(lines,'binary-v2')
    def run(tx):
        ee=ReadyAtAddressStart(profile.image());rx=UsartRx([],peripheral_first=True)
        host=CreditHost(rx,frames,credit=127,start=85*16000,frame_period=16000)
        witness=PairWitness(ee,frames,[],host,profile)
        try:
            return trial(mod,img,MotionPathCharge(irq),((SEGMENT_SLOTS,SEGMENT_SLOTS,1,1310),)*3,MAXIMUM_RATE,0,True,
                40 if img.board=='RF2000v2' else 36,False,rx=rx,rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
                    timer_read_order='early-before-clock',panel_bed_down=PRESS,panel_bed_up=UP,
                    twi_options=dict(eeprom=ee,sensor=dict(ready_cycle=2080000),control_read_order=control_order)),
                foreground=True,dms=True,tx=tx,tx_bounds=transmitter_bounds(transport),commands=lines,
                command_mode='binary-v2',mesh_service=witness)
        except AssertionError as error:
            witness.diagnose(error);raise
    rows=replay_store_orders(run)
    for r in rows:
        m=r['actualMeshLiveService'];p=m['continuousPair']
        print('Mesh continuous pair',img.board,control_order,p['initialTarget'],p['downTarget'],p['finalTarget'],len(p['physicalZPulses']),flush=True)
    return rows
