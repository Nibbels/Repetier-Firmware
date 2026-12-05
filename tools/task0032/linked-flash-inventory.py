#!/usr/bin/env python3
"""Archive-pinned Flash inventory; no AVR compiler or third-party ELF parser.

Distinct symbol-address/size spans of initialized ELF32 AVR objects are
reported with content and aliases. Text-like classification is deliberately
conservative: unlabelled/merged literals, custom LCD glyph bytes and embedded
text in tables are not inferred from arbitrary instruction bytes.
Sizing-probe maps provide real pre-padding usage even when CLI rejects a
candidate. Never interpret a failed sizing image as a recovery image.
"""
import argparse
import collections
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path

BOARDS=("RF1000","RF2000","RF2000v2","RF2000-X44")

def initialized_objects(data):
    h=struct.unpack_from("<16sHHIIIIIHHHHHH",data)
    assert h[0][:7]==b"\x7fELF\x01\x01\x01" and h[2]==83, "expected AVR ELF32 LE"
    shoff=h[6]
    entsize,n,stridx=h[11:14]
    assert entsize==40
    sections=[struct.unpack_from("<IIIIIIIIII",data,shoff+i*entsize) for i in range(n)]
    def section(s): return data[s[4]:s[4]+s[5]]
    def name(st,pos): return st[pos:st.index(b"\0",pos)].decode(errors="replace")
    names=[name(section(sections[stridx]),s[0]) for s in sections]
    sym=sections[names.index(".symtab")]
    assert sym[9]==16
    st=section(sections[sym[6]])
    objects={}
    for off in range(sym[4],sym[4]+sym[5],sym[9]):
        no,val,size,info,other,ix=struct.unpack_from("<IIIBBH",data,off)
        if info&15!=1 or ix>=n or not size or names[ix] not in (".text",".data"):
            continue
        sec=sections[ix];rel=val-sec[3]
        assert 0<=rel and rel+size<=sec[5]
        raw=data[sec[4]+rel:sec[4]+rel+size]
        key=(names[ix],val,size)
        if key not in objects:objects[key]=dict(raw=raw,aliases=[])
        objects[key]["aliases"].append(name(st,no))
    return objects

def inventory(data):
    rows=[];other=[];duplicates=collections.defaultdict(list)
    for (sec,addr,size),obj in sorted(initialized_objects(data).items()):
        raw=obj["raw"]
        row=dict(section=sec,address=hex(addr),bytes=size,aliases=sorted(obj["aliases"]),
                 sha256=hashlib.sha256(raw).hexdigest())
        if raw[-1]==0 and all(32<=v<127 or v in (0,9,10,13) for v in raw) and any(65<=v<=122 for v in raw):
            row["text"]=raw.decode("ascii")
            duplicates[raw].append(row)
            rows.append(row)
        else:
            other.append(row)
    # For exact equal data count only nonoverlapping physical spans. Alias
    # symbols are already folded; overlapping suffix objects are not savings.
    groups=[]
    for raw,items in duplicates.items():
        by_address=sorted(items,key=lambda x:(x["section"],int(x["address"],16)))
        independent=[];end={}
        for item in by_address:
            start=int(item["address"],16);sec=item["section"]
            if start>=end.get(sec,0):
                independent.append(item);end[sec]=start+item["bytes"]
        if len(independent)>1:
            groups.append(dict(text=raw.decode("ascii"),copies=independent,
                               theoreticalBytes=(len(independent)-1)*len(raw)))
    return dict(elfSha256=hashlib.sha256(data).hexdigest(),textObjects=rows,
                otherInitializedObjects=other,
                textObjectBytes=sum(x["bytes"] for x in rows),
                exactDuplicateGroups=groups,
                theoreticalDuplicateBytes=sum(x["theoreticalBytes"] for x in groups),
                limitation="symbol spans, not all anonymous literals or guaranteed reclaimable bytes")

def sizing_maps(z,board):
    rows=[]
    for n in z.namelist():
        if not n.startswith("layout-evidence/") or "/"+board+"-layout-probe" not in n or not n.endswith("/firmware.map"):
            continue
        m=z.read(n).decode()
        sizes={}
        for sec in (".text",".data",".bss"):
            found=re.search(r"^"+re.escape(sec)+r"\s+0x[0-9a-f]+\s+(0x[0-9a-f]+)",m,re.M)
            if found:sizes[sec]=int(found[1],16)
        if ".text" in sizes and ".data" in sizes:
            log=z.read(n.rsplit("/",1)[0]+"/compile.txt").decode()
            use=re.search(r"Sketch uses (\d+) bytes .*Maximum is (\d+) bytes",log)
            row=dict(path=n,sections=sizes,probeFlash=sizes[".text"]+sizes[".data"],
                     cliUsage=None if not use else int(use[1]),bootBoundary=0x3e000)
            if use:assert row["probeFlash"]==int(use[1]) and int(use[2])==0x3e000
            rows.append(row)
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    digest=hashlib.sha256(a.archive.read_bytes()).hexdigest();assert digest==a.sha256
    result=dict(sha256=digest,boards={})
    with zipfile.ZipFile(a.archive) as z:
        assert z.testzip() is None
        summary=json.loads(z.read("summary.json"));result["testedMerge"]=summary["sha"]
        for board in BOARDS:
            row=dict(sizingMaps=sizing_maps(z,board))
            if board in summary["targets"]:
                t=summary["targets"][board];row["flash"]=t["flash_bytes"]
                row["recoveryLayout"]=t.get("recovery_layout_retry")
                row.update(inventory(z.read(board+"/build/Repetier.ino.elf")))
            result["boards"][board]=row
    a.out.write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":main()
