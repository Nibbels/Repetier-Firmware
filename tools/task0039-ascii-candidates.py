#!/usr/bin/env python3
"""Task-private ASCII numeric conversion experiment, not a GCodeInput replacement.

Original RF-specific decimal algorithms. No AVR-libc source copied.
The legacy outer scanner does NOT advance to the conversion end pointer.
Preserve that behavior, M206 strict admission, and all transport semantics.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import runpy
import statistics
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
M=runpy.run_path(str(ROOT/"tools/task0039-math-candidates.py"))
run=M["run"]
PREFIX=M["PREFIX"]
CANDIDATES=r"""
#include <stdlib.h>
#include <limits.h>
static bool space(char c) { return c==' ' || (c>=9 && c<=13); }
static bool digit(char c) { return c>='0' && c<='9'; }
static __attribute__((noinline,noclone)) long legacyLong(const char* p) {
    char* end; while(*p==' ')++p;
    const long v=strtol(p,&end,10);return end==p?0:v;
}
static __attribute__((noinline,noclone)) float legacyFloat(const char* p) {
    char* end; while(*p==' ')++p;
    const float v=strtod(p,&end);return end==p?0.0f:v;
}
// Only the numeric return value matters to existing parseLongValue;
// errno and end-pointer semantics are NOT claimed by this candidate.
static __attribute__((noinline,noclone)) long decimalLong(const char* p) {
    while(space(*p))++p;
    const bool neg=*p=='-';
    if(*p=='-' || *p=='+')++p;
    uint32_t v=0;
    while(digit(*p)) {
        const uint8_t d=*p++-'0';
        if(v>214748364UL || (v==214748364UL && d>(neg?8:7)))
            return neg?LONG_MIN:LONG_MAX;
        v=v*10+d;
    }
    if(!neg)return long(v);
    return v==0x80000000UL?LONG_MIN:-long(v);
}
// Deliberately limited ordinary decimal subset: <=7 total digits and
// <=6 fractional digits, exactly representable numerator/denominator.
// Other spellings fall back to the original library. Even this subset
// may differ from avr-libc's particular decimal rounding: measure it.
static const uint32_t powers[] PROGMEM={1,10,100,1000,10000,100000,1000000};
volatile uint8_t usedFast;
static __attribute__((noinline,noclone)) float decimalFloat(const char* original) {
    const char* p=original;
    while(space(*p))++p;
    const bool neg=*p=='-';
    if(*p=='-' || *p=='+')++p;
    uint8_t count=0,fraction=0;uint32_t value=0;
    bool dot=false;
    for(;;) {
        if(digit(*p)) {
            if(count==7 || (dot && fraction==6))break;
            value=value*10+uint8_t(*p++-'0');
            ++count;if(dot)++fraction;
        }else if(!dot && *p=='.'){dot=true;++p;}
        else break;
    }
    if(!count || digit(*p) || *p=='e' || *p=='E' || *p=='x' || *p=='X') {
        usedFast=0;return legacyFloat(original);
    }
    usedFast=1;
    const float v=fraction?float(value)/float(pgm_read_dword(powers+fraction)):float(value);
    return neg?-v:v;
}
"""
def tokens():
    ints=[""," ","\t-1","\n+2","\r3","\v4","\f5","+","-","++1","--2","  -0","0001","12.5",
          "0x12","12e3","1E2","2147483646","2147483647","2147483648","2147483649",
          "-2147483647","-2147483648","-2147483649","99999999999999999999999999",
          "-99999999999999999999","000000000000000000000000000001","123X4","-32*7","NaN","inf"]
    floats=[""," ","\t-1","\n+2","+","-",".","-.","-0","-0.0","0.","1.",".1","-.1","1.2.3",
            "1e2","1E-2","1e+","1E","1E2X3","NaN","-nan","inf","-Infinity","0x1p2",
            "1e39","1e-46","1e-45","9999999","10000000","0.000001","0.0000001",
            "1234567.8","00000001","1.000000000000001","123X4","1.2*7","1.2E3","-3.4028235e38"]
    rng=random.Random(0x0039)
    for i in range(160):
        n=rng.randrange(-2147483648,2147483648)
        ints.append(str(n)+rng.choice(["","X9",".1"," ","*2"]))
        n=rng.randrange(0,1000000);f=rng.randrange(0,7)
        sign=rng.choice(["","-","+"]);v=str(n).rjust(f+1,"0")
        floats.append(sign+(v[:-f]+"."+v[-f:] if f else v)+rng.choice([""," X9","Y2","*3"]))
    assert max(len(ints),len(floats))<256
    return ints,floats

def array(name,t):
    # JSON's escaped control characters are valid C++ string literals.
    # Fixed rows are test fixtures in Flash, not application buffers.
    width=max(map(len,t))+1
    return 'static const char %s[][%d] PROGMEM={%s};\n'%(name,width,",".join(json.dumps(x).replace("\\u000b","\\v") for x in t))

def benchmark():
    ints,floats=tokens()
    return PREFIX+CANDIDATES+array("ints",ints)+array("floats",floats)+r"""
volatile uint32_t oldBits,newBits;
static char token[64];
int main() {
    cli(); fixture_id=5;
    for(uint8_t i=0;i<sizeof(ints)/sizeof(ints[0]);++i){
        queue_depth=i;strcpy_P(token,ints[i]);
        mark(1);rounded=legacyLong(token);mark(129);oldBits=uint32_t(rounded);
        mark(2);rounded=decimalLong(token);mark(130);newBits=uint32_t(rounded);
        require(oldBits==newBits);
    }
    fixture_id=6;
    for(uint8_t i=0;i<sizeof(floats)/sizeof(floats[0]);++i){
        queue_depth=i;strcpy_P(token,floats[i]);
        mark(3);output=legacyFloat(token);mark(131);oldBits=asBits(output);
        mark(4);output=decimalFloat(token);mark(132);newBits=asBits(output);
        // Emit result class and whether the fast path was exercised.
        const bool same=oldBits==newBits || (isnan(fromBits(oldBits))&&isnan(fromBits(newBits)));
        mark(10+2*usedFast+!same);
    }
    mark(255);while(true){}
}
"""

def compile_(cc,out,name,src):
    cpp=out/(name+".cpp");cpp.write_text(src)
    elf=out/(name+".elf")
    run([cc,"-mmcu=atmega2560","-Os","-flto","-std=gnu++11",
         "-ffunction-sections","-fdata-sections",cpp,"-Wl,--gc-sections,-Map="+str(out/(name+".map")),"-lm","-o",elf])
    sizes=run([cc.with_name("avr-size"),"-A",elf])
    nm=run([cc.with_name("avr-nm"),"-S","-n",elf])
    (out/(name+"-size.txt")).write_text(sizes)
    (out/(name+"-symbols.txt")).write_text(nm)
    (out/(name+"-disassembly.txt")).write_text(run([cc.with_name("avr-objdump"),"-d","-z",elf]))
    sections={m[1]:int(m[2]) for m in re.finditer(r"^(\.\S+)\s+(\d+)\s+",sizes,re.M)}
    return elf,nm,dict(flashBytes=sections.get(".text",0)+sections.get(".data",0),
                       staticSramBytes=sections.get(".data",0)+sections.get(".bss",0)+sections.get(".noinit",0),
                       elfSha256=hashlib.sha256(elf.read_bytes()).hexdigest())

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--compiler",type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True);cc=a.compiler.resolve()
    assert "7.3.0" in run([cc,"--version"]).splitlines()[0]
    elf,nm,resources=compile_(cc,out,"benchmark",benchmark())
    syms={m[2]:int(m[1],16)-0x800000 for m in re.finditer(r"^([0-9a-f]+)\s+[0-9a-f]+\s+\w\s+(phase|fixture_id|queue_depth)$",nm,re.M)}
    assert len(syms)==3
    with tempfile.TemporaryDirectory() as d:
        runner=Path(d)/"simavr"
        run(["cc","-O2",M["RUNNER"],"-lsimavr","-lelf","-o",runner])
        trace=run([runner,elf,*[hex(syms[k]) for k in ("phase","fixture_id","queue_depth")]])
    (out/"markers.csv").write_text(trace)
    events=[list(map(int,l.split(",")[1:])) for l in trace.splitlines() if l.startswith("E,")]
    assert events[-1][-1]==255 and all(r[-1]!=254 for r in events)
    stats={i:[] for i in range(1,5)};cases=[];pending=None;last=None
    for t,f,i,m in events[:-1]:
        if m in stats:
            assert pending is None;pending=(t,f,i,m)
        elif 129<=m<=132:
            assert pending and pending[1:]==(f,i,m-128)
            elapsed=t-pending[0];stats[m-128].append(elapsed);pending=None
            if m==132:last=(f,i,elapsed)
        else:
            assert 10<=m<=13 and last and last[:2]==(f,i)
            cases.append(dict(index=i,token=tokens()[1][i],fast=m>=12,equal=m%2==0,cycles=last[2]))
            last=None
    ints,floats=tokens()
    assert len(stats[1])==len(stats[2])==len(ints) and len(stats[3])==len(stats[4])==len(cases)==len(floats)
    # Isolated marginal links: same program and buffer, change only callee.
    # Whole firmware shares arithmetic helpers; these are not production savings.
    links={}
    for name,l,f in (("legacyBoth","legacyLong","legacyFloat"),("integerOnly","decimalLong","legacyFloat"),
                    ("decimalFastFallback","decimalLong","decimalFloat")):
        src=PREFIX+CANDIDATES+"""
static char buf[64]; volatile uint8_t offset;
int main(){buf[0]=char(offset);rounded=%s(buf);output=%s(buf);while(true){}}
"""%(l,f)
        _,_,links[name]=compile_(cc,out,name,src)
    report=dict(scope="isolated numeric return-value experiment; no parser integration or errno/end-pointer equivalence",
        integerTokens=len(ints),integerReturnMismatches=0,floatTokens=len(floats),
        fastFloatTokens=sum(c["fast"] for c in cases),
        floatMismatches=[c for c in cases if not c["equal"]],
        cycles={name:dict(n=len(v),minimum=min(v),median=statistics.median(v),maximum=max(v))
                for name,v in zip(("strtol","decimalLong","strtod","decimalFloatWithFallback"),stats.values())},
        fastFloatCycles=[c["cycles"] for c in cases if c["fast"]],
        isolatedLinks=links,benchmark=resources)
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
