"""X44 #2997 and #1433, WDRF recovery through the first 127 host bytes.

Pass current, ref2992, 2992.zip, avr-objdump, 2997.zip, 1433.zip.
Uses trusted sources and the same simulation fixtures as solo_build_print.
"""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import solo_pair_audit as audit
import solo_build_print as pair
from solo_trip_restart import RX, LOSS, TERMINAL, FRAME, SLOTS, QUEUE
from joint_three_start import s, start, recovery_panel, cold_boot
import joint_three_start as base


class Recovery(s.Loader):
    def __init__(self,img):
        super().__init__(img)
        self.mem[0x54] = self.mem[0x60] = 8
        self.mem[0x200:] = b'\xa5' * 8192
        # A previous live heating session must be superseded even though
        # STK500v2 clears the original MCUSR before entering application code.
        self.mem[0x17d6:0x17da] = bytes.fromhex('516c9ad3')
        self.recovery = []

    def boundary(self,pc):
        if pc == audit.RECOVERY:
            self.recovery.append(pc)
            assert self.mem[0x5c] == 1 and self.sp == 0x21fc and self.flag(7)
            assert self.mem[0x54] == self.mem[0x60] == 0
            assert self.mem[0x17d6:0x17da] == bytes.fromhex('516c9ad3')
        return super().boundary(pc)

    def handoff(self):
        try:
            self.run(s.BASE, 500)
        except cold_boot.Done:
            pass
        assert self.recovery == [audit.RECOVERY] and self.pc == 0
        assert self.sp == 0x21fc and not self.flag(7) and not self.writes
        assert sum(self.hit.values()) == 138 and self.hit['eicall'] == 1
        assert self.mem[0x17d6:0x17da] == audit.MARK
        self.candidate = True
        return self


# Per schedule: marker read, terminal write, first loop, first ring pop,
# bytes at loop, peak ring fill, maximum delay from byte completion to UDR.
EXPECTED = {
    'enable': (10348880, 10352085, 10352741, 10392552, 127, 127,  88),
    'check':  (10338943, 10342305, 10343043, 10383904,   8, 122, 356),
    'loop':   (10338705, 10341577, 10342313, 10383596,   0, 122, 340),
}

# RF2000 X4, X8, X10, X/Y/Z STEP, EXT0 STEP and EXT1 STEP.
LOW = {0x25: 0x10, 0x102: 0x40, 0x2e: 4, 0x31: 0x49, 0x22: 0x10, 0x28: 2}


class Watchdog(start.Trial):
    def __init__(self,boot,bank,mode):
        super().__init__(boot,bank,0,True)
        self.pending = b'M115\nG1 X1\nM104 S160\nM105\n'+b'G1 X1\n'*16+b'M105\n'
        assert len(self.pending) == 127 and self.pending.count(b'\n') == 21
        self.at_loop,self.loop = self.loop,None
        assert self.img.addr('heaterResetCookie') == 0x17d6
        assert self.img.addr('heaterWatchdogResetCause') == 0x17d5
        assert self.img.addr('Printer::printJob')+5 == TERMINAL
        assert self.img.addr('UsbSerial::lossFlags_') == LOSS
        assert self.img.addr('UsbSerial::rx_') == RX
        assert self.img.addr('Printer::movementUnlocked_') == 0x6cc
        assert self.img.addr('Printer::extrusionOutput') == 0xa35
        for key, addr in [('16ledgerE.',0x89e), ('13requestedDutyE.',0x7ec),
                          ('12commandQueueE.',SLOTS), ('5frameE.',FRAME)]:
            symbol, = [name for name in self.img.symbols if key in name]
            assert self.img.addr(symbol) == addr
        self.dispatch_pc = self.img.symbols['Commands::executeGCode(GCode*)']
        self.record = []
        self.backlog = 0
        self.mode = mode
        self.enabled = self.first_tail = self.origin = None

    def offer(self,origin):
        assert self.origin is None and not self.host
        self.origin = origin
        self.host.extend((origin+640*i,v) for i,v in enumerate(self.pending,1))

    def write(self,a,v):
        if a in LOW:
            assert not v & LOW[a]
        if a == TERMINAL and v == 4:
            self.record.append(('stop',self.cy))
        if self.ready and a in (QUEUE,LOSS,0x6cc):
            assert not v
        if self.ready and 0x7ec <= a < 0x7f0:
            assert v == 0
        if self.ready and a == RX+257 and v != self.mem[a] and self.first_tail is None:
            self.first_tail = self.cy
        if a == RX+256 and self.ready:
            self.backlog = max(self.backlog,(v-self.mem[RX+257])&255)
        super().write(a,v)
        if a == 0xc1 and v == 0x98 and self.enabled is None:
            assert self.ready and self.get(0xc4,2) == 3 and not self.drop
            self.enabled = self.cy
            if self.mode == 'enable':
                self.offer(self.cy)
            elif self.mode == 'check':
                self.offer(10338000-640)

    def closed(self):
        assert self.mem[LOSS] == self.mem[QUEUE] == 0 and self.mem[TERMINAL] == 4
        assert self.mem[0x8bf:0x8c1] == bytes([9,2])
        assert not any(self.mem[0x17d5:0x17da]) and not any(self.mem[0x168b:0x1690])
        assert not self.mem[0x6cc] and not self.get(0xa35,4) and not self.get(0x7ec,4)
        assert not self.get(0x2c8,4) and not self.get(0x362,4)
        assert not self.mem[0x71] and not self.grants and not self.x4 and not self.edges

    def boundary(self,pc):
        if pc == self.at_loop and not self.skip:
            self.loops.append(self.cy)
            if not self.started:
                self.closed()
                self.started = True
                assert not any(self.mem[FRAME:FRAME+101]) and not any(self.mem[SLOTS:QUEUE+1])
                n = len(self.reads)
                assert self.first_tail is None and self.mem[RX+256:RX+258] == bytes([n,0])
                assert self.mem[RX:RX+256] == self.pending[:n].ljust(256,b'\0')
                if self.mode == 'loop':
                    self.offer(self.cy)
                self.initial_rx = n
            elif self.cy >= self.loops[0]+19500000:
                raise cold_boot.Done
        if super().boundary(pc):
            return True
        assert pc != self.dispatch_pc
        if pc == audit.MAIN:
            assert self.sp == 0x21fc and not self.flag(7)
            digest = sha256(self.mem[0x200:0x17da]).hexdigest()
            assert digest == 'df069704d6a53101fec31a5debf9f5e5c19dafd74db24d56ecd9c4b3b11b90c3'
            self.record.append(('main',self.cy))
        elif pc == 0x36194:
            assert self.mem[0x17d6:0x17da] == audit.MARK and not self.mem[0x17d5]
            self.record.append(('check',self.cy))
        elif pc == 0x361d0:
            assert self.r[24] == 9
            self.record.append(('latch',self.cy))
        elif pc == 0x361e8:
            self.closed()
            self.record.append(('cleared',self.cy))
        return False

    def verify_fault(self,bank):
        self.closed()
        assert [e for e,t in self.record] == ['main','check','latch','stop','cleared']
        main,check,latch,stop,cleared = (t for e,t in self.record)
        assert main < self.enabled <= self.origin and check < latch < stop < cleared < self.loops[0] <= self.first_tail
        assert self.cy >= self.loops[0]+19500000
        assert self.output.startswith(b'\r\nstart\r\nInfo:Unknown Reset\r\n')
        duration = max(t-d for d,t,_ in self.reads)
        measured = (check,stop,self.loops[0],self.first_tail,self.initial_rx,self.backlog,duration)
        assert measured == EXPECTED[self.mode]
        if self.mode == 'check':
            assert self.reads[0][1] < check < stop < self.reads[-1][0]
        if self.mode == 'enable':
            assert self.reads[-1][1] < check
        if self.mode == 'loop':
            assert self.reads[0][0] > self.loops[0]
        assert self.ee == bank and not self.programs and not self.udr_writes
        assert self.received == [(self.origin+640*i,v) for i,v in enumerate(self.pending,1)]
        assert self.received == [(d,v) for d,t,v in self.reads]
        assert len(self.rows[25]) == 127 and not self.fifo and not self.host
        for (d,t,_),(due,entry,end) in zip(self.reads,self.rows[25],strict=True):
            assert d == due and 33 <= t-d < 1280 and entry+33 == t < end
        assert not self.irq and self.tx_end <= self.cy and not self.symget("UsbSerial::blockingTxFailed_")
        assert self.mem[RX+256:RX+258] == bytes([127,127])
        assert self.output.count(b'ok 0\r\n') == 21 and b'FIRMWARE_NAME:' not in self.output
        assert self.output.count(b'Error: THERMAL EMERGENCY\r\n') == 18
        assert (b'RequestStop:\r\n// action:cancel\r\nError: WATCHDOG RESET\r\n'
                b'Thermal first SYSTEM WATCHDOG RESET\r\n') in self.output
        assert b'HEATING INTERRUPTED' not in self.output
        assert [v for t,v in self.fan] == [True,False]
        print('WATCHDOG',self.mode,'enable',self.enabled,'first',self.received[0][0],
              'events',measured,'end',self.cy,'releaseProof=False',flush=True)
        return [self.record,self.loops,self.enabled,self.initial_rx,self.first_tail,self.cy,self.reads,self.rows,self.fan,bytes(self.output),
                self.backlog,self.published,self.trace,bytes(self.mem[0x200:0x17da])]


def replay(which,source,baseline,objdump,archive,loader,gates):
    ref = s.candidate_image(baseline)
    with ExitStack() as stack:
        img = pair.image(archive,objdump,ref,0x3b2ec,gates=gates,native=bool(which))
        base.observers(stack,ref,img)
        s.attach(img,loader,objdump)
        clean = s.timeout(img)
        clean.candidate = True
        saved,*_ = recovery_panel.first_boot(clean)
        bank = start.synthetic(saved,source)
        traces = []
        for mode in ('enable','check','loop'):
            trial = Watchdog(Recovery(img).handoff(),bank,mode)
            trial.execute()
            traces.append(trial.verify_fault(bank))
        return traces


def run(current,source,baseline,objdump,arduino,native):
    assert sha256(baseline.read_bytes()).hexdigest() == '12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1'
    assert sha256(Path(sys.modules['avr_peripherals'].__file__).read_bytes()).hexdigest() == '1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636'
    pair.solo_compare.compare(current,arduino,native,pair.BUILD,pair.CANONICAL,pair.NATIVE,247996,530)
    with ZipFile(arduino) as a, ZipFile(native) as n, TemporaryDirectory() as work:
        loader = Path(work)/'boot.hex'
        loader.write_bytes(n.read('replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'))
        irq = json.loads(a.read("task0032/irq-cpu.json"))
        assert irq['testedMerge'] == pair.BUILD
        gates = irq['boards'][pair.BOARD]['17']['pendingAdvanceGate']
        results = [replay(i,source,baseline,objdump,archive,loader,gates)
                   for i,archive in enumerate((arduino,native))]
        assert results[0] == results[1]
    print('X44 watchdog pair matched, releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 7:
        raise SystemExit(__doc__)
    run(*(Path(p).resolve() for p in sys.argv[1:]))
