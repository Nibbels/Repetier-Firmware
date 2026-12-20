"""Recognize exactly four empty-queue warmups before a specified move (last by default).

The physical slot is carried through the original queue, selection, and
lookahead observers. A warmup is a wait record, not a G1 generation.
Do not infer 'remaining == 0' from the unused data of a reused slot.
"""
from contextlib import contextmanager
import g1_queue_witness as witness
import printline_layout as pl
from advance_chain_linked import OUTPUT

N=4


def check_header(h,i):
    assert 0<=i<N
    assert (h['flags'],h['joinFlags'],h['direction'],h['task'],h['primaryAxis'])==(1,7,0,0,N-1-i),h


class WarmQueue(witness.ManifestPlannerForeground):
    reservation=None
    waiting=None
    resume_at=None

    @property
    def warmup_line(self):
        return max(self.expected) if self.resume_at is None else self.resume_at

    def warm_wait(self,address,value):
        # performQueueMove() releases an underfilled warmup after SEI.
        # Only accept a high-first zero pair without an intervening IRQ.
        q=self.queue
        pc=self.clock.instruction_pc
        now=self.clock.now()
        assert self.clock.vector==17 and self.c.flag(7) and value==0
        assert self.vector_before is not None and self.vector_before['generation'] is None
        assert self.reservation is not None and self.pending_read is None and self.pending_tail_commit is None
        i=len(self.retired)
        assert i<len(self.published)<=N
        slot=self.warm_slots[i]
        g=-4-i
        assert self.read_index==self.c.get(q+2)==slot
        assert self.active_generation==self.last_selected_generation==self.fifo[0]==self.slots[slot]==g
        assert self.generations[g]['activationCycle'] is None
        h=self.snapshot(slot)
        check_header(h,i)
        assert h==self.generations[g]['latest']
        assert 0<self.count==len(self.fifo)==len(self.slots)==self.c.get(q+4)<=h['primaryAxis']
        assert self.selections[-1]['generation']==g and self.selections[-1]['slot']==slot
        if self.waiting is None:
            assert address==q+1 and not self.active_bytes
            assert self.c.get(q,2)==(self.base+slot*pl.SLOT_SIZE)&255
            img=self.c.img
            name='StepExecutor::performQueueMove()'
            assert img.symbols[name]<=pc and pc+8<=img.symbols[name]+img.sizes[name]
            assert bytes(img.flash[pc:pc+8])==b'\x10\x92'+(q+1).to_bytes(2,'little')+b'\x10\x92'+q.to_bytes(2,'little')
            self.active_bytes.add(address)
            self.waiting=pc,now,g
        else:
            assert address==q and self.active_bytes=={q+1} and self.c.get(q,2)==0
            assert self.waiting==(pc-4,now-2,g)
            self.active_bytes.clear()
            self.waiting=None
            self.releases.append(dict(cycle=now,generation=g))
            self.active_generation=None
            print('WARMUP_WAIT',slot,self.count,now,hex(pc),flush=True)


    def begin(self,slot):
        line=self.current_line()
        assert self.reservation is None and line==self.warmup_line
        assert not self.fifo and not self.slots and self.count==self.c.get(self.queue+4)==0
        assert self.active_generation is None and self.c.get(self.queue,2)==0
        assert self.read_index==self.write_index==self.c.get(self.queue+3)
        assert self.expected[line]['primarySteps']>0 and line not in self.generations
        assert slot==(self.write_index+N)%pl.QUEUE_CAPACITY
        assert self.c.img.sizes[OUTPUT]==17 and self.c.symget(OUTPUT,1,4)==0
        self.reservation=slot
        self.warm_slots=[(self.write_index+i)%pl.QUEUE_CAPACITY for i in range(N)]
        self.published=[]
        self.retired=[]
        self.header=set()

    @contextmanager
    def draft_index(self):
        # Only the observer's address for draft stores and the r24:r25
        # argument changes. Never alter the firmware ring or its metadata.
        old=self.write_index
        self.write_index=self.reservation
        try:
            yield
        finally:
            assert self.write_index==self.reservation
            self.write_index=old

    def enter(self,row):
        if (self.reservation is not None and not self.published and
                self.kinds.get(row['function'])==self.EXTRA_CALLS[2]):
            assert self.current_line()==self.warmup_line and self.count==0
            with self.draft_index():
                return super().enter(row)
        return super().enter(row)

    def store(self,address,value):
        q=self.queue
        fg=self.clock.vector is None
        if address in (q,q+1) and (self.c.flag(7) or self.waiting is not None):
            return self.warm_wait(address,value)
        if self.base<=address<q:
            slot,offset=divmod(address-self.base,pl.SLOT_SIZE)
            if fg and slot not in self.slots and slot!=self.write_index:
                if self.reservation is None:
                    self.begin(slot)
                assert slot==self.reservation and not self.published and not self.header
                assert not self.count and not self.grid.open and not self.pending_repeat
                with self.draft_index():
                    return super().store(address,value)
            if self.reservation is not None and slot in self.warm_slots:
                if fg:
                    assert len(self.published)<N and slot==self.warm_slots[len(self.published)]
                    assert offset in (0,1,2,3,pl.TASK) and offset not in self.header
                    self.header.add(offset)
                else:
                    assert self.clock.vector==17 and offset==pl.TASK and value==0
                    assert self.active_generation==self.slots[slot]==self.pending_read
        if self.reservation is None or address!=q+4:
            return super().store(address,value)
        now=self.clock.now()
        if fg and len(self.published)<N:
            i=len(self.published)
            slot=self.warm_slots[i]
            assert self.pending_write==(slot,self.warmup_line)
            assert self.current_line()==self.warmup_line
            assert self.write_index==(slot+1)%pl.QUEUE_CAPACITY
            assert not self.c.flag(7) and value==self.count+1 and value<=N
            assert self.header=={0,1,2,3,pl.TASK}
            self.header.clear()
            h=self.snapshot(slot)
            check_header(h,i)
            g=-4-i
            assert slot not in self.slots and g not in self.generations
            self.generations[g]=dict(slot=slot,activationCycle=None,latest=h)
            self.fifo.append(g)
            self.slots[slot]=g
            self.published.append(now)
            self.pending_write=None
            kind='warmup-publish'
        elif not fg and len(self.retired)<N:
            i=len(self.retired)
            slot=self.warm_slots[i]
            g=-4-i
            assert self.clock.vector==17 and not self.c.flag(7)
            assert self.active_generation is None and self.last_selected_generation==g
            assert self.pending_read==self.fifo[0]==self.slots[slot]==g
            assert self.read_index==(slot+1)%pl.QUEUE_CAPACITY
            assert self.count>N-1-i and value==self.count-1
            assert self.snapshot(slot)==self.generations[g]['latest']
            assert self.pending_tail_commit is None and self.published[i]<now
            self.fifo.popleft()
            del self.slots[slot]
            self.retired.append(now)
            self.pending_read=None
            kind='warmup-retire'
        else:
            return super().store(address,value)
        self.count=value
        assert value==len(self.fifo)==len(self.slots)
        if self.fifo:
            assert self.generations[self.fifo[0]]['slot']==self.read_index
        self.count_events.append(dict(cycle=now,count=value,kind=kind))

    def report(self,foreground):
        if self.reservation is not None:
            assert len(self.published)==len(self.retired)==N and not self.header
            assert self.generations[self.warmup_line]['slot']==self.reservation
            for i in range(N):
                g=-4-i
                assert self.generations.pop(g)['activationCycle'] is None
                picks=[s for s in self.selections if s['generation']==g]
                assert picks and all(s['slot']==self.warm_slots[i] and
                    self.published[i]<s['cycle']<self.retired[i] for s in picks)
            print('WARMUP',self.warm_slots,self.reservation,self.published,self.retired,flush=True)
        return super().report(foreground)


def self_test():
    for i in range(N):
        h=dict(flags=1,joinFlags=7,direction=0,task=0,primaryAxis=N-1-i)
        check_header(h,i)
        for key in h:
            try:
                check_header(dict(h,**{key:h[key]^1}),i)
            except AssertionError:
                continue
            raise AssertionError(('accepted damaged warmup header',i,key))


@contextmanager
def observe_warmups(*, resume_at=None):
    self_test()
    original=witness.ManifestPlannerForeground
    assert WarmQueue.__bases__==(original,)
    assert resume_at is None or (type(resume_at) is int and resume_at > 0)
    WarmQueue.resume_at=resume_at
    witness.ManifestPlannerForeground=WarmQueue
    try:
        yield
    finally:
        witness.ManifestPlannerForeground=original
        WarmQueue.resume_at=None
