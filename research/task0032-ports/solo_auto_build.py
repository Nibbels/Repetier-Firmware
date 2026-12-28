"""Compare the actual Arduino X44 inputs to solo_tx_dms_zstage, offline.

Python 3.11+. Pass reference and candidate CI ZIPs. Both must come from
trusted builds. The caller separately binds the reference archive, scripts,
assumptions, tool versions and the saved result. No release decision.
"""
from bisect import bisect_right
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
from struct import unpack_from
import sys
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

BOARD = "RF2000-X44"
SKETCH = BOARD + "/build/sketch/"
REPORTS = ("irq-cpu", "compare-tail", "linked-transport", "advance-service")
SCHEMA = "x44-tx-archive-v1"
MEMBERS = ({"summary.json"} | {f"task0032/{name}.json" for name in REPORTS} |
           {BOARD+"/"+name for name in ("verification.json", "symbols.txt", "disassembly.txt",
                                         "build/Repetier.ino.elf", "build/Repetier.ino.hex")})


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def is_source(name):
    return name.startswith(SKETCH) and not name.endswith((".o", ".d", "/"))


@contextmanager
def track_reads(reference_zip):
    """Guard the single-process producer. Cover ZipFile.read and direct opens.

    The member check cannot detect new fields consulted inside JSON. Review
    the projection in reports() whenever changing the upstream checks.
    """
    path = Path(reference_zip).resolve()
    reads = set()
    original = ZipFile.open

    def checked(z, name, mode="r", *args, **kwargs):
        require(z.filename and Path(z.filename).resolve() == path and mode == "r",
                "unexpected ZIP in TX producer")
        key = name.filename if isinstance(name, ZipInfo) else name
        require(key in MEMBERS or is_source(key), "unbound TX input: " + key)
        reads.add(key)
        return original(z, name, mode, *args, **kwargs)

    with patch.object(ZipFile, "open", checked):
        yield reads
    require(reads, "no TX archive inputs observed")


def digest(data):
    return sha256(data).hexdigest()


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def flash_bytes(elf, ihex, target):
    """Match both flash load segments of the AVR ELF against every HEX record."""
    require(elf[:6] == b"\x7fELF\1\1" and unpack_from("<H", elf, 18) == (83,), "AVR ELF")
    offset, = unpack_from("<I", elf, 28)
    stride, count = unpack_from("<HH", elf, 42)
    require((stride, count) == (32, 3), "load headers")
    text, data, bss = [unpack_from("<8I", elf, offset+i*stride) for i in range(count)]
    sizes = target["sections"]
    n, m = sizes[".text"], sizes[".data"]
    require(text == (1, text[1], 0, 0, n, n, 5, 2)
            and data == (1, text[1]+n, 0x800200, n, m, m, 6, 1)
            and bss == (1, data[1]+m, 0x800200+m, 0x800200+m, 0,
                        sizes[".bss"]+sizes[".noinit"], 6, 1), "AVR segments")
    flash = elf[text[1]:text[1]+n+m]
    require(len(flash) == n+m == target["flash_bytes"], "flash size")
    base = pos = 0
    lines = ihex.splitlines()
    require(lines and lines[-1] == b":00000001FF", "HEX end")
    for line in lines[:-1]:
        record = bytes.fromhex(line[1:].decode("ascii"))
        require(line.startswith(b":") and len(record) == record[0]+5
                and sum(record) % 256 == 0, "HEX checksum")
        addr, kind, body = int.from_bytes(record[1:3], "big"), record[3], record[4:-1]
        if kind in (2, 4):
            require(addr == 0 and len(body) == 2, "HEX base")
            base = int.from_bytes(body, "big") << (4 if kind == 2 else 16)
        else:
            require(kind == 0 and base+addr == pos and body == flash[pos:pos+len(body)], "HEX/ELF")
            pos += len(body)
    require(pos == len(flash), "incomplete HEX")
    return flash, text[1]


def listing_body(raw):
    # The first line with content is the objdump input filename. Preserve
    # every byte of the remaining section metadata, source and opcodes.
    match = re.match(rb"\n/tmp/rfx000-p0-[A-Za-z0-9_-]+/RF2000-X44/build/"
                     rb"Repetier\.ino\.elf: +file format elf32-avr\n", raw)
    require(match is not None, "objdump header")
    return raw[match.end():]


def reports(z, sha, elf_hash, raw_listing):
    parts = {}
    for name in REPORTS:
        doc = json.loads(z.read(f"task0032/{name}.json"))
        row = doc.pop("boards")[BOARD]
        revision = doc.pop("testedMerge" if name in ("irq-cpu", "advance-service") else "candidate_sha")
        require(revision == sha, name + " revision")
        if name in ("irq-cpu", "advance-service"):
            # CI hash of the temporary input ZIP before these reports.
            require(re.fullmatch("[0-9a-f]{64}", doc.pop("sha256")), name + " input")
        if name == "irq-cpu":
            require(row["17"]["conditionalOwnCpuBudget"]["elfSha256"] == elf_hash, "IRQ ELF")
        elif name == "advance-service":
            require(row["elfSha256"] == elf_hash, "Advance ELF")
        elif name == "linked-transport":
            require(row["elf_sha256"] == elf_hash, "UART ELF")
            require(row.pop("disassembly_sha256") == digest(raw_listing), "UART listing")
        parts[name] = fingerprint([doc, row])
    return parts


@dataclass
class Build:
    info: dict
    parts: dict
    elf: bytes
    flash: bytes
    offset: int
    text_size: int
    symbols: bytes
    listing: bytes


def inspect(path):
    with Path(path).open("rb") as stream:
        archive_hash = file_digest(stream, "sha256").hexdigest()
        with ZipFile(stream) as z:
            names = z.namelist()
            require(len(names) == len(set(names)), "duplicate ZIP members")
            meta = json.loads(z.read("summary.json"))
            sha = meta.pop("sha")
            require(re.fullmatch("[0-9a-f]{40}", sha) and meta["failures"] == []
                    and meta["build_profile"] == "standard-recovery"
                    and meta["fqbn"] == "arduino:avr:mega:cpu=atmega2560", "CI summary")
            target = meta.pop("targets")[BOARD]

            def read(name):
                return z.read(BOARD + "/" + name)

            verification = read("verification.json")
            require(json.loads(verification) == {"status": "verified", "recovery": True}, "verification")
            elf, ihex = (read("build/Repetier.ino."+ext) for ext in ("elf", "hex"))
            elf_hash = digest(elf)
            require(target["elf_sha256"] == elf_hash, "ELF hash")
            require(target["image_sha256"]["Repetier.ino.hex"] == digest(ihex), "HEX hash")
            require(target.pop("map_sha256") == digest(read("build/firmware.map")), "map hash")
            flash, offset = flash_bytes(elf, ihex, target)
            symbols, raw = read("symbols.txt"), read("disassembly.txt")
            listing = listing_body(raw)
            sources = {k: digest(z.read(k)) for k in names if is_source(k)}
            require(SKETCH+"HAL.cpp" in sources, "sketch")
            parts = reports(z, sha, elf_hash, raw)
            parts.update(summary=fingerprint([meta, target]), verification=digest(verification),
                         sketch=fingerprint(sources), elf=elf_hash, hex=digest(ihex),
                         symbols=digest(symbols), listing=digest(listing))
    info = dict(sha=sha, archiveSha256=archive_hash, inputSha256=fingerprint([SCHEMA, BOARD, parts]),
                elfSha256=elf_hash, flashSha256=digest(flash), sourceFiles=len(sources))
    return Build(info, parts, elf, flash, offset, target["sections"][".text"], symbols, listing)


def firmware_date(build):
    """A diagnostic only. This literal is visible to the host."""
    symbol = re.findall(rb"^([0-9a-f]+) ([0-9a-f]+) [tT] Com::tFirmware$", build.symbols, re.M)
    if len(symbol) != 1:
        return None
    pc, length = (int(s, 16) for s in symbol[0])
    message = build.flash[pc:pc+length]
    hit = re.match(rb"FIRMWARE_NAME:[^\0 ]+ COMPILED:([A-Z][a-z]{2} [ 0-3][0-9] [0-9]{4}) "
                   rb"FIRMWARE_URL:", message)
    if hit and message.endswith(b"\0"):
        return pc+hit.start(1), hit[1].decode("ascii")
    return None


def date_change(a, b):
    old, new = firmware_date(a), firmware_date(b)
    if not old or not new or old[0] != new[0] or old == new or a.offset != b.offset:
        return None
    start = old[0]
    pos = a.offset + start
    if a.elf[:pos] != b.elf[:pos] or a.elf[pos+11:] != b.elf[pos+11:]:
        return None
    return dict(symbol="Com::tFirmware", before=old[1], after=new[1],
                flashOffsets=[hex(i) for i in range(start, start+11) if a.flash[i] != b.flash[i]])


def regions(build):
    """Partition .text by objdump labels, including local labels and padding."""
    first, = re.findall(rb"^([0-9a-f]+) [tT] __ctors_end$", build.symbols, re.M)
    floor = int(first, 16)
    labels = [(int(pc, 16), name.decode()) for pc, name in re.findall(
        rb"^([0-9a-f]{8}) <(.+)>:$", build.listing, re.M) if int(pc, 16) >= floor]
    starts = [p for p, _ in labels]
    require(starts and starts[0] == floor and starts == sorted(set(starts))
            and starts[-1] < build.text_size, "code labels")
    names = [name for _, name in labels]
    require(len(names) == len(set(names)), "ambiguous code labels")
    spans = {name: (p, build.flash[p:end]) for (p, name), end in
             zip(labels, starts[1:]+[build.text_size], strict=True)}
    return spans


def transfers(build, spans):
    # Direct edges only. Table dispatch, fallthrough, data dependencies and
    # interrupt interference still require revalidation on a changed image.
    starts = [p for p, _ in spans.values()]
    names = list(spans)
    edges = defaultdict(set)
    absolute = defaultdict(dict)
    for line in re.finditer(rb"^[ \t]*([a-f0-9]+):\t[a-f0-9 ]+\t(r?(?:call|jmp)|br\w+)"
                            rb"\t[^\n]*?; 0x([a-f0-9]+)", build.listing, re.M):
        pc, op, dest = int(line[1], 16), line[2], int(line[3], 16)
        if starts[0] <= min(pc, dest) and max(pc, dest) < build.text_size:
            owner, target = (names[bisect_right(starts, p)-1] for p in (pc, dest))
            if owner != target:
                edges[target].add(owner)
            if op in (b"call", b"jmp"):
                # ATmega2560 has 17-bit word addresses. Check both raw
                # words independently of the symbolic annotation.
                hi, lo = unpack_from("<HH", build.flash, pc)
                expected = 0x940e if op == b"call" else 0x940c
                require(hi & 0xfffe == expected and 2*((hi & 1)*65536+lo) == dest,
                        f"absolute transfer at {pc:#x}")
                start = spans[owner][0]
                absolute[owner][pc-start] = (op, target, dest-spans[target][0])
    return edges, absolute


def only_targets(left, right, old, new):
    """Same bytes except absolute CALL/JMP operands mapped by label and offset."""
    if not old or old != new or len(left) != len(right):
        return False
    end = 0
    for offset in sorted(old):
        if offset < end or offset+4 > len(left) or left[end:offset] != right[end:offset]:
            return False
        end = offset+4
    return left[end:] == right[end:]


def classify(a, b):
    left, right = regions(a), regions(b)
    changes, counts = {}, Counter()
    for name in sorted(left.keys() | right.keys()):
        old, new = left.get(name), right.get(name)
        if old is None:
            state = "added"
        elif new is None:
            state = "removed"
        elif old[1] != new[1]:
            state = "changed"
        elif old[0] != new[0]:
            state = "moved"
        else:
            state = "same"
        counts[state] += 1
        if state != "same":
            changes[name] = dict(state=state, before=hex(old[0]) if old else None,
                                 after=hex(new[0]) if new else None)
    affected = set(changes)
    mapped = []
    if affected:
        prior, old = transfers(a, left)
        current, new = transfers(b, right)
        mapped = [k for k, row in changes.items() if row["state"] == "changed"
                  and only_targets(left[k][1], right[k][1], old.get(k), new.get(k))]
        pending = list(affected)
        while pending:
            node = pending.pop()
            for graph in (prior, current):
                for caller in graph.get(node, ()):
                    if caller not in affected:
                        affected.add(caller)
                        pending.append(caller)
    return dict(counts=dict(counts), changes=changes, absoluteTargetsOnly=mapped,
                dependentLabels=sorted(affected-changes.keys()),
                affectedEntries=sorted(k for k in affected if k == "main" or k.startswith("__vector_")))


def compare(reference_zip, candidate_zip):
    a, b = inspect(reference_zip), inspect(candidate_zip)
    diff = sorted(k for k in a.parts if a.parts[k] != b.parts[k])
    date = date_change(a, b)
    if not diff:
        state = "same-inputs"
    elif date:
        state = "firmware-date"
    elif a.flash != b.flash:
        state = "changed-image"
    else:
        state = "changed-inputs"
    return dict(schema=SCHEMA, board=BOARD, reference=a.info, candidate=b.info,
                classification=state, changedInputs=diff, firmwareDate=date,
                codeRegions=classify(a, b), reusable=not diff, releaseProof=False)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(compare(*sys.argv[1:]), indent=2))
