#!/usr/bin/env python3
"""Task0032 H3, linked DRV8711 broadcast chip selects.

Run python3 -B tools/task0032-drv-broadcast.py MERGE ZIP_SHA256 ARCHIVE.
Assume the H3 model of CRT, switches, reset, intact returns and AVR ABI,
including IRQ preservation of live registers. Excludes arbitrary aliasing,
other bus users, scheduling, physical timing and any release decision.
"""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from struct import unpack_from
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent / "task0032"))
import h3_control as ctl

CUT = runpy.run_path(str(Path(ctl.__file__).resolve().parents[1] / "task0032-p0-cut.py"))
# The 32-byte loop audited by research/task0032-drv8711-current/linked-optimized-timing.py
# modifies r18:r19 and r25, preserving the saved PORTJ pair and Y.
TX_HASH = "7cc21dcf958451cf47ccc8f9244d01e381618cc370dd517b489b9c5b563edda0"


def recipe(board, tx):
    """Build the exact AVR words from the E1, E0, Z, Y, X pin contract."""
    def immediate(base, reg, value):
        return base | ((reg - 16) << 4) | ((value & 0xf0) << 4) | (value & 15)

    def guard(saved, body):
        # IN saved,SREG / CLI / body / OUT SREG,saved
        return [0xb60f | saved << 4, 0x94f8, *body, 0xbe0f | saved << 4]

    # Save the two address pairs. Neither chip-select run uses Y as a frame.
    words = [0x920f | r << 4 for r in (16, 17, 28, 29)]
    for high in (True, False):
        if not high:
            # Pack the register and value in r25:r24, then CALL the verified TX loop.
            words += [0xe090, 0x2f98, 0x2788, 0x9592, 0x7f90, 0x2b86, 0x2b97,
                      0x940e | tx >> 17, (tx >> 1) & 0xffff]
        for pin, mask in enumerate((0x80, 0x40, 0x10, 0x04, 0x01)):
            if pin == 2 and board != "RF1000":
                # Z select uses SBI/CBI PORTB,6 on the RF2000 family.
                words += guard(25 if high else 24, [0x9a2e if high else 0x982e])
                continue
            body = []
            if pin == 0:
                if high:
                    body += [0xe005, 0xe011]  # LDI r17:r16 = PORTJ (0x105)
                body += [0x01f8]              # MOVW Z,r16
            elif pin == 1 and high:
                body += [0xe0cb, 0xe0d1]      # LDI Y = PORTL (0x10b)
            reg = 25 if high else 24
            operand = reg << 4 | (0 if pin == 0 else 8)  # Z or Y, no increment
            modify = immediate(0x6000, reg, mask) if high else immediate(0x7000, reg, mask ^ 255)
            body += [0x8000 | operand, modify, 0x8200 | operand]  # LD / ORI or ANDI / ST
            words += guard(18 if high else 25, body)
    words += [0, 0] + [0x900f | r << 4 for r in (29, 28, 17, 16)] + [0x9508]
    return tuple(words)


def inspect(z, board, row):
    flash = CUT["flash"](z, board, row)
    exe = z.read(board + "/build/Repetier.ino.elf")
    listing = z.read(board + "/disassembly.txt")
    assert sha256(listing).hexdigest() == row["hashes"]["disassembly.txt"]
    symbols = z.read(board + "/symbols.txt").decode()
    image = ctl.CRT["elf_text"](exe)
    assert flash[:len(image)] == image
    ins, tables, labels = ctl.FG.decode_linked(listing.decode(), board, image)
    cert = ctl.SWITCH["prove_tables"](ins, tables, labels, ctl.FG.target)
    code, out, special = ctl.controls(image, ins, tables, labels)
    crt = ctl.CRT["verify"](board, image, listing.decode(), symbols, ctl.FG)
    reset = ctl.verify_terminal(board, ins, labels, symbols, ctl.FG.target, ctl.COST.__getitem__)
    assert crt == row["crt"] and reset == row["foregroundMask"]["terminalHeaterOffProof"]
    _, pred = ctl.closure(code, out, special, ins, labels, tables, cert, crt, reset)
    functions = [(name, start, size) for name, start, size, kind, _ in CUT["elf_symbols"](exe)
                 if kind & 15 == 2]

    def symbol(key):
        pair, = [(p, n) for name, p, n in functions if name.split(".lto_priv.")[0] == key]
        return pair

    main, length = symbol("main")
    start, size = symbol("_ZN12_GLOBAL__N_117broadcastRegisterENS_8RegisterEj")
    tx, tx_size = symbol("_ZN12_GLOBAL__N_115drv8711TransmitEj")
    expected = recipe(board, tx)
    assert size == len(expected) * 2 and tx_size == 32
    assert {start, tx, main} <= code

    def verify_bytes(data):
        assert unpack_from(f"<{len(expected)}H", data, start) == expected
        assert sha256(data[tx:tx + tx_size]).hexdigest() == TX_HASH

    def entries(edges):
        # Full graph includes fall-throughs, skips, call continuations,
        # switch dispatch, the constructor trampoline and reset handling.
        ctl.interior(edges, start, start + size)
        ctl.interior(edges, tx, tx + tx_size)
        assert len(edges[start]) == 5
        assert all(main <= p < main + length for p in edges[start])
        for entry in (start, tx):
            for p in edges[entry]:
                assert ins[p][1] == "call" and entry != p + 4 and out[p] == {entry, p + 4}
        assert sum(start <= p < start + size for p in edges[tx]) == 1

    verify_bytes(image)
    entries(pred)
    stores = [p for p in range(start, start + size, 2) if p in code and ins[p][1] == "st"]
    assert len(stores) == (10 if board == "RF1000" else 8)
    # Mutate every word, including CALL's second word. Independently
    # introduce incoming edges below the entry or at the first instruction.
    changed = bytearray(image)
    for base, n in ((start, size), (tx, tx_size)):
        for pc in range(base, base + n, 2):
            changed[pc] ^= 1
            ctl.reject(verify_bytes, changed)
            changed[pc] ^= 1
    targets = (start, stores[0], stores[-1], tx, tx + 2)
    for target in targets:
        ctl.reject(entries, {**pred, target: pred[target] | {0}})
    # Preserve the caller count but substitute an unrelated CALL in main.
    other = next(p for p in range(main, main + length, 2)
                 if p in code and ins[p][1] == "call" and p not in pred[start])
    ctl.reject(entries, {**pred, start: pred[start] - {min(pred[start])} | {other}})
    print(board, hex(start), "5 main calls, 10 guarded writes,", len(stores),
          "indirect,", (size + tx_size) // 2 + len(targets) + 1, "mutations rejected")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Python assertions required")
    merge, digest, path = sys.argv[1:]
    assert digest == sha256(Path(path).read_bytes()).hexdigest()
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        a = json.loads(z.read("a73-linked.json"))
        s = json.loads(z.read("summary.json"))
        assert a["merge"] == s["sha"] == merge and not a["archiveFailures"] and not s["failures"]
        assert set(a["boards"]) == set(s["targets"]) == set(ctl.BOARDS)
        print("tested merge", merge, "DRV8711 broadcast only, archived releaseProof", a["releaseProof"])
        for board in ctl.BOARDS:
            inspect(z, board, a["boards"][board])
