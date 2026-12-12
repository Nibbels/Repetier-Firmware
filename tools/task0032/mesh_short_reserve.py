"""Finite real header edit with a deliberately short ready queue tail.

This separate prefix ends at completed EEPROM publication and physical
X/E settlement. It does not replace the longer DMS/command/thermal gates.
Independent periods and floor targets apply to every physical slot,
including one-slot segments. The nested trial checks the realized lead
against the locked setter balance on each vector. The first partly elapsed slot is not counted
in the reserve lower bound. No claim about planner refill or arbitrary
program/clock timing follows.
"""
import bisect
import hashlib
from advance_arrival import fixed_profile_slots, fixed_lead_sequence
from advance_chain_linked import PREPARED_ACCELERATION, primary_edge_timing
from mesh_live_linked import MeshLiveWitness, ReadyAtAddressStart, PRESS, MAXIMUM_RATE, initial_image, header, HEADER_ADDRESS
from nested_e_linked import MotionPathCharge, receiver_bounds, transmitter_bounds, trial
from printline_layout import QUEUE_METADATA, SLOT_SIZE
from command_foreground import checked_frames, acknowledgements
from usart_rx import UsartRx
from usart_tx import replay_store_orders


class PrefixReached(Exception):
    def __init__(self,row):self.row=row


class ShortReserveWitness(MeshLiveWitness):
    def __init__(self,ee,frames,wire,segments,reserve_case):
        super().__init__(ee,frames,wire)
        self.segments=segments;self.reserve_case=reserve_case
        self.expected_periods,_,_,roots=fixed_profile_slots([s[0] for s in segments],MAXIMUM_RATE,PREPARED_ACCELERATION,1000)
        self.expected_floor_targets=fixed_lead_sequence(segments,roots,1000)
        self.queue_rows=[];self.last_count=len(segments)
        self.empty_cycle=None

    def queue_snapshot(self):
        c=self.fg.c;meta=self.queue+QUEUE_METADATA
        active,count=c.get(meta,2),c.mem[meta+4]
        assert active and 1<=count<=len(self.segments)
        assert (active-self.queue)%SLOT_SIZE==0
        from printline_layout import REMAINING
        return dict(active=active,count=count,activeRemaining=c.get(active+REMAINING,4))

    def checked_motion_vector(self,now,slots,nominal,periods,x_rises,e_rises,floor_targets,extra_leads,net_base,net_e,lead,pending,requests):
        fg=self.fg;c=fg.c;clock=fg.clock;meta=self.queue+QUEUE_METADATA;count=c.mem[meta+4]
        assert count<=self.last_count
        if count!=self.last_count:
            assert count==self.last_count-1
            self.queue_rows.append(dict(cycle=now,count=count,completedSlots=sum(slots)))
            self.last_count=count
            if not count:self.empty_cycle=now
        if count or pending or requests or clock.due is not None or not self.stores:return
        if c.symget('TwiTransfer::active_',2):return
        if bytes(c.mem[self.offset:self.offset+14])!=self.profile.offset_bytes(self.scale,True):return
        assert self.empty_cycle is not None and not lead and not extra_leads
        assert slots==[s[0] for s in self.segments] and nominal==[s[1] for s in self.segments]
        assert periods==self.expected_periods and floor_targets==self.expected_floor_targets
        assert net_base==net_e==sum(s[1] for s in self.segments)
        assert c.symget('Printer::xyMotion',4,0,signed=True)==c.symget('Printer::xyMotion',4,8,signed=True)==1000+sum(slots)
        timing=primary_edge_timing(periods,x_rises,MAXIMUM_RATE)
        assert not c.symget('Printer::blockAll') and not c.symget('Printer::printJob',1,5)
        assert not c.symget('UsbSerial::lossFlags_') and not clock.rx.dropped
        assert len(clock.rx.reads)==len(self.wire) and all(not r['status'] for r in clock.rx.reads)
        assert len(self.wire)<=63
        rx_report=clock.rx.report()
        assert rx_report['fifo2Certificate']['sufficient'] and rx_report['dorEvents']==0
        assert clock.rx_invocations==len(self.wire)
        wire_values=[v for _,_,v in self.wire]
        assert [(r['start'],r['complete'],r['value']) for r in clock.rx.reads]==self.wire
        retired=len(fg.rx_reads)
        assert [r['value'] for r in fg.rx_reads]==wire_values[:retired]
        assert [r['index'] for r in fg.rx_reads]==list(range(retired))
        assert [r['value'] for r in fg.rx_tails]==list(range(1,retired+1))
        assert c.mem[fg.rx_base+128]==len(wire_values) and c.mem[fg.rx_base+129]==retired
        assert list(c.mem[fg.rx_base+retired:fg.rx_base+len(wire_values)])==wire_values[retired:]
        wire_ack=bytes(r['value'] for r in clock.tx.completed)
        assert acknowledgements(tuple(range(1,len(self.frames)+1))).startswith(wire_ack)
        ee=[fg.dms.twi.transactions[f['id']-1] for f in fg.dms.external_frames]
        assert ee and self.queue_at_start
        begin=ee[0]['startWrite'];publish=max(s['cycle'] for s in self.stores)
        assert len(self.eeprom.programs)==1 and self.eeprom.pending is None
        program=self.eeprom.programs[0];assert program['address']==HEADER_ADDRESS and bytes(program['data'])==header(5)
        write,=[t for t in ee if t['addressByte']==0xa0 and len(t['transmitted'])>2]
        polls=[t for t in ee if t['addressByte']==0xa0 and not t['transmitted']]
        pointer,=[t for t in ee if t['addressByte']==0xa0 and len(t['transmitted'])==2]
        read,=[t for t in ee if t['addressByte']==0xa1]
        assert ee==[write,*polls,pointer,read] and polls and polls[-1]['addressAccepted']
        assert len(polls)>1 and all(not t['addressAccepted'] for t in polls[:-1])
        assert bytes(r['value'] for r in write['transmitted'])==HEADER_ADDRESS.to_bytes(2,'big')+header(5)
        assert write['stopComplete']==program['stopCycle'] and program['committedCycle']==program['stopCycle']+80000
        assert bytes(r['value'] for r in pointer['transmitted'])==HEADER_ADDRESS.to_bytes(2,'big')
        assert program['committedCycle']<read['startWrite'] and read['addressAccepted']
        assert bytes(r['value'] for r in read['received'])==header(5)
        assert [r['address'] for r in read['received']]==list(range(HEADER_ADDRESS,HEADER_ADDRESS+18))
        assert begin<read['stopComplete']<publish
        assert all(read['stopComplete']<s['cycle'] for s in self.stores if s['value'])
        expected=self.profile.image(True);assert self.eeprom.memory==expected
        assert bytes(c.mem[self.mesh:self.mesh+self.mesh_size])==self.mesh_initial
        assert any(begin<r['readComplete']<publish for r in clock.rx.reads)
        assert not any(begin<r['cycle']<read['stopComplete'] for r in fg.rx_reads)
        thermal,=fg.calls[fg.thermal]['completed']
        assert begin<thermal['start']<thermal['end']<publish and len(fg.peripherals.watchdog_resets)==1
        feed,=fg.calls[fg.feed]['completed'];deadline,=fg.peripherals.deadline_writes
        reset,=fg.peripherals.watchdog_resets
        assert thermal['start']<feed['start']<deadline['cycle']<reset['cycle']<feed['end']<thermal['end']
        assert not fg.peripherals.get('heaterLeaseFailed') and not c.mem[0x71]
        assert all(not c.mem[pin+2]&(1<<bit) for pin,bit in fg.peripherals.off_outputs)
        completed=bisect.bisect_left(x_rises,begin)
        at=self.queue_at_start
        idx=(at['active']-self.queue)//SLOT_SIZE
        assert completed==sum(s[0] for s in self.segments[:idx])+self.segments[idx][0]-at['activeRemaining']
        assert at['count']==len(self.segments)-idx
        remaining=len(x_rises)-completed;assert remaining>0
        # All full *future* periods are independent lower bounds on
        # physical gaps. Exclude the current partially elapsed period.
        lower=sum(self.expected_periods[completed+1:])
        assert x_rises[-1]-begin>=lower
        assert len([r for r in self.queue_rows if begin<r['cycle']<publish])>=3
        actual=x_rises[-1]-publish
        reserve_case=self.reserve_case
        if self.reserve_case=='boundary':
            # Keep the seven-slot witness and its positive observed tail.
            # A positive observed tail does NOT establish a sufficient
            # conservative reserve. The matrix requires a strict sufficient
            # witness independently, extending the fixture to eight slots
            # if any boundary ordering lacks that proof.
            assert actual>0,(lower-(publish-begin),actual,at,begin,publish)
            reserve_case='sufficient' if lower>publish-begin else 'unproved'
        if reserve_case=='sufficient':
            assert lower>publish-begin and actual>0,(lower-(publish-begin),actual,at,begin,publish)
        elif reserve_case=='exhausted':
            assert actual<0 and self.empty_cycle<publish,(lower-(publish-begin),actual,at,begin,publish)
        else:
            assert reserve_case=='unproved' and lower<=publish-begin
        row=dict(scope=__doc__,releaseProof=False,board=c.img.board,segments=self.segments,
            reserveCase=reserve_case,requestedReserveCase=self.reserve_case,
            queueAtStart=at,completedAtStart=completed,
            remainingSlotsAtStart=remaining,firstStartCycle=begin,lastPublicationCycle=publish,
            observedServiceCycles=publish-begin,derivedRemainingSlotTimeLowerCycles=lower,
            derivedRemainingReserveLowerAfterObservedService=lower-(publish-begin),
            observedFinalPhysicalXCycle=x_rises[-1],observedFinalPhysicalECycle=e_rises[-1],
            observedQueueEmptyCycle=self.empty_cycle,observedLastXMinusPublicationCycles=actual,
            completedSlots=sum(slots),physicalERises=len(e_rises),expectedPeriods=periods,
            actualXRises=x_rises,actualERises=e_rises,queueRetirements=self.queue_rows,edgeTiming=timing,
            eepromTransactions=ee,controlReadTies=fg.dms.twi.control_read_ties,
            finalImageSha256=hashlib.sha256(expected).hexdigest(),offsetStores=self.stores,
            actualThermalCall=thermal,watchdogPass=fg.peripherals.watchdog_resets[0],
            actualRx=rx_report,ordinaryRxRetired=retired,actualAckHex=wire_ack.hex(),
            maximumOfferedHostBytes=len(wire_values),hardwareDOR=0,firmwareLossFlags=0,
            scopeEndsBeforeFullDmsAndCommandRetirement=True)
        raise PrefixReached(row)


def replay_short_reserve(mod,img,irq,transport,short_count,control_order='early'):
    reserve_case={4:'exhausted',6:'unproved',7:'boundary',8:'sufficient'}[short_count]
    segments=((128,128,1,1310),)*2+((1,1,1,1310),)*short_count+((4,4,1,1310),)
    lines=tuple(range(1,7));frames=checked_frames(lines,'binary-v2');payload=b''.join(frames)
    start=98*16000;wire=[(start+i*640,start+i*640+616,v) for i,v in enumerate(payload)]
    assert len(wire)==60
    def run(tx):
        ee=ReadyAtAddressStart(initial_image());rx=UsartRx(wire,peripheral_first=True)
        witness=ShortReserveWitness(ee,frames,wire,segments,reserve_case)
        try:
            trial(mod,img,MotionPathCharge(irq),segments,MAXIMUM_RATE,0,True,
                40 if img.board=='RF2000v2' else 36,False,rx=rx,rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
                    timer_read_order='early-before-clock',panel_bed_down=PRESS,
                    twi_options=dict(eeprom=ee,sensor=dict(ready_cycle=2080000),control_read_order=control_order)),
                foreground=True,dms=True,tx=tx,tx_bounds=transmitter_bounds(transport),commands=lines,
                command_mode='binary-v2',mesh_service=witness)
        except PrefixReached as result:return result.row
        except AssertionError as error:
            witness.diagnose(error);raise
        raise AssertionError('short reserve prefix endpoint not reached')
    rows=replay_store_orders(run)
    for r in rows:print('Mesh short reserve',img.board,short_count,r['reserveCase'],control_order,r['observedServiceCycles'],r['derivedRemainingReserveLowerAfterObservedService'],r['observedLastXMinusPublicationCycles'],flush=True)
    return rows


def replay_short_reserve_matrix(mod,img,irq,transport):
    """Retain 4/6/7-slot witnesses; require a strict sufficient case."""
    def run(count):
        rows=replay_short_reserve(mod,img,irq,transport,count,'early')
        if any(row['controlReadTies'] for row in rows):
            rows.extend(replay_short_reserve(mod,img,irq,transport,count,'late'))
        return rows
    rows=run(4)+run(6)
    boundary=run(7)
    rows.extend(boundary)
    if not all(row['reserveCase']=='sufficient' for row in boundary):
        sufficient=run(8)
    else:
        sufficient=boundary
    assert sufficient and all(row['reserveCase']=='sufficient' and
        row['derivedRemainingReserveLowerAfterObservedService']>0 and
        row['observedLastXMinusPublicationCycles']>0 for row in sufficient)
    if sufficient is not boundary:rows.extend(sufficient)
    return rows
