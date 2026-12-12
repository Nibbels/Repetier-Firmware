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

ROOT = Path(__file__).resolve().parents[1]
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
        z.writestr(board+"/disassembly.txt",subprocess.check_output(["avr-objdump","-d","-C",elf]))
        z.writestr(board+"/build/Repetier.ino.hex",ihex.read_bytes())
    img = Image(data,board)
    assert CAPACITY == 24 and img.sizes[QUEUE] == TOTAL
    print(board,report["sha"],target["elf_sha256"])
    return img


def check_pair_guards(img):
    """Check the two count gates in the linked pair planner, separately
    from the suffix timings. The old one-read witness cannot cover them.
    """
    start = img.find("MotionPlanner::updateLookahead(")
    name, = [n for n,pc in img.symbols.items()
             if pc == start and n.startswith("MotionPlanner::updateLookahead(")]
    end = start + img.sizes[name]
    sites = sorted(pc for pc,(size,op,args,_) in img.code.items()
                   if start <= pc < end and size == 4 and op == "lds"
                   and int(args[1],0) == img.addr(QUEUE)+Q["count_"])
    assert len(sites) == 2, sites
    for pc in sites:
        assert img.code[pc-2][1] == "cli"
        assert img.code[pc+4][1] == "cpi"
        reg, limit = img.code[pc+4][2]
        assert reg == img.code[pc][2][0] and int(limit,0) == 3
    assert [img.code[pc+6][1] for pc in sites] == ["brcc","brcs"]
    print("Pair snapshot and commit CLI/count>=3 sites", *map(hex,sites))


def invoke(img, pc, data, expected):
    c = CPU(img)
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
    assert c.mem[0x200:base] == img.initial[0x200:base]
    assert c.mem[base+TOTAL:c.minsp+1] == img.initial[base+TOTAL:c.minsp+1]
    return c.cy, 0x21ff-c.minsp, c.maxirq


def rolling(img, pc, steps, rates, name, repeat=False):
    data = bytearray(TOTAL)
    rows, solved = [], []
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
        struct.pack_into("<I",data,latest+F["delta"],steps)
        struct.pack_into("<I",data,latest+layout.REMAINING,steps)
        struct.pack_into("<I",data,latest+layout.ACCELERATION,ACCEL)
        struct.pack_into("<H",data,latest+layout.V_MAX,peaks[-1])
        struct.pack_into("<f",data,latest+EXIT,160/peaks[-1])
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
        gain = 2*ACCEL*steps*(2 if repeat else 1)
        for i in range(2,count-1):
            end = (count-1-i)*gain
            bounds = [min(peaks[j:j+2])**2+(j-i)*gain for j in range(i,count-1)]
            expected[slots[i]+F["joinFlags"]] |= GRID
            struct.pack_into("<I",expected,slots[i]+EXIT,min([end]+bounds))
        result = invoke(img,pc,data,expected)
        data = expected
        if seq >= CAPACITY:
            rows.append(result)
            solved.append(invoke(img,pc,data,data))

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
    parser.add_argument("--repeat",action="store_true",
                        help="Also test 24 pre-paired X16 slots. Excludes pair admission and execution.")
    args = parser.parse_args()
    img = image(args.artifacts,args.board)
    check_pair_guards(img)
    entry = img.find("MoveQueue::extendLookahead()")
    rolling(img,entry,16,[15238],"X16")
    rolling(img,entry,4,[15238],"X4")
    rolling(img,entry,16,[15238,7000,2400,15238,9000],"X16 variable")
    rolling(img,entry,16,[1200],"X16 capped")
    if args.repeat:
        rolling(img,entry,16,[15238],"X16 paired",repeat=True)
