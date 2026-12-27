"""Cross-check RF2000-X44 P0 pins and direct Timer0 sites from raw flash words."""
import ast
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

from solo_coreless import (ARDUINO, BOARD, NATIVE, PREFIX, ROOT, STUBS, TABLES,
                           audit, compare, digest, file_digest)

REGISTERS = {0x35:"TIFR0",0x43:"GTCCR",0x44:"TCCR0A",0x45:"TCCR0B",0x46:"TCNT0",
             0x47:"OCR0A",0x48:"OCR0B",0x61:"CLKPR",0x64:"PRR0",0x66:"OSCCAL",0x6e:"TIMSK0"}


def writes(code):
    # Decode word boundaries from the first CRT instruction through libc.
    skip = dict(TABLES)
    pc, count, direct = 0x5094, 0, 0
    stores = {}
    while pc < 247316:
        if pc in skip:
            pc = skip[pc]
        op = int.from_bytes(code[pc:pc+2],"little")
        count += 1
        addr = None
        reg = (op >> 4) & 31
        if op & 0xfe0f == 0x9200:
            addr = int.from_bytes(code[pc+2:pc+4],"little")
            name = "sts"
        elif op & 0xf800 == 0xb800:
            addr = 32 + ((op >> 5) & 48) + (op & 15)
            name = "out"
        elif op & 0xff00 in (0x9800,0x9a00):
            addr = 32 + ((op >> 3) & 31)
            name = "sbi" if op & 0x200 else "cbi"
        if addr is not None and addr < 512:
            direct += 1
            if addr in REGISTERS:
                stores[pc] = REGISTERS[addr], name, "r"+str(reg)
        long = op & 0xfe0e in (0x940c,0x940e) or op & 0xfe0f in (0x9000,0x9200)
        pc += 4 if long else 2
    assert (pc,count,direct) == (247316,97848,1300), (pc,count,direct)
    return stores


def value(module, name):
    node, = [v for v in ast.parse(module.read_text()).body if isinstance(v, ast.Assign)
             and isinstance(v.targets[0], ast.Name) and v.targets[0].id == name]
    return ast.literal_eval(node.value)


def pins(cfg, a):
    row = json.loads(a.read("a73-linked.json"))["boards"][BOARD]
    structure = cfg/"linked_structure.py"
    elf = digest(a.read(ROOT+"Repetier.ino.elf"))
    listing = a.read(PREFIX+"disassembly.txt").split(b"\n",2)[2]
    symbols = a.read(PREFIX+"symbols.txt")
    assert value(structure,"IMAGES")[BOARD] == {elf:digest(symbols+b"\0"+listing)}
    assert value(structure,"SOURCE") == row["sourceOwnershipFingerprint"]
    sizes = value(cfg/"linked_stack.py","LIMITS")[BOARD]
    assert sizes == (247996,5594,1684,1734,144,8743)
    assert row["conditionalInterruptBytes"] == sizes[4]
    assert row["foreground"]["diagnosticBytes"] == sizes[2]
    assert row["conditionalFreeBytes"] == 8192-sizes[1]-sizes[2]-sizes[4] == 770
    assert 8192-sizes[1]-sizes[3]-sizes[4] == 720


# Immediate and adjacent register transfer words, little endian. These
# signatures check local sequences, not reachability or interleaving.
BLOCKS = {
    0xd992:"8f5f840f87bd82e085bb",
    0xd9d8:"20916e002d7f20936e00",
    0xdaf2:"80916e008d7f80936e00",
    0xdee8:"88b5805c88bd",
    0x1ec68:"20916e002d7f20936e00",
    0x2ee0e:"82e085bb",
    0x2ee66:"8f5f820f87bd82e085bb326030936e00",
    0x359de:"f89410926e0015bc14bc16bc80e488bd37e035bb",
    0x35aa6:"95bd80936e00",
    0x36122:("94e09093910021e020938f088fbf14bc83e085bd80916e008d7f80936e00"
             "14bc2fb7f89495bb80916e00846080936e002fbf"),
    0x36e82:"10926e00",
}


def signatures(code):
    for pc,h in BLOCKS.items():
        raw = bytes.fromhex(h)
        assert code[pc:pc+len(raw)] == raw, hex(pc)


def segments(code, elf):
    # Check all three ELF32 program headers and the entire load image.
    assert elf[:20].hex() == "7f454c4601010100000000000000000002005300"
    assert unpack_from("<I",elf,28) == (52,) and unpack_from("<HH",elf,42) == (32,3)
    assert [unpack_from("<8I",elf,52+i*32) for i in range(3)] == [
        (1,148,0,0,247316,247316,5,2),
        (1,247464,0x800200,247316,680,680,6,1),
        (1,248144,0x8004a8,0x8004a8,0,4914,6,1),
    ]
    assert elf[148:248144] == code

    # Low targets are referenced directly. High targets use a JMP stub.
    def word(pc):
        return unpack_from("<H",code,pc)[0]
    refs = {2*word(pc) for lo,hi in TABLES+((0x5092,0x5094),) for pc in range(lo,hi,2)}
    targets = {p:2*(word(p+2)+((word(p)&1)<<16)) for p in STUBS}
    assert len(refs) == len(set(targets.values())) == 177
    assert len(set(STUBS)-refs) == 103
    assert {targets.get(r,r) for r in refs} == set(targets.values())
    assert all((p in refs) == (addr >= 0x20000) for p,addr in targets.items())


def main(source, arduino, native, tools):
    assert file_digest(arduino) == ARDUINO and file_digest(native) == NATIVE
    with ZipFile(arduino) as a, ZipFile(native) as n:
        old,new,_ = audit(source,tools,a,n)
        pins(source/"tools/task0034",a)
        assert compare(old,new) == [421,1,108]
        report = json.loads(n.read("overflow-readiness.json"))
        assert report["sha256"] == ARDUINO and report["overflowSpacingCycles"] == 16384
        record = report["boards"][BOARD]
        assert record["elfSha256"] == digest(a.read(ROOT+"Repetier.ino.elf"))
        assert record["conditionalAckUpperCycles"] is record["conditionalNoCoalescence"] is None
        known = {int(r["address"],16):(r["register"],r["instruction"],r["operand"])
                 for r in record["directTimer0Writes"]}
        assert len(known) == len(record["directTimer0Writes"]) == 23
        known.update({pc:("OCR0A","out","r24") for pc in (0xd996,0x2ee6a)})
        for code,z in ((old,a),(new,n)):
            segments(code,z.read(ROOT+'Repetier.ino.elf'))
            assert writes(code) == known
            signatures(code)
            for pc in known:
                bad = bytearray(code)
                bad[pc] ^= 1
                try:
                    signatures(bad)
                except AssertionError:
                    continue
                raise AssertionError(("accepted changed store",hex(pc)))
    print(BOARD, "pins OK, 2 x 25 direct writes, 50 rejected changes, overflow bound open")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit("Require 7af9fd81 checkout, #2995 ZIP, #1431 ZIP and trusted AVR bin")
    main(*[Path(arg).resolve() for arg in sys.argv[1:]])
