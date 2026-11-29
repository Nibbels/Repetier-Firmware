#!/usr/bin/env python3
"""Verify the reviewed UART wake contract and derive finite-window IRQ counts.

This certifies direct linked wake/disarm patterns and source ownership,
conditional on valid C++/ABI accesses, one sequential foreground publisher,
no runtime reinitialization, and intact nominal UART clocks. It is not a
machine-level arbitrary indirect-store alias or loss-free service proof.
"""
import argparse
import bisect
import hashlib
import json
from pathlib import Path
import re
import zipfile
from tx_wake_model import replay

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")


def wire_envelope(window):
    assert type(window) is int and window > 0
    # 640 clocks per contiguous 8N1 frame. Allow three events initially
    # (RX FIFO + shift register / TX double buffer + arbitrary phase),
    # and one left-boundary overlapping invocation.
    n = window // 640 + 4
    return {"rx": n, "tx": n, "empty": n+1}


def audit(z, board):
    prefix = board+"/build/sketch/"
    source = z.read(prefix+"UsbSerial.cpp").decode()
    for anchor in ("UCSR0B = 0;", "UBRR0L = 3;",
                   "UCSR0C = _BV(UCSZ01) | _BV(UCSZ00);",
                   "UCSR0B = _BV(RXEN0) | _BV(TXEN0) | _BV(RXCIE0);",
                   "const uint8_t mask = UCSR0B;",
                   "if (!(mask & _BV(UDRIE0)) && tail != publishedHead)",
                   "UCSR0B = mask | _BV(UDRIE0);",
                   "UCSR0B &= ~_BV(UDRIE0);"):
        assert source.count(anchor)==1,(board,anchor)
    assert source.count("armTransmit(tx_.tail, next);")==2
    assert source.count("armTransmit(tx_.tail, head);")==1
    assert source.count("UCSR0B")==5
    for name in z.namelist():
        if name.startswith(prefix) and name.endswith((".h",".cpp",".ino")) and name!=prefix+"UsbSerial.cpp":
            assert not re.search(r"\b(?:UCSR0B|UDRIE0)\b",z.read(name).decode()),name
    dump=z.read(board+"/disassembly.txt").decode()
    labels=sorted((int(m[1],16),m[2]) for m in re.finditer(r"^([0-9a-f]+) <(.*)>:$",dump,re.M))
    ins={}
    for line in dump.splitlines():
        m=re.match(r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$",line)
        if m:
            ins[int(m[1],16)]=(len(bytes.fromhex(m[2])),m[3],m[4])
    def args(pc):
        return tuple(v.strip().lower() for v in ins[pc][2].split(";")[0].split(","))
    addresses=[a for a,n in labels]
    def owner(pc):
        return labels[bisect.bisect_right(addresses,pc)-1][1]
    def target(pc):
        m=re.search(r";\s*0x([0-9a-f]+)\s*<",ins[pc][2])
        assert m,ins[pc]
        return int(m[1],16)
    def seq_before(pc,count):
        pcs=sorted(ins)
        i=pcs.index(pc)
        out=pcs[i-count+1:i+1]
        assert len(out)==count and all(x+ins[x][0]==y for x,y in zip(out,out[1:]))
        return out
    writers=[pc for pc,(_,op,_) in ins.items() if op=="sts" and int(args(pc)[0],0)==0xc1]
    result=[]
    for pc in writers:
        name=owner(pc)
        if name.startswith("UsbSerial::"):
            q=seq_before(pc,8)
            assert [ins[x][1] for x in q]==["lds","sbrc","rjmp","lds","cp","breq","ori","sts"]
            reg=args(q[0])[0]
            assert int(args(q[0])[1],0)==0xc1 and args(q[1])==(reg,"5")
            assert args(q[6])==(reg,"0x20") and args(pc)==("0x00c1",reg)
            assert args(q[4])[1]==args(q[3])[0]
            tail=int(args(q[3])[1],0)
            assert "UsbSerial::tx_+0x41" in ins[q[3]][2]
            after=pc+ins[pc][0]
            if ins[after][1]=="rjmp":
                after=target(after)
            assert target(q[2])==target(q[5])==after
            assert owner(after)==name
            # Head publication in the same straight-line function prefix.
            publications=[a for a in ins if a<q[0] and owner(a)==name
                          and ins[a][1]=="sts" and int(args(a)[0],0)==tail-1]
            assert len(publications)==1 and args(publications[0])[1]==args(q[4])[0]
            result.append(dict(owner=name,site=hex(pc),headPublication=hex(publications[0]),kind="conditionalWake"))
        elif name=="__vector_26":
            q=seq_before(pc,3)
            assert [ins[x][1] for x in q]==["lds","andi","sts"]
            reg=args(q[0])[0]
            assert int(args(q[0])[1],0)==0xc1 and args(q[1])==(reg,"0xdf") and args(pc)[1]==reg
            result.append(dict(owner=name,site=hex(pc),kind="disarm"))
        else:
            assert name=="main" and args(pc)[1]=="r1",(board,name,hex(pc))
            result.append(dict(owner=name,site=hex(pc),kind="coldInitialization"))
    assert [x["kind"] for x in result].count("conditionalWake")==2
    assert [x["kind"] for x in result].count("disarm")==1
    assert [x["kind"] for x in result].count("coldInitialization")==1
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--archive-sha256",required=True)
    p.add_argument("--irq-report",type=Path,required=True)
    p.add_argument("--tested-merge",required=True)
    p.add_argument("--window-cycles",type=int,default=160000)
    a=p.parse_args()
    assert hashlib.sha256(a.archive.read_bytes()).hexdigest()==a.archive_sha256
    irq=json.loads(a.irq_report.read_text())
    assert irq["sha256"]==a.archive_sha256 and irq["testedMerge"]==a.tested_merge
    assert replay(63,"wake")== (635,4854,1)
    counts=wire_envelope(a.window_cycles)
    result=dict(testedMerge=a.tested_merge,archiveSha256=a.archive_sha256,
                windowCycles=a.window_cycles,conditionalCounts=counts,boards={},
                releaseProof=False,lossFreeProof=False)
    with zipfile.ZipFile(a.archive) as z:
        assert json.loads(z.read("summary.json"))["sha"]==a.tested_merge
        for board in BOARDS:
            owners=audit(z,board)
            rows=irq["boards"][board]
            assert all(not rows[v]["interruptOpenSites"] and not rows[v]["unresolvedOwnCpuCycles"] for v in ("25","26"))
            costs=dict(rx=rows["25"]["ownCpuBodyCycles"]+10,
                       tx=rows["26"]["txEventBodyCycles"]["byteDelivered"]+10,
                       empty=rows["26"]["txEventBodyCycles"]["emptyRing"]+10)
            result["boards"][board]=dict(writers=owners,costs=costs,
                conditionalOwnCycles=sum(counts[k]*costs[k] for k in costs),
                elfSha256=hashlib.sha256(z.read(board+"/build/Repetier.ino.elf")).hexdigest())
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
