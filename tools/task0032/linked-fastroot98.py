#!/usr/bin/env python3
"""Check linked geometry roots in declared finite scopes, not release/WCET."""
import argparse, hashlib, json, math, random, statistics, struct, sys, zipfile
from fractions import Fraction
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"avr-motion-diagnostics"))
from linked_motion import Image, CPU
from linked_exact_floor import check_exact_floor
from linked_period_hint import check_period_hint
from g1_helper_profile import authenticate_image

# Independently recover the historical table by flooring sqrt(k/16)*16384.
TABLE=tuple(math.isqrt((16+i)<<24) for i in range(49))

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

def check_low_count_geometry_sqrt(img):
    """One libc sqrt input needed by the declared one-step X G1 workload.

    Its mathematical rounded result is established by exact midpoint squares,
    independently of the AVR output. The G1 scope separately proves that its
    calibration and earlier queue-count argument select this input/branch.
    The existing 622 upper-root cases and their path contracts are unchanged.
    """
    argument, expected = 0x3834a2c7, 0x3bd70a95
    exact = lambda raw: Fraction.from_float(fl(raw))
    lower = ((exact(expected-1)+exact(expected))/2)**2
    upper = ((exact(expected)+exact(expected+1))/2)**2
    assert lower < exact(argument) < upper
    address = img.symbols['sqrt']
    assert img.symbols['sqrtf'] == address
    size = img.sizes['sqrt']
    assert size > 0
    geometry, = [name for name in img.symbols
                 if name.startswith('PrintLine::setSegmentGeometry(')]
    start, geometry_size = img.symbols[geometry], img.sizes[geometry]
    calls = [pc for pc, (_, op, args, _) in img.code.items()
             if start <= pc < start+geometry_size
             and op == 'call' and int(args[0], 0) == address]
    assert len(calls) == 1
    call_bytes = bytes(img.flash[calls[0]:calls[0]+4])
    first, second = struct.unpack('<HH', call_bytes)
    assert first & 0xfe0e == 0x940e
    target = 2*(((first & 0x1f0) << 13) | ((first & 1) << 16) | second)
    assert target == address
    actual, cycles, stack = measure(img, address, argument)
    assert actual == expected, (hex(argument), hex(actual), hex(expected))
    return dict(argumentBits=hex(argument), expectedBits=hex(expected),
        actualBits=hex(actual), strictSquaredMidpoint=True,
        midpointSquaredBounds=dict(lower=str(lower), argument=str(exact(argument)), upper=str(upper)),
        sqrtSymbol='sqrt', sqrtAddress=hex(address), sqrtfAliasSameAddress=True,
        sqrtFunctionBytes=size,
        sqrtFunctionSha256=hashlib.sha256(bytes(img.flash[address:address+size])).hexdigest(),
        geometrySymbol=geometry, geometryAddress=hex(start), geometryCallAddress=hex(calls[0]),
        geometryCallBytes=call_bytes.hex(),
        abiInputRegisters='r22:r25 binary32 little endian', ownCycles=cycles,
        stackIncludingEntryPc=stack, abiChecksPassed=True, releaseProof=False)

def verify_frame_allocation():
    # A true nested CALL, then RCALL .+0 with real frame bytes discarded
    # by POPs, then both genuine RETs. The latter must not be hidden by
    # the zero-displacement call's physical stack operation.
    from types import SimpleNamespace
    def ins(n,op,*args):return (n,op,args,"")
    img=SimpleNamespace(initial=bytearray(0x2200),labels={},step_pins={},code={
        0x100:ins(4,"call","0x200"),0x104:ins(2,"ret"),
        0x200:ins(2,"rcall",".+0"),0x202:ins(2,"pop","r18"),
        0x204:ins(2,"pop","r19"),0x206:ins(2,"pop","r20"),
        0x208:ins(2,"ret")})
    c=CPU(img);c.run(0x100)
    assert c.r[18:21]==bytes((0,1,1)) # word address 0x101
    assert c.cy==25 and 0x21ff-c.minsp==9 and not c.return_stack
    return dict(cycles=c.cy,stackIncludingEntryPc=9)

def normal_path_costs(img,start,size):
    # Audited GCC7.3.0 shape in #1658. Fail closed if branch placement
    # or the positive-normal gate changes; do not silently reuse the
    # result after compiler changes. All explored paths are acyclic.
    expected={
        0x4:("rcall",(".+0",)),
        0x1a:("sbrc",("r18","7")),0x1c:("rjmp",(".+20",)),
        0x2c:("breq",(".+4",)),0x30:("brne",(".+26",)),
        0x4a:("ret",()),0x5a:("sbrs",("r18","0")),
        0x5c:("rjmp",(".+4",)),0xb2:("sbrc",("r19","7")),
        0xb4:("rjmp",(".+44",)),0xe0:("rjmp",(".-164",)),
        0xe8:("rjmp",(".-50",))}
    assert size==234
    code={a-start:(n,op,args) for a,(n,op,args,_) in img.code.items()
          if start<=a<start+size}
    assert sum(n for n,_,_ in code.values())==size
    flow={a:(op,args) for a,(_,op,args) in code.items()
          if op.startswith(("br","sbr")) or op in
          ("call","rcall","icall","eicall","jmp","rjmp","ijmp","eijmp","ret","reti","cpse","sbic","sbis")}
    assert flow.pop(0x3a)[0]=="call" and flow==expected,flow
    # The sign bit is original b[3]; reconstruct exponent from b[3:2].
    # OR sets Z from e, then CPI 255 selects the exceptional CALL.
    guard=(("mov",("r25","r18")),("add",("r25","r25")),
           ("mov",("r18","r24")),("adc",("r18","r18")),
           ("eor",("r18","r18")),("adc",("r18","r18")),
           ("or",("r18","r25")))
    assert tuple(code[a][1:] for a in range(0x1e,0x2c,2))==guard
    assert code[0x2e][1:]==("cpi",("r18","0xFF"))
    # Odd exponent halves m: index <=15, hence even the upper end of
    # its table interval plus the bias cannot require normalization.
    assert TABLE[16]+6<32768
    result={}
    for parity,normalize in ((0,0),(0,1),(1,0)):
        pc=0;cycles=0;stack=peak=3;seen=set()
        while True:
            assert pc in code and pc not in seen,(pc,seen)
            seen.add(pc)
            address=pc
            n,op,args=code[pc];pc+=n;cycles+=1
            if op=="rcall":
                assert args==(".+0",);cycles+=3;stack+=3
            elif op=="push":cycles+=1;stack+=1
            elif op=="pop":cycles+=1;stack-=1
            elif op=="ret":
                cycles+=4;stack-=3;assert stack==0;break
            elif op=="lpm":cycles+=2
            elif op in ("ldd","std","mul"):cycles+=1
            elif op in ("sbrc","sbrs"):
                skip={0x1a:True,0x5a:bool(parity),0xb2:not normalize}[address]
                if skip:cycles+=code[pc][0]//2;pc+=code[pc][0]
            elif op in ("breq","brne"):
                if address==0x30:cycles+=1;pc+=int(args[0][1:])
                else:assert address==0x2c
            elif op=="rjmp":cycles+=1;pc+=int(args[0][1:])
            else:
                assert op in ("in","mov","movw","add","adc","eor","or","ori","cpi",
                    "ldi","andi","lsr","ror","subi","sbci","sub","asr","sbc","neg","bst","bld"),(address,op)
            assert stack>=3
            peak=max(peak,stack)
        result[(parity,normalize)]=(cycles,peak)
    return result

def path_key(bits):
    parity=(bits>>23)&1
    m=(bits>>8&65535)|32768
    if parity:m//=2
    i=(m-16384)//1024
    f=(m>>2)&255
    return parity,int(TABLE[i]+(TABLE[i+1]-TABLE[i])*f//256+6>=32768)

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
                lowCountGeometrySqrtWitnessSourceSha256=digest(Path(__file__).read_bytes()),
                frameAllocationRegression=verify_frame_allocation(),
                scope="finite upper-root cases/audited paths and one low-count libc sqrt input, entry to RET, no nested interrupts")
    with zipfile.ZipFile(a.archive) as z:
        summary=json.loads(z.read("summary.json"))
        assert summary["sha"]==a.merge and not summary["failures"]
        for board,t in summary["targets"].items():
            assert digest(z.read(board+"/build/Repetier.ino.elf"))==t["elf_sha256"]
            img=Image(a.archive,board)
            # The archive view avoids a redundant extraction while retaining
            # the shared ELF-text/HEX/disassembly authentication contract.
            authentication=authenticate_image(a.archive,board,img,summary,zipfile.Path(z))
            authentication.pop('dwarfLayouts')  # This arithmetic ABI probe does not inspect DWARF.
            root,=[n for n in img.symbols if "fastGeometryUpperRoot(" in n and img.sizes[n]]
            table,=[n for n in img.symbols if "roots1024Upper" in n and img.sizes[n]]
            start=img.symbols[table]
            assert img.sizes[table]==98 and start+98<=65536,(board,start)
            assert struct.unpack("<49H",img.flash[start:start+98])==tuple(v+6 for v in TABLE)
            paths=normal_path_costs(img,img.symbols[root],img.sizes[root])
            seen=set()
            costs=[];stacks=[];max_error=0
            for bits in cases:
                got,cy,stack=measure(img,img.symbols[root],bits)
                key=path_key(bits);seen.add(key)
                assert (cy,stack)==paths[key],(board,hex(bits),key,cy,stack,paths[key])
                assert got==oracle(bits),(board,hex(bits),hex(got),hex(oracle(bits)))
                error=fl(got)/math.sqrt(fl(bits))-1
                assert 0<=error<=0.00036623,(board,hex(bits),error)
                max_error=max(max_error,error);costs.append(cy);stacks.append(stack)
            assert seen==set(paths),(board,seen,paths)
            result["boards"][board]=dict(elfSha256=t["elf_sha256"],root=root,
                imageAuthentication=authentication,
                rootBytes=img.sizes[root],tableAddress=start,tableBytes=98,
                normalCases=len(cases),numericMismatches=0,
                lowCountGeometrySqrt=check_low_count_geometry_sqrt(img),
                exactEnergyFloor=check_exact_floor(img),
                exactPeriodHint=check_period_hint(img),
                ownCycles=dict(min=min(costs),median=statistics.median(costs),max=max(costs)),
                normalPathCosts=[dict(exponentParity=p,normalized=bool(n),cycles=cy,stackIncludingEntryPc=st)
                    for (p,n),(cy,st) in sorted(paths.items())],
                normalPathUpperCycles=max(cy for cy,_ in paths.values()),
                normalPathStackUpperIncludingEntryPc=max(st for _,st in paths.values()),
                maxTestedStackIncludingEntryPc=max(stacks),maxRelativeExcess=max_error)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
