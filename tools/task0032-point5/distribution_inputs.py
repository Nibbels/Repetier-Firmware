#!/usr/bin/env python3
"""Offline distribution inventory for the #2935 and #1371 push archives.

The reviewed inputs are intentionally pinned. A pass verifies the inventory.
It cannot approve redistribution, prove source correspondence for libraries
or replace the independent source and release review.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

SOURCE = "6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880"
CANONICAL = "a7d6488d5dd2bdac00bffd73adefd21d5c228613525b31022f20a1b4dd65d400"
NATIVE = "f883b12283c7a83d2e4e6a93d20972f39a61fa66dd83712382adb342f207e184"
BOOT = "081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b"
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")

# Upstream SHA256 references, distinct from the installed package hashes.
# avrdudes/avr-libc 8c0baff524181d8a8a57889b352d2d326a1a08bb include/
# (version.h.in with configure.ac 2.0.0, 20000, 20150208 via include/avr/Makefile.am).
# gcc-mirror/gcc 6184085fc664265dc78fd1ad4204c0cbef202628 gcc/ginclude/
# (stdint-wrap.h is installed as stdint.h per gcc/Makefile.in).
UPSTREAM = {
    "avr/include/avr/common.h": "a5c449e9388f19e70eb261391673ac207dea51c9dde336b1253fa1ecf8519a89",
    "avr/include/avr/eeprom.h": "1fa69b38e4ed6436219607602f585c2647a498cb8e1cdc46eedadc22c56de67d",
    "avr/include/avr/fuse.h": "5050c2b9991f064e464c0a5a6632474efde3686fe62d4da50ddd352808595fc9",
    "avr/include/avr/interrupt.h": "9627582846252bf42efd6eb4d1ea6d03ae125b021b6ea630a2f08ebf0a0bf041",
    "avr/include/avr/io.h": "608d52d155b5c23453e8d16a178afce49be5d70fd2d8b62e1336dcc81886d901",
    "avr/include/avr/iom2560.h": "4ced75b08b6172b903d09bddd2d9bbb4fd3a291e429923a54322f10cb7679059",
    "avr/include/avr/iomxx0_1.h": "1b5bbcc4956c040916836476e569ce8d90e3273c0fbf9ec3f61bb952129541e0",
    "avr/include/avr/lock.h": "25d50151b6d307018be0cf6307f586a14aea07885f14cafae6d6434b62075c79",
    "avr/include/avr/pgmspace.h": "efbcaa52d695bf38d32516d8e681f94f1b1aeed0982e763d76e6c40fa0d58001",
    "avr/include/avr/portpins.h": "fe68db55c60eff33f91b86bcad41f7c8a181d27c36300d737ddf958125eec5b9",
    "avr/include/avr/sfr_defs.h": "045310c428bf77517300487e9434ecedd4f98f7c879f6c6ae364e6012c5d77f5",
    "avr/include/avr/version.h": "9fdff81acdbb6a5af3598fdc4f23f55f2439e7ab677c26acbfcc8051ea207368",
    "avr/include/avr/wdt.h": "8e8f86e348b0f98f1a694a8967ccb7abdd3ba1bce839995da3cf0e9f99922299",
    "avr/include/inttypes.h": "586b6b2a09017f5608c1b78367c04b498aa6fb6a58684368f413d83443a2fcef",
    "avr/include/math.h": "145af47055f005ff3ceaba26f2ed3d80057867ee3edc356edde5e9f460bb3db2",
    "avr/include/stdint.h": "495d8aa0957d03e7a4c32781f372b812db43fc7b5b29b20e515c324f5fa2df36",
    "avr/include/stdlib.h": "9946ada088a3471b476311febf316c741b1fe75e45eac3c5fb7e72096378b660",
    "avr/include/string.h": "809da1818cbc92ee20946ccb352e2715e66125219261d9139d3ebcb0e49d6a06",
    "avr/include/util/atomic.h": "7f8086185f093aaeef001a6cfca47bf229c0961a683072bd5dd82caaee8313e9",
    "avr/include/util/delay_basic.h": "789bc57aefb5162bc3cd59b8b41f7b9ff211ea375e0624b0714be00230d6c962",
    "avr/include/util/twi.h": "541dbad4c17019c6a824a57655073abd1021210d291ad1219121b8f3b1596cbb",
    "lib/gcc/avr/7.3.0/include/float.h": "a4a7abc2ae5164a888f0842b35fd8fbcb65d278baa8adb218637d45a632f387c",
    "lib/gcc/avr/7.3.0/include/stddef.h": "1ec68deac2c5c0f846949de67d8266c02964132fa216165ea2ec4e70c8fcb930",
    "lib/gcc/avr/7.3.0/include/stdint.h": "86a7914ab7d6a18465a6fb9a7b54f945cad604fdbf3ca0d10e4e0254e0037911",
}
DIFFERENT = {"avr/include/" + p for p in (
    "avr/io.h", "avr/iom2560.h", "avr/iomxx0_1.h", "avr/eeprom.h",
    "avr/pgmspace.h", "avr/wdt.h", "stdlib.h")}


def digest(raw):
    return sha256(raw).hexdigest()


def segments(raw):
    """Decode the exact Intel HEX record types in these archives, no overlaps."""
    base, result, ended = 0, [], False
    for line in raw.splitlines():
        assert not ended and line.startswith(b":")
        rec = bytes.fromhex(line[1:].decode("ascii"))
        assert len(rec) >= 5 and rec[0] + 5 == len(rec) and sum(rec) % 256 == 0
        offset, kind, data = int.from_bytes(rec[1:3], "big"), rec[3], rec[4:-1]
        if kind == 0:
            addr = base + offset
            assert data and addr + len(data) <= 0x40000
            if result:
                end = result[-1][0] + len(result[-1][1])
                assert addr >= end
                if addr == end:
                    result[-1][1].extend(data)
                    continue
            result.append((addr, bytearray(data)))
        elif kind in (2, 4):
            assert not offset and len(data) == 2
            base = int.from_bytes(data, "big") << (4 if kind == 2 else 16)
        elif kind == 3:
            assert not offset and data == bytes.fromhex("3000e000")
        else:
            assert kind == 1 and not offset and not data
            ended = True
    assert ended and result
    return result


def library_members(z, summary, board, inventory):
    target = summary["targets"][board]
    prefix = board + "/build/"
    link = z.read(prefix + "firmware.map")
    assert digest(link) == target["map_sha256"]
    assert digest(z.read(prefix + "Repetier.ino.elf")) == target["elf_sha256"]
    for name, value in target["image_sha256"].items():
        assert digest(z.read(prefix + name)) == value
    pre, live = link.decode().split("Linker script and memory map", 1)
    assert "crtatmega2560.o" in live
    extracted = set(re.findall(r"([^/\s]+\.a\([^)]+\))", pre))
    members = inventory["boards"][board]["members"]
    assert extracted == set(members)
    assert all(m["flashBytes"] or m["staticSramBytes"] for m in members.values())
    assert {m.split("(")[0] for m in members} == {
        "libgcc.a", "libm.a", "libc.a", "libatmega2560.a"}
    assert b"notice and this notice are preserved." in z.read(board + "/avr6-recovery.x")
    return {k: (v["flashBytes"], v["staticSramBytes"]) for k, v in members.items()}


def application_inputs(canonical, audit, board, sources):
    headers = {}
    for path, want in audit["dependencies"].items():
        if "/avr-toolchain/" in path:
            headers[path.split("/avr-toolchain/")[1]] = want
            continue
        name = path.split("/Repetier/")[1]
        first, source = canonical.read(board + "/build/sketch/" + name).split(b"\n", 1)
        assert first.decode() == f'#line 1 "{path}"' and digest(source) == want, name
        assert sources.setdefault(name, source) == source
    assert len(audit["objects"]) == 51 and len(audit["dependencies"]) == 196 + 24
    assert headers.keys() == UPSTREAM.keys()
    assert {h for h in headers if headers[h] != UPSTREAM[h]} == DIFFERENT
    return headers


def review(canonical, native):
    summaries, inventories = [], []
    for z, kind in ((canonical, "canonical"), (native, "native")):
        assert len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None
        summary = json.loads(z.read("summary.json"))
        inventory = json.loads(native.read(kind + "-library-inventory.json"))
        assert summary["sha"] == inventory["merge"] == SOURCE and not summary["failures"]
        assert set(summary["targets"]) == set(inventory["boards"]) == set(BOARDS)
        summaries.append(summary)
        inventories.append(inventory)
    assert not summaries[1]["toolchain_license_notice_sha256"]
    assert inventories[0]["archiveSha256"] == CANONICAL
    # Native inventory's digest names the intermediate pair ZIP, not the
    # enclosing final artifact. Reconcile members with the final maps above.
    boot_hex = native.read("replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex")
    assert digest(boot_hex) == summaries[1]["bootloader_fixture_sha256"] == BOOT
    (start, boot), = segments(boot_hex)
    assert start == 0x3e000 and len(boot) == 7454
    sources, links = {}, {}
    for board in BOARDS:
        prefix = board + "/build/"
        path = prefix + "Repetier.ino"
        assert canonical.read(prefix + "core/core.a").startswith(b"!<arch>\n")
        assert b"SPDX-License-Identifier: GPL-3.0-or-later" in canonical.read(prefix + "sketch/Repetier.ino.cpp")
        raw = native.read(board + "/native-input-audit.json")
        assert digest(raw) == summaries[1]["targets"][board]["native_input_audit_sha256"]
        audit = json.loads(raw)
        assert not audit["arduino_core_input"]
        headers = application_inputs(canonical, audit, board, sources)
        for i, z in enumerate((canonical, native)):
            members = library_members(z, summaries[i], board, inventories[i])
            assert links.setdefault(board, members) == members
            (origin, app), = segments(z.read(path + ".hex"))
            assert origin == 0 and len(app) == summaries[i]["targets"][board]["flash_bytes"] < start
            if z is canonical:
                assert segments(z.read(path + ".with_bootloader.hex")) == [(0, app), (start, boot)]
                assert z.read(path + ".with_bootloader.bin") == app.ljust(start, b"\xff") + boot
        print(board, len(members), "members, archive flash/SRAM", tuple(map(sum, zip(*members.values()))))
    assert len(links["RF1000"]) == 75 and links["RF1000"] == links["RF2000-X44"]
    assert links["RF2000"] == links["RF2000v2"] == {
        k: v for k, v in links["RF1000"].items() if k != "libc.a(memset.o)"}
    assert len(sources) == 197
    gpl = {p for p, s in sources.items() if b"GNU General Public License" in s and
           b"version 3 of the License" in s and b"(at your option) any later version" in s}
    spdx = {p for p, s in sources.items() if b"SPDX-License-Identifier: GPL-3.0-or-later" in s}
    assert len(gpl) == 59 and spdx == {"FastRoot98.h", "PhysicalEClock.h"} and not gpl & spdx
    wiring = {p for p, s in sources.items() if b"GNU Lesser General Public" in s}
    assert wiring == {"HAL.h", "UsbSerial.cpp"} and wiring <= gpl
    for p in wiring:
        assert b"Nicholas Zambetti" in sources[p] and b"version 2.1" in sources[p]
    print("Source files", len(sources), "GPL markers", len(gpl | spdx), "Wiring", sorted(wiring))
    print("Upstream header matches", len(headers) - len(DIFFERENT), "/", len(headers))
    print("Vendor header review required", sorted(DIFFERENT))
    print("Inventory verified. Distribution approval remains open.")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("Use Python 3 without -O: distribution_inputs.py canonical.zip native.zip")
    c, n = map(Path, sys.argv[1:])
    assert digest(c.read_bytes()) == CANONICAL and digest(n.read_bytes()) == NATIVE
    with ZipFile(c) as first, ZipFile(n) as second:
        review(first, second)

