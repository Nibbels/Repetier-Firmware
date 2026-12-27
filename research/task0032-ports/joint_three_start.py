"""Finite RF2000-X44 boot, Auto and B4096 witness on the three-opening link.

Arguments as for joint_start.py, then the local build root. Always include
the 640 shifted RX completions. No hardware connection or firmware edits.
"""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory
from inspect import getsource
from textwrap import dedent
import json
import re
import sys

import joint_auto
import joint_start as start
from joint_start import s, cold_boot, recovery_panel
from joint_rx import Shifted, snapshot

ZERO = 36239
COLD = 10330907
PID = 10331585


def image(root, objdump, ref, constructor=0x3B2C0):
    joint_auto.local_root = root
    img = cold_boot.linked.Image(joint_auto.data(), cold_boot.BOARD)
    board = root / img.board
    elf = board / "build/Repetier.ino.elf"
    vector = json.loads((root / "irq.json").read_bytes())["17"]
    digest = sha256(elf.read_bytes()).hexdigest()
    assert vector["conditionalOwnCpuBudget"]["elfSha256"] == digest
    # Re-extract the linked program. Discard paths and source annotations,
    # retaining the original instruction bytes, operands and call targets.
    symbols = check_output([objdump.with_name("avr-nm"), "-a", "-S", "-C", elf])
    assert symbols == (board / "symbols.txt").read_bytes()
    with TemporaryDirectory() as work:
        hexfile = Path(work) / "check.hex"
        check_output([objdump.with_name("avr-objcopy"), "-O", "ihex", "-R", ".eeprom", elf, hexfile])
        assert hexfile.read_bytes() == (board / "build/Repetier.ino.hex").read_bytes()
    machine = re.compile(rb"^[ \t]*[0-9a-f]+:[ \t]+(?:[0-9a-f]{2}[ \t]+)+.*$", re.M)
    dis = check_output([objdump, "-d", "-C", "-z", elf])
    assert machine.findall(dis) == machine.findall((board / "disassembly.txt").read_bytes())
    assert img.initial == ref.initial and joint_auto.sram(img) == joint_auto.sram(ref)
    joint_auto.check_gates(img, vector["pendingAdvanceGate"])
    # The single constructor now runs through one extra three-clock JMP.
    for program, entry, target in ((ref, 0xBB08, 0xBB08), (img, 0x39E, constructor)):
        assert program.symbols["__ctors_start"] == 0x5092
        assert program.symbols["__ctors_end"] == 0x5094
        assert 2 * int.from_bytes(program.flash[0x5092:0x5094], "little") == entry
        assert program.find("global constructors keyed to ") == target
    assert img.code[0x39E][:3] == (4, "jmp", (hex(constructor),))
    print("COLD_THREE", img.board, "ELF", digest, "flash", sha256(img.flash).hexdigest(),
          "releaseProof=False", flush=True)
    return img


def observers(stack, ref, img, *, m400=False):
    def constants(f, table):
        old = f.__code__
        assert all(old.co_consts.count(k) == 1 for k in table)
        new = tuple(table.get(c, c) for c in old.co_consts)
        stack.callback(setattr, f, "__code__", old)
        f.__code__ = old.replace(co_consts=new)

    def location(pc):
        name, = [name for name, at in ref.symbols.items() if at <= pc < at + ref.sizes[name]]
        assert ref.sizes[name] == img.sizes[name]
        new = img.symbols[name] + pc - ref.symbols[name]
        if ref.code[pc][1] == "call":
            assert ref.code[pc][:2] == img.code[new][:2]
            assert ref.code[pc][3].split("<", 1)[1] == img.code[new][3].split("<", 1)[1]
        else:
            assert ref.code[pc][:3] == img.code[new][:3]
        return new

    def move(f, *pcs):
        constants(f, {pc: location(pc) for pc in pcs})

    assert location(0x62BE) + 4 == location(0x62C2)
    move(s.Serial.__init__, 0x62C2, 0x664A, 0x6B20)
    move(s.candidate_boundary, 0x6334, 0x664A, 0x6B20)
    for f in (recovery_panel.Panel.__init__, recovery_panel.Panel.boundary):
        move(f, 0x3454A, 0x3006C, 0x9440, 0x12FA0)
    move(start.Trial.boundary, 0x28BFC)
    # Pin only the changed clock observations. Keep the ADC, interrupt,
    # transport, EEPROM and output-state tests of both branches intact.
    # At PID +128 the first byte now completes before COMPB entry.
    # Preserve the old order in a second branch from the very same run.
    source = dedent(getsource(start.Trial.verify))
    order = "flag<=entry<update<start<clear<exit_<read"
    assert source.count(order) == 1
    scope = {}
    exec(source.replace(order, "flag<start<entry<update<clear<exit_<read"), vars(start), scope)
    before_entry = scope["verify"]
    clocks = {
        36236: ZERO,
        10330846: COLD, 10331524: PID,
        204: 205, 215: 216,
        15296: 15040,
        10942595: 10943614, 10945172: 10945527,
        (12443258, True): (12443259, True),
    }
    if m400:
        # New link moves the startup call and the first claim. Check
        # absolute events, including the two different COMPB orderings.
        assert img.code[0x39E][:3] == (4, "jmp", ("0x3b2ec",))
        clocks = {
            36236: ZERO,
            10330846: 10330604, 10331524: 10331282,
            204: 201, 215: 211, 14528: 14784, 15296: 15552,
            10942595: 10943306, 10945172: 10945340,
        }
    constants(start.Trial.verify, clocks)
    constants(before_entry, clocks)
    # Recompute the same 256 initial phases and +/-1024 conditional
    # projection with measured timer origins. Ranges are half-open.
    if m400:
        assert 10331282 - 10330604 == 678
        constants(start.phase_bounds, {
            (-1313, 13230): (-1068, 13475),
            15040: 15296, 15297: 15553,
            14400: 14592, 14657: 14849,
            14016: 14272, 16321: 16577,
            "q>1792 if delta in [-1313,13230]": "q>1792 if delta in [-1068,13475]",
        })
        return before_entry
    assert PID - COLD == 678
    constants(start.phase_bounds, {
        (-1313, 13230): (-1371, 13172),
        15040: 14976, 15297: 15233,
        14400: 14336, 14657: 14593,
        14016: 13952, 16321: 16257,
        "q>1792 if delta in [-1313,13230]": "q>1792 if delta in [-1371,13172]",
    })
    return before_entry


def after_update(test, offset=256):
    # Reuse the pre-B4096 interpreter snapshot. Complete the branch all
    # the way to the original stop condition, including the final TX.
    state = test.pivot
    flag = test.rows[22][4095][0]
    assert state.cy < flag - 64 and state.host[0][0] == flag + 128
    late = snapshot(state)
    late.pivot = state
    late.host = [(t + offset - 128, byte) for t, byte in state.host]
    try:
        late.run(late.pc, 1000000)
    except cold_boot.Done:
        pass
    assert late.reads[-8][0] == flag + offset
    assert late.pre[4095] == test.pre[4095]
    print("PID OFFSET", offset, "after update")
    late.verify(1)


def run(source, archive, loader, objdump, root, *, m400=False):
    assert sha256(archive.read_bytes()).hexdigest() == "12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1"
    model = Path(sys.modules["avr_peripherals"].__file__)
    assert sha256(model.read_bytes()).hexdigest() == "1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636"
    ref = s.candidate_image(archive)
    img = image(root, objdump, ref, 0x3B2EC if m400 else 0x3B2C0)
    with ExitStack() as stack:
        before_entry = observers(stack, ref, img, m400=m400)
        start.phase_bounds(zero=ZERO, lease=10330604 if m400 else COLD)
        s.attach(img, loader, objdump)
        boot = s.timeout(img)
        boot.candidate = True
        assert sha256(bytes(boot.r) + bytes(boot.mem)).hexdigest() == "bf2c1550570be9e55b27aa872ffd2f1b6e71377c445f24932df21ab7f34298f0"
        saved, *_ = recovery_panel.first_boot(boot)
        for pid, bank in [(0, saved), (1, start.synthetic(saved, source))]:
            test = (Shifted if pid else start.Trial)(boot, bank, 0, True)
            test.execute()
            print("BOOT_MEASURED PID", pid, "T0", test.zero, "T3", test.epochs[3],
                  "residue", test.trace["lease"][1], "first B", test.rows[22][0][0],
                  "EE reads/writes", test.ee_reads, test.programs, flush=True)
            assert test.ready and not test.udr_writes
            assert test.rows[22][0][0] == 10345920
            if pid:
                assert test.reads[-8][0] == test.rows[22][4095][0] + 128
                expected = ([(12443258, True), (27131797, False)] if m400
                            else [(12443259, True), (27134842, False)])
                assert test.x4 == expected
                print("PID OFFSET 128 before entry")
                before_entry(test, 1)
                after_update(test, 384 if m400 else 256)
                test.sweep()
            else:
                test.verify(0)
    print("JOINT_THREE_BOOT_OK RF2000-X44 releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 6:
        raise SystemExit("Supply #2992 firmware, archive, bootloader HEX, avr-objdump, local build root")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
