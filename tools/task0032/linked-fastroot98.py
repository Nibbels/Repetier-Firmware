#!/usr/bin/env python3
"""Check actual linked upper-only geometry root, not a release/WCET proof."""
import argparse, hashlib, json, math, random, statistics, struct, sys, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"avr-motion-diagnostics"))
from linked_motion import Image, CPU

# Independently recover the historical table by rounding sqrt(k/16)*16384.
TABLE=tuple(round(math.sqrt(1+i/16)*16384) for i in range(49))

def oracle(bits):
    e=bits>>23&255
    m=(bits>>8&65535)|32768
    if e&1: m//=2
    i=(m-16384)//1024
    f=(m>>2)&255
    r=TABLE[i]+(TABLE[i+1]-TABLE[i])*f//256+6
    oe=e//2+63+(e&1)
    if r>=32768:r=16384;oe+=1
    return (oe<<23)|((r&16383)<<9)

def fl(bits):return struct.unpack("<f",struct.pack("<I",bits))[0]

def measure(img,address,bits):
    c=CPU(img)
    c.r[22:26]=struct.pack("<I",bits)
    c.r[2:18]=bytes(range(2,18))
    c.r[28:30]=bytes((0x55,0xaa))
    c.sreg=128
    result=c.run(address,limit=3000)
    assert c.r[1]==0 and c.r[2:18]==bytes(range(2,18)) and c.r[28:30]==bytes((0x55,0xaa))
    assert c.flag(7) and not c.edges
    return result,c.cy,0x21ff-c.minsp

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("sha256");p.add_argument("merge")
    a=p.parse_args()
    digest=lambda b:hashlib.sha256(b).hexdigest()
    assert digest(a.archive.read_bytes())==a.sha256
    rng=random.Random(0x00390098)
    cases=sorted(set((e<<23)|m for e in (1,2,63,64,126,127,128,129,253,254)
        for m in (0,1,255,256,1023,1024,2097151,4194303,4194304,8388606,8388607))
        | {rng.randrange(0x00800000,0x7f800000) for _ in range(512)})
    result=dict(testedMerge=a.merge,archiveSha256=a.sha256,boards={},releaseProof=False,
                scope="finite linked normal-positive roots, actual entry to RET, no nested interrupts")
    with zipfile.ZipFile(a.archive) as z:
        summary=json.loads(z.read("summary.json"))
        assert summary["sha"]==a.merge and not summary["failures"]
        for board,t in summary["targets"].items():
            assert digest(z.read(board+"/build/Repetier.ino.elf"))==t["elf_sha256"]
            img=Image(a.archive,board)
            root,=[n for n in img.symbols if "fastGeometryUpperRoot(" in n and img.sizes[n]]
            table,=[n for n in img.symbols if "roots1024Upper" in n and img.sizes[n]]
            start=img.symbols[table]
            assert img.sizes[table]==98 and start+98<=65536,(board,start)
            assert struct.unpack("<49H",img.flash[start:start+98])==tuple(v+6 for v in TABLE)
            costs=[];stacks=[];max_error=0
            for bits in cases:
                got,cy,stack=measure(img,img.symbols[root],bits)
                assert got==oracle(bits),(board,hex(bits),hex(got),hex(oracle(bits)))
                error=fl(got)/math.sqrt(fl(bits))-1
                assert 0<=error<=0.00036623,(board,hex(bits),error)
                max_error=max(max_error,error);costs.append(cy);stacks.append(stack)
            result["boards"][board]=dict(elfSha256=t["elf_sha256"],root=root,
                rootBytes=img.sizes[root],tableAddress=start,tableBytes=98,
                normalCases=len(cases),numericMismatches=0,
                ownCycles=dict(min=min(costs),median=statistics.median(costs),max=max(costs)),
                maxTestedStackIncludingEntryPc=max(stacks),maxRelativeExcess=max_error)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
