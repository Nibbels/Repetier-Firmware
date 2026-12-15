#!/usr/bin/env python3
"""Task0044 native AVR probe, entry through RET. No caller/interrupt execution.
Use --artifacts with one native build (summary.json and board directories)
or flat board-prefixed files. The matching avr-nm and avr-objdump must be on PATH.
"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
from statistics import median
import struct
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT/"tools"/p) for p in ("avr-motion-diagnostics", "task0032")]
from linked_motion import CPU, Image
import printline_layout as layout

QUEUE = "PrintLine::queue"
SLOT, F = layout.PRINT_LINE
TOTAL, Q = layout.MOVE_QUEUE
CAPACITY = layout.QUEUE_METADATA // SLOT
EXIT = F[None] + layout.LOOKAHEAD[1]["invFullSpeed"]
GRID, HOST, READY, REPEAT = 64, 128, 1, 32
ACCEL = 152380


def image(directory, board):
    flat = (directory/(board+".json")).is_file()
    report = json.loads((directory/(board+".json" if flat else "summary.json")).read_text())
    assert not report["failures"]
    target = report["targets"][board]
    prefix = directory if flat else directory/board/"build"
    elf, ihex = (prefix/((board+"-" if flat else "")+"Repetier.ino."+ext) for ext in ("elf","hex"))
    assert hashlib.sha256(elf.read_bytes()).hexdigest() == target["elf_sha256"]
    assert hashlib.sha256(ihex.read_bytes()).hexdigest() == target["image_sha256"]["Repetier.ino.hex"]
    data = BytesIO()
    with zipfile.ZipFile(data,"w") as z:
        z.writestr(board+"/symbols.txt",subprocess.check_output(["avr-nm","-a","-S","-C",elf]))
        z.writestr(board+"/disassembly.txt",subprocess.check_output(["avr-objdump","-z","-d","-C",elf]))
        z.writestr(board+"/build/Repetier.ino.hex",ihex.read_bytes())
    img = Image(data,board)
    print(board,report["sha"],target["elf_sha256"])
    return img


def check_pair_guards(img):
    """Check the two count gates in the linked pair planner, separately
    from the suffix timings. The old one-read witness cannot cover them.
    """
    start = img.find("MotionPlanner::updateLookahead(")
    name, = [n for n,pc in img.symbols.items()
             if pc == start and n.startswith("MotionPlanner::updateLookahead(")]
    from g1_queue_witness import lookahead_guard_layout
    gates = lookahead_guard_layout(img, name)
    sites = [gates[phase]["readPc"] for phase in ("selection", "commit")]
    # Check the two destinations by their effects on the linked queue.
    # A count change between reads models retirement, not ISR execution.
    base = img.addr(QUEUE)
    tail, newest = base + 2*SLOT, base + 3*SLOT
    for counts in ((2,), (3, 2), (3, 3)):
        reads, writes = [], []

        class Pair(CPU):
            def read(self, a):
                if a == base + Q["count_"]:
                    assert not self.flag(7) and self.pc == sites[len(reads)] + 4
                    reads.append(counts[len(reads)])
                    return reads[-1]
                return super().read(a)

            def write(self, a, v):
                if base <= a < newest:
                    assert not self.flag(7) and reads == [3, 3]
                    writes.append(a)
                super().write(a, v)

        c = Pair(img)
        c.mem[base:base+TOTAL] = bytes(TOTAL)
        c.put(base + Q["writeIndex_"], 3)
        c.put(base + Q["readIndex_"], 3-counts[0])
        c.put(base + Q["count_"], counts[0])
        struct.pack_into("<f", c.mem, img.addr("Printer::maxXYJerk_"), 10)
        struct.pack_into("<4f", c.mem, img.addr("Printer::axisMMPerSteps_"), 1/160, 1/160, 1/1280, 1/256)
        for slot in (tail, newest):
            c.put(slot + F["dir"], 0x11)
            c.put(slot + F["delta"], 16, 4)
            c.put(slot + layout.REMAINING, 16, 4)
            c.put(slot + layout.ACCELERATION, ACCEL, 4)
            c.put(slot + layout.V_MAX, 1600, 2)
            struct.pack_into("<ff", c.mem, slot + F["fullSpeed"], 10, 10)
            struct.pack_into("<f", c.mem, slot + EXIT, 0.1)
        c.put(tail + F["joinFlags"], READY)
        c.put(newest + layout.V_START, 123, 2)
        c.setpair(24, base)
        c.sreg = 128
        c.run(start)
        assert tuple(reads) == counts and c.flag(7) and not c.edges
        rate = 1600 if counts == (3, 3) else 0
        assert c.get(newest + layout.V_START, 2) == c.get(tail + layout.V_END, 2) == rate
        assert c.get(tail + F["joinFlags"]) == (READY | (2 if rate else 0))
        expected = [tail + F["joinFlags"], tail + layout.V_END, tail + layout.V_END+1]
        assert sorted(writes) == (expected if rate else [])
    print("Pair snapshot and commit CLI/count>=3 sites", *map(hex,sites))


def invoke(img, pc, data, expected, jerk):
    c = CPU(img)
    if jerk is not None:
        pitch, limit = "Printer::axisMMPerSteps_", "Extruder::motionJerk_"
        assert img.sizes[pitch] == 16 and img.sizes[limit] == 4
        c.mem[img.addr(pitch):img.addr(pitch)+16] = struct.pack("<4f",1/152.38,1/152.38,1/1280,1/256)
        c.mem[img.addr(limit):img.addr(limit)+4] = struct.pack("<f",jerk)
    before = bytes(c.mem)
    base = img.addr(QUEUE)
    c.mem[base:base+TOTAL] = data
    c.r[24:26] = struct.pack("<H",base)  # this, unless specialized by LTO
    c.r[2:18] = bytes(range(2,18))
    c.r[28:30] = b"\x55\xaa"
    c.sreg = 128
    c.run(pc)
    assert c.r[1] == 0 and c.r[2:18] == bytes(range(2,18)) and c.r[28:30] == b"\x55\xaa"
    assert c.flag(7) and not c.edges
    actual = c.mem[base:base+TOTAL]
    assert actual == expected, [(i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:12]
    assert c.mem[0x200:base] == before[0x200:base]
    assert c.mem[base+TOTAL:c.minsp+1] == before[base+TOTAL:c.minsp+1]
    return c.cy, 0x21ff-c.minsp, c.maxirq


def rolling(img, pc, steps, rates, name, jerk=None, repeat=False):
    assert not (repeat and jerk is not None)
    data = bytearray(TOTAL)
    rows, solved = [], []
    # Synthetic half-step E pattern with 7/8 X deltas. Keep the primary
    # ceiling fixed, without low-occupancy pacing or UART service.
    def length(i):
        return steps if jerk is None else round((i+1)*7.619)-round(i*7.619)
    for seq in range(3*CAPACITY):
        # Emulate publication of another ordinary X move, retiring the
        # active front first at capacity. Only extendLookahead is timed.
        count = min(seq+1,CAPACITY)
        head = seq+1-count
        slots = [(head+i)%CAPACITY*SLOT for i in range(count)]
        peaks = [rates[(head+i)%len(rates)] for i in range(count)]
        latest = slots[-1]
        data[latest:latest+SLOT] = bytes(SLOT)
        data[latest+F["joinFlags"]] = HOST | READY
        data[latest+F["flags"]] = REPEAT if repeat else 0
        data[latest+F["dir"]] = 0x11
        if jerk is not None:
            e = seq % 2
            data[latest+F["joinFlags"]] |= 8  # positive demand
            data[latest+F["dir"]] |= 8 | (e<<7)
            struct.pack_into("<I",data,latest+F["delta"]+12,e)
            struct.pack_into("<f",data,latest+F[None]+layout.LOOKAHEAD[1]["speedE"],
                             e*peaks[-1]/(length(seq)*256))
        struct.pack_into("<I",data,latest+F["delta"],length(seq))
        struct.pack_into("<I",data,latest+layout.REMAINING,length(seq))
        struct.pack_into("<I",data,latest+layout.ACCELERATION,ACCEL)
        struct.pack_into("<H",data,latest+layout.V_MAX,peaks[-1])
        struct.pack_into("<f",data,latest+EXIT,(160 if jerk is None else 152.38)/peaks[-1])
        if count >= 4:
            struct.pack_into("<H",data,latest+layout.V_START,100)
            struct.pack_into("<H",data,slots[-2]+layout.V_END,100)
        struct.pack_into("<H",data,Q["active_"],img.addr(QUEUE)+slots[0])
        data[Q["readIndex_"]] = head%CAPACITY
        data[Q["writeIndex_"]] = (seq+1)%CAPACITY
        data[Q["count_"]] = count

        # Independent minimum over all later junctions and the stop at
        # the end of the last slot. Compare every byte, including
        # the two protected fronts and the unmarked open tail.
        expected = data[:]
        distance = [0]
        for j in range(count):
            distance.append(distance[-1]+length(head+j)*(2 if repeat else 1))
        for i in range(2,count-1):
            if jerk is not None:
                # The E1 side alone determines the jump at the common rate.
                one = head+i if (head+i)%2 else head+i+1
                eligible = min(peaks[i:i+2]) / length(one) + 3 <= jerk*256
                # These fixtures are homogeneous. With mixed barriers
                # the independent minimum below would need a new end.
                assert eligible == (jerk == 12)
                if not eligible:
                    continue
            end = (distance[-1]-distance[i+1])*2*ACCEL
            bounds = [min(peaks[j:j+2])**2+(distance[j+1]-distance[i+1])*2*ACCEL
                      for j in range(i,count-1)]
            expected[slots[i]+F["joinFlags"]] |= GRID
            gain=(distance[i+2]-distance[i+1])*2*ACCEL
            struct.pack_into("<I",expected,slots[i]+EXIT+4,min(gain,1<<30))
            struct.pack_into("<I",expected,slots[i]+EXIT,min([end]+bounds))
        result = invoke(img,pc,data,expected,jerk)
        data = expected
        if seq >= CAPACITY:
            rows.append(result)
            solved.append(invoke(img,pc,data,data,jerk))

    for mode,cases in (("append",rows),("unchanged",solved)):
        ticks,stack,masked = zip(*cases)
        print(f"{name} {mode} n={len(cases)} clocks={min(ticks)}/{median(ticks)}/{max(ticks)} "
              f"maxStack={max(stack)} maxMasked={max(masked)}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts",type=Path,required=True)
    parser.add_argument("--board",default="RF2000v2")
    parser.add_argument("--repeat", action="store_true",
                        help="Also test 40 pre-paired X16 slots, excluding admission and execution.")
    args = parser.parse_args()
    img = image(args.artifacts,args.board)
    assert CAPACITY == 40 and img.sizes[QUEUE] == TOTAL
    check_pair_guards(img)
    entry = img.find("MoveQueue::extendLookahead()")
    rolling(img,entry,16,[15238],"X16")
    rolling(img,entry,8,[15238],"X8")
    rolling(img,entry,4,[15238],"X4")
    rolling(img,entry,16,[15238,7000,2400,15238,9000],"X16 variable")
    rolling(img,entry,16,[1200],"X16 capped")
    # All E changes pass at J12. All fail at J6 at this fixed rate.
    for jerk in (12,6):
        rolling(img,entry,None,[15238],f"X7/8 E0/1 J{jerk}",jerk)
    if args.repeat:
        rolling(img,entry,16,[15238],"X16 paired",repeat=True)
