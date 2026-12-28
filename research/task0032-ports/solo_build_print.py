"""X44 #2997 and #1433, unchanged AVR applications from boot to M114.

Run once per build in a new process. Pass arduino|native, checkout 22defc36,
checkout 35798809, ZIP #2992, bootloader HEX, avr-objdump, ZIP #2997,
ZIP #1433 and a fresh trace folder. No generated data belongs in Git.
"""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import solo_compare
import solo_endpoint_inputs as reference
from solo_tx_arrivals import Arrivals, solo_route as route

BOARD = solo_compare.BOARD
BUILD = "22defc3618ba3445c4eafe324529fe8e9aa73f17"
CANONICAL = "47ad5c08122c866c3744d55097444b50421ae90fbbb17a026231f45fafe94aa6"
NATIVE = "623b472ddb69950ab0dc4dacf5f2fcca96f46da36d6cdf79649624a791e03429"
ELF = "e92a1943f40416699358f819264af72de366fdced5800ddf429075b2f6119ea0"
FLASH = "683b45ae5024d13e2b41e2734e27533283183c44b1389ce86ccf850fce84ea69"
PINS = reference.PINS | {
    "disassembly.txt": "a58c8256feff6d09000bf7127dd0fe5b2ea163cea22d30df94253b526f246243",
    "build/Repetier.ino.hex": "1f3b835b15290be18ddb04e9163bf8bb9f54fb282b7752df3dd169fcee4a194b"}


def image(archive, objdump, ref, constructor, *, gates, native):
    # Use the actual build's HEX, symbol table and listing. The five
    # instruction sequences are compared to Arduino's gate addresses.
    # No native IRQ report is inferred from that reference.
    digest, flash, pins, entry = ((ELF, FLASH, PINS, 0x282) if native else
                                  (reference.ELF, reference.FLASH, reference.PINS, 0x39e))
    with ZipFile(archive) as z, TemporaryDirectory() as work:
        status = json.loads(z.read("summary.json"))
        assert status["sha"] == BUILD and status["targets"][BOARD]["elf_sha256"] == digest
        elf, ihex = Path(work)/"image.elf", Path(work)/"image.hex"
        elf.write_bytes(z.read(BOARD+"/build/Repetier.ino.elf"))
        solo_compare.verify(elf, digest)
        members = {n: z.read(BOARD+"/"+n) for n in pins}
        for name, data in members.items():
            if name == "disassembly.txt":
                _, data = data.split(b"Disassembly of section .text:\n")
            assert sha256(data).hexdigest() == pins[name]
        assert check_output([objdump.with_name("avr-nm"), "-a", "-S", "-C", elf]) == members["symbols.txt"]
        check_output([objdump.with_name("avr-objcopy"), "-O", "ihex", "-R", ".eeprom", elf, ihex])
        assert ihex.read_bytes() == members["build/Repetier.ino.hex"]
        machine = re.compile(rb"^[ \t]*[0-9a-f]+:[ \t]+(?:[0-9a-f]{2}[ \t]+)+.*$", re.M)
        dis = check_output([objdump, "-d", "-C", "-z", elf])
        assert machine.findall(dis) == machine.findall(members["disassembly.txt"])
    img = route.cold_boot.linked.Image(archive, BOARD)
    assert sha256(img.flash).hexdigest() == flash
    assert img.initial == ref.initial and route.joint_auto.sram(img) == route.joint_auto.sram(ref)
    route.joint_auto.check_gates(img, gates)
    for program, address, target in ((ref, 0xbb08, 0xbb08), (img, entry, constructor)):
        assert program.symbols["__ctors_start"] == 0x5092 and program.symbols["__ctors_end"] == 0x5094
        assert 2*int.from_bytes(program.flash[0x5092:0x5094], "little") == address
        assert program.find("global constructors keyed to ") == target
    assert img.code[entry][:3] == (4, "jmp", (hex(constructor),))
    print("SOLO_PRINT_IMAGE", digest, flash, hex(entry), "releaseProof=False", flush=True)
    return img


def main(name, current, source, baseline, loader, objdump, arduino, native, folder):
    assert name in ("arduino", "native") and not folder.exists()
    assert check_output(["git", "rev-parse", "HEAD"], cwd=current).decode().strip() == BUILD
    assert not check_output(["git", "status", "--porcelain", "--", "tools"], cwd=current)
    solo_compare.compare(current, arduino, native, BUILD, CANONICAL, NATIVE, 247996, 530)
    with ZipFile(arduino) as z:
        report = json.loads(z.read("task0032/irq-cpu.json"))
        assert report["testedMerge"] == BUILD
        vector = report["boards"][BOARD]["17"]
        assert vector["conditionalOwnCpuBudget"]["elfSha256"] == reference.ELF
    use_native = name == "native"
    app = native if use_native else arduino
    folder.mkdir()
    with patch.object(route.base, "image", partial(image, gates=vector["pendingAdvanceGate"], native=use_native)), \
            patch.object(route.start, "synthetic", partial(route.start.synthetic, with_bed_pid=True)):
        route.simulate(source, baseline, loader, objdump, app, "mesh", folder/"replay.json",
                       PINS if use_native else reference.PINS, 0x3b2ec, partial(Arrivals, ms=0, folder=folder))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 10:
        raise SystemExit(__doc__)
    main(sys.argv[1], *(Path(p).resolve() for p in sys.argv[2:]))
