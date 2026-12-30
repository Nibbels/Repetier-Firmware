"""Re-link trusted, pinned RF2000-X44 sketch objects without Arduino core objects.

Linux, Python 3.11+, Arduino AVR GCC 7.3.0-atmel3.6.1-arduino7. No execution
of board code. The comparison covers loaded flash bytes and layout only.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

BOARD = "RF2000-X44"
PREFIX = BOARD + "/"
ROOT = PREFIX + "build/"
MERGE = "1b16d0320fe91624862b47eaf07987b5c74c0f00"
ARDUINO = "c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61"
NATIVE = "811db3bf902b9e6ddee4b51e8bfe77f30b800e5fb6398bee209967a8ed2effde"
# Ordered CI archives -> tested revision and digest of the 45 Task0034 scripts.
PAIRS = {
    (ARDUINO, NATIVE): (MERGE, "ee642e36cf283e8e04d2391d23b8a02ad566ac4d3155700ecabb475b4f692d01"),
    ("a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a",
     "3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc"):
        ("c48c392c0f0d8cd2fa074e57079126c48d5ed70c",
         "00d0e18bb2e4a2e1d07a43219397a3e399bb0115fb9cccd30fb8481be31e99ab"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def selected(text):
    preface = text.split("Discarded input sections")[0]
    names = re.findall(r"^/[^\n]+/([^/\s]+\.a\([^)]+\.o\))\s*$", preface, re.M)
    assert len(names) == len(set(names)) == 75
    return set(names)


def objects(z, native):
    manifest = z.read(PREFIX+("commands.txt" if native else "compile.txt")).decode()
    line, = [line for line in manifest.splitlines() if "-Wl," in line and "Repetier.ino.elf" in line]
    assert ("core.a" in line) != native
    names = [Path(arg).name for arg in line.split() if arg.endswith(".o")]
    assert len(set(names)) == len(names) == (51 if native else 52)
    assert [ROOT+"sketch/"+name for name in names] == sorted(
        p for p in z.namelist() if p.startswith(ROOT+"sketch/") and p.endswith(".o"))
    assert all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.cpp\.o", name) for name in names)
    return names


def relink(z, names, tools, members, *, empty=False):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        for name in names:
            (root/name).write_bytes(z.read(ROOT+"sketch/"+name))
        (root/"app.x").write_bytes(z.read(PREFIX+"avr6-recovery.x"))
        extra = []
        if empty:
            # Keep the archive position in the input list, without any members.
            (root/"empty.a").write_bytes(b"!<arch>\n")
            assert subprocess.check_output([tools/"avr-ar", "t", "empty.a"], cwd=root) == b""
            extra.append("empty.a")
        subprocess.run([tools/"avr-gcc", "-w", "-Os", "-g", "-flto", "-fuse-linker-plugin",
                        "-Wl,--gc-sections", "-mmcu=atmega2560", "-Wl,-Map,app.map", "-Wl,--cref",
                        "-flto-partition=balanced", "--param=lto-partitions=16",
                        "--param=lto-min-partition=100", "-Wl,-T,app.x", "-o", "app.elf",
                        *names, *extra, "-lm"], check=True, cwd=root)
        text = (root/"app.map").read_text()
        assert "core.a" not in text and "crtatmega2560.o" in text
        assert selected(text) == members
        subprocess.run([tools/"avr-objcopy", "-O", "binary", "-j", ".text", "-j", ".data",
                        "app.elf", "app.bin"], check=True, cwd=root)
        code = (root/"app.bin").read_bytes()
        assert len(code) == 247996
        return code


def application(z, stats, members):
    target = stats["targets"][BOARD]
    assert target["flash_bytes"] == 247996 and target["global_sram_bytes"] == 5594
    assert [target["sections"][key] for key in (".text",".data",".bss",".noinit")] == [247316,680,4909,5]
    binary = z.read(ROOT+"Repetier.ino.elf")
    link = z.read(ROOT+"firmware.map")
    assert digest(binary) == target["elf_sha256"] and digest(link) == target["map_sha256"]
    assert selected(link.decode()) == members
    data = z.read(ROOT+"Repetier.ino.hex")
    assert digest(data) == target["image_sha256"]["Repetier.ino.hex"]
    # The two uncombined images use data records, extended segment addresses
    # and a single end marker. No gaps, overlapping records or trailing data.
    code = bytearray()
    segment = 0
    eof = False
    for line in data.splitlines():
        assert not eof and line.startswith(b":")
        raw = bytes.fromhex(line[1:].decode())
        assert len(raw) == raw[0]+5 and sum(raw)%256 == 0
        addr = int.from_bytes(raw[1:3],"big")
        kind, payload = raw[3], raw[4:-1]
        if kind == 2:
            assert not addr and len(payload) == 2
            segment = int.from_bytes(payload,"big") << 4
        elif kind == 0:
            assert payload and segment+addr == len(code)
            code.extend(payload)
        else:
            assert kind == 1 and not payload and not addr
            eof = True
    assert eof and len(code) == 247996
    assert code[0x1ff00:0x20000] == bytes(256)
    assert code[0x20000:0x2001e] == bytes.fromhex(
        "f89482e58093d6178ce68093d7178ae98093d81783ed8093d9170c940000")
    return bytes(code)


def audit(source, tools, a, n, *, pair=(ARDUINO, NATIVE)):
    revision, scripts = PAIRS[pair]
    cfg = source/"tools/task0034"
    files = sorted(cfg.glob("*.py"))
    assert len(files) == 45
    ids = b"".join(p.name.encode()+b"\0"+hashlib.sha256(p.read_bytes()).digest() for p in files)
    assert digest(ids) == scripts
    src = source/"Repetier"
    expected = [p for p in src.iterdir() if p.suffix in (".h",".cpp",".ino",".hpp",".S",".c")]
    assert len(expected) == 200
    project = "/home/runner/work/Repetier-Firmware/Repetier-Firmware/Repetier/"
    for p in expected:
        first = ('#line 1 "'+project+p.name+'"\n').encode()
        raw = first+p.read_bytes()
        dest = p.name
        if p.suffix == ".ino":
            raw = b"#include <Arduino.h>\n"+raw+b"\n"
            dest += ".cpp"
        assert a.read(ROOT+"sketch/"+dest) == raw
    for z in (a, n):
        assert len(z.namelist()) == len(set(z.namelist()))
    stats, native = [json.loads(z.read("summary.json")) for z in (a,n)]
    assert stats["sha"] == native["sha"] == revision and not stats["failures"] and not native["failures"]
    assert stats["build_profile"] == "standard-recovery" and native["profile"] == "native-avr-recovery"
    assert a.read(PREFIX+"avr6-recovery.x") == n.read(PREFIX+"avr6-recovery.x")
    cmake = json.loads(n.read("cmake-reports/"+BOARD+".json"))
    assert set(cmake["targets"]) == {BOARD}
    assert {k:v for k,v in cmake.items() if k != "targets"} == {
        k:v for k,v in native.items() if k != "targets"}
    nt, ct = native["targets"][BOARD], cmake["targets"][BOARD]
    assert nt.keys() == ct.keys()
    assert {k for k in nt if nt[k] != ct[k]} == {"map_sha256","native_input_audit_sha256"}
    na = n.read(PREFIX+"native-input-audit.json")
    assert digest(na) == nt["native_input_audit_sha256"]
    record = json.loads(na)
    assert not record["arduino_core_input"] and record["map_sha256"] == nt["map_sha256"]
    assert len(record["objects"]) == 51 and len(record["dependencies"]) == 220
    for k,v in record["objects"].items():
        assert digest(n.read(PREFIX+k)) == v
    assert len(native["toolchain_sha256"]) == 28 and len(record["librariesAndCrt"]) == 5
    for name,value in native["toolchain_sha256"].items():
        assert file_digest(tools/name) == value
    compiler = Path(record["compiler_bin"]).parent
    production = 0
    for name,value in (record["dependencies"] | record["librariesAndCrt"]).items():
        if name.startswith(project):
            path = src/Path(name).relative_to(project)
            production += 1
        else:
            path = tools.parent/Path(name).relative_to(compiler)
        assert file_digest(path) == value
    assert production == 196
    one,two = [set(json.loads(n.read(k+"-library-inventory.json"))["boards"][BOARD]["members"])
               for k in ("canonical","native")]
    assert one == two
    return application(a,stats,one), application(n,native,two), one


# Verified switch-table ranges from the original A73 report. Verify the raw
# dispatcher and the table base independently of the objdump disassembly.
STUBS = range(0x102,0x3c6,4)
TABLES = ((0x5180,0x5222), (0x5d58,0x5d80), (0x68e6,0x68fe), (0x12b52,0x12b7a),
          (0x180d4,0x180e2), (0x18b18,0x18b58), (0x18ee8,0x18efe), (0x19068,0x1907e),
          (0x24b7c,0x24ba6), (0x256d0,0x256e4), (0x2ae32,0x2ae48), (0x2e4e2,0x2e4fa),
          (0x35036,0x35060))


def resolved(code):
    def u16(addr):
        return int.from_bytes(code[addr:addr+2],"little")

    def absolute(pc):
        assert u16(pc) in (0x940c,0x940d)
        dst = 2*(u16(pc+2)+((u16(pc)&1)<<16))
        assert 0x5094 <= dst < 247316 and not 0x1ff00 <= dst < 0x20000
        return dst

    stubs = {p:absolute(p) for p in STUBS}

    def pointer(p):
        loc = 2*u16(p)
        return stubs.get(loc,loc)

    vectors = [absolute(pc) for pc in range(0,228,4)]
    assert vectors[0] == 0x5094 and pointer(0x5092) == 0x3b2ec
    assert code[0x3c2fa:0x3c30a] == bytes.fromhex("ee0fff1f881f8bbf0790f691e02d1994")
    targets = []
    for lo,hi in TABLES:
        assert absolute(lo-4) == 0x3c2fa
        assert u16(lo-12) == 0x2788
        delta = 0
        for offset,op in enumerate((0x50e0,0x40f0,0x4080)):
            w = u16(lo-10+2*offset)
            assert w & 0xf0f0 == op
            delta |= ((w&15) | ((w>>4)&240)) << (offset*8)
        assert (delta + lo//2) % (1<<24) == 0
        targets += [pointer(i) for i in range(lo,hi,2)]
    assert len(targets) == 269
    return vectors,sorted(stubs.values()),targets


def compare(original, relinked):
    assert len(original) == len(relinked)
    assert resolved(original) == resolved(relinked)
    changed = {i for i,(l,r) in enumerate(zip(original,relinked)) if l!=r}
    regions = [set(range(STUBS.start,STUBS.stop)), {0x5092,0x5093},
               {i for lo,hi in TABLES for i in range(lo,hi)}]
    assert not changed-set().union(*regions)
    return [len(changed & region) for region in regions]


def controls(code):
    # A branch, a trampoline, the constructor, one entry per table, an
    # unrelated instruction, recovery and .data must all remain covered.
    probes = [2,0x104,0x5092,0x70a0,0x20000,247316]+[lo for lo,_ in TABLES]
    for pc in probes:
        bad = bytearray(code)
        bad[pc] ^= 1
        try:
            compare(code,bad)
        except AssertionError:
            continue
        raise AssertionError(("modified byte accepted",hex(pc)))
    return len(probes)


def main(source, arduino, native, tools):
    pair = file_digest(arduino), file_digest(native)
    if pair not in PAIRS:
        raise ValueError("unreviewed or swapped archive pair")
    with ZipFile(arduino) as a, ZipFile(native) as n:
        old,new,members = audit(source,tools,a,n,pair=pair)
        aa,nn = objects(a,False),objects(n,True)
        common = [name for name in aa if name != "Repetier.ino.cpp.o"]
        assert common == nn
        assert compare(old,new) == [421,1,108]
        assert controls(old) == controls(new) == 19
        print("inputs and relocation checks passed, 38 controls rejected", flush=True)
        assert relink(n,nn,tools,members) == new
        assert relink(a,common,tools,members) == new
        assert relink(a,aa,tools,members,empty=True) == old
        bare = relink(a,aa,tools,members)
        assert compare(old,bare) == [422,2,102]
        for label,image in (("canonical",old),("native",new),("wrapperOnly",bare)):
            print(BOARD,label,len(image),digest(image),flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit("Require source, Arduino ZIP, native ZIP and trusted AVR bin "
                         "(7af9fd81/#2995/#1431 or c48c392c/#3000/#1436)")
    main(*[Path(arg).resolve() for arg in sys.argv[1:]])
