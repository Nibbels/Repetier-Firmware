"""Actual nested T0A in T1 using the pinned instruction interpreter.

The default trace admits only the physical E compare and observes RX gaps.
Separate RX cases execute the real receive ISR with a FIFO/shift event
model. Additional declared warm cases execute PWM/OVF with persistent
Timer0/3/5 and ADC state; separate cases continue the real main PC/stack,
consume comment RX and complete a regular zero-demand thermal pass.
T1 retains the single-slot queue and self-mask. Separate TX cases execute
the actual UDRE consumer. Powered heater leases and general response
bounds remain outside these finite experiments.
"""
import printline_layout as pl
from collections import deque
from advance_chain_linked import (OUTPUT, PREPARED_ACCELERATION, prepare_chain,
                                  MotionPathCharge, signed_epoch_trace, other_queue_reason,
                                  primary_edge_timing)
from advance_arrival import NominalChainEnvelope, PreparedQueueEnvelope, projected_lead
from timer0_compare import compare_times
from usart_rx import UsartRx, rx_ring_size


class StampAccessWitness:
    """Diagnostic-only observation of the actual linked batch/stamp accesses.

    Read-only observation; the separate foreground_stamp_order verifier may
    accept only an independently witnessed finite stamp difference. A post-tie
    instruction/address/MMIO digest supplements the explicit stamp accesses.
    """
    def __init__(self, clock):
        from peripheral_fixture import ram_symbol
        import hashlib
        import struct
        self.clock = clock
        self.c = clock.c
        img = self.c.img
        self.words = {}
        self.addresses = set()
        for part in ('heaterBatchStart', 'heaterBatchValid', 'heaterBatchPrevious',
                     'heaterSampleStamp', 'heaterSampleState', 'requestedDuty'):
            name = ram_symbol(img, part)
            addr, size = img.addr(name), img.sizes[name]
            assert addr >= 0x200 and size > 0
            self.words[part] = dict(symbol=name, address=addr, size=size)
            self.addresses.update(range(addr, addr+size))
        # Also capture the actual Timer3 low/high reads and overflow flag.
        self.addresses.update((0x94, 0x95, 0x38))
        self.events = []
        self.digest = hashlib.sha256()
        self.pack = struct.Struct('<BIIB').pack
        self.instructions = self.accesses = self.mmio_writes = 0

    def tied(self):
        return any(t['timer'] == 3 for t in self.clock.peripherals.timer_read_ties)

    def boundary(self, pc):
        if self.tied():
            self.digest.update(self.pack(0, self.clock.now(), pc, 0))
            self.instructions += 1

    def access(self, addr, value=None):
        if self.tied():
            # Address sequence for all executed CPU read/write hooks.
            # Include actual external MMIO write bytes, not internal
            # register/SREG/SP values or transient SRAM values.
            kind = 1 if value is None else 2
            data = 0
            if value is not None and 0x20 <= addr < 0x200 and addr not in (0x5d, 0x5e, 0x5f):
                kind = 3
                data = value & 255
                self.mmio_writes += 1
            self.digest.update(self.pack(kind, self.clock.now(), addr, data))
            self.accesses += 1
        if value is not None and addr in self.addresses:
            self.event(addr, value, 'write')

    def event(self, addr, value, op):
        clock = self.clock
        active = clock.peripheral_active
        vector = active['vector'] if active is not None else clock.vector
        self.events.append(dict(cycle=clock.now(), pc=clock.instruction_pc,
            vector=vector, address=addr, value=value & 255, operation=op))

    def report(self):
        # Push/pop bypass the normal SRAM hooks in the interpreter.
        # The observed minimum SP must exclude these static watched objects.
        assert self.c.minsp > max(a for a in self.addresses if a >= 0x200)
        return dict(words=self.words, events=self.events,
                    minimumSp=self.c.minsp, postTieInstructions=self.instructions,
                    postTieAccesses=self.accesses, postTieMmioWrites=self.mmio_writes,
                    postTieExecutionSha256=self.digest.hexdigest(),
                    releaseProof=False)


class NestedE:
    """Instruction-boundary dispatch and exact timer/debt bookkeeping."""
    def __init__(self,c,defer_sreg,cmp_gate=None,*,entry_gate=None,cmp_pre_gate=None,rx=None,rx_bounds=None,peripherals=None,
                 tx=None,tx_bounds=None):
        self.c=c;self.defer_sreg=defer_sreg
        self.entry_gate=entry_gate;self.entry_gate_visits=0
        self.cmp_gate=cmp_gate;self.cmp_gate_visits=0
        self.cmp_pre_gate=cmp_pre_gate;self.cmp_pre_gate_visits=0
        self.entry=0;self.t1_elapsed=0;self.vector=None
        self.stop_pc=0x3fffe;self.stop_returns=[];self.foreground=None
        self._due=None;self.arm=None;self.sample=None;self.overflow_cleared=0
        from peripheral_fixture import e_compare_sites
        if peripherals is None:
            self.arm_sites, self.start_clear = e_compare_sites(c.img)
        else:
            self.arm_sites, self.start_clear = peripherals.arm_sites, peripherals.start_clear
        self.masked_start = None
        self.peripherals=peripherals;self.peripheral_active=None;self.peripheral_records=[]
        self.nested_peripherals={22:0,23:0};self.instruction_pc=None
        self.partial=set();self.before=0;self.base_stores=[]
        self.active=None;self.resume=None;self.records=[]
        self.rx=rx;self.rx_bounds=rx_bounds;self.rx_active=None;self.rx_records=[]
        assert (rx is None)==(rx_bounds is None)
        self.rx_invocations=self.nested_rx_count=self.rx_max_own=0
        self.rx_max_prefix=0;self.instruction=None
        self.foreground_sph=None
        self.tx=tx;self.tx_bounds=tx_bounds;self.tx_active=None;self.tx_records=[]
        self.tx_history=[];self.tx_masks=[];self.nested_tx_count=0
        self.rx_status_ties=[]
        assert (tx is None)==(tx_bounds is None)
        if tx is not None:
            self.tx_base=c.img.addr('UsbSerial::tx_')
            assert c.img.sizes['UsbSerial::tx_']==66
            self.tx_writes={self.tx_base+65,c.img.addr('UsbSerial::lossFlags_'),
                            0xc1,0xc6,0x5b,0x5c,0x5f}
        if rx is not None:
            ring=c.img.addr('UsbSerial::rx_')
            # Payload/head, sticky loss, and legitimate CPU restores.
            # RX owns neither the ring tail nor any motion/GPIO state.
            self.rx_writes=set(range(ring,ring+rx_ring_size(c.img)+1))|{c.img.addr('UsbSerial::lossFlags_'),0x5b,0x5c,0x5f}
        self.stamp_witness=None
        self.nested_count=0;self.previous=False
        self.rx_gap_start=None;self.rx_gap_pc=None;self.rx_gap_record_start=0
        self.rx_longest=None;self.rx_long_gaps=0
        self.rx_admission_opportunities=0
        self.debt=c.img.addr(OUTPUT)
        self.lead_pc=None
        self.lead_calls=[]
        self.original_read=c.read;self.original_write=c.write
        self.original_boundary=c.boundary
        c.read=self.read;c.write=self.write;c.boundary=self.boundary

    def watch_lead(self):
        # Only the motion trials require this linked symbol. Synthetic
        # transport and foreground-only images have no Advance routine.
        self.lead_pc,=(addr for name,addr in self.c.img.symbols.items()
                       if name.startswith('ExtrusionOutput::setLeadSteps('))

    def now(self):
        return self.entry+self.c.cy

    def at_return(self,pc):
        return pc==self.stop_pc and self.c.return_stack==self.stop_returns

    def hardware_entry(self,pc):
        c=self.c
        c.pushreturn(pc);c.setflag(7,0)
        if self.foreground is not None:self.foreground.observe_mask(self.now(),False)
        c.cy+=5

    @property
    def due(self):
        return self.peripherals.e_due if self.peripherals is not None else self._due

    def rx_tx_flags(self, cycle):
        """TX bits sampled by the RX vector's two-cycle UCSR0A load."""
        if self.tx is None:
            return 0x20
        tx = self.tx
        end = cycle + 1
        tx.advance(cycle)
        event = cycle if tx.last_event == cycle else tx.next_event
        if event is None or event > end:
            return tx.flags(cycle, end)

        # Both TX sampling orders converge at ANDI. The intervening loads
        # neither use r24 nor enable interrupts. Check the executed image.
        c = self.c
        pc = self.instruction_pc
        assert self.rx_active is not None and not c.flag(7)
        assert self.active is self.peripheral_active is self.tx_active is None
        assert pc == c.img.symbols['__vector_25'] + 0x18
        assert c.img.code[pc][:3] == (4, 'lds', ('r24', '0x00C0'))
        assert c.img.code[pc+4][:3] == (4, 'lds', ('r18', '0x00C6'))
        assert c.img.code[pc+8][:3] == (4, 'lds', ('r25', '0x%04X' % c.img.addr('UsbSerial::lossFlags_')))
        assert c.img.code[pc+12][:3] == (2, 'andi', ('r24', '0x1C')), 'RX status mask changed'
        # TX and RX events are independent, but the error mask is observable.
        # Prove the existing receive head and its associated error bits at
        # both possible sampling endpoints; never discard an RX event.
        self.rx.assert_stable_status_head(cycle, end)
        # Use the state at the first endpoint. The outer clock owns subsequent
        # TX progress, including an event at the last endpoint of this load.
        flags = tx.status_bits
        self.rx_status_ties.append(dict(readPc=pc, accessCycle=cycle, endCycle=end,
                                        txEventCycle=event, sampledTxBits=flags))
        return flags

    def read(self,addr):
        witness=self.stamp_witness
        if witness is not None:witness.access(addr)
        if addr in (0xc0,0xc1,0xc2,0xc4,0xc5,0xc6):
            if self.tx is not None and addr==0xc1:
                assert self.tx_active is not None or (self.vector is None and self.foreground is not None)
                assert self.c.mem[addr] in (0x98,0xb8)
                return self.c.mem[addr]
            # Only actual RX execution may observe USART state. The old
            # hypothetical-gap trace still forbids every USART access.
            assert self.rx_active is not None and addr in (0xc0,0xc6),hex(addr)
            _,op,args,_=self.instruction
            assert op=='lds' and int(args[1],0)==addr
            if addr==0xc0:
                flags=self.rx_tx_flags(self.now())
                return self.rx.status(self.now(),tx_status=flags)
            # The pinned CPU calls read after LDS's first charged cycle.
            # Record/release at its end; test both equal-cycle event orders.
            return self.rx.begin_read(self.now(),self.now()+1)
        c=self.c
        if self.vector is None and self.foreground is not None:
            ring=self.foreground.rx_base
            if ring<=addr<ring+self.foreground.rx_size:
                self.foreground.observe_rx_read(self.instruction_pc,self.now(),addr-ring,c.mem[addr])
        if self.peripherals is not None:
            end=self.now()+int(self.instruction[1] in ('lds','ld','ldd'))
            value=self.peripherals.read(addr,self.now(),end,self.instruction[1],self.instruction_pc)
            if value is not None:
                if witness is not None and addr in witness.addresses:witness.event(addr,value,'read')
                if addr==0x46 and self.instruction_pc in self.arm_sites:
                    assert self.sample is None and self.arm is None
                    self.sample=(self.now(),value)
                return value
        if addr==0x46:
            assert self.sample is None and self.arm is None
            self.sample=(self.now(),(self.now()//64)&255)
            return self.sample[1]
        if addr==0x35:
            value=c.mem[addr]&~3
            if self.now()//16384>self.overflow_cleared:value|=1
            if self.due is not None and self.now()>=self.due:value|=2
            return value
        if addr==0x84:
            assert self.vector==17 and self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None
            c.tcnt_latch=self.t1_elapsed+c.cy
            assert c.tcnt_latch<61001
            return c.tcnt_latch&255
        if addr==0x85:
            assert self.vector==17 and self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None
            return c.tcnt_latch>>8
        value=self.original_read(addr)
        if witness is not None and addr in witness.addresses:witness.event(addr,value,'read')
        return value

    def write(self,addr,value):
        if self.stamp_witness is not None:self.stamp_witness.access(addr,value)
        if self.tx_active is not None:assert addr in self.tx_writes,('unexpected TX write',hex(addr))
        if self.tx_active is not None and addr==self.tx_base+65:
            assert self.tx_active['tailStoreCycle'] is None
            self.tx_active['tailStoreCycle']=self.now()
        if self.tx is not None and addr in (0xc1,0xc6):
            if addr==0xc6:
                assert self.tx_active is not None and self.instruction[1]=='sts'
                assert self.c.mem[0xc1]==0xb8
                self.tx.write(self.now(),value)
            else:
                old=self.c.mem[addr]
                assert (old,value) in ((0x98,0xb8),(0xb8,0x98))
                assert (value==0x98)==(self.tx_active is not None)
                assert self.tx_active is not None or (self.vector is None and self.foreground is not None)
                self.tx_masks.append(dict(cycle=self.now(),old=old,value=value))
                self.c.mem[addr]=value
            return
        assert addr not in (0xc0,0xc1,0xc2,0xc4,0xc5,0xc6),hex(addr)
        if self.rx_active is not None:assert addr in self.rx_writes,('unexpected RX write',hex(addr))
        c=self.c
        if addr==0x5e and self.vector is None and self.foreground is not None:
            self.foreground_sph=(self.instruction_pc,self.now())
        if addr==0x5f and value&0x80 and not c.flag(7) and self.vector is None and self.foreground is not None:
            # Microchip AVR-LibC FAQ, "Why are interrupts re-enabled in the
            # middle of writing the stack pointer?": an I-bit restore protects
            # the next SPL store. Preserve alternative SREG timing elsewhere.
            pc=self.instruction_pc
            if (self.foreground_sph==(pc-2,self.now()-1)
                    and c.img.code[pc-2][1:3]==('out',('0x3e','r29'))
                    and self.instruction[1:3]==('out',('0x3f','r0'))
                    and c.img.code.get(pc+2,())[1:3]==('out',('0x3d','r28'))):
                self.previous=True
        if self.vector is None and self.foreground is not None and addr==self.foreground.rx_base+self.foreground.rx_size+1:
            self.foreground.observe_rx_tail(self.instruction_pc,self.now(),value)
        if addr==0x47:
            assert self.sample is not None and self.arm is None
            if self.masked_start is not None:
                old, remaining = self.masked_start
                assert (old - self.sample[1]) % 256 > 1
                assert c.get(self.debt+9,4) == max(0, remaining-254)
                self.masked_start = None
            stamp,counter=self.sample
            ticks=(value-counter)&255
            assert 2<=ticks<=255
            if self.peripherals is None:equality,flag=compare_times(stamp,ticks)
            else:
                phase=self.peripherals.t0.phase
                equality=((stamp+phase)//64+ticks)*64-phase
                flag=equality+64
            self.arm=(stamp,equality,flag)
            self.sample=None
        if addr==0x35:
            if value&1 and self.peripherals is None:self.overflow_cleared=self.now()//16384
            if value&2 and self.instruction_pc == self.start_clear:
                assert value==2 and not c.flag(7) and not c.mem[0x6e]&2
                assert self.sample is None and self.arm is None and self.masked_start is None
                old = self.peripherals.t0.ocr[0] if self.peripherals is not None else c.mem[0x47]
                self.masked_start = (old, c.get(self.debt+9,4))
            elif value&2:
                assert self.arm is not None
                stamp,equality,flag=self.arm
                if self.peripherals is None:self._due=flag
                assert self.now()-stamp<65 and self.now()<equality
                self.arm=None
        if addr==0x6e and value&2 and self.masked_start is not None:
            # An unchanged old target on this or the following tick supplies
            # the first wakeup. No chunk has been consumed and no OCR was written.
            old, remaining = self.masked_start
            stamp, counter = self.sample
            distance = (old - counter) % 256
            assert distance <= 1 and not c.mem[0x6e]&2 and not c.flag(7)
            assert self.arm is None and c.get(self.debt+9,4) == remaining
            if self.peripherals is None:
                self._due = (stamp//64 + distance + 1)*64
            else:
                timer = self.peripherals.t0
                expected = ((stamp+timer.phase)//64 + distance + 1)*64 - timer.phase
                assert timer.ocr[0] == old and timer.due(2) == expected
            self.masked_start = self.sample = None
        if addr==0x6e and not value&2 and self.peripherals is None:self._due=None
        if self.debt<=addr<self.debt+2:
            assert not c.flag(7) and addr not in self.partial
            if not self.partial:self.before=c.get(self.debt,2,signed=True)
            self.partial.add(addr)
        if self.active is not None and addr==self.debt+13:
            if value!=c.mem[addr]:
                assert self.active["directionWrite"] is None
                # The electrical direction write precedes this owner-byte
                # publication, so this is a conservative later timestamp.
                self.active["directionWrite"]=self.now()
        if self.peripherals is None or not self.peripherals.write(addr,value,self.now(),self.instruction_pc):
            self.original_write(addr,value)
        if self.vector is None and self.foreground is not None and self.foreground.dms is not None:
            assert self.peripherals.foreground_active
            self.foreground.dms.store(addr,value)
        if self.vector is None and self.foreground is not None and self.foreground.commands is not None:
            self.foreground.commands.store(addr,value)
        if self.foreground is not None and self.foreground.planner is not None:
            self.foreground.planner.store(addr,value)
        mesh=getattr(self.foreground,'mesh_service',None)
        if mesh is not None:mesh.store(addr,value)
        if len(self.partial)==2:
            delta=c.get(self.debt,2,signed=True)-self.before
            if delta:
                dest=self.active["stores"] if self.active else self.base_stores
                dest.append((self.now(),delta))
            self.partial.clear()

    def begin_e(self,nested_pc=None):
        c=self.c
        assert self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None and self.due is not None and self.now()>=self.due
        assert c.mem[0x6e]&2 and not self.partial and self.arm is None
        self.active=dict(start=self.now(),due=self.due,stores=[],edge=len(c.edges),
            timeline=len(c.timeline),pending=c.symget(OUTPUT,2,signed=True),
            lead=c.symget(OUTPUT,2,2,signed=True),direction=c.symget(OUTPUT,1,13,signed=True),
            directionWrite=None)
        if self.peripherals is None:
            self._due=None
            c.mem[0x35]&=~2
        if nested_pc is not None:
            assert c.flag(7) and not c.mem[0x6f]&2
            self.resume=(nested_pc,len(c.return_stack),c.sp,bytes(c.r),c.sreg,bytes(c.mem[0x5b:0x5d]))
            self.hardware_entry(nested_pc);c.pc=21*4
            if self.peripherals is not None:self.peripherals.acknowledge(21,self.now())
            self.nested_count+=1

    def finish_e(self):
        c=self.c;v=self.active
        assert v is not None and not self.partial and self.arm is None
        assert c.symget(OUTPUT,2,2,signed=True)==v["lead"]
        pending=c.symget(OUTPUT,2,signed=True)
        direction=c.symget(OUTPUT,1,13,signed=True)
        edges=c.edges[v["edge"]:]
        assert not any(name in ("X","Y","Z","E1") for name,_,_ in edges)
        pulses=[(value,self.entry+t) for name,value,t in edges if name=="E0"]
        assert [x for x,_ in pulses]==([1,0] if v["pending"]!=pending else [])
        if pulses:
            sign=1 if v["pending"]>0 else -1
            assert direction==sign and pending==v["pending"]-sign
            assert [d for _,d in v["stores"]]==[-sign]
            assert ((c.mem[0x22]>>6)&1)==int(sign>0)
            rise,fall=pulses[0][1],pulses[1][1]
            assert fall-rise>=31
        else:
            assert not v["stores"]
            rise=fall=None
        aligned=direction if direction!=v["direction"] else 0
        assert not aligned or (aligned in (-1,1) and not pulses)
        assert bool(aligned)==(v["directionWrite"] is not None)
        v.update(end=self.now(),rise=rise,fall=fall,alignment=aligned)
        self.records.append(v)
        del c.edges[v["edge"]:]
        del c.timeline[v["timeline"]:]
        self.active=None

    def begin_rx(self,nested_pc=None):
        c=self.c
        assert self.rx is not None and self.rx.pending and (c.mem[0xc1]&0x90)==0x90
        assert self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None and not self.partial
        assert self.sample is None and self.arm is None
        self.rx_active=dict(start=self.now(),edge=len(c.edges),timeline=len(c.timeline),
            writes=len(c.timer_writes),reads=len(self.rx.reads),status=len(self.rx.status_reads),
            extrusion=bytes(c.mem[self.debt:self.debt+17]),timer1=bytes(c.mem[0x84:0x8c]))
        if nested_pc is not None:
            assert c.flag(7) and not c.mem[0x6f]&2
            self.resume=(nested_pc,len(c.return_stack),c.sp,bytes(c.r),c.sreg,bytes(c.mem[0x5b:0x5d]))
            self.hardware_entry(nested_pc);c.pc=25*4
            self.nested_rx_count+=1

    def finish_rx(self):
        c=self.c;v=self.rx_active
        assert v is not None and self.active is None and self.rx.pending_read is None
        assert len(c.edges)==v['edge'] and len(c.timer_writes)==v['writes']
        assert bytes(c.mem[self.debt:self.debt+17])==v['extrusion']
        assert bytes(c.mem[0x84:0x8c])==v['timer1']
        read,=self.rx.reads[v['reads']:]
        status,=self.rx.status_reads[v['status']:]
        assert status[1]==read['id'] and status[0]<read['readAccess']
        assert status[2]&0x1c == read['status']&0x1c, 'RX status/data error mismatch'
        own=self.now()-v['start'];prefix=read['readComplete']-v['start']
        assert 0<prefix<=self.rx_bounds['prefix'] and own<=self.rx_bounds['own']
        self.rx_records.append(dict(start=v['start'],end=self.now(),byteId=read['id']))
        self.rx_invocations+=1;self.rx_max_own=max(self.rx_max_own,own)
        self.rx_max_prefix=max(self.rx_max_prefix,prefix)
        del c.timeline[v['timeline']:]
        self.rx_active=None

    def begin_peripheral(self,vector,nested_pc=None):
        c=self.c
        assert self.peripherals is not None and vector in (22,23)
        assert self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None
        assert not self.partial and self.sample is None and self.arm is None
        self.peripheral_active=dict(vector=vector,start=self.now(),edge=len(c.edges),
            timeline=len(c.timeline),writes=len(c.timer_writes),regs=bytes(c.r),sreg=c.sreg,
            far=bytes(c.mem[0x5b:0x5d]),
            extrusion=bytes(c.mem[self.debt:self.debt+17]),timer1=bytes(c.mem[0x84:0x8c]))
        self.peripherals.begin(vector,self.now())
        if nested_pc is not None:
            assert c.flag(7) and not c.mem[0x6f]&2
            self.resume=(nested_pc,len(c.return_stack),c.sp,bytes(c.r),c.sreg,bytes(c.mem[0x5b:0x5d]))
            self.hardware_entry(nested_pc);c.pc=vector*4
            self.peripherals.acknowledge(vector,self.now())
            self.nested_peripherals[vector]+=1

    @property
    def tx_pending(self):
        return self.tx is not None and self.tx.udre and bool(self.c.mem[0xc1]&0x20)

    def begin_tx(self,nested_pc=None):
        c=self.c
        assert self.tx_pending and c.mem[0xc1]==0xb8
        assert self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None
        assert not self.partial and self.sample is None and self.arm is None
        ring=c.img.addr('UsbSerial::rx_');head,tail=c.mem[self.tx_base+64:self.tx_base+66]
        self.tx_active=dict(start=self.now(),edge=len(c.edges),timeline=len(c.timeline),
            writes=len(c.timer_writes),accepted=len(self.tx.accepted),head=head,tail=tail,
            tailStoreCycle=None,
            byte=c.mem[self.tx_base+tail],loss=c.symget('UsbSerial::lossFlags_'),
            rx=bytes(c.mem[ring:ring+rx_ring_size(c.img)+2]),extrusion=bytes(c.mem[self.debt:self.debt+17]),
            timer1=bytes(c.mem[0x84:0x8c]))
        if nested_pc is not None:
            assert c.flag(7) and not c.mem[0x6f]&2
            self.resume=(nested_pc,len(c.return_stack),c.sp,bytes(c.r),c.sreg,bytes(c.mem[0x5b:0x5d]))
            self.hardware_entry(nested_pc);c.pc=26*4
            self.nested_tx_count+=1

    def finish_tx(self):
        c=self.c;row=self.tx_active
        assert row is not None and self.active is None and self.rx_active is None and self.peripheral_active is None
        assert len(c.edges)==row['edge'] and len(c.timer_writes)==row['writes']
        assert bytes(c.mem[self.debt:self.debt+17])==row['extrusion']
        assert bytes(c.mem[0x84:0x8c])==row['timer1']
        ring=c.img.addr('UsbSerial::rx_')
        assert bytes(c.mem[ring:ring+rx_ring_size(c.img)+2])==row['rx']
        assert c.mem[self.tx_base+64]==row['head']
        writes=self.tx.accepted[row['accepted']:];count=int(row['head']!=row['tail'])
        assert len(writes)==count
        loss=row['loss']
        if count:
            byte,=writes;tail=(row['tail']+1)&63
            assert byte['value']==row['byte'] and c.mem[self.tx_base+65]==tail
            assert byte['accepted']-row['start'] in self.tx_bounds[1]['prefix']
            assert byte['accepted']<row['tailStoreCycle']<self.now()
            assert c.mem[0xc1]==0xb8
            if tail==c.symget('UsbSerial::resyncTxMarker_'):loss &= 0x7f
        else:
            assert c.mem[self.tx_base+65]==row['tail'] and c.mem[0xc1]==0x98
            assert row['tailStoreCycle'] is None
        assert c.symget('UsbSerial::lossFlags_')==loss
        own=self.now()-row['start']
        assert own in self.tx_bounds[count]['cycles'],('TX path cost',own,count)
        summary=dict(start=row['start'],end=self.now(),writes=count,tailBefore=row['tail'],
                     tailAfter=c.mem[self.tx_base+65],tailStoreCycle=row['tailStoreCycle'],
                     byteId=writes[0]['id'] if writes else None)
        self.tx_records.append(summary);self.tx_history.append(summary)
        del c.timeline[row['timeline']:]
        self.tx_active=None

    def finish_peripheral(self):
        c=self.c;row=self.peripheral_active
        assert row is not None and self.active is None and self.rx_active is None
        # Audit before removing lower-handler instructions from T1's own
        # classification. No STEP or E ownership violation is discarded.
        assert len(c.edges)==row['edge'] and bytes(c.r)==row['regs']
        assert c.sreg==row['sreg']|0x80 and bytes(c.mem[0x5b:0x5d])==row['far']
        assert bytes(c.mem[self.debt:self.debt+17])==row['extrusion']
        assert bytes(c.mem[0x84:0x8c])==row['timer1']
        assert not any(a in (0x88,0x89,0x6f) for _,a,_ in c.timer_writes[row['writes']:])
        self.peripherals.finish(row['vector'],self.now())
        self.peripheral_records.append(dict(vector=row['vector'],start=row['start'],end=self.now()))
        del c.timeline[row['timeline']:]
        self.peripheral_active=None

    def close_rx_gap(self, end, pc):
        if self.rx is not None:return # actual RX has byte-level measurements
        # Deliberately use only gaps contained within a single T1 vector,
        # ending at the earliest *possible* RX selection or T1 return.
        # Entry after selection is not an RX opportunity; nested T0A
        # consumes the sole gate if it is due. No cross-vector accumulation.
        assert self.rx_gap_start is not None and end>=self.rx_gap_start
        length=end-self.rx_gap_start
        nested=self.records[self.rx_gap_record_start:]
        assert all(self.rx_gap_start<=x['start']<x['end']<=end for x in nested)
        nested_cycles=sum(x['end']-x['start'] for x in nested)
        row=dict(start=self.rx_gap_start,end=end,cycles=length,
                 vectorEntry=self.entry,startPc=hex(self.rx_gap_pc),endPc=hex(pc),
                 nestedEInvocations=len(nested),nestedEOwnCycles=nested_cycles,
                 timer1OwnCycles=length-nested_cycles)
        assert row['timer1OwnCycles']>=0
        if self.rx_longest is None or length>self.rx_longest["cycles"]:
            self.rx_longest=row
        # Three complete contiguous 8N1 frames, then a new start, from
        # empty hardware at the beginning of the gap. Two whole bit
        # times extra for start detection/phase and strict boundaries.
        # This is deliberately sufficient only, not a necessary DOR limit.
        self.rx_long_gaps+=int(length>2048)
        self.rx_gap_start=end;self.rx_gap_pc=pc
        self.rx_gap_record_start=len(self.records)

    def rx_gap_report(self):
        if self.rx is not None:return None
        assert self.rx_longest is not None
        return dict(longestNoSelectionOpportunity=self.rx_longest,
            interiorPossibleRxAdmissions=self.rx_admission_opportunities,
            gapsLongerThan2048=self.rx_long_gaps,
            wireFrameCycles=640,emptyFifoWitnessThresholdCycles=2048,
            hardwareOverrunCandidate=self.rx_long_gaps>0,
            deferSregRestore=self.defer_sreg,
            scope="Observed single T1 inclusive paths; no lower IRQ or UART model; not a response upper bound",
            releaseProof=False)

    def boundary(self,pc):
        c=self.c
        # These observers sample the same instruction boundary. Dispatch below
        # can advance the CPU, so later probes still read their own time.
        now=self.now()
        if self.peripherals is not None:self.peripherals.advance(now)
        if self.rx is not None:self.rx.advance(now)
        if self.tx is not None:self.tx.advance(now)
        mesh=getattr(self.foreground,'mesh_service',None)
        if mesh is not None:mesh.observe_wire(now,self.tx)
        if self.foreground is not None:self.foreground.observe_mask(now,c.flag(7))
        if self.vector is None and self.foreground is not None:
            self.foreground.boundary(pc)
        if pc is not None and pc in (self.entry_gate,self.cmp_pre_gate,self.cmp_gate):
            # All three windows must lie between motion transactions, never
            # within an unfinished STEP, torn E publication or TOP write.
            assert self.vector==17 and self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None and self.resume is None
            assert not c.flag(7) and not c.mem[0x6f]&2 and c.get(0x88,2)==61000
            assert not self.partial and self.arm is None and not self.base_stores
            assert [v for pin,v,_ in c.edges if pin=='Z'] in ([],[1,0])
            assert not any(pin in ('X','Y') for pin,_,_ in c.edges)
            if pc==self.entry_gate:
                assert not any(pin=='Z' for pin,_,_ in c.edges)
                self.entry_gate_visits+=1
            elif pc==self.cmp_pre_gate:
                assert not any(pin=='Z' for pin,_,_ in c.edges)
                self.cmp_pre_gate_visits+=1
            else:
                self.cmp_gate_visits+=1
        if self.resume is not None:
            resume,depth,sp,regs,sreg,far=self.resume
            if pc==resume and len(c.return_stack)==depth:
                assert c.sp==sp and bytes(c.r)==regs and c.sreg==sreg
                assert bytes(c.mem[0x5b:0x5d])==far and not c.mem[0x6f]&2
                if self.tx_active is not None:self.finish_tx()
                elif self.rx_active is not None:self.finish_rx()
                elif self.peripheral_active is not None:self.finish_peripheral()
                else:self.finish_e()
                self.resume=None
                # Mandatory one instruction after RETI.
                self.previous=True
        if (self.vector==17 and self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None and not self.at_return(pc)
                and c.flag(7) and not self.previous):
            assert not c.mem[0x6f]&2
            due=self.due if c.mem[0x6e]&2 else None
            if due is not None and self.now()>=due:
                self.begin_e(pc)
                pc=c.pc
            elif self.peripherals is not None and self.peripherals.select() in (22,23):
                self.begin_peripheral(self.peripherals.select(),pc);pc=c.pc
            else:
                # Any possible RX opportunity invalidates a continuous
                # no-service witness, even if a real higher vector wins.
                self.close_rx_gap(self.now(),pc)
                self.rx_admission_opportunities+=1
                if self.rx is not None and self.rx.pending and c.mem[0xc1]&0x80:
                    self.begin_rx(pc);pc=c.pc
                elif self.tx_pending:
                    self.begin_tx(pc);pc=c.pc
        if (self.active is not None or self.rx_active is not None or self.peripheral_active is not None or self.tx_active is not None) and not self.at_return(pc):
            assert not c.flag(7),"Lower IRQ handlers are nonnested"
        self.original_boundary(pc)
        if self.at_return(pc):
            self.previous=True
        else:
            self.instruction_pc=pc
            if pc==self.lead_pc and self.vector==17:
                # The E timer can settle pending work after the base store.
                # Sample the signed balance and int16_t argument at the
                # locked setter, including calls which store no change.
                assert not c.flag(7) and not self.partial
                pending=self.entry_pending+sum(d for _,d in self.base_stores)
                pending+=sum(d for r in self.records for _,d in r["stores"])
                assert self.active is None and pending==c.get(self.debt,2,signed=True)
                self.lead_calls.append((c.get(self.debt+2,2,signed=True),pending,
                                        c.r[24] | c.r[25]<<8))
            if self.stamp_witness is not None:self.stamp_witness.boundary(pc)
            self.instruction=c.img.code[pc]
            _,op,args,_=self.instruction
            self.previous=(op in ("sei","reti") or (op=="bset" and int(args[0],0)==7)
                or (self.defer_sreg and op in ("out","sts") and int(args[0],0)==
                    (0x3f if op=="out" else 0x5f)))

    def run(self,vector,entry,t1_elapsed=0,*,interrupted=False):
        c=self.c
        assert self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None and self.resume is None and not self.partial
        if interrupted:
            saved=(c.pc,c.sp,c.return_stack[:],bytes(c.r),c.sreg,bytes(c.mem[0x5b:0x5d]))
            assert c.flag(7)
            self.stop_pc=c.pc;self.stop_returns=c.return_stack[:]
        else:
            self.stop_pc=0x3fffe;self.stop_returns=[]
        self.vector=vector;self.entry=entry;self.t1_elapsed=t1_elapsed
        self.lead_calls=[]
        self.entry_pending=c.get(self.debt,2,signed=True)
        self.base_stores=[];self.records=[];self.rx_records=[];self.tx_records=[];self.peripheral_records=[];self.previous=False
        c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        c.cy=0
        if interrupted:
            c.setflag(7,0)
            if self.foreground is not None:self.foreground.observe_mask(self.now(),False)
        else:c.sreg=0
        self.rx_gap_start=entry if vector==17 else None
        self.rx_gap_pc=vector*4;self.rx_gap_record_start=0
        c.timer0_phase=(entry//64)&255;c.timer0_prescaler_phase=entry%64
        c.timer0_flag_cleared_at_wrap=0
        if self.rx is not None:self.rx.advance(entry)
        if self.tx is not None:self.tx.advance(entry)
        if self.peripherals is not None:self.peripherals.advance(entry)
        if vector==21:self.begin_e()
        elif vector==25:self.begin_rx()
        elif vector==26:self.begin_tx()
        elif vector in (22,23):self.begin_peripheral(vector)
        c.cy=5
        if self.peripherals is not None and vector in (21,22,23):
            self.peripherals.acknowledge(vector,self.now())
        c.run(vector*4,return_pc=self.stop_pc)
        if vector==21:self.finish_e()
        elif vector==25:self.finish_rx()
        elif vector==26:self.finish_tx()
        elif vector in (22,23):self.finish_peripheral()
        else:self.close_rx_gap(self.now(),self.stop_pc)
        self.rx_gap_start=None
        assert self.active is None and self.rx_active is None and self.peripheral_active is None and self.tx_active is None and self.resume is None and not self.partial
        assert self.sample is None and self.arm is None and self.masked_start is None
        if interrupted:
            pc,sp,returns,regs,sreg,far=saved
            assert c.pc==pc and c.sp==sp and c.return_stack==returns
            assert bytes(c.r)==regs and c.sreg==sreg and bytes(c.mem[0x5b:0x5d])==far
        else:assert c.sp==0x21ff and not c.return_stack
        assert bool(c.mem[0x6e]&2)==(self.due is not None)
        return self.now()


def initialize_rx(c, initial_bytes=()):
    # Explicit cold, already initialized 250000/8N1 receiver fixture.
    # No parser or fabricated foreground ring consumption is supplied.
    size=rx_ring_size(c.img)
    assert len(initial_bytes)<size
    base=c.img.addr('UsbSerial::rx_')
    c.mem[base:base+size+2]=bytes(size+2)
    c.mem[base:base+len(initial_bytes)]=bytes(initial_bytes)
    c.mem[base+size]=len(initial_bytes)
    c.symput('UsbSerial::lossFlags_',0)
    c.mem[0xc0]=0x20;c.mem[0xc1]=0x98;c.mem[0xc2]=6
    c.mem[0xc4]=3;c.mem[0xc5]=0


def receiver_result(c,clock,initial_bytes=()):
    size=rx_ring_size(c.img)
    rx=clock.rx;out=rx.report()
    if clock.foreground is not None:
        fg=clock.foreground;ring=c.img.addr('UsbSerial::rx_')
        assert not initial_bytes and not out['lostByteIds']
        assert fg.pending_rx_read is None, 'unpublished final consumer load'
        expected=[r['value'] for r in rx.reads]
        assert [r['value'] for r in fg.rx_reads]==expected
        assert [r['index'] for r in fg.rx_reads]==[i%size for i in range(len(expected))]
        assert [r['value'] for r in fg.rx_tails]==[(i+1)%size for i in range(len(expected))]
        assert all(udr['readComplete'] <= retired['loadCycle'] < retired['cycle']
                   for udr,retired in zip(rx.reads,fg.rx_reads))
        assert c.mem[ring+size]==c.mem[ring+size+1]==len(expected)%size
        assert not c.symget('UsbSerial::lossFlags_')
        out.update(firmwareLossFlags=0,softwareRingNewBytes=len(expected),softwareRingInitialBytes=0,
            softwareRingConsumedBytes=len(fg.rx_reads),softwareRingRemainingBytes=0,
            rxInvocations=clock.rx_invocations,nestedRxInvocations=clock.nested_rx_count,
            maximumRxOwnCycles=clock.rx_max_own,maximumRxReadPrefixCycles=clock.rx_max_prefix,
            scope='Actual linked RX and main comment consumption with warm IRQ/ADC interference; finite schedule, no command/TX or silicon sampling proof')
        assert clock.rx_invocations==len(rx.reads)
        if clock.tx is not None:
            out['scope']='Actual linked RX, UDRE and main comment consumption with warm IRQ/ADC/DMS interference; finite schedule, no command publication or silicon sampling proof'
        if fg.commands is not None:
            out['scope']='Actual linked RX, UDRE and main checked G21/comment consumption with warm IRQ/ADC/DMS interference; finite schedule, no silicon sampling or global throughput proof'
        return out
    expected=list(initial_bytes);loss=0
    for row in rx.reads:
        loss|=row['status']&0x1c
        if loss:continue
        if len(expected)==size-1:loss|=1
        else:expected.append(row['value'])
    base=c.img.addr('UsbSerial::rx_')
    assert c.mem[base+size+1]==0 and c.mem[base+size]==len(expected)
    assert list(c.mem[base:base+len(expected)])==expected
    assert c.symget('UsbSerial::lossFlags_')==loss
    out.update(firmwareLossFlags=loss,softwareRingNewBytes=len(expected)-len(initial_bytes),
        softwareRingInitialBytes=len(initial_bytes),rxInvocations=clock.rx_invocations,
        nestedRxInvocations=clock.nested_rx_count,maximumRxOwnCycles=clock.rx_max_own,
        maximumRxReadPrefixCycles=clock.rx_max_prefix,
        scope=('Actual linked RX on declared clean-frame events plus modeled DOR; no FE/UPE injection, PWM/OVF/TX/parser or oscillator proof'
               if clock.peripherals is None else
               'Actual linked RX with warm T1/E/PWM/OVF/ADC interference and declared clean-frame events; no FE/UPE injection, TX/parser or oscillator proof'))
    assert clock.rx_invocations==len(rx.reads)
    return out


def receiver_bounds(transport):
    assert all(r['reads']==1 and r['writes']==0 for r in transport['rx'])
    return dict(own=transport['rx_max_cycles'],
                prefix=max(max(r['last_read']) for r in transport['rx']))


def transmitter_bounds(transport):
    result={}
    for row in transport['udre']:
        assert row['reads']==0 and row['writes'] in (0,1)
        assert row['writes'] not in result
        result[row['writes']]=dict(cycles=row['cycles'],prefix=row['first_write'])
    assert set(result)=={0,1}
    return result


def initialize_tx(c,payload,tail=57,enabled=True):
    assert len(payload)<64 and 0<=tail<64
    ring=c.img.addr('UsbSerial::tx_')
    assert c.img.sizes['UsbSerial::tx_']==66 and c.mem[0xc1]==0x98
    c.mem[ring:ring+66]=bytes(66)
    for i,byte in enumerate(payload):c.mem[ring+((tail+i)&63)]=byte
    head=(tail+len(payload))&63
    c.mem[ring+64]=head;c.mem[ring+65]=tail
    c.symput('UsbSerial::txPublished_',tail+len(payload),2)
    c.symput('UsbSerial::blockingTxFailed_',0)
    assert enabled or not payload
    c.mem[0xc1]=0xb8 if enabled else 0x98
    return dict(payloadHex=bytes(payload).hex(),head=head,tail=tail,published=tail+len(payload),
                scope='explicit completed software publication prehistory; hardware initially empty')


def replay_rx_controls(mod,img,transport):
    """Real RX ISR: buffered third byte, hardware loss, and software full.

    The late initial selection is a deliberately supplied blocking state,
    not a timing claim for the motion workload or the real foreground.
    """
    rows=[]
    for name,start,initial in (('held-third-byte',1886,()),
                               ('hardware-overrun',1921,()),
                               ('software-ring-full',616,(0,)*(rx_ring_size(img)-1))):
        frames=[(i*640,i*640+616,65+i) for i in range(1 if initial else 4)]
        rx=UsartRx(frames)
        c=mod.CPU(img);c.mem[0x6e]=0;initialize_rx(c,initial)
        clock=NestedE(c,False,rx=rx,rx_bounds=receiver_bounds(transport))
        now=start
        while rx.unfinished:
            rx.advance(now)
            if not rx.pending:
                assert rx.next_event is not None
                now=rx.next_event;continue
            now=clock.run(25,now)+1
        out=receiver_result(c,clock,initial)
        assert out['lostByteIds']==([2] if name=='hardware-overrun' else [])
        assert out['firmwareLossFlags']==(1 if initial else 8 if name=='hardware-overrun' else 0)
        assert out['fifo2Certificate']['sufficient']==bool(initial)
        assert out['fifo2Certificate']['allOfferedIdsRead']==(name!='hardware-overrun')
        rows.append(dict(case=name,initialSelectionCycle=start,rx=out))
    return rows


def trial(mod,img,charge,segments,maximum,ratio,advance,interval,defer_sreg,cmp_target=0,
          initial_phase=0,phase_probe=False,*,rx=None,rx_bounds=None,peripheral_options=None,foreground=False,dms=False,
          tx=None,tx_bounds=None,tx_payload=(),commands=(),command_mode='ascii',planner_move=False,planner_e_steps=0,
          rx_witness_window=None, final_state_witnesses=None, mesh_service=None, ascii_pair=None):
    assert mesh_service is None or (foreground and dms and commands and not planner_move)
    dynamic_cmp=bool(mesh_service is not None and getattr(mesh_service,'dynamic_cmp',False))
    assert not dynamic_cmp or not cmp_target
    assert final_state_witnesses is None or foreground
    if rx_witness_window is not None:
        assert rx is not None and peripheral_options is not None
        assert not foreground and tx is None
        assert 0<=rx_witness_window[0]<rx_witness_window[1]
    rx_witness=[]
    assert not dms or foreground
    assert not commands or (foreground and dms and tx is not None and rx is not None)
    assert planner_e_steps in (0,4) and (not planner_e_steps or planner_move)
    assert 0<=initial_phase<64
    assert not initial_phase or phase_probe
    assert not phase_probe or (advance and cmp_target and maximum==5000 and not defer_sreg)
    if foreground:
        from foreground_fixture import prepare_image,Foreground
        assert peripheral_options is not None and not cmp_target and ratio==0
        img=prepare_image(mod,img)
    c,base,q=prepare_chain(mod,img,segments,maximum,1000,ratio,advance,interval)
    planner_initial=None
    manifest=None
    if planner_move:
        from planner_foreground import initialize_planner
        assert commands and segments==((144,144,1,1310),)*3
        assert maximum==5000 and ratio==0 and advance and not cmp_target
        planner_initial=initialize_planner(c,mod,append_e_steps=planner_e_steps)
        segments=(*segments,(8,planner_e_steps,1,655 if planner_e_steps else 0))
        if planner_e_steps:
            # Declare ingress geometry and a representation-rate ceiling
            # before any measured parser/planner/output instruction runs.
            manifest=[dict(primarySlots=144,nominalESteps=144,sign=1,maximumRateUpper=5000) for _ in range(3)]
            manifest.append(dict(primarySlots=8,nominalESteps=planner_e_steps,sign=1,
                maximumRateUpper=planner_initial['appendExtrusion']['independentMaximumRateUpper']))
    cmp_rises=[];cmp_falls=[]
    cmp_sign=1 if cmp_target>0 else -1
    initial_z=c.symget("Printer::zMotion",4,0,signed=True)
    nominal_z=c.symget("Printer::zMotion",4,4,signed=True)
    if cmp_target:
        assert advance and img.sizes["Printer::zMotion"]==43
        # Admit the target without delaying activation. Both switches
        # remain at the prepared fixture's open levels.
        assert abs(cmp_target)<=c.symget("Printer::zMotion",2,38)
        assert initial_z-abs(cmp_target)>0
        assert initial_z+abs(cmp_target)<c.symget("Printer::zMotion",4,32,signed=True)
        c.symput("Printer::zMotion",1,1,42)
        c.symput("Printer::zMotion",cmp_target,4,12)
    if rx is not None:initialize_rx(c)
    peripherals=None
    if peripheral_options is not None:
        from peripheral_fixture import WarmPeripherals
        assert rx is not None and not initial_phase
        peripherals=WarmPeripherals(c,**peripheral_options)
    if mesh_service is not None:mesh_service.prepare(c)
    tx_initial=(initialize_tx(c,(),tail=0,enabled=False) if commands else initialize_tx(c,tx_payload)) if tx is not None else None
    if commands:tx_initial.update(scope='empty conditional warm TX; no seeded publication; all new bytes must come from actual foreground',udreInitiallyEnabled=False)
    clock=NestedE(c,defer_sreg,charge.cmp_gate,entry_gate=charge.entry_gate,cmp_pre_gate=charge.cmp_pre_gate,rx=rx,rx_bounds=rx_bounds,peripherals=peripherals,
                  tx=tx,tx_bounds=tx_bounds)
    clock.watch_lead()
    fg=Foreground(c,clock,dms=dms,commands=commands,command_mode=command_mode,planner_initial=planner_initial) if foreground else None
    if mesh_service is not None:
        fg.mesh_service=mesh_service
        mesh_service.attach(fg)
    if final_state_witnesses is not None:clock.stamp_witness=StampAccessWitness(clock)
    units=1<<23;ratio_units=round(ratio*units)
    remainder=net_base=net_e=0
    c.symput("Printer::extrusionCompensation",0,4,4)
    assert c.symget("Printer::extrusionCompensation",4,signed=True)==ratio_units
    slots=[0]*len(segments);nominal=[0]*len(segments)
    periods=[];base_times=[];minimum_periods=[None]*len(segments);primary_rises=[]
    observed_floor_targets=[];extra_lead_updates=0
    publications=[];alignments=[];motion=[];motion_own=[];classes=[]
    services=[];rises=[];waits=[];other_reasons=[]
    requests=deque();max_debt=max_age=max_wait=cancelled=retries=0
    max_delivered_age=0;direction_setup_min=None;last_alignment=None
    now=t1_due=initial_phase;t1_calls=e_calls=0
    last_rise=last_fall=None
    def unfinished():
        return (c.get(q+4) or clock.due is not None or (rx is not None and rx.unfinished)
                or (tx is not None and (tx.unfinished or c.mem[0xc1]&0x20))
                or (fg is not None and not fg.finished)
                or (peripherals is not None and (len(peripherals.services[22])<400
                    or peripherals.select() is not None or t1_due<=now)))
    while unfinished():
        assert t1_calls+e_calls+clock.rx_invocations+len(clock.tx_history)<20000
        if peripherals is not None:assert now<(fg.scope_ms*16000 if fg is not None else (3200000 if dms else 1920000)), 'warm fixture exceeds its declared scope'
        # AVR executes one foreground instruction after top-level RETI,
        # even with another IRQ pending. This fixture has a NOP stream,
        # not actual foreground work or a worst-case resume instruction.
        if fg is not None:
            def may_finish():
                return (not c.get(q+4) and clock.due is None and not rx.unfinished
                    and (tx is None or (not tx.unfinished and not c.mem[0xc1]&0x20))
                    and len(peripherals.services[22])>=400 and peripherals.select() is None
                    and (not commands or fg.commands.can_finish())
                    and (mesh_service is None or mesh_service.can_finish())
                    and t1_due>clock.now() and (not dms or fg.dms.can_finish()))
            number,now=fg.run_until_interrupt(now,t1_due,may_finish)
            if number is None:break
        else:
            if t1_calls+e_calls+clock.rx_invocations+len(clock.tx_history):now+=1
            while True:
                if rx is not None:rx.advance(now)
                if tx is not None:tx.advance(now)
                if peripherals is not None:peripherals.advance(now)
                if t1_due<=now:number=17;break
                if clock.due is not None and clock.due<=now:number=21;break
                if peripherals is not None and peripherals.select() is not None:
                    number=peripherals.select();break
                if rx is not None and rx.pending:number=25;break
                if clock.tx_pending:number=26;break
                now=min(t for t in (t1_due,clock.due,rx.next_event if rx is not None else None,
                    peripherals.next_interrupt if peripherals is not None else None,
                    tx.next_event if tx is not None else None) if t is not None)
        entry=now
        cmp_before=mesh_service.cmp_before_vector() if dynamic_cmp else None
        before_pending=c.symget(OUTPUT,2,signed=True)
        before_lead=c.symget(OUTPUT,2,2,signed=True)
        old_active=c.get(q,2);old_count=c.get(q+4)
        idx=(old_active-base)//pl.SLOT_SIZE if old_active else None
        left=c.get(old_active+pl.REMAINING,4) if old_active else None
        period=c.symget("StepExecutor::stepIntervalTicks",4)
        wait=c.symget("stepperWait",4)
        before_errors=bytes(c.mem[img.addr("StepExecutor::stepErrors")+16:img.addr("StepExecutor::stepErrors")+32])
        if number==17:
            t1_elapsed=entry-t1_due;top=c.get(0x88,2);old_top=top;hi=top>>8
            assert t1_elapsed<=top
            if not t1_calls:c.mem[0x6f]=2
            assert c.mem[0x6f]&2
            c.mem[0x36]=0;t1_calls+=1
        else:t1_elapsed=0
        now=clock.run(number,entry,t1_elapsed,interrupted=fg is not None)
        e_calls+=len(clock.records)
        events=[]
        lead=c.symget(OUTPUT,2,2,signed=True)
        pending=c.symget(OUTPUT,2,signed=True)
        first_base_stamp=None
        if number==17:
            assert c.mem[0x6f]&2
            for t,a,v in c.timer_writes:
                if a==0x89:
                    assert t+t1_elapsed<top+1;hi=v
                elif a==0x88:
                    assert t+t1_elapsed<top+1
                    top=(hi<<8)|v;assert t+t1_elapsed<=top
            assert top==c.get(0x88,2) and t1_elapsed+c.cy<top+1
            t1_due+=top+1
            own=c.cy-sum(v["end"]-v["start"] for v in clock.records+clock.rx_records+clock.peripheral_records+clock.tx_records)
            motion.append((entry,now));motion_own.append(own)
            classes.append(charge.classify(c.timeline,own))
            other_reasons.append(other_queue_reason(c,classes[-1][0],wait,old_count,old_top,top,cmp_before[0] if dynamic_cmp else cmp_target))
            if clock.rx_longest is not None and clock.rx_longest['vectorEntry']==entry:
                clock.rx_longest.update(linkedWork=list(classes[-1][0]),
                    otherReason=other_reasons[-1],oldTop=old_top,remainingWait=wait,
                    vectorOwnCycles=own)
                # A nested RETI can consume the otherwise eligible
                # point, so one observed wall gap may concatenate
                # several intrinsic own fragments. Do not compare it
                # against a single-fragment bound without that charge.
                assert clock.rx_longest['timer1OwnCycles']<=own
            z=[(v,entry+stamp) for pin,v,stamp in c.edges if pin=="Z"]
            assert [v for v,_ in z] in ([],[1,0])
            if dynamic_cmp:
                mesh_service.cmp_after_vector(cmp_before,z,number,entry,now)
                if z:
                    rise,fall=z[0][1],z[1][1]
                    cmp_rises.append(rise);cmp_falls.append(fall)
            else:
                if z:
                    assert cmp_target and (bool(c.mem[0x10b]&2)==(cmp_sign>0))
                    rise,fall=z[0][1],z[1][1]
                    assert fall-rise>=31
                    if cmp_rises:
                        assert rise-cmp_rises[-1]>=6002 and rise-cmp_falls[-1]>=31
                    cmp_rises.append(rise);cmp_falls.append(fall)
                assert c.symget("Printer::zMotion",4,4,signed=True)==nominal_z
                assert c.symget("Printer::zMotion",4,16,signed=True)==cmp_sign*len(cmp_rises)
                assert c.symget("Printer::zMotion",4,0,signed=True)==initial_z+cmp_sign*len(cmp_rises)
                assert len(cmp_rises)<=abs(cmp_target)
            assert not any(name.startswith("E") for name,_,_ in c.edges)
            new_active=c.get(q,2);new_count=c.get(q+4)
            count=left-c.get(old_active+pl.REMAINING,4) if old_active else 0
            assert count in (0,1)
            assert sum(name=="X" and value for name,value,_ in c.edges)==count
            base_add=0
            if count:
                rise,=[entry+t for name,value,t in c.edges if name=='X' and value]
                primary_rises.append(rise)
                if fg is not None and fg.planner is not None:fg.planner.record_step(idx,rise,period)
                n,e,sign,_=segments[idx]
                slots[idx]+=1;assert slots[idx]<=n
                expected=(slots[idx]*e+n-1)//n
                due=expected-nominal[idx];assert due in (0,1)
                nominal[idx]=expected
                assert period>0;periods.append(period)
                minimum_periods[idx]=period if minimum_periods[idx] is None else min(minimum_periods[idx],period)
                if due:
                    ecmp_sign=mod.ecmp_sign(img.board,sign)
                    extra,remainder=divmod(remainder+ecmp_sign*ratio_units,units)
                    assert extra in (0,ecmp_sign);base_add=sign+extra
            elif old_active and left and before_pending and not advance and not c.symget("stepperWait",4):
                retries+=1
                assert bytes(c.mem[img.addr("StepExecutor::stepErrors")+16:img.addr("StepExecutor::stepErrors")+32])==before_errors
            if new_count<old_count:
                assert old_active and new_count==old_count-1 and slots[idx]==segments[idx][0]
                if idx+1<len(segments):
                    if not planner_move:
                        assert new_active==old_active+pl.SLOT_SIZE
                        assert c.symget("StepExecutor::queuedRate",2)==1000
                    elif new_active:
                        assert new_active==old_active+pl.SLOT_SIZE
                        assert c.symget("StepExecutor::queuedRate",2)==c.get(new_active+pl.V_START,2)
                    else:
                        assert c.get(old_active+pl.V_END,2)==0, 'unreserved nonzero join'
                else:assert not new_active
            product=(segments[(new_active-base)//pl.SLOT_SIZE][3]*c.symget("StepExecutor::queuedRate",2)
                     if new_active and advance else 0)
            if clock.lead_calls:
                (old,pre_pending,argument),=clock.lead_calls
                assert old==before_lead
                expected_lead=projected_lead(product,old,pre_pending)
                assert argument==expected_lead,(img.board,product,clock.lead_calls,expected_lead)
            else:
                assert not (advance and (count or old_active!=new_active))
                expected_lead=before_lead
                if not new_active or not advance:assert expected_lead==0
            assert lead==expected_lead,(img.board,product,lead,expected_lead)
            lead_add=lead-before_lead
            if count:observed_floor_targets.append(product>>16)
            elif lead_add:extra_lead_updates+=1
            expected=[(1 if base_add>0 else -1)]*abs(base_add)+([lead_add] if lead_add else [])
            assert [v for _,v in clock.base_stores]==expected
            net_base+=base_add
            if base_add:
                first=first_base_stamp=clock.base_stores[0][0]
                last=clock.base_stores[abs(base_add)-1][0]
                if base_times:
                    previous_slot,_,previous_last=base_times[-1]
                    assert first-previous_last>=sum(periods[previous_slot:])
                base_times.append((len(periods),first,last))
            events.extend((t,d,"base" if j<abs(base_add) else "lead",None)
                for j,(t,d) in enumerate(clock.base_stores))
        else:
            if dynamic_cmp:mesh_service.cmp_after_vector(cmp_before,[],number,entry,now)
            assert lead==before_lead and not clock.base_stores
        for v in clock.records:
            assert v["end"]-v["start"]<=charge.e_own
            services.append((v["start"],v["end"]))
            max_wait=max(max_wait,v["start"]-v["due"])
            if v["start"]>v["due"]:waits.append((v["due"],v["start"]))
            if v["alignment"]:
                alignments.append((v["start"],v["alignment"]))
                # Actual direction store precedes the final TCNT0 sample,
                # then a fresh 40-tick compare delay. The vector-start
                # timestamp alone would not prove direction setup.
                last_alignment=v["directionWrite"]
            if v["rise"] is not None:
                rise,fall=v["rise"],v["fall"]
                if last_alignment is not None:
                    setup=rise-last_alignment
                    assert setup>=40*64
                    direction_setup_min=setup if direction_setup_min is None else min(direction_setup_min,setup)
                    last_alignment=None
                if last_rise is not None:assert rise-last_rise>=interval*64 and rise-last_fall>=31
                last_rise,last_fall=rise,fall;rises.append(rise)
                (stamp,delta),=v["stores"]
                events.append((stamp,delta,"service",rise))
        local_pending=before_pending
        for stamp,delta,kind,rise in sorted(events):
            publications.append((stamp,delta,kind))
            if requests:max_age=max(max_age,stamp-requests[0][1])
            if kind=="service":
                request_sign,t=requests.popleft()
                assert request_sign==-delta and rise>=t
                max_delivered_age=max(max_delivered_age,rise-t)
                max_age=max(max_age,rise-t);net_e-=delta
            else:
                if not advance and kind=="base":
                    assert local_pending==(0 if stamp==first_base_stamp else delta)
                sign=1 if delta>0 else -1
                for _ in range(abs(delta)):
                    if requests and requests[-1][0]!=sign:
                        requests.pop();cancelled+=1
                    else:requests.append((sign,stamp))
                max_debt=max(max_debt,len(requests))
            local_pending+=delta
            assert len(requests)==abs(local_pending)
            if not advance:assert abs(local_pending)<=2
        assert local_pending==pending==net_base+lead-net_e
        assert c.symget("Printer::extrusionCompensation",4,4,signed=True)==remainder
        if requests:max_age=max(max_age,now-requests[0][1])
        checked=getattr(mesh_service,'checked_motion_vector',None)
        if checked is not None:
            checked(now,slots,nominal,periods,primary_rises,rises,observed_floor_targets,
                extra_lead_updates,net_base,net_e,lead,pending,requests)
        if rx_witness_window is not None and entry<rx_witness_window[1] and now>rx_witness_window[0]:
            # Read-only export of existing vector records and T1 timeline.
            # Do not rerun an instruction, add cycles, change a flag or
            # credit hypothetical receive service. Include entire vectors
            # intersecting the window, not only instructions inside it.
            witness_services=[
                dict(vector=21,start=v['start'],end=v['end'],due=v['due'],
                     rise=v['rise'],fall=v['fall'],alignment=v['alignment'])
                for v in clock.records]
            witness_services.extend(dict(vector=25,**v) for v in clock.rx_records)
            witness_services.extend(clock.peripheral_records)
            witness_services.sort(key=lambda v:v['start'])
            assert all(entry<=v['start']<v['end']<=now for v in witness_services)
            assert all(a['end']<=b['start'] for a,b in zip(witness_services,witness_services[1:]))
            record=dict(vector=number,start=entry,end=now,services=tuple(witness_services),
                        pendingBefore=before_pending,pendingAfter=pending,
                        leadBefore=before_lead,leadAfter=lead)
            if number==17:
                exclusive=now-entry-sum(v['end']-v['start'] for v in witness_services)
                assert exclusive==motion_own[-1]
                timeline=[(entry+t,pc,int(i),int(ocie),sp,depth)
                          for t,pc,i,ocie,sp,depth in c.timeline]
                assert timeline and all(entry<=v[0]<=now for v in timeline)
                assert all(a[0]<=b[0] for a,b in zip(timeline,timeline[1:]))
                record.update(ownCycles=exclusive,linkedWork=list(classes[-1][0]),
                    otherReason=other_reasons[-1],oldTop=old_top,remainingWait=wait,
                    armedPeriodBefore=period,remainingSlotsBefore=left,
                    timer1Timeline=timeline)
            else:
                only,=witness_services
                assert only['vector']==number and (only['start'],only['end'])==(entry,now)
                record['ownCycles']=now-entry
            rx_witness.append(record)
    assert slots==[s[0] for s in segments] and nominal==[s[1] for s in segments]
    assert c.symget("Printer::xyMotion",4,0,signed=True)==1000+sum(slots)
    assert c.symget("Printer::xyMotion",4,8,signed=True)==1000+sum(slots)
    assert lead==0
    assert net_base==sum(e*sign for _,e,sign,_ in segments)+(
        sum(e*mod.ecmp_sign(img.board,sign) for _,e,sign,_ in segments)*ratio_units)//units
    assert c.symget("Printer::extrusionCompensation",4,4,signed=True)==remainder
    if pending:
        assert advance and abs(pending)==1 and c.symget(OUTPUT,1,13,signed=True)!=pending
    else:assert net_base==net_e
    if last_rise is not None:assert now-last_rise>=interval*64
    epoch=signed_epoch_trace(publications,alignments)
    assert epoch["maximumAtomicPending"]==max_debt
    # Compare clipped waiting on the same integer window as the serial report.
    # Reuse the shared window diagnostics, replacing T1 elapsed by its
    # measured exclusive execution to avoid double charging nested work.
    from advance_chain_linked import observed_windows
    envelope=NominalChainEnvelope([(n,e,sign,p) for (n,e,sign,_),p in zip(segments,minimum_periods)])
    independent=PreparedQueueEnvelope(segments,maximum,PREPARED_ACCELERATION,advance,0,not cmp_target and not dynamic_cmp,cmp_target,
                                      fixed_join_rate=1000)
    if planner_move:
        # The real planner publishes its own low-occupancy paced profile.
        # Keep the independent scalar integer oracle for both the unchanged
        # prepared prefix and the new published zero-join X-only move.
        from advance_arrival import fixed_profile_slots,fixed_lead_sequence
        prefix=fixed_profile_slots(tuple(s[0] for s in segments[:-1]),maximum,PREPARED_ACCELERATION,1000)
        published,=fg.planner.publications
        appended=fixed_profile_slots((8,),published['maximumRate'],published['acceleration'],0)
        assert periods==prefix[0]+appended[0],(img.board,'real planner profile arm periods')
        assert not extra_lead_updates
        appended_leads=(fixed_lead_sequence((segments[-1],),appended[3],0)
                        if planner_e_steps else [0]*8)
        assert observed_floor_targets==fixed_lead_sequence(segments[:-1],prefix[3],1000)+appended_leads
    if not planner_move and independent.fixed_profile is not None:
        assert periods==independent.fixed_profile[0],(img.board,'fixed nested arm periods',segments,maximum,cmp_target)
    if not planner_move and independent.fixed_leads is not None:
        assert extra_lead_updates==0
        assert observed_floor_targets==independent.fixed_leads,(img.board,'fixed completed floor target',segments,maximum)
    assert all(p>=independent.period for p in minimum_periods)
    # Additional phase probes retain all electrical, profile, debt,
    # exact slot and CMP assertions. They do not duplicate the expensive
    # finite-window scan; the original phase-zero cases still run it.
    windows=None if phase_probe or rx is not None else observed_windows(publications,services,motion,rises,[],now,interval,[],classes,
        charge.e_own,base_times,ratio_units,epoch["maximumObservedLead"],waits,alignments,envelope,independent,
        motion_own=motion_own,other_reasons=other_reasons)
    if cmp_target:
        assert len(cmp_rises)==abs(cmp_target) and other_reasons.count('cmpShort')>0
        if charge.cmp_gate is not None:assert clock.cmp_gate_visits>0
    if dynamic_cmp:assert cmp_rises and other_reasons.count('cmpShort')>0
    if charge.entry_gate is not None:assert clock.entry_gate_visits>0
    if charge.cmp_pre_gate is not None:assert clock.cmp_pre_gate_visits==clock.cmp_gate_visits
    result=dict(initialTimer0PrescalerPhase=initial_phase,phaseProbeOnly=phase_probe,
        segments=segments,maximum=maximum,ratioUnits=ratio_units,advance=advance,
        stableCmpTarget=cmp_target,cmpPhysicalRises=len(cmp_rises),cmpShortContinuations=other_reasons.count('cmpShort'),
        cmpMinimumRiseGap=min((b-a for a,b in zip(cmp_rises,cmp_rises[1:])),default=None),
        intervalTicks=interval,deferSregRestore=defer_sreg,completedSlots=sum(slots),
        physicalRises=len(rises),finalPending=pending,maximumAtomicPending=max_debt,
        maximumOutstandingAgeCycles=max_age,maximumDeliveredAgeCycles=max_delivered_age,
        maximumCompareResponseCycles=max_wait,minimumObservedDirectionSetupCycles=direction_setup_min,
        nominalRetryCount=retries,cancelledOppositePairs=cancelled,timer1Invocations=t1_calls,
        timer0Invocations=e_calls,nestedEInvocations=clock.nested_count,
        peakStackBytes=0x21ff-c.minsp,elapsedCycles=now-initial_phase,signedEpochTrace=epoch,
        preMotionGateVisits=clock.entry_gate_visits,
        cmpPreServiceGateVisits=clock.cmp_pre_gate_visits,
        cmpServiceGateVisits=clock.cmp_gate_visits,
        observedRxNoSelectionGaps=clock.rx_gap_report(),
        actualRx=receiver_result(c,clock) if rx is not None else None,
        observedPrimaryEdgeTiming=primary_edge_timing(periods,primary_rises,maximum),
        observedWindows=windows,releaseProof=False)
    if rx_witness_window is not None:
        lo,hi=rx_witness_window
        assert rx_witness and all(a['end']<=b['start'] for a,b in zip(rx_witness,rx_witness[1:]))
        # Validate the final serialized records, not merely their state
        # at capture; the accumulating E service ledger must not alias
        # a per-vector record.
        for v in rx_witness:
            spans=v['services']
            assert all(isinstance(s,dict) and v['start']<=s['start']<s['end']<=v['end'] for s in spans)
            assert all(a['end']<=b['start'] for a,b in zip(spans,spans[1:]))
            if v['vector']==17:
                assert v['ownCycles']+sum(s['end']-s['start'] for s in spans)==v['end']-v['start']
            else:
                only,=spans
                assert (only['vector'],only['start'],only['end'])==(v['vector'],v['start'],v['end'])
        result['rxVectorWitness']=dict(windowCycles=[lo,hi],
            timelineColumns=['cycle','pc','I','OCIE1A','stackBytes','callDepth'],
            scope='Observed linked execution, raw I bit not an admission guarantee; idle NOPs omitted; full intersecting top-level vector intervals and service intervals',
            vectors=rx_witness,
            fifoTransfers=[v for v in rx.transfers if lo<=v[0]<hi],
            statusReads=[v for v in rx.status_reads if lo<=v[0]<hi],
            modeledDrops=[dict(cycle=t,id=i) for t,i in rx.dropped if lo<=t<hi],
            releaseProof=False)
    if peripherals is not None:
        result.update(actualPeripherals=peripherals.report(now),
                      nestedPeripheralInvocations=clock.nested_peripherals)
        if final_state_witnesses is not None:
            state=capture_final_cpu_sram(c, result['actualPeripherals'])
            state['stampAccessWitness']=clock.stamp_witness.report()
            final_state_witnesses.append(state)
    if fg is not None:result['actualForeground']=fg.report()
    if planner_move:result['actualPlanner']=fg.planner.report(result['actualForeground'])
    if planner_move:
        result['actualPlanner']['independentArmPeriods']=appended[0]
        result['actualPlanner']['independentPreparedPrefixSlots']=len(prefix[0])
        if planner_e_steps:
            from bisect import bisect_left
            assert manifest is not None
            independent_base=NominalChainEnvelope([(s['primarySlots'],s['nominalESteps'],s['sign'],
                (16000000+s['maximumRateUpper']-1)//s['maximumRateUpper']) for s in manifest])
            # The input manifest was declared before measured execution.
            # These real stores test it; they do not supply a fitted rate.
            stores=[first for _,first,last in base_times]
            assert ratio_units==0 and all(first==last for _,first,last in base_times)
            assert len(stores)==sum(s['nominalESteps'] for s in manifest)
            rows=[]
            for width in (1,640,4096,16384,160000):
                upper=independent_base.count_upper(width)
                observed=max(bisect_left(stores,t+width)-i for i,t in enumerate(stores))
                assert observed<=upper
                rows.append(dict(windowCycles=width,independentNominalUpper=upper,
                                 maximumObservedNominalStores=observed))
            result['actualPlanner']['nominalArrivalContract']=dict(inputManifest=manifest,
                nominalFirstStoreCycles=stores,halfOpenWindows=rows,
                expectedAppendedSignedNominalSteps=planner_e_steps,
                finalSignedPhysicalSteps=net_e,finalPending=pending,finalLead=lead,
                unchangedImmutableFields=['primaryAxis','delta','maximumRate','acceleration','leadGain'],
                directionPreservedUntilFinalRetirement=True,
                completeManifestExecution=(slots==[row['primarySlots'] for row in manifest]),
                terminalAbortOrSegmentSkipObserved=False,
                releaseProof=False,
                scope='Declared finite prepared-prefix and real host-E append manifest; delayed-refill nominal/base lemma only under its independent timer and ownership premises; no fitted rate, lead/work-class transfer or foreground lower bound')
    if dms:result['actualDms']=fg.dms.report(primary_rises,rises)
    if tx is not None:
        out=tx.report();ring=c.img.addr('UsbSerial::tx_')
        if clock.rx_status_ties:
            out['rxStatusReadTies'] = clock.rx_status_ties
            out['mmioEventTies'] += ' except RX status reads with linked FE/DOR/UPE-only mask'
        if commands:
            from command_foreground import acknowledgements
            expected=acknowledgements(commands)
            assert out['wireBytes']==list(expected)
            assert c.mem[ring+64]==c.mem[ring+65]==len(expected)%64
            assert c.symget('UsbSerial::txPublished_',2)==len(expected)
        else:
            assert out['wireBytes']==list(tx_payload)
            assert c.mem[ring+64]==c.mem[ring+65]==tx_initial['head']
            assert c.symget('UsbSerial::txPublished_',2)==tx_initial['published']
        assert c.mem[0xc1]==0x98 and not c.symget('UsbSerial::blockingTxFailed_')
        out.update(initialSoftwareRing=tx_initial,actualInterrupts=clock.tx_history,
            maskStores=clock.tx_masks,nestedInvocations=clock.nested_tx_count,
            nonemptyInvocations=sum(r['writes'] for r in clock.tx_history),
            emptyInvocations=sum(not r['writes'] for r in clock.tx_history))
        if commands:
            assert out['nonemptyInvocations']==len(expected)
            assert 1<=out['emptyInvocations']<=len(commands)
            assert len(clock.tx_masks)==2*out['emptyInvocations']
            assert [(r['old'],r['value']) for r in clock.tx_masks]==[(0x98,0xb8),(0xb8,0x98)]*out['emptyInvocations']
        else:
            assert out['nonemptyInvocations']==len(tx_payload) and out['emptyInvocations']==1
        out['motionDuringWire']=None
        if out['wireBytes']:
            first,last=out['startedFrames'][0]['start'],out['completedFrames'][-1]['complete']
            primary=[t for t in primary_rises if first<t<last]
            extrusion=[t for t in rises if first<t<last]
            out['motionDuringWire']=dict(start=first,end=last,primaryRises=primary,eRises=extrusion,
                firstPrimaryRise=primary_rises[0],firstERise=rises[0])
            if commands:
                transmitting=lambda t:any(f['start']<t<f['complete'] for f in out['completedFrames'])
                overlap=out['motionDuringWire']
                overlap['primaryRisesInFrames']=[t for t in primary if transmitting(t)]
                overlap['eRisesInFrames']=[t for t in extrusion if transmitting(t)]
                overlap['rxReadCompletionsInFrames']=[r['readComplete'] for r in result['actualRx']['byteReads'] if transmitting(r['readComplete'])]
                assert overlap['primaryRisesInFrames'] and overlap['eRisesInFrames']
                if getattr(mesh_service,'wire_phase_control',False):
                    # Only the original X44 tail is paired with an additional
                    # mandatory full-duplex witness. Never count a gap as one.
                    host=mesh_service.host
                    assert img.board=='RF2000-X44' and host.credit==63 and host.frame_period==16000
                    assert host.tail_release==(6,100*16000) and host.scheduled[0]['wireStart']==85*16000
                    overlap['wirePhaseControl']=True
                elif ascii_pair is not None:
                    # On X44 the original ASCII E input can finish before
                    # ACK 1 starts. Its full-duplex partner must still
                    # pass the unmodified strict assertion below.
                    assert img.board=='RF2000-X44' and command_mode=='ascii' and planner_move
                    assert mesh_service is None and planner_e_steps==4 and commands==tuple(range(1,13))
                    check_ascii_pair(result['actualRx']['byteReads'],out,ascii_pair,
                                     peripheral_options['e_old_equality'])
                    result['asciiWireWitness']=ascii_pair
                else:
                    assert overlap['rxReadCompletionsInFrames'], 'missing UDR completion in active TX frame'
                assert max(overlap['firstPrimaryRise'],overlap['firstERise'])<first
        result['actualTx']=out
        if commands:
            result['actualCommands']=fg.commands.report(out)
            overlaps=[]
            for transaction in result['actualPeripherals']['actualTwi']['transactions']:
                start,end=transaction['startWrite'],transaction['stopComplete']
                frames=[f for f in out['completedFrames'] if max(start,f['start'])<min(end,f['complete'])]
                invocations=[i for i in clock.tx_history if max(start,i['start'])<min(end,i['end'])]
                byte_intersections=[]
                for byte in transaction['received']:
                    for frame in frames:
                        begin,finish=max(byte['byteStart'],frame['start']),min(byte['byteComplete'],frame['complete'])
                        if begin<finish:byte_intersections.append(dict(byteIndex=byte['index'],frameId=frame['id'],start=begin,end=finish))
                overlaps.append(dict(transactionId=transaction['id'],start=start,end=end,
                    txFrameIds=[f['id'] for f in frames],udreStarts=[i['start'] for i in invocations],
                    receivedByteIntersections=byte_intersections))
            tx_during_twi=any(r['txFrameIds'] and r['udreStarts'] for r in overlaps)
            if not tx_during_twi and getattr(mesh_service,'dms_prefix_control',False):
                # Only a drained prefix in a required pair can finish TX
                # before START. Its 24-command partner has no exemption.
                from mesh_host_credit import DMS_PAIRED_STREAMS
                first=result['actualDms']['transactionMotionAndRxOverlap'][0]
                assert first['allInputBeforeStart'] and len(mesh_service.frames)==20
                assert (img.board,mesh_service.host.credit) in DMS_PAIRED_STREAMS
                first['lastAckComplete']=out['completedFrames'][-1]['complete']
                assert first['lastAckComplete']<first['start']
            else:
                assert tx_during_twi
            result['actualCommands']['twiOverlap']=dict(transactions=overlaps,
                scope='TWI transaction lifetime includes firmware-held waits; actual received-byte/USART-frame intersections are separately listed, not inferred')
    if mesh_service is not None:
        result['actualMeshLiveService']=mesh_service.report(result,primary_rises,rises)
    return result


def replay_status_orders(replay):
    """Branch only on the explicit first-bit ambiguity in a status read."""
    from twi_peripheral import AdsStatusOverlap
    try:
        return replay(None)
    except AdsStatusOverlap as edge:
        rows=[]
        # Start both whole replays from the same warm state. Each
        # independently explores both USART store orders on a TX tie.
        timing = edge.args[1]
        for order in ('busy','ready'):
            batch = replay((timing, order))
            for row in batch:
                frames = row['actualDms']['frames']
                transactions = row['actualPeripherals']['actualTwi']['transactions']
                status, = [t for t in transactions if any(
                    'statusBitOrder' in b for b in t['received'])]
                frame, = [f for f in frames if f['id']==status['id']]
                assert frame['phase']==4 and status['addressByte']==0x93
                assert status['received'][2]['statusBitOrder']==order
                publication, = row['actualDms']['publications']
                assert publication['frameId'] != status['id']
            assert batch
            rows.extend(batch)
        return rows


def replay_joint_sustained_rx(mod,img,irq,transport):
    """Diagnostic only: separate 20k wire/RX workload, unchanged G1 semantics."""
    rows=[]
    for mode in ('cancel-old-match','retain-old-match'):
        rows.extend(replay_checked_commands(mod,img,irq,transport,True,
            planner_e_steps=4,e_old_equality=mode,command_modes=('binary-v2',),
            sustained_rx=True))
    return rows


def replay_joint_commands(mod,img,irq,transport):
    """Actual numbered checked G21 parser, dispatcher and ACK producer."""
    return replay_checked_commands(mod,img,irq,transport,False)


def replay_joint_planner(mod,img,irq,transport):
    """Actual checked G1 appends eight X slots, then Timer1 emits every step."""
    return replay_checked_commands(mod,img,irq,transport,True)


def check_ascii_pair(reads,tx,paired,order):
    # Compare the transmitted input, including the original comment
    # prelude. Count only completions strictly inside a real wire frame.
    assert order in ('cancel-old-match','retain-old-match')
    assert len(paired) in (1,2) and len(reads)>80
    assert reads[0]['start']==65536 and reads[80]['start']==1936000
    if not tx['motionDuringWire']['rxReadCompletionsInFrames']:
        assert reads[-1]['readComplete']<tx['completedFrames'][0]['start']
    for other in paired:
        assert other['actualCommands']['mode']=='ascii'
        assert other['oldOcrEqualitySensitivity']['mode']==order
        shifted=other['actualRx']['byteReads']
        for i,(a,b) in enumerate(zip(reads,shifted,strict=True)):
            assert a['id']==b['id']==i and a['value']==b['value'] and not (a['status'] or b['status'])
            assert b['start']-a['start']==b['complete']-a['complete']==(640 if i>=80 else 0)
        witness=other['actualTx']
        frames=witness['completedFrames']
        assert [f['value'] for f in frames]==[f['value'] for f in tx['completedFrames']]
        inside=[b['readComplete'] for b in shifted
                if any(f['start']<b['readComplete']<f['complete'] for f in frames)]
        assert inside and inside==witness['motionDuringWire']['rxReadCompletionsInFrames']


def replay_joint_planner_extrusion(mod,img,irq,transport):
    """Real host-E admission binds a declared manifest to physical execution."""
    # Original input phase, two explicit event-order sensitivity models.
    # The strict default and pinned rejected chronologies remain separate.
    rows=[]
    for mode in ('cancel-old-match','retain-old-match'):
        rows.extend(replay_checked_commands(mod,img,irq,transport,True,
            planner_e_steps=4,e_old_equality=mode))
    return rows


def replay_checked_commands(mod,img,irq,transport,planner_move,*,planner_e_steps=0,
                            command_start=1936000,e_old_equality='reject',command_modes=('ascii','binary-v2'),
                            sustained_rx=False):
    # A change in the linked image can move the same ADS edge into
    # either command stream. Branch per protocol, without duplicating
    # the unaffected input or conflating TX orders across protocols.
    # The sensor clock is independent of the presence of E and of
    # the configured OCR equality policy. Keep strict OCR handling
    # for X-only moves, including when both ADS outcomes are needed.
    if planner_move and command_start==1936000:
        rows=[]
        for protocol in command_modes:
            def replay(status):
                return _checked_commands(mod,img,irq,transport,planner_move,planner_e_steps,
                    command_start,e_old_equality,(protocol,),sustained_rx,status)
            rows.extend(replay_status_orders(replay))
        return rows
    return _checked_commands(mod,img,irq,transport,planner_move,planner_e_steps,
        command_start,e_old_equality,command_modes,sustained_rx,None)


def _checked_commands(mod,img,irq,transport,planner_move,planner_e_steps,command_start,
                      e_old_equality,command_modes,sustained_rx,status_bit):
    from usart_tx import replay_store_orders
    from command_foreground import checked_frames
    motion_x=motion_e=None
    if planner_move:
        import struct
        from planner_foreground import fget
        scale=fget(mod.CPU(img),'Printer::axisStepsPerMM_')
        motion_x=struct.unpack('<f',struct.pack('<f',1440/scale))[0]
        if planner_e_steps:
            initial=mod.CPU(img);tool=img.addr('extruder')
            e_scale=struct.unpack('<f',bytes(initial.mem[tool+9:tool+13]))[0]
            assert e_scale>0
            motion_e=struct.unpack('<f',struct.pack('<f',(432+planner_e_steps)/e_scale))[0]
    lines=tuple(range(1,13));comments=b';xxxxxx\n'*(200 if sustained_rx else 10);rows=[]
    if sustained_rx:
        assert planner_move and planner_e_steps==4 and command_modes==('binary-v2',)
        # 1600 bytes of real foreground comment processing before the original
        # checked G1 plus G21/ACK sequence, without changing its payload.
        assert len(comments)==1600 and len(comments)%4==0
        sustained_start=command_start-800*len(comments)
        assert sustained_start>=0
    assert command_start>=1936000 and (planner_e_steps or command_start==1936000)
    assert e_old_equality=='reject' or planner_e_steps
    assert command_modes and all(mode in ('ascii','binary-v2') for mode in command_modes)
    for mode in command_modes:
        ascii_pair=None
        if (img.board=='RF2000-X44' and mode=='ascii' and planner_e_steps==4
                and command_start==1936000 and e_old_equality!='reject'):
            ascii_pair=replay_checked_commands(mod,img,irq,transport,True,
                planner_e_steps=4,command_start=1936640,e_old_equality=e_old_equality,
                command_modes=('ascii',))
        commands=b''.join(checked_frames(lines,mode,motion_x,motion_e))
        frames=[(65536+i*640,65536+i*640+616,value) for i,value in enumerate(comments)]
        frames += [(command_start+i*640,command_start+i*640+616,value) for i,value in enumerate(commands)]
        if sustained_rx:
            # At 16MHz: four full 250kbaud frames per 3200-cycle group,
            # including one idle 640-cycle slot. Exactly 20k offered B/s
            # over complete groups; not host-credit or G1 rate evidence.
            payload=comments+commands
            assert len(payload)%4==0
            frames=[]
            for i,value in enumerate(payload):
                at=sustained_start+(i//4)*3200+(i%4)*640
                frames.append((at,at+616,value))
            assert frames[len(comments)][0]==command_start
            assert all(b[0]-a[0] in (640,1280) for a,b in zip(frames,frames[1:]))
        def run(tx):
            return trial(mod,img,MotionPathCharge(irq),((144,144,1,1310),)*3,5000,0,True,
                40 if img.board=='RF2000v2' else 36,False,
                rx=UsartRx(frames),rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
                    timer_read_order='early-before-clock',twi_options=dict(sensor=dict(ready_cycle=2080000,status_bit=status_bit)),
                    e_old_equality=e_old_equality),
                foreground=True,dms=True,tx=tx,tx_bounds=transmitter_bounds(transport),commands=lines,command_mode=mode,
                planner_move=planner_move,planner_e_steps=planner_e_steps,ascii_pair=ascii_pair)
        for row in replay_store_orders(run):
            row['commandCase']=mode+('-checked-g1-queue-refill-physical-steps' if planner_move else '-checked-numbered-g21-ack-wrap')
            if planner_e_steps:
                row['commandCase']=mode+'-checked-g1-e-admission-refill-physical-steps'
                if e_old_equality!='reject':
                    row['commandCase']+='-'+e_old_equality
                    row['oldOcrEqualitySensitivity']=dict(mode=e_old_equality,
                        scope='Explicit alternative old-equality event ordering; not a silicon ordering proof',
                        releaseProof=False)
            row['receiveSchedule']=dict(bursts=[dict(start=65536,frames=len(comments)),dict(start=command_start,frames=len(commands))],
                framePeriod=640,completionAfterStart=616,frames=len(frames),payloadHex=(comments+commands).hex(),analogSamplingValidated=False)
            assert row['actualRx']['udrReads']==row['actualRx']['softwareRingConsumedBytes']==len(frames)
            assert row['actualRx']['fifo2Certificate']['sufficient']
            if sustained_rx:
                row['commandCase']+='-sustained-rx-20k'
                row['receiveSchedule']=dict(firstDetectedStart=sustained_start,
                    groupBytes=4,groupPeriodCycles=3200,intraGroupFramePeriod=640,
                    completionAfterStart=616,frames=len(frames),
                    completeGroupIntervalCycles=len(frames)*800,
                    nominalOfferedBytesPerSecond=20000,commentBytes=len(comments),
                    checkedCommandBytes=len(commands),payloadHex=(comments+commands).hex(),
                    analogSamplingValidated=False)
                # A conservative observed software backlog: charge each
                # UDR read before publication and release on actual tail store.
                # If simultaneous, charge the arrival first.
                observed=row['actualRx']
                reads=observed['byteReads']
                consumed=row['actualForeground']['rxCommittedReads']
                assert len(reads)==len(consumed)==len(frames)
                assert [v['id'] for v in reads]==list(range(len(frames)))
                events=[(v['readComplete'],0,1) for v in reads]+[
                    (v['cycle'],1,-1) for v in consumed]
                backlog=peak=0
                for _,_,delta in sorted(events):
                    backlog+=delta
                    assert backlog>=0
                    peak=max(peak,backlog)
                assert backlog==0 and peak<rx_ring_size(img)
                row['sustainedRxObservation']=dict(
                    udrToConsumerBacklogUpper=peak,
                    maximumObservedWireCompletionToConsumerCycles=max(
                        c['cycle']-r['complete'] for r,c in zip(reads,consumed)),
                    releaseProof=False,
                    scope='Finite open-loop input, real foreground/ADC/DMS/motion and checked G1 append; predominantly comments, not sustained G1 or positive heater load')
            rows.append(row)
    return rows


def replay_joint_tx(mod,img,irq,transport):
    """Real UDRE drain/empty control beside existing main/RX/thermal/DMS.

    The nonempty ring is declared initial prehistory, not a foreground
    publisher claim. Its early drain overlaps RX and Timer1 startup work,
    but completes before the first physical motion pulse and later DMS.
    """
    from usart_tx import UsartTx
    charge=MotionPathCharge(irq)
    interval=40 if img.board=='RF2000v2' else 36
    comments=b';xxxxxx\n'*12
    # Preserve the original two bursts exactly. #2264 RF1000 exhausted RX
    # before its first status transaction (start 1997825, end 2027520).
    # Add a fixed complete-comment burst inside that observed interval.
    # Every actual RX/overlap/transport assertion remains mandatory.
    overlap_comments=b';xxxxxx\n'*2
    overlap_start=1998000
    rows=[]
    for payload in (bytes((i*73+19)&255 for i in range(63)),b''):
        frames=[(100+i*640,100+i*640+616,value) for i,value in enumerate(comments[:16])]
        frames += [(1936000+i*640,1936000+i*640+616,value) for i,value in enumerate(comments[16:])]
        frames += [(overlap_start+i*640,overlap_start+i*640+616,value)
                   for i,value in enumerate(overlap_comments)]
        row=trial(mod,img,charge,((144,144,1,1310),)*3,5000,0,True,interval,False,
            rx=UsartRx(frames),rx_bounds=receiver_bounds(transport),
            peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
                timer_read_order='early-before-clock',twi_options=dict(sensor=dict(ready_cycle=2080000))),
            foreground=True,dms=True,tx=UsartTx(initial_txc=True),tx_bounds=transmitter_bounds(transport),tx_payload=payload)
        row['txCase']='warm-ring-wrap' if payload else 'empty-enabled-control'
        row['receiveSchedule']=dict(bursts=[dict(start=100,frames=16),dict(start=1936000,frames=80),
                                                dict(start=overlap_start,frames=len(overlap_comments))],
            framePeriod=640,completionAfterStart=616,frames=len(comments)+len(overlap_comments),
            payloadHex=(comments+overlap_comments).hex(),analogSamplingValidated=False)
        assert row['actualRx']['udrReads']==row['actualRx']['softwareRingConsumedBytes']==len(frames)==112
        assert row['actualRx']['fifo2Certificate']['sufficient']
        if payload:
            first,last=row['actualTx']['startedFrames'][0]['start'],row['actualTx']['completedFrames'][-1]['complete']
            assert any(first<r['readComplete']<last for r in row['actualRx']['byteReads'])
            edges=row['actualTx']['motionDuringWire']
            assert not edges['primaryRises'] and not edges['eRises']
            assert last<min(edges['firstPrimaryRise'],edges['firstERise'])
        rows.append(row)
    return rows


def replay_nested(mod,img,irq,stable_cmp=False):
    charge=MotionPathCharge(irq)
    interval=40 if img.board=="RF2000v2" else 36
    r=419430/(1<<23)
    dense=((192,192,1,0),(192,192,1,0),(192,192,1,0))
    lead=tuple((n,e,sign,1310) for n,e,sign,_ in dense)
    mixed=((96,96,1,1310),(96,0,1,0),(96,31,-1,301),(96,96,-1,1310))
    held=((32,32,1,0),(32,1,-1,0),(64,0,1,0))
    if stable_cmp:
        # 1000 primary/s exercises short CMP subevents even in cruise;
        # 5000 exercises simultaneous E service and correction on ramps.
        return [trial(mod,img,charge,lead,rate,r,True,interval,defer,target)
                for rate in (1000,5000) for defer in (False,True) for target in (-32,32)]
    rows=[]
    for defer in (False,True):
        for chain,maximum,ratio,advance in ((dense,5000,r,False),(lead,5000,r,True),
                (mixed,5000,r,True),(held,1000,0,True)):
            row=trial(mod,img,charge,chain,maximum,ratio,advance,interval,defer)
            if chain!=held:assert row["nestedEInvocations"]>0
            if chain==held:assert row["finalPending"]==-1
            rows.append(row)
    return rows


def replay_initial_timer_phase(mod,img,irq,stable_rows):
    """Same workload and clock, change only initial /64 prescaler phase.

    Uniform 8-cycle sampling is deliberately NOT exhaustive phase
    coverage, nor arbitrary in-flight E or foreground arrival coverage.
    Preserve both stock E intervals; compare across boards only after
    checking each board's own phase sensitivity.
    """
    charge=MotionPathCharge(irq)
    interval=40 if img.board=="RF2000v2" else 36
    lead=((192,192,1,1310),)*3
    r=419430/(1<<23)
    baseline,=[x for x in stable_rows if x["maximum"]==5000
               and x["stableCmpTarget"]==-32 and not x["deferSregRestore"]]
    rows=[baseline]+[trial(mod,img,charge,lead,5000,r,True,interval,False,-32,
                          initial_phase=p,phase_probe=True) for p in range(8,64,8)]
    assert [x["initialTimer0PrescalerPhase"] for x in rows]==list(range(0,64,8))
    return dict(sampledPhases=list(range(0,64,8)),exhaustive=False,
        cases=[dict(initialPhase=x["initialTimer0PrescalerPhase"],
                    gap=x["observedRxNoSelectionGaps"]["longestNoSelectionOpportunity"],
                    maximumCompareResponseCycles=x["maximumCompareResponseCycles"],
                    maximumAtomicPending=x["maximumAtomicPending"],
                    maximumDeliveredAgeCycles=x["maximumDeliveredAgeCycles"],
                    physicalRises=x["physicalRises"],completedSlots=x["completedSlots"],
                    cmpPhysicalRises=x["cmpPhysicalRises"],
                    cmpServiceGateVisits=x["cmpServiceGateVisits"]) for x in rows],
        releaseProof=False)


def replay_nested_rx(mod,img,irq,transport):
    """Finite 96-byte bursts, actual T1/E/RX execution, no ring draining.

    Frame starts are spaced 640 CPU cycles, with completed reception at
    start+616 as a declared event schedule. This is not a validated analog
    receiver sampling/pipeline model. Exercise neighboring burst positions
    and both simultaneous peripheral/read-completion orders explicitly.
    """
    charge=MotionPathCharge(irq)
    interval=40 if img.board=='RF2000v2' else 36
    segments=((192,192,1,1310),)*3
    rows=[]
    for phase,shift in ((0,-1),(32,0),(63,1)):
        start=49152+shift
        frames=[(start+i*640,start+i*640+616,(73*i+19)&255) for i in range(96)]
        for order in (False,True):
            rx=UsartRx(frames,peripheral_first=order)
            row=trial(mod,img,charge,segments,5000,419430/(1<<23),True,
                interval,False,-32,initial_phase=phase,phase_probe=True,
                rx=rx,rx_bounds=receiver_bounds(transport))
            row['receiveSchedule']=dict(firstDetectedStart=start,framePeriod=640,
                completionAfterStart=616,frames=96,analogSamplingValidated=False)
            result=row['actualRx']
            assert result['udrReads']==96 and result['softwareRingNewBytes']==96
            assert not result['dorEvents'] and not result['firmwareLossFlags']
            assert result['fifo2Certificate']['sufficient']
            assert result['fifo2Certificate']['allOfferedIdsRead']
            assert result['nestedRxInvocations']>0
            rows.append(row)
    return rows


def timer5_renewal_outcomes(img, p):
    """Bind this one foreground read/renewal/feed to the running image and finite horizon."""
    from avr_peripherals import NormalTimer
    tie, = p['timer16ReadCoincidences']
    write, = p['timer5DeadlineWrites']
    reset, = p['watchdogResetInstructions']
    read_pc = int(tie['readPc'], 16)
    write_pc = int(write['writePc'], 16)
    wdr_pc = int(reset['pc'], 16)
    owner, = (name for name in img.symbols if name.startswith('tryThermalWatchdogFeed('))
    start = img.symbols[owner]
    assert start <= read_pc < write_pc < wdr_pc < start + img.sizes[owner], 'renewal owner'
    def instruction(pc):
        return img.code[pc][1:3]
    low, high = (instruction(pc)[1][0] for pc in (read_pc, read_pc + 4))
    assert instruction(read_pc) == ('lds', (low, '0x0124'))
    assert instruction(read_pc + 4) == ('lds', (high, '0x0125'))
    assert instruction(write_pc - 8) == ('subi', (low, '0x2C'))
    assert instruction(write_pc - 6) == ('sbci', (high, '0xCF'))
    assert instruction(write_pc - 4) == ('sts', ('0x0129', high))
    assert instruction(write_pc) == ('sts', ('0x0128', low))
    assert instruction(wdr_pc)[0] == 'wdr'
    initial = p['initialState']
    duration = initial['watchdogPermissionTicks']
    assert duration == 12500 and tie['timer'] == 5
    first, last = tie['firstCycle'], tie['lastCycle']
    stamp, fed, stop = write['cycle'], reset['cycle'], p['stopCycle']
    assert first + 1 == last < stamp < fed <= stop, 'renewal event order'
    clock = NormalTimer(16, 256, initial['sharedTimerPrescalerPhase'],
                        initial['timer5Counter'], initial['timer5Ocr'])
    early, late = clock.counter_at(first - 1), clock.counter_at(last)
    assert (late - early) & 65535 == 1
    assert (early, late) == (tie['beforeClock'], tie['afterClock'])
    before = initial['timer16ReadOrder'] == 'early-before-clock'
    assert tie['clockOrder'] == ('before' if before else 'after')
    assert tie['logicalAccessBoundary'] == (first if before else last)
    assert tie['selected'] == (early if before else late), 'renewal latch'
    deadline = (tie['selected'] + duration) & 65535
    timer = p['timer5']
    assert deadline == write['value'] == reset['deadline'] == timer['ocr'][0], 'renewal deadline'
    assert reset['counter'] == clock.counter_at(fed) and timer['counter'] == clock.counter_at(stop)
    assert 4 < (deadline - reset['counter']) & 65535 <= duration
    assert not (reset['flags'] | timer['flags']) & 2 and timer['occurrences']['2'] == 0
    outcomes = {}
    for key, sample in (('earlyCompareFlagCycle', early), ('lateCompareFlagCycle', late)):
        clock.write_ocr(0, (sample + duration) & 65535, stamp)
        outcomes[key] = clock.due(2)
    assert stop < outcomes['earlyCompareFlagCycle'] == outcomes['lateCompareFlagCycle'] - 256, 'renewal horizon'
    return outcomes


def check_preceding_timer3_read(p):
    """RF1000 phase 63: a separate heater stamp preceded the guard read.

    Check the full latch witness before dropping order-only fields for
    comparison. This case gets no deadline or final-state normalization.
    """
    from avr_peripherals import NormalTimer
    ties = p['timer16ReadCoincidences']
    assert [t['timer'] for t in ties] == [3, 5], 'unexpected mixed timer reads'
    tie, guard = ties
    initial = p['initialState']
    assert 'finalCpuAndSramWithEarlyStampSha256' not in p
    assert 'timer5RenewalOutcomes' not in p
    first, last = tie['firstCycle'], tie['lastCycle']
    assert 0 < first and first + 1 == last < guard['firstCycle'] <= p['stopCycle']
    clock = NormalTimer(16, 256, initial['sharedTimerPrescalerPhase'],
                        initial['timer3Counter'], initial['timer3Ocr'])
    early, late = clock.counter_at(first - 1), clock.counter_at(last)
    assert (late - early) & 65535 == 1
    assert (early, late) == (tie['beforeClock'], tie['afterClock'])
    assert initial['timer16ReadOrder'] in ('early-before-clock', 'late-after-clock')
    before = initial['timer16ReadOrder'] == 'early-before-clock'
    assert tie['clockOrder'] == ('before' if before else 'after')
    assert tie['logicalAccessBoundary'] == (first if before else last)
    assert tie['selected'] == (early if before else late), 'heater stamp latch'


def timer5_progress_read_outcomes(img, p, tie):
    """Prove an ambiguous read of the existing permission, not a renewal.

    #1991/X44 reaches watchdogProgressLive() at the clock boundary. The
    helper only reads OCR5A/TCNT5/TIFR5 and returns the guarded boolean.
    Admit the two samples only if both preserve live permission. Do NOT
    normalize the subsequent OCR write: it is not derived from this read.
    """
    from avr_peripherals import NormalTimer
    write, = p['timer5DeadlineWrites']
    reset, = p['watchdogResetInstructions']
    read_pc = int(tie['readPc'], 16)
    from peripheral_fixture import linked_watchdog_guard
    linked_watchdog_guard(img, read_pc)
    owner, = (name for name in img.symbols if name.startswith('tryThermalWatchdogFeed('))
    assert img.symbols[owner] <= int(write['writePc'],16) < int(reset['pc'],16) < img.symbols[owner]+img.sizes[owner]
    initial = p['initialState']
    duration = initial['watchdogPermissionTicks']
    assert duration == 12500 and tie['timer'] == 5
    first, last = tie['firstCycle'], tie['lastCycle']
    stamp, fed, stop = write['cycle'], reset['cycle'], p['stopCycle']
    assert 4 <= first and first + 1 == last <= stop and stamp < fed <= stop
    assert last < stamp or stamp < first - 4, 'OCR read crosses renewal'
    clock = NormalTimer(16, 256, initial['sharedTimerPrescalerPhase'],
                        initial['timer5Counter'], initial['timer5Ocr'])
    early, late = clock.counter_at(first - 1), clock.counter_at(last)
    assert (late - early) & 65535 == 1
    assert (early, late) == (tie['beforeClock'], tie['afterClock'])
    before = initial['timer16ReadOrder'] == 'early-before-clock'
    assert tie['clockOrder'] == ('before' if before else 'after')
    assert tie['logicalAccessBoundary'] == (first if before else last)
    assert tie['selected'] == (early if before else late), 'progress latch'
    # Exactly one actual renewal; verify both guard outcomes against the
    # deadline that was live for the complete linked read sequence.
    deadline = initial['timer5Ocr'][0] if last < stamp else write['value']
    remaining = [(deadline - sample) & 65535 for sample in (early, late)]
    assert all(4 < left <= duration for left in remaining), ('progress guard changed', remaining)
    assert initial['timerFlags'][2] == 0
    assert not clock.flags & 2
    clock.write_ocr(0, write['value'], stamp)
    clock.advance(stop)
    timer = p['timer5']
    assert not (clock.flags | reset['flags'] | timer['flags']) & 2
    assert not clock.events[2] and timer['occurrences']['2'] == 0
    assert clock.ocr[0] == reset['deadline'] == timer['ocr'][0] == write['value']
    assert reset['counter'] == clock.counter_at(fed) and timer['counter'] == clock.counter_at(stop)
    assert 4 < (write['value'] - reset['counter']) & 65535 <= duration
    return dict(readPc=hex(read_pc), permissionDeadline=deadline,
                earlyRemainingTicks=remaining[0], lateRemainingTicks=remaining[1],
                bothLive=True, noDeadlineNormalization=True)


def normalize_adc_order(p):
    """Normalize only independently verified future completion of a tied start."""
    adc=p['adc'];order=adc.pop('startTieOrder');ties=adc.pop('startClockCoincidences')
    if ties and adc['starts'] and adc['starts'][-1]['cycle']==ties[-1]['startCycle']:
        tie=ties[-1];stamp=tie['writeCycle'];start=tie['startCycle']
        assert (stamp+adc['prescalerPhase'])%128==0
        assert order in ('write-before-edge','edge-before-write')
        assert start==stamp+(128 if order=='edge-before-write' else 0)
        if len(adc['starts'])==len(adc['completions'])+1:
            assert adc['control']&0x40 and adc['nextEvent']==start+13*128
            assert start<=p['stopCycle']<adc['nextEvent']
            # Both possible completions must be beyond the observed horizon.
            assert p['stopCycle']<stamp+13*128
            adc['nextEvent']=stamp+13*128
    for event in adc['starts']+adc['completions']:event.pop('cycle')


def first_order_mismatch(expected, actual, path='$'):
    """Locate a difference for failure reporting only; never normalize it."""
    if expected == actual:
        return None
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in expected:
            here = f'{path}[{key!r}]'
            if key not in actual:
                return here, repr(expected[key])[:160], '<missing>'
            diff = first_order_mismatch(expected[key], actual[key], here)
            if diff is not None:
                return diff
        for key in actual:
            if key not in expected:
                return f'{path}[{key!r}]', '<missing>', repr(actual[key])[:160]
    elif isinstance(expected, (list, tuple)) and isinstance(actual, type(expected)):
        for index, (left, right) in enumerate(zip(expected, actual)):
            diff = first_order_mismatch(left, right, f'{path}[{index}]')
            if diff is not None:
                return diff
        if len(expected) != len(actual):
            return f'{path}.length', len(expected), len(actual)
    return path, repr(expected)[:160], repr(actual)[:160]


def hardware_order_differences(reference, candidate, path=()):
    """Yield differing values, preserving type/length/missing-key distinctions."""
    if reference == candidate:
        return
    if isinstance(reference, dict) and isinstance(candidate, dict):
        for key in sorted(reference.keys() | candidate.keys(), key=str):
            if key not in reference or key not in candidate:
                yield dict(path=[*path, key],
                           referenceMissing=key not in reference,
                           candidateMissing=key not in candidate)
            else:
                yield from hardware_order_differences(reference[key], candidate[key],
                                                      (*path, key))
    elif isinstance(reference, (list, tuple)) and isinstance(candidate, type(reference)):
        if len(reference) != len(candidate):
            yield dict(path=list(path), referenceLength=len(reference),
                       candidateLength=len(candidate))
        for index, (left, right) in enumerate(zip(reference, candidate)):
            yield from hardware_order_differences(left, right, (*path, index))
    else:
        yield dict(path=list(path), reference=reference, candidate=candidate)


def capture_final_cpu_sram(c, report):
    """Read-only witness of exactly the state used by the existing hash."""
    import hashlib
    sram = bytes(c.mem[0x200:])
    registers = bytes(c.r)
    tail = bytes([c.sreg]) + c.sp.to_bytes(2, 'little')
    digest = hashlib.sha256(sram + registers + tail).hexdigest()
    assert digest == report['finalCpuAndSramSha256'], 'diagnostic state differs from compared digest'
    return dict(sramStart=0x200, sramHex=sram.hex(), registersHex=registers.hex(),
                sreg=c.sreg, stackPointer=c.sp, sha256=digest)


def final_cpu_sram_differences(states):
    """Keep every differing byte, including dead stack and CPU registers."""
    if not states:
        return []
    ref = states[0]
    differences = []
    for index, row in enumerate(states[1:], 1):
        assert ref['sramStart'] == row['sramStart']
        changed = []
        for field, region, start in (('sramHex', 'SRAM', ref['sramStart']),
                                     ('registersHex', 'register', 0)):
            left, right = bytes.fromhex(ref[field]), bytes.fromhex(row[field])
            assert len(left) == len(right)
            changed.extend(dict(region=region, address=start+i, reference=a, candidate=b)
                           for i, (a, b) in enumerate(zip(left, right)) if a != b)
        for field in ('sreg', 'stackPointer'):
            if ref[field] != row[field]:
                changed.append(dict(region=field, reference=ref[field], candidate=row[field]))
        differences.append(dict(case=index, differences=changed))
    return differences


def save_hardware_order_disagreement(path, board, raw_cases, comparable, final_states):
    """Export the raw cases and exact byte differences without changing the comparison."""
    import itertools
    import json
    summary = [
        dict(case=index, differences=list(itertools.islice(
            hardware_order_differences(comparable[0], row), 12)))
        for index, row in enumerate(comparable[1:], 1) if row != comparable[0]
    ]
    if final_states is not None:
        assert len(final_states) == len(raw_cases)
        assert all(state['sha256'] == case['actualPeripherals']['finalCpuAndSramSha256']
                   for state, case in zip(final_states, raw_cases))
    report = dict(board=board, releaseProof=False, differingCases=summary,
                  rawCases=raw_cases, comparedCases=comparable,
                  finalStates=final_states,
                  finalStateDifferences=final_cpu_sram_differences(final_states))
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Hardware-order disagreement", board, path.name,
          json.dumps(summary, separators=(",", ":")), flush=True)
    print("Exact CPU/SRAM byte differences",
          json.dumps(report['finalStateDifferences'], separators=(",", ":")), flush=True)


def assert_hardware_order_agreement(cases, img, *, failure_path=None, final_states=None):
    """Retain raw observations and validate each allowed order-sensitive value."""
    import copy
    adc_by_order = {}
    for case in cases:
        p = case['actualPeripherals']
        order = p['initialState']['adcStartTieOrder']
        assert p['adc'] == adc_by_order.setdefault(order, p['adc']), 'timer latch changed ADC execution'
        if 'watchdogResetInstructions' in p and any(t['timer'] == 5 for t in p['timer16ReadCoincidences']):
            ties = p['timer16ReadCoincidences']
            if len(ties) != 1:
                check_preceding_timer3_read(p)
            tie = ties[-1]
            read_pc = int(tie['readPc'], 16)
            owner, = (name for name in img.symbols if name.startswith('tryThermalWatchdogFeed('))
            start = img.symbols[owner]
            if start <= read_pc < start + img.sizes[owner]:
                assert len(ties) == 1, 'mixed renewal not proven'
                p['timer5RenewalOutcomes'] = timer5_renewal_outcomes(img, p)
            else:
                p['timer5ProgressReadOutcomes'] = timer5_progress_read_outcomes(img, p, tie)
    comparable=copy.deepcopy(cases)
    for case in comparable:
        p=case['actualPeripherals']
        if 'timer5RenewalOutcomes' in p:
            early = (p['timer16ReadCoincidences'][0]['beforeClock'] + p['initialState']['watchdogPermissionTicks']) & 65535
            p['timer5']['ocr'][0] = p['timer5DeadlineWrites'][0]['value'] = p['watchdogResetInstructions'][0]['deadline'] = early
        if 'finalCpuAndSramWithEarlyStampSha256' in p:
            digest=p.pop('finalCpuAndSramWithEarlyStampSha256')
            if p['initialState']['timer16ReadOrder']=='early-before-clock' or not p['timer16ReadCoincidences']:
                assert digest==p['finalCpuAndSramSha256']
            p['finalCpuAndSramSha256']=digest
        p['initialState'].pop('timer16ReadOrder');p['initialState'].pop('adcStartTieOrder')
        for event in p['timer16ReadCoincidences']:
            for key in ('selected','logicalAccessBoundary','clockOrder'):event.pop(key)
        normalize_adc_order(p)
    stamp_proof = None
    if final_states is not None and any(case != comparable[0] for case in comparable[1:]):
        if all(d['path'] == ['actualPeripherals', 'finalCpuAndSramSha256']
               for case in comparable[1:]
               for d in hardware_order_differences(comparable[0], case)):
            from foreground_stamp_order import verify_foreground_stamp_orders
            try:
                stamp_proof = verify_foreground_stamp_orders(cases, final_states, img)
            except (AssertionError, KeyError, ValueError, IndexError):
                if failure_path is not None:
                    save_hardware_order_disagreement(failure_path, getattr(img, 'board', '<synthetic>'),
                                                     cases, comparable, final_states)
                raise
            for case in comparable:
                case['actualPeripherals']['finalCpuAndSramSha256'] = stamp_proof['comparedSha256']
    if failure_path is not None and any(case != comparable[0] for case in comparable[1:]):
        save_hardware_order_disagreement(failure_path, getattr(img, 'board', '<synthetic>'),
                                         cases, comparable, final_states)
    for index, case in enumerate(comparable[1:], 1):
        assert case == comparable[0], (
            'declared hardware-order sensitivity changed reported execution',
            getattr(img, 'board', '<synthetic>'), index, first_order_mismatch(comparable[0], case))
    if stamp_proof is not None:
        for case in cases:
            case['actualPeripherals']['foregroundStampOrderProof'] = stamp_proof


def replay_joint_peripherals(mod,img,irq,transport):
    """Three declared warm phase/schedule cases; finite T1/E/PWM/OVF/ADC/RX.

    Keep both original early RX bursts. The third offers the same byte
    stream across the second ADC publication and Timer3 wrap. This is
    explicitly a heater-off chronology test, not powered-lease WCET.

    RX capacity is observed, not presumed: extra real interference may
    reject the sufficient FIFO2 certificate without proving silicon loss.
    Heater/fan duties remain off, no foreground consumes posted ticks.
    Each phase runs both uniform ADC-start/clock tie orders. When a Timer16
    low-byte LDS spans a counter transition, replay both existing uniform
    latch orders, also without foreground. If neither early run encounters
    such a transition, the late policy is identical by first-divergence
    induction and needs no duplicate run. No mixed per-event or silicon
    ordering proof is claimed.
    """
    import copy
    charge=MotionPathCharge(irq)
    interval=40 if img.board=='RF2000v2' else 36
    rows=[]
    for timer_phase,adc_phase,counter,rx_start in (
            (0,0,0,49152),(63,37,0xfc00,49152),(63,37,0xfc00,240136)):
        phase_rows=[]
        for read_order in ('early-before-clock','late-after-clock'):
            pair=[]
            for order in ('write-before-edge','edge-before-write'):
                frames=[(rx_start+i*640,rx_start+i*640+616,(73*i+19)&255) for i in range(96)]
                rx=UsartRx(frames,peripheral_first=True)
                # Diagnose the known delayed-ID14 / dropped-ID16 window
                # of the late burst, on every board and existing order.
                # This remains a diagnostic even if a future image repairs
                # the failure; do not make DOR an expected invariant.
                witness=(frames[12][1],frames[20][1]+1) if rx_start==240136 else None
                row=trial(mod,img,charge,((96,96,1,1310),)*2,5000,419430/(1<<23),True,
                    interval,False,-32,rx=rx,rx_bounds=receiver_bounds(transport),
                    peripheral_options=dict(timer_phase=timer_phase,adc_phase=adc_phase,
                        timer3_counter=counter,adc_start_tie=order,timer_read_order=read_order),
                    rx_witness_window=witness)
                row['receiveSchedule']=dict(firstDetectedStart=rx_start,framePeriod=640,
                    completionAfterStart=616,frames=96,analogSamplingValidated=False)
                assert row['elapsedCycles']<1920000
                assert row['actualRx']['udrReads']+len(row['actualRx']['lostByteIds'])==96
                if rx_start==240136:
                    # Regression for S3.155: the prior image lost ID16
                    # on RF1000/v2. Require complete ordered receipt in
                    # this finite burst, without changing its schedule.
                    observed=row['actualRx']
                    assert observed['udrReads']==96 and not observed['lostByteIds'], (img.board,observed['lostByteIds'])
                    assert not observed['firmwareLossFlags']
                    assert observed['fifo2Certificate']['sufficient']
                    assert [r['id'] for r in observed['byteReads']]==list(range(96))
                    # Do not silently call a shifted schedule adequate.
                    # Verify actual conversion consumption and TOV3 clear
                    # during the offered wire burst, in the same PWM ISR.
                    p=row['actualPeripherals']
                    batch=p['adc']['resultReads'][63]
                    end=frames[-1][1]
                    wrap,=[event for event in p['timer3']['clears'] if event['bit']==1]
                    assert rx_start<=batch['highCycle']<=end
                    assert rx_start<=wrap['firstPending']<=wrap['cycle']<=end
                    pwm,=[event for event in p['actualPwmServices']
                          if event['start']<=batch['highCycle']<=wrap['cycle']<=event['end']]
                    # The prior image's phase is only a target. Report
                    # actual completions and release endpoints, including
                    # completions whose byte was lost (not just UDR reads).
                    # Earlier RX service can shift the motion/PWM schedule.
                    offered=[i for i,(_,completion,_) in enumerate(frames)
                             if pwm['start']<=completion<pwm['end']]
                    read_by_id={v['id']:v for v in row['actualRx']['byteReads']}
                    row['rxDuringAdcAndWrap']=dict(
                        batchNumber=2,channel=batch['channel'],adcHighReadCycle=batch['highCycle'],
                        timer3WrapCycle=wrap['firstPending'],timer3ClearCycle=wrap['cycle'],
                        pwmStart=pwm['start'],pwmEnd=pwm['end'],
                        offeredCompletionIdsDuringPwm=offered,
                        completionToUdrCycles=[
                            dict(id=i,complete=frames[i][1],
                                 readComplete=read_by_id[i]['readComplete'] if i in read_by_id else None,
                                 delay=read_by_id[i]['readComplete']-frames[i][1] if i in read_by_id else None)
                            for i in offered],
                        releaseProof=False)
                pair.append(row)
            comparable=copy.deepcopy(pair)
            for case in comparable:
                p=case['actualPeripherals']
                p['initialState'].pop('adcStartTieOrder')
                normalize_adc_order(p)
            assert comparable[0]==comparable[1], 'ADC start-order sensitivity changed observed firmware execution'
            phase_rows.extend(pair)
            if read_order=='early-before-clock' and not any(
                    case['actualPeripherals']['timer16ReadCoincidences'] for case in pair):
                # Before the first differing read the deterministic trace
                # is identical. With no such read this covers both policies.
                break
        assert_hardware_order_agreement(phase_rows, img)
        for row in phase_rows:
            row['timer16ReadOrderSensitivity']=dict(
                executedOrders=2 if len(phase_rows)==4 else 1,
                bothUniformOrdersCovered=True,
                identicalWithoutCoincidence=len(phase_rows)==2,
                releaseProof=False)
        rows.extend(phase_rows)
    return rows


def replay_joint_foreground(mod,img,irq,transport,*,failure_path=None):
    """Real main, comment RX and one completed regular zero-demand pass.

    The queue and admitted warm settings are conditional inputs, not an
    executed host/boot path. DMS is actively waiting for its first 120ms
    status check; no sensor conversion or command/TX response is invented.
    """
    from itertools import product
    charge=MotionPathCharge(irq)
    interval=40 if img.board=='RF2000v2' else 36
    payload=b';xxxxxx\n'*12
    rows=[]
    for timer_phase,adc_phase,counter in ((0,0,0),(63,37,0xfc00)):
        final_states = [] if failure_path is not None else None
        for order,read_order in product(('write-before-edge','edge-before-write'),
                                       ('early-before-clock','late-after-clock')):
            frames=[(49152+i*640,49152+i*640+616,value) for i,value in enumerate(payload)]
            row=trial(mod,img,charge,((96,96,1,1310),)*2,5000,0,True,interval,False,
                rx=UsartRx(frames,peripheral_first=True),rx_bounds=receiver_bounds(transport),
                peripheral_options=dict(timer_phase=timer_phase,adc_phase=adc_phase,
                    timer3_counter=counter,adc_start_tie=order,foreground=True,
                    timer_read_order=read_order),foreground=True,
                final_state_witnesses=final_states)
            row['receiveSchedule']=dict(firstDetectedStart=49152,framePeriod=640,
                completionAfterStart=616,frames=len(payload),payloadHex=payload.hex(),
                analogSamplingValidated=False)
            assert row['actualRx']['udrReads']==row['actualRx']['softwareRingConsumedBytes']==96
            assert row['actualRx']['fifo2Certificate']['sufficient']
            assert row['actualRx']['fifo2Certificate']['allOfferedIdsRead']
            fg=row['actualForeground']
            assert fg['completedMainRounds']==len(fg['completedCalls']['GCodeInput::readFromSerial()'])
            rows.append(row)
        assert_hardware_order_agreement(rows[-4:], img, failure_path=failure_path,
                                        final_states=final_states)
    return rows


def replay_fresh_sense_concurrent(mod,img,transport,*,phases=('pinned-before','critical','material'),material_index=None):
    """One actual hot wrapper with existing RX/T0/PWM/T1/E dispatch.

    The baseline is completed before freezing bursts around its actual commit
    and every material service mask. These finite schedules are not a global
    UART response bound.
    """
    from dms_foreground import replay_fresh_sense_services,observe_driver_event,dirty_footer_revoke,observe_dirty_footer
    from foreground_fixture import Foreground,InterruptReady
    from peripheral_fixture import WarmPeripherals,ram_symbol
    from avr_peripherals import NormalTimer
    footer_revoke=dirty_footer_revoke(img,img.symbols['Commands::serviceStrainGauge()'])

    class ServiceForeground:
        commands=planner=None
        def __init__(self,c,clock,event_storage,event_sites,state):
            self.c=c;self.clock=clock;self.peripherals=clock.peripherals
            self.rx_base=c.img.addr('UsbSerial::rx_')
            self.rx_size=rx_ring_size(c.img)
            self.crt_return=0x3fffe;self.started=False;self.finished=False
            self.slices=[];self.mask_start=None;self.masked_intervals=[];self.mask_pcs={};self.mask_pc=None
            self.events=[];self.event_storage=event_storage;self.event_sites=event_sites
            self.footer_exits=[]
            self.dms=self;self.offset=c.img.addr('Printer::zOffset');self.offset_stores=[]
            self.state=state;self.entry_state=None;self.owner=c.img.symbols['Commands::serviceStrainGauge()']
            c.pc=self.owner;c.pushreturn(self.crt_return);c.sreg=128
            clock.foreground=self
        def observe_mask(self,now,enabled):
            prior=self.mask_start
            if not enabled and prior is None:self.mask_pc=self.c.pc
            Foreground.observe_mask(self,now,enabled)
            if enabled and prior is not None:self.mask_pcs[prior,now]=(hex(self.mask_pc),hex(self.c.pc))
        run_until_interrupt=Foreground.run_until_interrupt
        def observe_rx_read(self,*args):raise AssertionError('service read the RX ring')
        def observe_rx_tail(self,*args):raise AssertionError('service consumed the RX ring')
        def store(self,addr,value):
            if self.offset+8<=addr<self.offset+14:
                assert not self.c.flag(7)
                self.offset_stores.append(dict(cycle=self.clock.now(),pc=hex(self.clock.instruction_pc),address=hex(addr),value=value))
        def boundary(self,pc):
            c=self.c;clock=self.clock;now=clock.now()
            assert now<100000,'finite fresh-service scope exceeded'
            if pc==self.crt_return and not c.return_stack:
                self.finished=True
                raise InterruptReady(None)
            if c.flag(7) and not clock.previous:
                vector=17 if self.t1_due<=now else self.peripherals.select()
                if vector is None and clock.rx.pending and c.mem[0xc1]&0x80:vector=25
                if vector is not None:raise InterruptReady(vector)
            if pc==self.owner and self.entry_state is None:self.entry_state=self.state()
            if pc in self.event_sites:
                self.events.append(observe_driver_event(c,pc,now,self.event_storage,self.event_sites))
            if pc==footer_revoke:
                self.footer_exits.append(observe_dirty_footer(c,pc,now))

    def run(frames,peripheral_first,defer_sreg):
        def execute(c,before,state,event_storage,event_sites):
            initialize_rx(c)
            elapsed=ram_symbol(c.img,'elapsedMs')
            initial_ms=c.symget(elapsed,4)
            c.symput(elapsed,0,4)
            p=WarmPeripherals(c,foreground=True,adc_start_tie='write-before-edge',
                timer_read_order='early-before-clock',twi_options=dict(sensor=dict(ready_cycle=1,raw=3000)))
            # Declared warm clock phase: first overflow at4096 cycles and
            # first PWM compare at8192. Firmware time is an existing130ms
            # epoch; these are initial inputs, never writes during execution.
            p.t0=NormalTimer(8,64,0,192,(0,64))
            p.initial['timer0Counter']=192
            p.initial_clock=(initial_ms,0);c.symput(elapsed,initial_ms,4)
            rx=UsartRx(frames,peripheral_first=peripheral_first)
            clock=NestedE(c,defer_sreg,rx=rx,rx_bounds=receiver_bounds(transport),peripherals=p)
            fg=ServiceForeground(c,clock,event_storage,event_sites,state)
            now=t1_due=0;vectors=[];x=[];e=[];services=0
            while True:
                if not fg.finished:
                    vector,now=fg.run_until_interrupt(now,t1_due,lambda:False)
                    if vector is None:
                        assert c.sp==0x21ff and not c.return_stack
                        continue
                else:
                    if not rx.unfinished and clock.due is None and p.select() is None and t1_due>now:break
                    now+=1 # declared ideal resume instruction after top-level RETI
                    while True:
                        p.advance(now);rx.advance(now)
                        vector=17 if t1_due<=now else p.select()
                        if vector is None and rx.pending:vector=25
                        if vector is not None:break
                        now=min(t for t in (t1_due,p.next_interrupt,rx.next_event) if t is not None)
                assert services<100 and now<100000
                entry=now;queue=c.img.addr('PrintLine::queue')+pl.QUEUE_METADATA
                active=c.get(queue,2);left=c.get(active+pl.REMAINING,4)
                old_top=c.get(0x88,2)
                lateness=entry-t1_due if vector==17 else 0
                if vector==17:
                    assert 0<=lateness<=old_top
                    c.mem[0x6f]=2;c.mem[0x36]=0
                now=clock.run(vector,entry,lateness,interrupted=not fg.finished)
                services+=1
                if vector==17:
                    count=left-c.get(active+pl.REMAINING,4)
                    assert c.get(queue,2)==active and count in (0,1)
                    edges=[(v,entry+t) for pin,v,t in c.edges if pin=='X']
                    assert [v for v,_ in edges]==([1,0] if count else [])
                    assert not any(pin in ('Y','Z','E0','E1') for pin,_,_ in c.edges)
                    if edges:x.append(dict(rise=edges[0][1],fall=edges[1][1]))
                    top=old_top;high=top>>8
                    for stamp,addr,value in c.timer_writes:
                        if addr==0x89:
                            assert stamp+lateness<top+1
                            high=value
                        elif addr==0x88:
                            top=high*256+value
                            assert stamp+lateness<=top
                    assert top==c.get(0x88,2)
                    t1_due+=top+1
                    assert now<t1_due
                e.extend(dict(rise=r['rise'],fall=r['fall']) for r in clock.records if r['rise'] is not None)
                vectors.append(dict(vector=vector,start=entry,end=now,nestedE=len(clock.records),
                    nestedRx=len(clock.rx_records),nestedPeripheral=clock.peripheral_records[:]))
            after=state()
            assert fg.events and all(r['value']==3 for r in fg.events)
            assert len(fg.footer_exits)==int(footer_revoke is not None)
            assert after['senseMicrometers']==13 and after['stage']==1,'positive path did not commit under finite load'
            assert x and len(x)==len(e) and after['nominalBalance']==0
            assert all(b['rise']-a['rise']>=40*64 and b['rise']-a['fall']>=31 for a,b in zip(e,e[1:]))
            assert p.services[22] and p.services[23]
            assert not p.t0.coalesced[1] and not p.t0.coalesced[4]
            assert not p.get('heaterLeaseFailed') and not p.adc.locked and not p.adc.lost_locked
            out=rx.report()
            assert out['udrReads']==len(frames) and not out['lostByteIds'] and not out['dorEvents'],out
            assert not c.symget('UsbSerial::lossFlags_')
            ring=c.img.addr('UsbSerial::rx_')
            assert c.mem[ring+fg.rx_size+1]==0 and c.mem[ring+fg.rx_size]==len(frames)
            assert list(c.mem[ring:ring+len(frames)])==[f[2] for f in frames]
            out.update(softwareRingNewBytes=len(frames),softwareRingConsumedBytes=0,
                firmwareLossFlags=0,rxInvocations=clock.rx_invocations,nestedRxInvocations=clock.nested_rx_count)
            masks=[dict(start=a,end=b,cycles=b-a,startPc=fg.mask_pcs[a,b][0],endPc=fg.mask_pcs[a,b][1]) for a,b in fg.masked_intervals
                   if any(lo<=a and b<=hi for lo,hi in fg.slices)]
            assert masks
            sense_stores=[s for s in fg.offset_stores if int(s['address'],16)<fg.offset+10]
            assert len(sense_stores)==2
            commit_mask,=[m for m in masks if all(m['start']<=s['cycle']<m['end'] for s in sense_stores)]
            footer_cycle=(fg.footer_exits[0]['cycle'] if fg.footer_exits else
                next(e['cycle'] for e in fg.events if e['testedBit']==0))
            footer_mask,=[m for m in masks if m['start']<=footer_cycle<m['end']]
            assert footer_mask['start']>=commit_mask['end']
            return dict(before=before,actualEntry=fg.entry_state,after=after,ownCycles=sum(b-a for a,b in fg.slices),
                elapsedCycles=now,stackBytes=0x21ff-c.minsp,foregroundSlices=fg.slices,
                serviceIclearIntervals=masks,maximumObservedIclearCycles=max(m['cycles'] for m in masks),
                offsetStores=fg.offset_stores,finalCommitMask=commit_mask,footerMask=footer_mask,
                dirtyFooterExit=fg.footer_exits[0] if fg.footer_exits else None,
                consumedDriverEvents=fg.events,actualRx=out,vectors=vectors,primaryPulses=x,extrusionPulses=e,
                timer0OverflowServices=p.services[23],pwmServices=p.services[22],
                deferSregRestore=defer_sreg,initialTimer0Counter=192,initialFirmwareClockMs=initial_ms,
                releaseProof=False,scope='one actual hot wrapper and finite frozen RX burst with existing IRQ/peripheral scheduler; no parser consumption, analog or global response bound')
        return replay_fresh_sense_services(mod,img,prepared=execute)

    assert phases and set(phases)<={'pinned-before','critical','material'}
    assert material_index is None or phases==('material',)
    # Preserve the board-specific authority-image counterexamples as literal
    # schedules too. The dual boards lost byte2; X44 received all four bytes
    # but missed the independent two-byte FIFO certificate by one cycle.
    # A later code layout must not hide either failure by moving its mask.
    board_regressions={
        'RF2000':(20356,'0243e2e30a5ec6546be3b911a73fd11d241735ac01775ee17312112afd524f29'),
        'RF2000v2':(20356,'ffdd402cd72278f7f06f36a08a41fea555ba4d9d10ed916eb4a30bcb52f098e7'),
        'RF2000-X44':(20259,'dc0e31180dbba029482fcf49b986eb7e249b347e33e639dfc4c6a38c5bd7eebb'),
    }
    rows=[]
    for defer_sreg in (False,True):
        baseline=run([],True,defer_sreg)
        baseline['case']='concurrent-without-rx'
        maximum=max(baseline['serviceIclearIntervals'],key=lambda m:m['cycles'])
        final_mask=baseline['finalCommitMask']
        # Carry the previously long successor footer as a phase even when
        # its explicit dirty revoke/return reduces it below300 cycles.
        material=[m for m in baseline['serviceIclearIntervals']
                  if (m['cycles']>=300 or m==baseline['footerMask']) and m!=final_mask]
        rows.append(baseline)
        for phase in phases:
            if phase=='pinned-before':
                sources=[dict(firstComplete=20225,sourceBoard='RF1000',
                    sourceElfSha256='1a7142c3ff907951c2428d3f0555cd47dc7dfc0cff19d900a547112da8ea44a9',
                    method='unchanged four-byte DOR counterexample from the completed pre-metadata RF1000 diagnostic')]
                if img.board in board_regressions:
                    first,sha=board_regressions[img.board]
                    sources.append(dict(firstComplete=first,sourceBoard=img.board,sourceElfSha256=sha,
                        method='unchanged four-byte counterexample from the completed authority-image diagnostic'))
            elif phase=='critical':
                sources=[dict(firstComplete=final_mask['start']+1,sourceMask=final_mask,
                    method='first completion one cycle after completed independent current-image final commit mask start; frozen before fresh replay')]
            else:
                selected=list(enumerate(material)) if material_index is None else [(material_index,material[material_index])]
                sources=[dict(firstComplete=m['start']+1,sourceMask=m,materialIndex=i,
                    method='one frozen completion after each independently observed non-final service mask of at least 300 cycles, plus the retained successor footer') for i,m in selected]
            for source in sources:
                first_complete=source['firstComplete'];first_start=first_complete-616
                assert first_start>=0
                frames=[(first_start+i*640,first_complete+i*640,v) for i,v in enumerate((0x31,0x32,0x33,0x34))]
                for peripheral_first in (False,True):
                    row=run(frames,peripheral_first,defer_sreg)
                    row['case']='frozen-rx-'+phase
                    row['receiveSchedule']=dict(framePeriod=640,completionAfterStart=616,frames=frames,**source)
                    assert row['actualRx']['fifo2Certificate']['sufficient'], dict(
                        rx=row['actualRx'],source=source,final=row['after'],deferSreg=defer_sreg)
                    rows.append(row)
    return rows


def replay_joint_dms(mod,img,irq,transport):
    """Five frozen finite DMS schedules on persistent actual main/IRQ state.

    The adversarial completion time is selected from a completed nominal
    trace, then used as a fixed input to a fresh whole replay. No sensor
    callback observes or changes the live firmware's state.
    """
    charge=MotionPathCharge(irq)
    interval=40 if img.board=='RF2000v2' else 36
    payload=b';xxxxxx\n'*24
    rows=[]
    # Freeze a common 121-ms, 192-byte burst before every fresh replay.
    # The former 96-byte burst finished before RF2000's first hardware
    # transaction on Task0043's 2f329733 image (start 2006956, last
    # foreground RX read 2003569). Extend the independent offered load;
    # do not tune a board phase or inject bytes from firmware callbacks.
    # Retain every motion, fault, byte/rate and actual overlap assertion.
    # No firmware-state-dependent sensor or RX injection.
    rx_start=1936000
    def run(fault=None,ready=2080000):
        frames=[(rx_start+i*640,rx_start+i*640+616,value) for i,value in enumerate(payload)]
        row=trial(mod,img,charge,((144,144,1,1310),)*3,5000,0,True,interval,False,
            rx=UsartRx(frames,peripheral_first=True),rx_bounds=receiver_bounds(transport),
            peripheral_options=dict(adc_start_tie='write-before-edge',foreground=True,
                timer_read_order='early-before-clock',twi_options=dict(fault=fault,sensor=dict(ready_cycle=ready))),
            foreground=True,dms=True)
        row['receiveSchedule']=dict(firstDetectedStart=rx_start,framePeriod=640,
            completionAfterStart=616,frames=len(payload),payloadHex=payload.hex(),analogSamplingValidated=False)
        assert row['actualRx']['udrReads']==row['actualRx']['softwareRingConsumedBytes']==192
        assert row['actualRx']['fifo2Certificate']['sufficient']
        assert row['actualRx']['fifo2Certificate']['allOfferedIdsRead']
        row['dmsCase']=fault or 'nominal'
        return row
    rows.append(run())
    first=rows[0]['actualPeripherals']['actualTwi']['transactions'][0]
    low,config=first['received'][1:]
    ready=(low['byteComplete']+config['byteStart'])//2
    assert low['byteComplete']<ready<config['byteStart']
    race=run(ready=ready)
    race['dmsCase']='old-data-idle-status'
    race['conversionSelection']=dict(sourceCase='nominal',sourceFrameId=first['id'],
        lowerExclusive=low['byteComplete'],upperExclusive=config['byteStart'],selectedCycle=ready,
        method='integer midpoint of the completed nominal LOW-to-CONFIG gap; frozen before fresh replay')
    hardware=race['actualPeripherals']['actualTwi']['transactions']
    status=hardware[0]['received'];result=hardware[1]['received']
    assert status[1]['byteComplete']<ready<status[2]['byteStart']
    assert [b['resultId'] for b in status]==[0,0,1]
    assert [b['value'] for b in status]==[0x7f,0xff,0x1c]
    assert [b['resultId'] for b in result]==[1,1,1]
    assert all(status[i]['value']!=result[i]['value'] for i in (0,1))
    assert race['actualDms']['frames'][1]['phase']==5
    rows.append(race)
    rows.extend(run(fault) for fault in ('start-stuck','address-nack','stop-stuck'))
    # Keep the five original main/IRQ/TWI schedules and their assertions.
    # Conditional warm-window instruction costs are a distinct experiment.
    from dms_foreground import replay_fresh_sense_services
    rows[0]['freshSenseServices']=replay_fresh_sense_services(mod,img)
    rows[0]['freshSenseConcurrent']=replay_fresh_sense_concurrent(mod,img,transport)
    return rows
