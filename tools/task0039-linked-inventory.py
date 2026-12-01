#!/usr/bin/env python3
"""Actual linked library ownership, direct transfer sites, and clock costs.

Not a whole-firmware WCET tool. Dynamic indirect calls, runtime frequencies,
loop bounds in general library code and global interrupt admission need their
own proofs. This diagnostic refuses unrecognized clock instruction paths.
"""
import argparse
from bisect import bisect_right
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import zipfile

BOARDS=("RF1000","RF2000","RF2000v2","RF2000-X44")
ARCHIVE=re.compile(r"([^/\s]+\.a)\(([^)]+)\)")
EXPLICIT={"strtod","strtol","sqrt","sqrtf","sin","sinf","cos","cosf","lround","lroundf",
          "strcpy_P","strcat_P","memcpy_P","memset","memcpy","memcmp","strlen",
          "eeprom_read_byte","eeprom_update_byte","isspace","strncasecmp_P"}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def map_spans(text):
    pre,live=text.split("Linker script and memory map",1)
    extracted={m.group(0) for m in ARCHIVE.finditer(pre)}
    section=None; spans=[]
    for line in live.splitlines():
        # GNU ld output section at column zero, input sections indented.
        m=re.match(r"^(\.[\w.]+)(?:\s|$)",line)
        if m:section=m[1]
        if section not in (".text",".data",".bss",".noinit",".eeprom"):continue
        m=re.search(r"^\s+(?:(?:\.[\w.$]+|COMMON)\s+)?(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+(\S+\.a\([^)]+\))\s*$",line)
        if not m:continue
        addr,size=int(m[1],16),int(m[2],16)
        if not size:continue
        owner=ARCHIVE.search(m[3]).group(0)
        assert owner in extracted,(owner,section)
        spans.append((addr,addr+size,owner,section))
    spans.sort()
    assert spans and all(a[1]<=b[0] for a,b in zip(spans,spans[1:]))
    return extracted,spans

def listing(text):
    labels={int(m[1],16):m[2] for m in re.finditer(r"^([0-9a-f]+) <(.*)>:$",text,re.M)}
    ins={}
    for line in text.splitlines():
        m=re.match(r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$",line)
        if m:ins[int(m[1],16)]=(len(bytes.fromhex(m[2])),m[3],m[4])
    return labels,ins

def target(arg):
    m=re.search(r";\s*0x([0-9a-f]+)\s*<",arg) or re.match(r"0x([0-9a-f]+)",arg)
    assert m,arg
    return int(m[1],16)

def clock_costs(labels,ins):
    addr={name:a for a,name in labels.items()}
    # Exact acyclic paths for the owned clock on the pinned GCC7 image.
    # No asynchronous interrupts; ATmega2560 has a 3-byte return PC.
    one={"in","out","cli","mov","movw","andi","and","ldi","add","adc","eor","subi","sbci"}
    two={"lds","sts","mul","push","pop","adiw","sbiw"}
    def walk(start,pending,helper=False):
        pc=start;cycles=0;closed=None;masked=None;visited=set()
        while True:
            assert pc not in visited,(labels[start],hex(pc),"loop")
            visited.add(pc)
            w,op,arg=ins[pc]
            nxt=pc+w; bare=arg.split(";")[0].strip()
            if op in one:cost=1
            elif op in two:cost=2
            elif op=="ret":cost=5
            elif op in ("call","rcall"):
                dest=target(arg)
                assert labels[dest] in ("__muluhisi3","__umulhisi3"),labels[dest]
                cost=(5 if op=="call" else 4)+walk(dest,pending,True)[0]
            elif op=="rjmp":cost=2;nxt=target(arg)
            elif op=="sbrc":
                assert not helper and bare=="r25, 0",arg
                if pending:cost=1
                else:cost=1+ins[nxt][0]//2;nxt+=ins[nxt][0]
            elif op=="breq":
                assert not helper and ins[pc-2][1:] == ("and","r23, r23"),(hex(pc),arg)
                cost=1 if pending else 2
                if not pending:nxt=target(arg)
            else:raise AssertionError((labels[start],hex(pc),op,arg))
            cycles+=cost
            if op=="cli":
                assert closed is None;closed=cycles
            if op=="out" and bare.startswith("0x3f,"):
                assert closed is not None;masked=cycles-closed;closed=None
            if op=="ret":
                assert closed is None
                return cycles,masked
            pc=nxt
    result={}
    for name in ("millis","micros"):
        for pending in (False,True):
            cycles,masked=walk(addr[name],pending)
            result[name+("Pending" if pending else "Normal")]=dict(bodyCycles=cycles,
                cliCompletionToSregRestoreCompletionCycles=masked)
    delay=addr["delayMicroseconds"]
    expected=["add","adc","add","adc","sbiw","brne","ret"]
    assert [ins[delay+2*i][1] for i in range(7)]==expected
    assert target(ins[delay+10][2])==delay+8
    for i,oparg in enumerate(("r24, r24","r25, r25","r24, r24","r25, r25","r24, 0x01")):
        assert ins[delay+2*i][2].split(";")[0].strip()==oparg
    calls=[]
    for pc,(w,op,arg) in ins.items():
        if op not in ("call","rcall","jmp","rjmp") or "<delayMicroseconds>" not in arg:continue
        assert target(arg)==delay and op in ("call","rcall"),(hex(pc),op)
        args={}
        for back in (2,4):
            prev=ins[pc-back]
            m=re.match(r"r(24|25), 0x([0-9a-fA-F]+)",prev[2])
            assert prev[1]=="ldi" and m,(hex(pc),prev)
            args[int(m[1])]=int(m[2],16)
        us=args[24]+256*args[25]
        assert 0<us<=16383
        # 4 one-cycle setup instructions, N=4*us loop iterations,
        # SBIW+BRNE=4 cycles except last=3, RET=5 cycles.
        cycles=16*us+8+(5 if op=="call" else 4)
        calls.append(dict(address=hex(pc),microseconds=us,callThroughReturnCycles=cycles))
    assert calls
    result["delayMicroseconds"]=calls
    result["scope"]="own CPU only; interrupted wall-clock duration requires scheduler proof"
    return result

def board(z,b,s):
    p=b+"/"
    def read(name):return z.read(p+name)
    for n,h in {"Repetier.ino.elf":s["elf_sha256"],"firmware.map":s["map_sha256"],**s["image_sha256"]}.items():
        assert digest(read("build/"+n))==h,(b,n)
    extracted,spans=map_spans(read("build/firmware.map").decode())
    assert all(not x.startswith("core.a(") for x in extracted)
    labels,ins=listing(read("disassembly.txt").decode())
    starts=[a[0] for a in spans]
    def owner(pc):
        i=bisect_right(starts,pc)-1
        return spans[i][2] if i>=0 and pc<spans[i][1] else None
    symbols=defaultdict(list)
    for line in read("symbols.txt").decode().splitlines():
        m=re.match(r"^([0-9a-f]+) (?:([0-9a-f]+) )?([TtDdBbRrWw]) (.+)$",line)
        if not m:continue
        addr=int(m[1],16);member=owner(addr)
        if member:symbols[member].append(dict(name=m[4],address=hex(addr),bytes=int(m[2],16) if m[2] else None))
    members={m:dict(flashBytes=0,staticSramBytes=0,eepromBytes=0,symbols=symbols[m],directTransfers=[]) for m in sorted(extracted)}
    for lo,hi,m,section in spans:
        if section in (".text",".data"):members[m]["flashBytes"]+=hi-lo
        if section in (".data",".bss",".noinit"):members[m]["staticSramBytes"]+=hi-lo
        if section==".eeprom":members[m]["eepromBytes"]+=hi-lo
    label_starts=sorted(labels)
    for pc,(w,op,arg) in ins.items():
        if op not in ("call","rcall","jmp","rjmp"):continue
        try:dest=target(arg)
        except AssertionError:continue
        m=owner(dest)
        if not m or owner(pc)==m:continue # intra-member branch, not entry
        i=bisect_right(label_starts,pc)-1
        if i<0:continue
        label=labels.get(dest,hex(dest))
        caller=labels[label_starts[i]]
        cls="library-internal" if owner(pc) else ("explicit-api" if label in EXPLICIT else "compiler-runtime-or-other")
        members[m]["directTransfers"].append(dict(site=hex(pc),caller=caller,target=label,classification=cls))
    totals={}
    for m,r in members.items():
        lib=m.split("(")[0]
        t=totals.setdefault(lib,dict(extractedMembers=0,flashBytes=0,staticSramBytes=0))
        t["extractedMembers"]+=1
        for k in ("flashBytes","staticSramBytes"):t[k]+=r[k]
    return dict(libraries=totals,members=members,clock=clock_costs(labels,ins))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("sha256")
    a=p.parse_args()
    assert digest(a.archive.read_bytes())==a.sha256
    with zipfile.ZipFile(a.archive) as z:
        assert z.testzip() is None
        s=json.loads(z.read("summary.json"))
        assert not s["failures"] and set(s["targets"])==set(BOARDS)
        report=dict(merge=s["sha"],archiveSha256=a.sha256,boards={})
        for b in BOARDS:report["boards"][b]=board(z,b,s["targets"][b])
        print(json.dumps(report,indent=2))
if __name__=="__main__":main()
