#!/usr/bin/env python3
"""Read only exact linked AVR ELF SRAM objects from canonical evidence.

Report allocated .data and .bss and named STT_OBJECT spans; source-level
immutability and actual readers must be checked before relocation to Flash.
Aliases are grouped; overlapping objects and anonymous/padding bytes are not
claimed as savings. No external ELF library or toolchain needed.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")

def inspect(data):
    h = struct.unpack_from("<16sHHIIIIIHHHHHH", data)
    assert h[0][:7] == b"\x7fELF\x01\x01\x01" and h[2] == 83
    shoff = h[6]
    entsize, n, stridx = h[11:14]
    assert entsize == 40
    sections = [struct.unpack_from("<IIIIIIIIII", data, shoff + i * entsize)
                for i in range(n)]
    def contents(s):
        return data[s[4]:s[4] + s[5]]
    def name(strings, pos):
        return strings[pos:strings.index(b"\0", pos)].decode(errors="replace")
    names = [name(contents(sections[stridx]), s[0]) for s in sections]
    sym = sections[names.index(".symtab")]
    assert sym[9] == 16
    strings = contents(sections[sym[6]])
    objects = {}
    for off in range(sym[4], sym[4] + sym[5], sym[9]):
        no, val, size, info, other, ix = struct.unpack_from("<IIIBBH", data, off)
        if info & 15 != 1 or ix >= n or not size or names[ix] not in (".data", ".bss", ".noinit"):
            continue
        sec = sections[ix]
        rel = val - sec[3]
        assert 0 <= rel and rel + size <= sec[5]
        key = (names[ix], val, size)
        row = objects.setdefault(key, {"section": names[ix], "address": hex(val),
                                       "bytes": size, "aliases": []})
        row["aliases"].append(name(strings, no))
        if names[ix] == ".data":
            raw = data[sec[4] + rel:sec[4] + rel + size]
            row["initialHex"] = raw.hex()
    totals = {names[i]: s[5] for i, s in enumerate(sections)
              if names[i] in (".data", ".bss", ".noinit")}
    return dict(elfSha256=hashlib.sha256(data).hexdigest(),
                totals=totals, objects=sorted(objects.values(),
                key=lambda row: (row["section"], -row["bytes"], row["address"])))

def main():
    directory = Path(sys.argv[1])
    expected = sys.argv[2]
    summary = json.loads((directory / "summary.json").read_text())
    assert summary["sha"] == expected, (summary["sha"], expected)
    for board in BOARDS:
        row = inspect((directory / board / "build/Repetier.ino.elf").read_bytes())
        print(board, expected, json.dumps(row["totals"]), row["elfSha256"])
        for obj in row["objects"]:
            if obj["section"] == ".data":
                print(board, json.dumps(obj, sort_keys=True))
        print(board, "BSS_TOP", json.dumps([x for x in row["objects"] if x["section"] != ".data"][:15]))

if __name__ == "__main__":
    main()
