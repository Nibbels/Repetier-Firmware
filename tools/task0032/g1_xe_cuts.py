"""Branch the live linked replay at fixed Timer1 entries (POSIX).

Fork copies CPU, memory, all peripheral clocks and foreground continuations.
Only the child receives one external publication at a time. Stop starts at
the PrintJob phase boundary and ends at the actual foreground drain commit,
before queue disposal. No UI, ADC trigger, stop API or heater claim.
"""
import json
import os
import tempfile

JOB = 'Printer::printJob'
SCALE = 'Printer::digitCompensation'
OUTPUT = 'Printer::extrusionOutput'
# (generation, number of already consumed primary slots)
CUTS = {(100,1): 'reduce', (100,6): 'stop-first', (101,6): 'stop-second'}


class Branches:
    def __init__(self, c, fg, energy, vectors, services, pulses, adds, directions, interrupts):
        self.c, self.fg, self.energy = c, fg, energy
        assert c.img.sizes[JOB] == 6 and c.img.sizes[SCALE] == 23
        self.logs = dict(records=energy.records, timer1=vectors, timer0=services, pulses=pulses,
                         publications=adds, alignments=directions, irqs=interrupts,
                         edges=fg.planner.physical_edges)
        # Time-stamp the same locked setter that NestedE samples, including
        # unchanged targets. No second register read or simulated instruction.
        self.setter = None
        original = energy.timer_original_boundary
        def observe(pc):
            original(pc)
            if fg.clock.vector == 17 and pc == fg.clock.lead_pc:
                assert self.setter is None
                self.setter = fg.clock.now()
        energy.timer_original_boundary = observe
        self.results = {}
        self.cut = None
        self.scale = 0

    def before(self, pending):
        c = self.c
        self.setter = None
        snapshot = pending['before']
        g = snapshot['generation']
        if g is None or g < 1:
            return
        at = (g, 8-snapshot['profile']['remaining'])
        if self.cut is None:
            if at not in CUTS:
                return
            name = CUTS[at]
            assert name not in self.results and len(self.fg.planner.publications)==128
            assert snapshot['profile']['flags'] & 96 == (32 if g==100 else 96)
            # Parent continues the unmodified trace only after the finite
            # branch has reported or failed. A failed child is never a pass.
            out = tempfile.TemporaryFile(mode='w+')
            pid = os.fork()
            if pid:
                _, status = os.waitpid(pid,0)
                assert os.waitstatus_to_exitcode(status)==0, (name,status)
                out.seek(0)
                self.results[name] = json.load(out)
                out.close()
                return
            self.out = out
            self.cut = name
            self.offsets = {k:len(v) for k,v in self.logs.items()}
            self.start = pending['start']
            self.events = []
            assert c.symget(JOB)==1 and c.symget(JOB,1,5)==0
            assert c.symget(SCALE,2,21)==0
            if name=='reduce':
                self.publish(pending, SCALE, 21, 2, 2048)
                self.scale = 2048
            else:
                self.publish(pending, JOB, 0, 1, 7)
                self.fg.mesh_service.store = self.store
        assert c.symget(SCALE,2,21)==self.scale, 'scale changed outside the declared schedule'
        if self.cut=='reduce' and at==(101,2):
            self.publish(pending, SCALE, 21, 2, 0)
            self.scale = 0
        assert pending['start']-self.start < 800000, 'branch exceeded 50 ms'

    def publish(self, pending, symbol, offset, width, value):
        old = self.c.symget(symbol,width,offset)
        self.events.append(dict(start=pending['start'],symbol=symbol,offset=offset,
                                width=width,old=old,value=value))
        self.c.symput(symbol,value,width,offset)

    def store(self, address, value):
        if address==self.c.img.addr(JOB):
            assert value==9 and self.fg.clock.vector is None and not self.c.flag(7)
            self.finish(self.fg.clock.now(),self.fg.clock.instruction_pc)

    def after(self, step, now):
        if self.cut=='reduce' and step['generation']==102 and step['primarySlots']==1:
            self.finish(now, None)

    def finish(self, now, pc):
        c = self.c
        assert c.symget(JOB,1,5)==0 and c.symget(SCALE,2,21)==0
        row = dict(events=self.events,end=now,drainPc=pc,phase=c.symget(JOB),
                   finalPending=c.symget(OUTPUT,2,signed=True),
                   finalLead=c.symget(OUTPUT,2,2,signed=True),
                   **{k:v[self.offsets[k]:] for k,v in self.logs.items()})
        json.dump(row,self.out)
        self.out.flush()
        os._exit(0)

    def report(self):
        assert self.cut is None and set(self.results)==set(CUTS.values())
        return self.results
