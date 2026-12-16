#!/usr/bin/env python3
"""Compare the actual Arduino-compatible and compiler-only recovery images.

Fail closed on unexpected executable or data changes. GNU AVR ld may assign
different addresses to identical far-jump stubs; validate the actual target
of each changed, proven table/constructor/callback reference.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "task0034"))
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
CORE = re.compile(r"(?:[/\\](?:cores[/\\]arduino|variants[/\\][^/\\\s]+)[/\\]|[/\\]libraries[/\\])", re.I)
BOOT_MESH_CALLBACK = re.compile(
    r"<(?:prepareZCompensationWithProgress|\(anonymous namespace\)::WorkingBedMesh::(?:prepareForUse|reload))"
    r"\(void \(\*\)\(\)\)(?: \[clone \.(?:lto_priv|constprop)\.\d+\])?>$"
)

BOOT_STAGED_MESH_CALLBACK = re.compile(
    r"<\(anonymous namespace\)::WorkingBedMesh::loadSector\(unsigned int, void \(\*\)\(\)\)"
    r"(?: \[clone \.(?:lto_priv|constprop)\.\d+\])?>$"
)


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / "task0034" / file)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


fg = load("fg", "foreground-stack-depth.py")
startup = load("startup", "startup-stack.py")
switches = load("switches", "switch-table-guards.py")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode_hex(raw):
    result, base, eof = {}, 0, False
    for line in raw.decode().splitlines():
        assert line.startswith(":") and not eof
        row = bytes.fromhex(line[1:])
        assert len(row) == row[0] + 5 and not sum(row) & 255
        size, hi, lo, kind = row[:4]
        addr, data = hi * 256 + lo, row[4:-1]
        if kind == 0:
            for i, b in enumerate(data):
                pos = base + addr + i
                assert pos not in result
                result[pos] = b
        elif kind in (2, 4):
            assert size == 2 and addr == 0
            base = int.from_bytes(data, "big") << (4 if kind == 2 else 16)
        elif kind == 1:
            assert size == addr == 0
            eof = True
        else:
            assert kind in (3, 5)
    assert eof
    return result


def word(image, pc):
    return image[pc] | image[pc + 1] << 8


def absolute_jump(image, pc):
    op = word(image, pc)
    assert op & 0xfe0e == 0x940c, (hex(pc), hex(op))
    return 2 * (((op & 0x1f0) << 13) | ((op & 1) << 16) | word(image, pc + 2))


def ldi(image, pc, reg):
    op = word(image, pc)
    assert op & 0xf0f0 == 0xe000 | ((reg - 16) << 4), (hex(pc), hex(op))
    return ((op >> 4) & 0xf0) | (op & 15)


def cold_zero_watchdog_branch(image, read, target, pc):
    """Follow only the proven BSS-zero outcome, validating encoded destinations."""
    w, op, _ = read(pc)
    assert w == 2 and op in ('brne', 'breq')
    opcode = word(image, pc)
    assert opcode & 0xfc07 == (0xf001 if op == 'breq' else 0xf401)
    displacement = (opcode >> 3) & 0x7f
    if displacement & 0x40:
        displacement -= 0x80
    destination = pc + 2 + 2 * displacement
    assert target(pc) == destination
    if op == 'breq':
        return destination, 2  # taken conditional branch
    # The nonzero outcome must skip exactly one relative jump.
    assert destination == pc + 4
    pc += 2
    w, op, _ = read(pc)
    assert w == 2 and op == 'rjmp'
    opcode = word(image, pc)
    assert opcode & 0xf000 == 0xc000
    displacement = opcode & 0xfff
    if displacement & 0x800:
        displacement -= 0x1000
    destination = pc + 2 + 2 * displacement
    assert target(pc) == destination
    return destination, 3  # non-taken BRNE plus RJMP


def cold_startup(board, image, dump, symbols, ins, crt, recovery):
    """Cold reset/verified recovery only, not arbitrary inherited peripherals.

    Reuse the exact CRT proof, then inspect the linked, actually executed
    main prefix. All used disassembly bytes must match the application.
    """
    raw={int(m[1],16):bytes.fromhex(m[2]) for m in re.finditer(
        r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t",dump,re.M)}
    def read(pc):
        w,op,arg=ins[pc]
        assert len(raw[pc])==w and raw[pc]==bytes(image[pc+i] for i in range(w))
        return w,op,arg.split(";")[0].strip()
    def symbol(pattern):
        rows=[(int(m[1],16),int(m[2],16) if m[2] else None)
              for m in re.finditer(r"^([0-9a-f]+) (?:([0-9a-f]+) )?\w (.*)$",symbols,re.M)
              if re.fullmatch(pattern,m[3])]
        assert len(rows)==1,(board,pattern,rows)
        return rows[0]
    bs,be=(symbol(n)[0]-0x800000 for n in ("__bss_start","__bss_end"))
    def bss(pattern,size=None):
        a,n=symbol(pattern);a-=0x800000
        assert n and bs<=a<a+n<=be and (size is None or n==size)
        return a,n
    started,_=bss(r"(?:\(anonymous namespace\)::watchdogStarted|_ZN12_GLOBAL__N_115watchdogStartedE\.lto_priv\.\d+)",1)
    active,_=bss(r".*watchdogActiveE(?:\.lto_priv\.\d+)?",1)
    duty,n=bss(r".*requestedDutyE(?:\.lto_priv\.\d+)?",4 if board in ("RF1000","RF2000-X44") else 5)
    elapsed,ne=bss(r"\(anonymous namespace\)::elapsedMs",4)
    fraction,_=bss(r"\(anonymous namespace\)::remainder",1)
    watched={started,active,fraction,*range(duty,duty+n),*range(elapsed,elapsed+ne)}
    # Reuse the same bounded, exact-byte constructor proof as A73.
    # BSS starts zero. Reject every nonzero write to a watched byte, even
    # if a later store would overwrite it with zero.
    def check_store(address, value):
        if address in watched:
            assert value == 0, (board, hex(address), value)
    count, depth = startup.verify_constructor(
        board, read, lambda site: fg.target(ins[site][2]),
        int(crt["constructor"],16), symbol("__data_start")[0]-0x800000,
        be, symbol("_end")[0]-0x800000, symbol("__stack")[0], check_store)
    assert count == crt["constructorInstructions"]
    assert depth == crt["preMainStackBytes"]

    # The verified reset JMP, eight .init2 one-cycle instructions and
    # .init3 sequence put the second WDTCSR write 23 CPU cycles after
    # application address zero. STS writes finish two cycles apart.
    assert not crt["interruptsEnabledBeforeMain"]
    assert recovery["entry_byte_address"]=="0x20000"
    assert recovery["bootloader_hex_sha256"]=="081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b"
    assert recovery["boot_replay"]["cases"]==36
    entry=bytes.fromhex(recovery["entry_bytes"])
    assert entry==bytes(image[0x20000+i] for i in range(len(entry)))
    assert len(entry)==30 and entry[:2]==b"\xf8\x94" and entry[-4:]==b"\x0c\x94\x00\x00"
    # Exact expected peripheral write order from the owned initializer.
    # Convert I/O-space OUT addresses to data-space addresses.
    expected=[(0x6e,0),(0x45,0),(0x44,0),(0x46,0),(0x48,159),(0x35,7)]
    for mask,a,b,c,hi,lo,flag in (
        (0x6f,0x80,0x81,0x82,0x85,0x84,0x36),
        (0x71,0x90,0x91,0x92,0x95,0x94,0x38),
        (0x72,0xa0,0xa1,0xa2,0xa5,0xa4,0x39),
        (0x73,0x120,0x121,0x122,0x125,0x124,0x3a)):
        if mask==0x71:
            expected.extend([(0x70,0),(0xb1,0),(0xb0,0),(0xb2,0),(0x37,7),(0xb0,1),(0xb1,4)])
        expected.extend([(mask,0),(b,0),(a,0),(c,0),(hi,0),(lo,0),(flag,47),(a,1),(b,3)])
    expected.extend([(0x7a,0x97),(0xc1,0),(0x45,3),(0x6e,1)])
    pc=symbol("main")[0];main=pc;cycles=0;clock=None;uart=None;reg={"r1":0};writes=[]
    # The pinned 3-byte-PC CRT enters main with SP=RAMEND-3 and I=0.
    # GCC may emit a frame before CLI. Authenticate the complete sequence;
    # only unused stack SRAM and SPL/SPH may be touched before the initializer.
    frame_bytes = 0
    frame_rcalls = set()
    if read(pc)[1] == "push":
        def frame_instruction(op, arg, cost):
            nonlocal pc, cycles
            w, actual_op, actual_arg = read(pc)
            assert (w, actual_op, actual_arg) == (2, op, arg), (board, hex(pc), actual_op, actual_arg)
            pc += w
            cycles += cost
        frame_instruction("push", "r28", 2)
        frame_instruction("push", "r29", 2)
        # Only known linked AVR-GCC allocation shapes: the historical
        # two zero pushes / single RCALL, and three RCALL + two zero pushes.
        # A true RCALL with a nonzero displacement is never a reservation.
        calls = pushes = 0
        while read(pc)[1] == "rcall":
            assert calls < 3
            frame_rcalls.add(pc)
            assert word(image, pc) == 0xd000 and fg.target(ins[pc][2]) == pc+2
            frame_instruction("rcall", ".+0", 4)
            calls += 1
        while read(pc)[1] == "push":
            assert pushes < 2
            frame_instruction("push", "r1", 2)
            pushes += 1
        assert (calls, pushes) in ((0, 2), (1, 0), (3, 2)), (board, calls, pushes)
        frame_bytes = 2 + 3*calls + pushes
        frame_instruction("in", "r28, 0x3d", 1)
        frame_instruction("in", "r29, 0x3e", 1)
        static_end = symbol("_end")[0] - 0x800000
        assert be <= static_end <= 0x21ff - 3 - frame_bytes
    frame_cycles = cycles
    w,op,arg=read(pc);assert (op,arg)==("cli","");pc+=w;cycles+=1
    while len(writes)<len(expected):
        w,op,arg=read(pc);pc+=w
        dst,src=arg.split(", ")
        if op=="ldi":
            reg[dst]=int(src,16);cycles+=1;continue
        assert op in ("sts","out"),(board,hex(pc-w),op)
        addr=int(dst,16)+(0x20 if op=="out" else 0)
        value=reg[src];cycles+=2 if op=="sts" else 1
        assert (addr,value)==expected[len(writes)],(board,hex(pc-w),addr,value,expected[len(writes)])
        writes.append((addr,value))
        if (addr,value)==(0xc1,0):uart=pc-w
        if (addr,value)==(0x45,3):clock=cycles
    assert clock is not None and uart is not None
    # The entire initializer is a straight-line prefix of the verified
    # CRT entry, not a second callable UART owner. Reject any direct
    # transfer into its interior or a second call to its entry.
    incoming=[]
    for site,(_,op,arg) in ins.items():
        if op not in ("call","rcall","jmp","rjmp") and not op.startswith("br"):
            continue
        m=re.search(r";\s*0x([0-9a-f]+)\s*<",arg)
        if m and main<=int(m[1],16)<pc and site not in frame_rcalls:
            incoming.append((site,op,int(m[1],16)))
    ctor_walk=symbol("__do_global_ctors")[0]
    assert len(incoming)==1 and incoming[0][1:]==("call",main) and incoming[0][0]==ctor_walk+32,(board,incoming)
    init_end=pc
    # Proven BSS-zero branch: watchdogStarted cannot be true on this path.
    w,op,arg=read(pc);assert (op,arg)==("lds",f"r24, 0x{started:04X}");pc+=w;cycles+=2
    w,op,arg=read(pc);assert (op,arg)==("and","r24, r24");pc+=w;cycles+=1
    pc, branch_cycles = cold_zero_watchdog_branch(image, read, lambda site: fg.target(ins[site][2]), pc)
    assert main <= pc < main + symbol("main")[1]
    cycles += branch_cycles
    w,op,arg=read(pc);assert (op,arg)==("sts",f"0x{active:04X}, r1");pc+=w;cycles+=2
    gpio=("0x08, 0","0x07, 0") if board=="RF1000" else ("0x02, 7","0x01, 7")
    for args in gpio:
        w,op,arg=read(pc);assert (op,arg)==("cbi",args);pc+=w;cycles+=2
    w,op,arg=read(pc);assert op=="rjmp";pc=fg.target(ins[pc][2]);cycles+=2
    for a in range(duty,duty+n):
        w,op,arg=read(pc);assert (op,arg)==("sts",f"0x{a:04X}, r1");pc+=w;cycles+=2
    sei=pc;w,op,arg=read(pc);assert (op,arg)==("sei","");pc+=w;cycles+=1
    w,op,arg=read(pc);assert (op,arg)==("cbi","0x0a, 1");cycles+=2
    assert cycles-clock<16320 # even earliest prescaler phase cannot wrap
    return dict(mainAddress=hex(main),firstSeiAddress=hex(sei),
                uartDisableAddress=hex(uart),peripheralInitEnd=hex(init_end),
                applicationZeroToWdtDisableCycles=23,
                recoveryEntryToWdtDisableCycles=39,
                wdtTimedWriteCompletionSeparationCycles=2,
                mainFrameBytesBeforeCli=frame_bytes,mainFrameCyclesBeforeCli=frame_cycles,
                mainToFirstAdmissionCycles=cycles,
                timer0StartToFirstAdmissionCycles=cycles-clock,
                soleTimerIrqAtAdmission=23,requestedDutyBytesZeroed=n,
                scope="verified reset/boot fixture and CRT; reset peripheral domain, WDTON fuse not programmed, intact hardware; not physical output bias or bootloader residence bound")


def board_image(z, board, stats, native):
    prefix = board + "/"
    def read(name):
        return z.read(prefix + name)
    assert json.loads(read("verification.json")) == {"status": "verified", "recovery": True}
    for name, sha in {"Repetier.ino.elf": stats["elf_sha256"],
                      "firmware.map": stats["map_sha256"],
                      **stats["image_sha256"]}.items():
        assert digest(read("build/" + name)) == sha, (board, name)
    map_text = read("build/firmware.map").decode()
    # LOAD of an archive is not extraction. Even an LTO-inlined archive
    # member must first satisfy a symbol reference and be extracted.
    assert not re.search(r"\bcore\.a\s*\(", map_text), (board, "core archive extraction")
    assert not CORE.search(map_text), (board, "core/platform path in linked map")
    # The scan wear-spreading mapping owns no PRNG or libc random state.
    assert not re.search(r"\b(?:libc|libm)\.a\s*\((?:s?random|s?rand)(?:_r)?\.o\)", map_text), (board, "unexpected PRNG archive member")
    core_loads = re.findall(r"^LOAD .*[/\\]core\.a\s*$", map_text, re.M)
    assert len(core_loads) == (0 if native else 1)
    deps = [n for n in z.namelist() if n.startswith(prefix + "build/sketch/") and n.endswith(".d")]
    assert deps
    core_deps = [n for n in deps if CORE.search(z.read(n).decode())]
    if native:
        assert not core_deps
        audit = json.loads(read("native-input-audit.json"))
        assert digest(read("native-input-audit.json")) == stats["native_input_audit_sha256"]
        assert audit["map_sha256"] == stats["map_sha256"] and audit["arduino_core_input"] is False
        for path, sha in audit["objects"].items():
            assert digest(read(path)) == sha
        assert len(audit["objects"]) == len(deps)
    else:
        assert core_deps == [prefix + "build/sketch/Repetier.ino.cpp.d"], core_deps
        wrapper = read("build/sketch/Repetier.ino.cpp").decode()
        wrapper = re.sub(r"/\*.*?\*/|//[^\n]*", "", wrapper, flags=re.S)
        lines = [l.strip() for l in wrapper.splitlines() if l.strip()]
        assert len(lines) == 2 and lines[0] == "#include <Arduino.h>"
        assert re.fullmatch(r'#line 1 ".*[/\\]Repetier\.ino"', lines[1]), lines
    symbols = read("symbols.txt").decode()
    assert not re.search(r"^\s*[0-9a-f]+(?:\s+[0-9a-f]+)?\s+\w\s+(?:s?random|s?rand)(?:_r)?(?:\..*)?$", symbols, re.M), (board, "unexpected PRNG symbol")
    assert not re.search(r"^\s*[0-9a-f]+(?:\s+[0-9a-f]+)?\s+\w\s+(?:malloc|calloc|realloc|free|operator new(?:\[\])?\(|operator delete(?:\[\])?\()", symbols, re.M)
    dump = read("disassembly.txt").decode()
    image = decode_hex(read("build/Repetier.ino.hex"))
    assert min(image) == 0 and max(image) < 0x3e000
    text = startup.elf_text(read("build/Repetier.ino.elf"))
    assert all(image[i] == b for i, b in enumerate(text))
    ins, tables, labels = fg.decode_linked(dump, board)
    verified = switches.prove_tables(ins, tables, labels, fg.target)
    crt = startup.verify(board, text, dump, symbols, fg)
    boot = cold_startup(board, image, dump, symbols, ins, crt, stats["recovery_verification"])
    cold_lo,cold_hi=int(boot["mainAddress"],16),int(boot["peripheralInitEnd"],16)
    assert not any(cold_lo<=t<cold_hi for targets in tables.values() for t in targets)
    def sym(name):
        m = re.search(r"^([0-9a-f]+) (?:[0-9a-f]+ )?\w " + re.escape(name) + "$", symbols, re.M)
        assert m, name
        return int(m[1], 16)
    lo, hi = sym("__trampolines_start"), sym("__trampolines_end")
    assert lo % 2 == hi % 2 == 0 and (hi-lo) % 4 == 0
    stubs = {a: absolute_jump(image, a) for a in range(lo, hi, 4)}
    assert all(t in ins and not lo <= t < hi for t in stubs.values())
    return dict(image=image, stubs=stubs, lo=lo, hi=hi, ins=ins, labels=labels,
                tables=verified["tables"], ctor=(sym("__ctors_start"), sym("__ctors_end")),
                crt=crt, boot=boot, deps=len(deps), eep=read("build/Repetier.ino.eep"))


def compare(a, n):
    assert a["image"].keys() == n["image"].keys()
    assert a["eep"] == n["eep"]
    assert a["lo"] == n["lo"] and a["hi"] == n["hi"]
    assert sorted(a["stubs"].values()) == sorted(n["stubs"].values())
    changed = {i for i in a["image"] if a["image"][i] != n["image"][i]}
    allowed = set(range(a["lo"], a["hi"]))
    def resolve(x, addr):
        return x["stubs"].get(addr, addr)
    def pointer(x, pos):
        return resolve(x, 2 * word(x["image"], pos))
    assert a["ctor"] == n["ctor"] and a["crt"]["constructor"] == n["crt"]["constructor"]
    lo, hi = a["ctor"]
    for pos in range(lo, hi, 2):
        assert pointer(a, pos) == pointer(n, pos)
        allowed.update((pos, pos + 1))
    assert len(a["tables"]) == len(n["tables"])
    for left, right in zip(a["tables"], n["tables"]):
        for key in ("dispatch", "guard", "kind", "count", "owner", "targets"):
            assert left[key] == right[key], (key, left, right)
        pc = int(left["dispatch"], 16)
        assert a["ins"][pc][0] == n["ins"][pc][0]
        start = pc + a["ins"][pc][0]
        for pos in range(start, start + 2 * left["count"], 2):
            assert pointer(a, pos) == pointer(n, pos)
            allowed.update((pos, pos + 1))
    # Only the startup boot-eye callback is a relocated immediate. Loading
    # the reserved journal sector passes a second argument in r23:r22; the
    # legacy loader and the active-sector reload take the callback in r25:r24.
    callbacks = []
    remaining = changed - allowed
    for pc, (width, op, arg) in a["ins"].items():
        if op != "call":
            continue
        if BOOT_MESH_CALLBACK.search(arg):
            first, low = pc-4, 24
        elif BOOT_STAGED_MESH_CALLBACK.search(arg):
            first, low = pc-8, 22
        else:
            continue
        if not remaining.intersection(range(first, first+4)):
            continue
        assert n["ins"][pc] == (width, op, arg)
        for x in (a, n):
            if low == 22:
                assert ldi(x["image"], pc-4, 25) == ldi(x["image"], pc-2, 24) == 0
            value = ldi(x["image"], first, low) | ldi(x["image"], first+2, low+1) << 8
            target = resolve(x, 2 * value)
            assert x["labels"][target].startswith("setupForPrinting()::{lambda()#1}::_FUN")
            callbacks.append(target)
        assert callbacks[-2] == callbacks[-1]
        allowed.update(range(first, first+4))
    assert not changed-allowed, ("unclassified application bytes", [hex(i) for i in sorted(changed-allowed)[:32]])
    return {"applicationBytes": len(a["image"]), "changedBytes": len(changed),
            "stubCount": len(a["stubs"]), "switchTables": len(a["tables"]),
            "startupCallbackRelocations": len(callbacks)//2,
            "allDifferencesResolved": True, "byteIdentical": not changed}


def negative_checks(arduino, native, board, x, y, a, n):
    """Exercise the real positive audit against isolated, intentional corruption."""
    checked = []
    def reject(name, fn):
        try:
            fn()
        except AssertionError:
            checked.append(name)
        else:
            raise AssertionError(("mutation not rejected", name))
    class Mutation:
        def __init__(self, base, path, replacement):
            self.base, self.path, self.replacement = base, path, replacement
        def read(self, path):
            return self.replacement if path == self.path else self.base.read(path)
        def namelist(self):
            return self.base.namelist()
    path = board + "/build/firmware.map"
    raw = arduino.read(path) + b"\nforeign/core.a(hidden.o)\n"
    reject("core archive member even with recomputed map digest",
           lambda: board_image(Mutation(arduino, path, raw), board,
                               dict(x, map_sha256=digest(raw)), False))
    dep = next(p for p in native.namelist() if p.startswith(board+"/build/sketch/") and p.endswith(".d"))
    reject("native Arduino header dependency",
           lambda: board_image(Mutation(native, dep, native.read(dep)+b" /foreign/cores/arduino/Arduino.h\n"),
                               board, y, True))
    obj = next(p for p in native.namelist() if p.startswith(board+"/build/sketch/") and p.endswith(".o"))
    reject("native object hash mismatch",
           lambda: board_image(Mutation(native, obj, native.read(obj)+b"corruption"), board, y, True))
    # Mutations of the validated byte/relocation model exercise the second
    # audit stage, not only the archive's cryptographic integrity checks.
    main = next(pc for pc, name in n["labels"].items() if name == "main")
    bad = dict(n, image=n["image"].copy())
    bad["image"][main] ^= 1
    reject("unexpected executable byte", lambda: compare(a, bad))
    bad = dict(n, stubs=n["stubs"].copy())
    first = next(iter(bad["stubs"]))
    other = next(t for t in bad["stubs"].values() if t != bad["stubs"][first])
    bad["stubs"][first] = other
    reject("changed far-jump destination multiset", lambda: compare(a, bad))
    # A pointer-shaped changed word is not accepted unless the actual
    # verified table/constructor destination is unchanged.
    pos = n["ctor"][0]
    assert pos < n["ctor"][1]
    old = 2*word(n["image"], pos)
    old = n["stubs"].get(old, old)
    different = next(pc for pc,t in n["stubs"].items() if t != old)
    bad = dict(n, image=n["image"].copy())
    bad["image"][pos] = (different//2)&255
    bad["image"][pos+1] = (different//2)>>8
    reject("changed constructor destination", lambda: compare(a, bad))
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arduino", type=Path)
    parser.add_argument("arduino_sha256")
    parser.add_argument("native", type=Path)
    parser.add_argument("native_sha256")
    args = parser.parse_args()
    for path, sha in ((args.arduino, args.arduino_sha256), (args.native, args.native_sha256)):
        assert digest(path.read_bytes()) == sha
    with zipfile.ZipFile(args.arduino) as arduino, zipfile.ZipFile(args.native) as native:
        a, n = [json.loads(z.read("summary.json")) for z in (arduino, native)]
        assert not a["failures"] and not n["failures"]
        assert a["sha"] == n["sha"]
        assert set(a["targets"]) == set(n["targets"]) == set(BOARDS)
        report = {"testedMerge": a["sha"], "arduinoSha256": args.arduino_sha256,
                  "nativeSha256": args.native_sha256, "boards": {}}
        for board in BOARDS:
            x, y = a["targets"][board], n["targets"][board]
            assert x["flash_bytes"] == y["flash_bytes"] and x["global_sram_bytes"] == y["global_sram_bytes"]
            left, right = board_image(arduino, board, x, False), board_image(native, board, y, True)
            assert left["deps"] == right["deps"] + 1
            report["boards"][board] = dict(compare(left, right),
                flashBytes=x["flash_bytes"], staticSramBytes=x["global_sram_bytes"],
                arduinoCoreExtractedMembers=0, firmwareTranslationUnits=right["deps"],
                generatedArduinoWrapperOnly=True, startupArduino=left["boot"], startupNative=right["boot"])
            if board == BOARDS[0]:
                report["negativeChecks"] = negative_checks(arduino, native, board, x, y, left, right)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
