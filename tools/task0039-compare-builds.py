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
                crt=crt, deps=len(deps), eep=read("build/Repetier.ino.eep"))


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
    # The only non-table relocated immediate allowed is the startup
    # boot-eye callback passed in r25:r24 directly to the matrix routine.
    callbacks = []
    remaining = changed - allowed
    for pc, (width, op, arg) in a["ins"].items():
        if op != "call" or "<prepareZCompensationWithProgress(void (*)())>" not in arg:
            continue
        if not remaining.intersection(range(pc-4, pc)):
            continue
        assert n["ins"][pc] == (width, op, arg)
        for x in (a, n):
            value = ldi(x["image"], pc-4, 24) | ldi(x["image"], pc-2, 25) << 8
            target = resolve(x, 2 * value)
            assert x["labels"][target].startswith("setupForPrinting()::{lambda()#1}::_FUN")
            callbacks.append(target)
        assert callbacks[-2] == callbacks[-1]
        allowed.update(range(pc-4, pc))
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
                generatedArduinoWrapperOnly=True)
            if board == BOARDS[0]:
                report["negativeChecks"] = negative_checks(arduino, native, board, x, y, left, right)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
