#!/usr/bin/env python3
"""Measure a warm queue fill with actual linked Binary V2 parser and planner.

Each checked frame starts in the RX ring. IRQs, wire time, TX drain, periodic
services and physical motion are excluded. The four named foreground calls
are entered directly with no caller overhead. Counts are samples, not WCET.
With --rolling N, the harness retires one oldest physical slot between
commands whenever full, until N more commands have been admitted. No
physical execution or backpressure is implied. Supply a passing native
build and avr-nm/avr-objdump as in task0044-linked.py.
"""
import argparse
from pathlib import Path
import runpy
from statistics import median
import struct
import sys

sys.dont_write_bytecode = True
linked = runpy.run_path(str(Path(__file__).with_name("task0044-linked.py")))
import linked_motion as avr
import printline_layout as pl
from foreground_fixture import prepare_image
from g1_manifest import encode_binary_v2_g1
from command_foreground import GCODE_SLOT_BYTES, QUEUE_COUNT_OFFSET
from peripheral_fixture import ram_symbol
from planner_foreground import fget, fput, initialize_planner
from thermal_layout import EXTRUDER
from usart_rx import rx_ring_size

QUEUE = "PrintLine::queue"
CALLS = {"prepare": "MotionPlanner::prepareCheckedMove(",
         "pair": "MotionPlanner::updateLookahead(",
         "suffix": "MoveQueue::extendLookahead("}


class CallLog(list):
    """Preserve the interpreter's diagnostic log, also record plan entries."""
    def __init__(self, cpu):
        super().__init__()
        self.cpu = cpu

    def append(self, call):
        super().append(call)
        c = self.cpu
        # linked_motion records CALL/RCALL *after* entering the callee.
        key = c.entries.get(c.pc)
        if key:
            assert key not in c.windows and not c.pending
            c.pending[len(c.return_stack)] = (key, c.cy, c.return_stack[-1])


class Observe(avr.CPU):
    """Mark actual call entry through RET and the store publishing this G1."""
    count = None
    previous = None

    def __init__(self, img):
        super().__init__(img)
        self.pending = {}
        self.entries = {self.img.find(name): key for key, name in CALLS.items()}

    def observe(self, count, previous):
        self.store = None
        self.count = count
        self.previous = previous
        self.windows = {}
        self.calls = CallLog(self)

    def popreturn(self):
        active = self.pending.pop(len(self.return_stack), None)
        pc = super().popreturn()
        if active:
            key, start, caller = active
            assert caller == pc and start < self.cy
            self.windows[key] = (start, self.cy)
        return pc

    def write(self, addr, value):
        if addr == self.count or (addr == self.previous and value & linked["REPEAT"]):
            assert self.store is None and not self.flag(7)
            self.store = self.cy
        super().write(addr, value)


def warm(img, advance, cpu_type=Observe):
    c = cpu_type(img)
    c.symput("Extruder::current", img.addr("extruder"), 2)
    for i in range(2):
        fput(c, "Printer::axisStepsPerMM_", 152.38, i)
        fput(c, "Printer::maxAccelerationMMPerSquareSecond_", 1500, i)
    for field, value in (("stepsPerMM", 256.), ("maxEJerk", 12.)):
        struct.pack_into("<f", c.mem, img.addr("extruder")+EXTRUDER[1][field], value)
    for i in range(4):
        c.symput("Printer::xyMotion", 1000, 4, i*4)
    for i in range(2):
        c.symput("Printer::zMotion", 1000, 4, i*4)
    # Reuse the warm, referenced, commissioned fixture. append_e_steps=4
    # supplies its heater calibration stamps, not a queued command.
    initial = initialize_planner(c, avr, prefix_x_steps=0, prefix_e_steps=0, append_e_steps=4)
    assert initial["printAccelerationSteps"][0] == 228570
    assert fget(c, "Extruder::motionJerk_") == 12.
    assert img.sizes["Printer::extrusionOutput"] == 17
    struct.pack_into("<f", c.mem, img.addr("extruder")+EXTRUDER[1]["advanceL"], advance)
    c.symput("Printer::extrusionOutput", int(bool(advance)), 1, 15)
    c.symput("Printer::extrusionOutput", 70, 1, 4)  # recent motion, relaxation not due
    for addr, value in ((0xc0, 0x20), (0xc1, 0x98), (0xc2, 6), (0xc4, 3)):
        c.mem[addr] = value
    c.sreg = 128
    return c, initial["moveTargetFloats"][0]


def seed_frame(c, frame):
    """Offer one complete frame in an empty linked RX ring, without retiring it."""
    rx = c.img.addr("UsbSerial::rx_")
    size = rx_ring_size(c.img)
    head = c.get(rx + size)
    tail_addr = rx + size + 1
    assert head == c.get(tail_addr) and head < size and 0 < len(frame) < size
    for byte in frame:
        c.put(rx + head, byte)
        head = (head + 1) % size
    c.put(rx + size, head)
    return tail_addr, head


def trial(img, advance, feed, details, rolling):
    c, x0 = warm(img, advance)
    base = img.addr(QUEUE)
    count = base+img.sizes[QUEUE]-1
    capacity, remainder = divmod(img.sizes[QUEUE]-5, pl.SLOT_SIZE)
    assert not remainder and 16 <= capacity <= 48 and c.get(count) == 0
    tx = img.addr("UsbSerial::tx_")
    fifo = img.addr(ram_symbol(img, "commandQueue"))
    assert img.sizes["UsbSerial::tx_"] == 66
    read, peek, pop = [img.find(f"GCodeInput::{name}(")
                       for name in ("readFromSerial", "peekCurrentCommand", "popCurrentCommand")]
    execute = img.symbols["Commands::executeGCode(GCode*)"]
    rows = []
    x_steps = e_steps = 0
    first_full = None
    while True:
        if c.get(count) == capacity:
            if first_full is None:
                first_full = len(rows)
            if len(rows) == first_full+rolling:
                break
            c.put(count-2, (c.get(count-2)+1) % capacity)
            c.put(count, capacity-1)
        occupancy = c.get(count)
        head_slot = c.get(count-2)
        write_slot = c.get(count-1)
        assert not c.get(count-4, 2) and write_slot == (head_slot+occupancy) % capacity
        line = len(rows)+1
        assert line <= 2*capacity+rolling
        x, e = x0+.05*line, .002*line
        frame = encode_binary_v2_g1(line, dict(x=x, e=e, f=60*feed))
        # Identity check for the protected prefix even across a ring wrap.
        prefix = [base+(head_slot+i)%capacity*pl.SLOT_SIZE for i in range(min(occupancy, 2))]
        before = [c.mem[a:a+pl.SLOT_SIZE] for a in prefix]
        assert len(frame) == 22
        tail_addr, head = seed_frame(c, frame)
        start = c.cy
        c.run(read)
        parsed = c.cy
        assert c.get(tail_addr) == head and c.get(fifo+QUEUE_COUNT_OFFSET) == 1
        tail = c.get(tx+65)
        assert bytes(c.get(tx+(i+tail)%64) for i in range((c.get(tx+64)-tail)%64)) == f"ok {line}\r\n".encode()
        # Explicit TX sink between top-level calls, never inside measured firmware.
        c.put(tx+65, c.get(tx+64))
        c.run(peek)
        ptr = c.pair(24)
        assert ptr in (fifo, fifo+GCODE_SLOT_BYTES) and c.get(ptr+4, 2) == line and c.get(ptr+8, 2) == 1
        assert c.mem[ptr+10:ptr+14] == frame[8:12] and c.mem[ptr+22:ptr+30] == frame[12:20]
        previous = base+(write_slot-1)%capacity*pl.SLOT_SIZE+1 if occupancy else None
        c.observe(count, previous)
        begin = c.cy
        c.run(execute)
        end = c.cy
        c.run(pop)
        assert c.flag(7) and not c.edges and not c.pending
        assert not c.get(fifo+QUEUE_COUNT_OFFSET)
        assert before == [c.mem[a:a+pl.SLOT_SIZE] for a in prefix]
        assert c.windows.keys() == CALLS.keys(), c.windows
        prep, pair, suffix = (c.windows[k] for k in CALLS)
        assert begin < prep[0] < prep[1] < pair[0] < pair[1] < c.store < suffix[0] < suffix[1] < end
        assert occupancy <= c.get(count) <= occupancy+1
        assert c.get(count-1) == (head_slot+c.get(count)) % capacity and c.get(count-2) == head_slot
        slot = base+(c.get(count-1)-1)%capacity*pl.SLOT_SIZE
        assert bool(c.get(slot+1) & linked["REPEAT"]) == (occupancy == c.get(count))
        assert not c.get(slot+pl.V_END, 2) and c.get(slot) & linked["READY"]
        assert c.get(slot) & linked["HOST"]
        assert c.get(slot+pl.ADVANCE, 2) == (88 if advance else 0)
        dx, dy, dz, de = struct.unpack_from("<4I", c.mem, slot+4)
        assert dx in (7, 8) and dy == dz == 0 and de in (0, 1)
        assert c.get(slot+3) & 0xF1 == 0x11 + 128*de
        assert not de or c.get(slot+3) & 8
        x_steps += dx
        e_steps += de
        assert x_steps == round(line*7.619) and e_steps == round(line*.512)
        rows.append(dict(read=parsed-start, prepare=prep[1]-prep[0], pair=pair[1]-pair[0],
                         toStore=c.store-begin, suffix=suffix[1]-suffix[0], execute=end-begin,
                         total=c.cy-start))
        if details:
            print(f"L{advance} line={line} depth={c.get(count)} X{dx} E{de}", rows[-1])
    print(f"L{advance} {feed} mm/s, depth={capacity}, X{x_steps} E{e_steps}, "
          "cycles min/median/max (prepare,pair within toStore, toStore,suffix within execute)")
    for name, start, group in (("fill", 0, rows[:first_full]),
                               ("rolling", first_full, rows[first_full:])):
        if not group:
            continue
        print(f"{name} n={len(group)} sum={sum(row['total'] for row in group)}")
        for field in group[0]:
            values = [row[field] for row in group]
            peak = max(values)
            print(f"  {field} {min(values)}/{median(values)}/{peak} maxLine={start+values.index(peak)+1}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifacts", type=Path, required=True)
    p.add_argument("--board", default="RF2000v2")
    p.add_argument("--feed", type=int, choices=(20, 60, 100), default=60)
    p.add_argument("--details", action="store_true")
    p.add_argument("--rolling", type=int, default=0,
                   help="additional commands with simulated slot retirement, 0 to 128")
    args = p.parse_args()
    if not 0 <= args.rolling <= 128:
        p.error("--rolling outside 0..128")
    image = prepare_image(avr, linked["image"](args.artifacts, args.board))
    for level in (0, 20):
        trial(image, level, args.feed, args.details, args.rolling)
