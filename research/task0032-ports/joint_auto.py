"""RF2000-X44 local three-opening experiment. No release or CI claim.

Pass the unmodified #2992 mod/img/irq/transport to replace_inputs. Only
the injected per-trial arguments change. Set local_root to the directory
containing RF2000-X44 and its newly computed irq.json.
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

BOARD = "RF2000-X44"
local_root = None
REF_ELF = "5a61a5cf499e61e3be886b259613d2255e41f6de6c5faec9df590e7309bd25d8"
PINS = {
    "symbols.txt": "625cb26f1df5d1261bc6d16c8b91e22c951230b06c7cbe19c8cd52e761a3af3d",
    "disassembly.txt": "5efa498508d0baec98696676f43ef3bdaff0e76293962d8da3c0a25d09007074",
    "build/Repetier.ino.hex": "5a25f2718aba1af13332631dfacff84f99f252e9fd69be314e0c3531b43861c1",
}
PATH_BUDGET = "9db48e77d287d07e72c481c83d160a7db34fe8423a033f30e93a1fae19044531"


def data():
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        for name, pin in PINS.items():
            body = (Path(local_root) / BOARD / name).read_bytes()
            if name == "disassembly.txt":
                # Exclude only the header, which depends on DWARF path lengths.
                _, body = body.split(b"Disassembly of section .text:\n")
            assert sha256(body).hexdigest() == pin, name
            archive.writestr(BOARD + "/" + name, body)
    return buf


def check_gates(alt, gates):
    # The M400 build moves the whole Timer1 routine to a different LTO partition.
    entry = alt.symbols["__vector_17"]
    assert entry in (0x9376, 0xe5ba)
    shift = entry - 0x9376
    for name, pc, count in (
            ("gateEntry", 0x955c, 3),
            ("cmpPreServiceAdmissionGate", 0x9584, 4),
            ("cmpServiceAdmissionGate", 0x95aa, 3),
            ("idleCorrectionAdmissionGate", 0x99ca, 2),
            ("idleCorrectionReturnGate", 0x99d6, 5)):
        pc += shift
        assert gates[name] == hex(pc)
        sequence = ["sei"] + ["nop"] * count + ["cli"]
        assert [alt.code[pc+2*i][:2] for i in range(len(sequence))] == [(2, op) for op in sequence]
        raw = bytes.fromhex("7894" + "0000"*count + "f894")
        assert alt.flash[pc:pc+len(raw)] == raw
    assert gates["gateInstructions"] == [hex(pc + shift) for pc in range(0x955c, 0x9566, 2)]
    # OCIE0A and OCF0A must both still be set at the private E opening.
    checks = [pc + shift for pc in (0x9566, *range(0x956a, 0x9578, 2))]
    assert gates["exclusiveRecheckInstructions"] == [hex(pc) for pc in checks]
    assert [alt.code[pc][1] for pc in checks] == [
        "lds", "sbrs", "rjmp", "sbis", "rjmp", "sei", "nop", "cli"]
    assert gates["normalDispatchSuccessor"] == hex(0x9578 + shift)
    assert alt.flash[0x9566 + shift:0x9578 + shift] == bytes.fromhex("00906e00 01fe 05c0 a99b 03c0 7894 0000 f894")


def sram(img):
    return {name: (pc, img.sizes[name]) for name, pc in img.symbols.items() if 0x800200 <= pc < 0x802200}


def replace_inputs(mod, img, irq, transport, *args):
    if not __debug__:
        raise RuntimeError("The diagnostic requires Python assertions")
    assert img.board == BOARD and sha256(img.flash).hexdigest() == "f0af2b71079e56396db451f54269ce5728561e00f44d92a027beea52dbd5eedb"
    assert irq["17"]["conditionalOwnCpuBudget"]["elfSha256"] == transport["elf_sha256"] == REF_ELF
    assert img.flash[0x292a2:0x292a8] == bytes.fromhex("7894 0000 f894")
    alt = mod.Image(data(), BOARD)
    # SRAM symbols and the entire initialized SRAM image, including pointers,
    # are identical despite relinking different code partitions.
    assert alt.initial == img.initial and sram(alt) == sram(img)
    root = Path(local_root)
    linked = json.loads((root / "irq.json").read_bytes())
    proof = linked["17"]["conditionalOwnCpuBudget"]
    elf = (root / BOARD / "build/Repetier.ino.elf").read_bytes()
    assert proof["elfSha256"] == sha256(elf).hexdigest()
    assert proof["closedConditionalGraph"] and not proof["includesNestedIrqTime"]
    assert proof["bodyUpperCyclesByAssumedMaxGroup"]["1"] == 12925
    paths = proof["pathBudget"]
    assert sha256(json.dumps(paths, sort_keys=True).encode()).hexdigest() == PATH_BUDGET
    before = irq["17"]["conditionalOwnCpuBudget"]["pathBudget"]["landmarks"]
    assert before.keys() == paths["landmarks"].keys()
    for name, sites in paths["landmarks"].items():
        assert [alt.code[int(pc, 16)][:2] for pc in sites] == [img.code[int(pc, 16)][:2] for pc in before[name]], name
    check_gates(alt, linked["17"]["pendingAdvanceGate"])
    # The observer uses only the reference RX/UDRE scalar bounds. Verify
    # their entire relocated ISR bodies before retaining these bounds.
    for vector in ("25", "26"):
        symbol = "__vector_" + vector
        old, new = img.symbols[symbol], alt.symbols[symbol]
        length = img.sizes[symbol]
        assert length == alt.sizes[symbol] > 0
        assert img.flash[old:old+length] == alt.flash[new:new+length]
        assert irq[vector]["ownCpuBodyCycles"] == linked[vector]["ownCpuBodyCycles"]
    gate = linked["17"]["pendingAdvanceGate"]["gateEntry"]
    print("LOCAL DIAGNOSTIC", sha256(alt.flash).hexdigest(), f"entry={gate} openings=3 releaseProof=False", flush=True)
    return (mod, alt, linked, transport, *args)
