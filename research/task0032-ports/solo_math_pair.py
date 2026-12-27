"""Re-run the C27/C28 proof on native #1431 and compare with Arduino #2995.

Pass clean firmware, clean observer, both ZIPs (Arduino first), and the
unmodified full solo_endpoint_audit.py math output for Arduino #2995.
Requires Python 3.11+ with assertions and a C11 compiler.
"""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile

import joint_arithmetic as ar
import solo_endpoint_audit as audit
from solo_compare import BOARD, compare, verify

RESULT = "b645501ab1ffd5edb5ef555936c8a3007497afb1fbbf390f411c7c956f345014"
DRIVER = "b7cfa860e1e0d35cdbc1201beb6ba17e29c197dad41473617356b23218d34bf7"
OBSERVER = "0e71ea8a15103c89ce9c47b9260db9541e0947a2"
NATIVE = {
    "build/Repetier.ino.elf": "e92a1943f40416699358f819264af72de366fdced5800ddf429075b2f6119ea0",
    "build/Repetier.ino.hex": "1f3b835b15290be18ddb04e9163bf8bb9f54fb282b7752df3dd169fcee4a194b",
    "symbols.txt": audit.PINS["symbols.txt"],
    "disassembly.txt": "50202cefcc076c2d344b5e141d3e88fbab6d28b775c1eaf45416aab0d41dc25b",
}
CODE = (
    ("queuedEnergyPeriod(",0x2ca54,342),
    ("PreparedDirectProfile::ceilEnergyPeriod(",0x3b27a,114),
    ("__udivmodsi4",0x3c278,68),
    ("HAL::integerSqrt(",0xdd9e,124),
    ("ExactEnergyRoot::fastEnergyRoot(",0xd2c0,258))
DATA = (
    ("ExactQueuedPeriod::periodQuotientTable",0x2e77,450),
    ("ExactQueuedPeriod::periodQuotientLowTable",0x3039,1026),
    ("ExactEnergyRoot::rootKnots",0x18b5,386))
SPAN = "0ade3efbab50d604993826d5167791486e5d2bacb679627e7a93fea807ed7ce2"


def check_tools(source,observer):
    for folder,commit in ((source,audit.COMMIT),(observer,OBSERVER)):
        assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=folder,
                                       text=True).strip()==commit
        assert not subprocess.check_output(["git","status","--porcelain","--",
                                            "tools","Repetier"],cwd=folder)
    driver=observer/"tools/task0032-arithmetic-2979.py"
    verify(driver,DRIVER)
    for name,pin in ar.PRODUCTION.items():
        if name.endswith("/linked_period_hint.py"):
            # The historical driver explicitly used the production revision.
            assert pin in driver.read_text()
        else:
            verify(observer/"tools"/name,pin)
    return ar.tools(source,observer)


def region(image):
    """Check all internal branches, skip edges and outgoing transfers."""
    body=bytearray()
    for prefix,start,size in CODE+DATA:
        matches={(a,image.sizes[n]) for n,a in image.symbols.items()
                 if n.startswith(prefix) and image.sizes[n]}
        assert matches=={(start,size)},(prefix,matches)
        body.extend(image.flash[start:start+size])
    assert len(body)==2768 and ar.sha(body)==SPAN
    calls={}
    ops={}
    for _,start,size in CODE:
        pc=start
        sites=set()
        jumps=set()
        while pc<start+size:
            assert pc in image._helperAuthenticatedCode
            width,op,args,_=image.code[pc]
            sites.add(pc)
            ops[pc]=(width,op,args)
            nxt=pc+width
            if op in ("call","jmp"):
                calls[pc]=(op,int(args[0],0))
            elif op=="rjmp" or op.startswith("br"):
                assert args[0].startswith(".")
                jumps.add(nxt+int(args[0][1:]))
            elif op in ("sbrc","sbrs","cpse"):
                jumps.add(nxt+image.code[nxt][0])
            else:
                assert op not in ("rcall","icall","eicall","ijmp","eijmp","reti")
            if op not in ("ret","jmp","rjmp"):
                jumps.add(nxt)
            pc=nxt
        assert pc==start+size and jumps<=sites
    assert len(ops)==450
    assert calls=={0x2cba6:("jmp",0x3b27a),0x3b29e:("call",0x3c278),0xddc6:("jmp",0xd2c0)}
    return bytes(body),ops


def bridge(image,math,x,p,d,rest,worst):
    """Stop the linked interpreter on the first fetch after the period RET."""
    from copy import copy
    start,stop=(0x2cc20,0x2cc2c) if rest else (0x2cea0,0x2ce3e)
    class Done(Exception):
        pass
    class View:
        def __getitem__(self,pc):
            if pc==stop:
                raise Done
            return image.code[pc]
    img=copy(image)
    img.code=View()
    cpu=math.CPU(img)
    cpu.sreg=128
    cpu.r[22:26]=x.to_bytes(4,"little")
    cpu.put(0x6ab,p,2)
    try:
        cpu.run(start,limit=3000)
    except Done:
        assert cpu.pc==stop and cpu.return_stack==[0x3fffe] and cpu.sp==0x21fc
        assert cpu.flag(7) and not cpu.edges and cpu.r[1]==0
        assert int.from_bytes(cpu.r[22:26],"little")==((32000000+d-1)//d)
        assert cpu.cy==worst+(13 if rest else 22)
    else:
        raise AssertionError("missing return to caller")


def joint(left,right,math,folder):
    """A positive root q and an old rate p give d=p+q without overflow.
    A rest triangle uses d=q. Bound the exact PAIR, even outside the seven
    synthetic profiles. The caller before and after the slice is excluded.
    """
    for img in (left,right):
        for addr,seq in (
            (0x2cea0,[("call","0xdd9e"),("movw","r10","r24"),("rjmp",".-126")]),
            (0x2ce2a,[("lds","r24","0x06AB"),("lds","r25","0x06AC"),
                      ("add","r24","r10"),("adc","r25","r11"),("sbiw","r24","0x00"),
                      ("breq",".+110"),("call","0x2ca54")]),
            (0x2cc20,[("call","0xdd9e"),("sbiw","r24","0x00"),
                      ("breq",".-44"),("call","0x2ca54")])):
            for op,*args in seq:
                assert addr in img._helperAuthenticatedCode
                width=4 if op in ("lds","call") else 2
                assert img.code[addr][:3]==(width,op,tuple(args))
                addr+=width
    assert 0x2cea8-126==0x2ce2a
    # For d>=512, 118 + 325 already suffices. For smaller d the
    # NEW energy is below 512^2, so evaluate each admissible input.
    text="".join(f"{n}\n" for n in range(512**2))
    raw=subprocess.check_output([folder/"probe"],text=True,input=text)
    costs=list(map(int,raw.split()))
    assert len(costs)==512**2 and max(costs)==316
    roots=[max((costs[x],x) for x in range(q*q,(q+1)**2)) for q in range(512)]
    assert all(math.exact_root(right,x)==t for t,x in roots)
    periods=[math.run_period(right,0x2ca54,d)[0] for d in range(512)]
    pairs=[(periods[d]+roots[q][0],d,q) for d in range(1,512) for q in range(1,d+1)]
    assert len(pairs)==130816
    for kind,rule,expected in (("rising",lambda p,q:p<=q,968),
                               ("falling",lambda p,q:p>=q,965),
                               ("rest",lambda p,q:p==0,962)):
        peak=max(t for t,d,q in pairs if rule(d-q,q))
        assert peak==expected and peak>118+325
        t,d,q=next((t,d,q) for t,d,q in pairs if t==peak and rule(d-q,q))
        x=roots[q][1]
        for img in (left,right):
            bridge(img,math,x,d-q,d,kind=="rest",t)
        print("SOLO_MATH_SLICE",kind,d-q,q,x,d,t,t+(13 if kind=="rest" else 22))


def run(source,observer,arduino,native,report):
    verify(report,RESULT)
    baseline=json.loads(report.read_bytes())
    pins=audit.PINS | {"build/Repetier.ino.elf":audit.ELF,"disassembly.txt":audit.LISTING}
    assert baseline["board"]==BOARD and baseline["inputs"]==pins and baseline["scope"]=="all"
    assert baseline["archiveSha256"]==audit.CI_SHA and baseline["archiveCommit"]==audit.COMMIT
    assert baseline["releaseProof"] is False
    compare(source,arduino,native,audit.COMMIT,audit.CI_SHA,audit.NATIVE_SHA,247996,530)
    math,root=check_tools(source,observer)
    with tempfile.TemporaryDirectory() as work:
        folder=Path(work)
        with patch.multiple(ar, INPUTS=pins, COMMIT=audit.COMMIT):
            left,count,ramp=ar.authenticate(arduino,audit.CI_SHA,math,folder)
        assert count==baseline["authenticatedInstructions"]==98347
        with ZipFile(native) as z:
            meta=json.loads(z.read("summary.json"))
            assert meta["profile"]=="native-avr-recovery"
            stats=meta["targets"][BOARD]
            assert stats["elf_sha256"]==NATIVE["build/Repetier.ino.elf"]
            assert stats["image_sha256"]["Repetier.ino.hex"]==NATIVE["build/Repetier.ino.hex"]
            for name,pin in NATIVE.items():
                assert ar.sha(z.read(BOARD+"/"+name))==pin
            path=folder/"native"
            z.extract(BOARD+"/build/Repetier.ino.elf",path)
        right=math.Image(native,BOARD)
        bound=math.authenticate_image(native,BOARD,right,meta,path)
        assert bound["authenticatedInstructionCount"]==98341
        assert region(left)==region(right)
        assert root.bodies(left)==root.bodies(right)
        print("SOLO_MATH_PAIR",count,98341,450,2768,SPAN,flush=True)
        measured=ar.period_profiles(right,math,ramp)
        for key,value in measured.items():
            assert value==baseline[key],key
        sweep=ar.exhaustive_root(right,math,root,folder)
        assert sweep==baseline["exhaustiveRoot"]
        joint(left,right,math,folder)
    print("SOLO_MATH_OK",BOARD,audit.COMMIT,"releaseProof=False")


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
