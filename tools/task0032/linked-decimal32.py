#!/usr/bin/env python3
"""Measure and differentially check the actual linked signed decimal owner.

No change to the ASCII scanner, strict M206, checksums or binary admission.
The canonical serial-protocol replay separately covers those full paths.
Instruction replay is own CPU time, not an interrupt admission bound.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import runpy
import statistics
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/avr-motion-diagnostics"))
from linked_motion import Image, CPU

BOARDS=("RF1000","RF2000","RF2000v2","RF2000-X44")
MIN,MAX=-(1<<31),(1<<31)-1

def oracle(raw):
    # Arbitrary-precision independent result, no narrow multiply or cutoff.
    m=re.match(rb"[ \t\n\v\f\r]*([+-]?[0-9]+)",raw)
    return max(MIN,min(MAX,int(m[1]))) if m else 0

def inputs():
    old=runpy.run_path(str(ROOT/"tools/task0039-ascii-candidates.py"))["tokens"]()[0]
    old=[s.encode("ascii") for s in old]
    assert len(old)==191
    boundary=set(old)
    for ch in range(1,256):
        b=bytes([ch])
        boundary.update((b,b+b"42",b"12"+b+b"34",b"-"+b+b"42"))
    for v in range(2147483630,2147483661):
        for sign in (b"",b"+",b"-"):
            for tail in (b"",b"X2",b".3",b"9",b"*7"):
                boundary.add(sign+str(v).encode()+tail)
    for length in range(1,96):
        for prefix,tail in ((b"",b"0"),(b"-",b"0"),(b" ",b"1"),
                            (b"+",b"9"),(b"-",b"9"),(b"\t",b""),
                            (b"",b"9")):
            if len(prefix)+length+len(tail)<=95:
                boundary.add(prefix+b"0"*length+tail)
        boundary.add(b"9"*length)
    rng=random.Random(0x00320039)
    for _ in range(1024):
        value=rng.randrange(-(1<<48),1<<48)
        prefix=rng.choice((b"",b" ",b"\t ",b"\v"))
        suffix=rng.choice((b"",b"*32",b"e1",b"X4",b".1",b"\r"))
        boundary.add(prefix+str(value).encode()+suffix)
    assert all(len(s)<=95 and b"\0" not in s for s in boundary)
    return old,sorted(boundary)

def measure(img,address,raw):
    c=CPU(img)
    # Disjoint synthetic receiver bytes below the simulated stack.
    ptr=0x2100
    assert img.addr("__bss_end")<=ptr and ptr+len(raw)+1<0x21c0
    c.mem[ptr:ptr+len(raw)+1]=raw+b"\0"
    c.r[2:18]=bytes(range(2,18))
    c.r[28:30]=bytes((0x55,0xaa))
    c.setpair(24,ptr);c.sreg=0x80
    result=c.run(address,limit=20000)
    result=result-(1<<32) if result&(1<<31) else result
    assert result==oracle(raw),(img.board,raw,result,oracle(raw))
    assert c.r[1]==0 and c.r[2:18]==bytes(range(2,18)) and c.r[28:30]==bytes((0x55,0xaa))
    assert c.flag(7) and not c.edges and c.mem[ptr:ptr+len(raw)+1]==raw+b"\0"
    return c.cy,0x21ff-c.minsp

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("sha256");p.add_argument("merge")
    a=p.parse_args()
    digest=lambda b:hashlib.sha256(b).hexdigest()
    assert digest(a.archive.read_bytes())==a.sha256
    old,cases=inputs()
    report=dict(testedMerge=a.merge,archiveSha256=a.sha256,historicalTokens=len(old),
                distinctCases=len(cases),boards={},releaseProof=False,
                scope="actual linked entry through RET including calls, no caller CALL or interrupts; finite cases, not arbitrary-WCET")
    with zipfile.ZipFile(a.archive) as z:
        summary=json.loads(z.read("summary.json"))
        assert summary["sha"]==a.merge and not summary["failures"]
        for board in BOARDS:
            t=summary["targets"][board];base=board+"/"
            assert digest(z.read(base+"build/Repetier.ino.elf"))==t["elf_sha256"]
            assert digest(z.read(base+"build/Repetier.ino.hex"))==t["image_sha256"]["Repetier.ino.hex"]
            source=z.read(base+"build/sketch/GCodeInput.cpp").decode()
            assert "return parseDecimal32(s);" in source and "strtod(s, &endPtr)" in source
            img=Image(a.archive,board)
            name,=[n for n in img.symbols if "::parseDecimal32(" in n and img.sizes[n]]
            assert not any(n=="strtol" and img.sizes[n] for n in img.symbols)
            address=img.symbols[name]
            rows={s:measure(img,address,s) for s in cases}
            cost=[rows[s][0] for s in old]
            worst=max(rows,key=lambda s:rows[s][0])
            report["boards"][board]=dict(elfSha256=t["elf_sha256"],symbol=name,
                address=hex(address),bodyBytes=img.sizes[name],
                historicalOwnCycles=dict(min=min(cost),median=statistics.median(cost),max=max(cost)),
                maxTestedCycles=rows[worst][0],maxTestedTokenHex=worst.hex(),
                maxTestedStackIncludingEntryPc=max(v[1] for v in rows.values()),
                historicalPerTokenCycles=cost,
                cases=len(rows),numericMismatches=0)
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
