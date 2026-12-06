#!/usr/bin/env python3
"""Compare exact-source isolated rest-junction reference and alternatives.

The full jerk-limit calculation is extracted verbatim. Replace only the
two rest caps and final quantization in the candidate. Compare exact
integer rates and all non-endpoint bytes on real prepared slot snapshots.
Host boundary oracle plus isolated linked AVR timing, not whole-firmware
WCET or a release test. Nothing in Repetier/ changes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import statistics
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/"tools/avr-motion-diagnostics"))
from linked_motion import Image,CPU
import printline_layout as pl

SHAS={"MotionNumericDomain.h":"ea4b21654366260b3d219038374c3a4d611896fea5f914419771f02bbe8098c8",
      "MotionPlanner.cpp":"9e2868d81964450f1eea6b4096afefd4d3cf63b23ed75a66c52d6947eaa18df8",
      "HAL.cpp":"333f22618572bb95a9e5ab85e5b00993319671d9cf8e9a2ba0e14a867aa56047",
      "ExactEnergyRoot.h":"3792fb0aff06f63988b73fcaa48977f72e117e8e536e59a7d807903230eca1e0"}
BASELINE='d15be417fe098cf3af739abcb4bed963478029b9'

def f32(x):return struct.unpack("<f",struct.pack("<f",x))[0]
def extract(s,start,stop):
    i=s.index(start)
    return s[i:s.index(stop,i)]

PREFIX=r"""
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <math.h>
#include "MotionNumericDomain.h"
#include "ExactEnergyRoot.h"
#include "junction-rest-research.h"

#pragma pack(push,1)
struct LookaheadData { float speedX,speedY,speedZ,speedE,invFullSpeed,distance;uint32_t accelerationPrim; };
struct StepProfile { uint32_t fAcceleration;uint16_t vMax,vStart,vEnd,advanceL; };
struct PrintLine {
    uint8_t joinFlags,flags,primaryAxis,dir;
    int32_t delta[4];
    float fullSpeed;
    LookaheadData lookahead;
    StepProfile stepProfile;
    int32_t stepsRemaining;
    char task;
};
#pragma pack(pop)
static_assert(sizeof(PrintLine)==69,"exact AVR move layout");
static_assert(offsetof(PrintLine,fullSpeed)==20 && offsetof(PrintLine,lookahead)==24 &&
              offsetof(PrintLine,stepProfile)==52 && offsetof(PrintLine,stepsRemaining)==64,"move layout");
enum {X_AXIS,Y_AXIS,Z_AXIS,E_AXIS};
extern "C" {
__attribute__((used,externally_visible)) PrintLine benchFrom,benchTo;
__attribute__((used,externally_visible)) float benchSettings[7];
}
namespace Printer {
inline float mmPerStep(uint8_t axis){return benchSettings[axis];}
inline float xyJerkLimit(){return benchSettings[4];}
inline float zJerkLimit(){return benchSettings[5];}
}
namespace Extruder { inline float motionJerk(){return benchSettings[6];} }
namespace RMath { inline float min(float a,float b){return a<b?a:b;} }
"""

SUFFIX=r"""
extern "C" __attribute__((noinline,noclone,used,externally_visible)) void benchmark() {
    asm volatile("" ::: "memory");
    junction(benchFrom,benchTo);
    asm volatile("" ::: "memory");
}
#ifdef __AVR__
// Force ordinary CRT .data copy symbols required by the common Image
// loader. The initialized byte is read only in main, outside measurement.
volatile uint8_t initializedDataSentinel=1;
int main(){for(;;){(void)initializedDataSentinel;benchmark();}}
#else
#include <cassert>
#include <cstdio>
#include <random>
int main() {
    using namespace MotionNumericDomain;
    std::mt19937 g(0x00321206);
    uint32_t constrained=0,unchanged=0;
    for(unsigned i=0;i<250000;++i) {
        const uint16_t m=uint16_t(1+g()%31250);
        const uint32_t a=62+g()%1023999938UL;
        const uint32_t steps=(i%3==0)?1+g()%64:1+g()%2147483647UL;
        // Exact normal binary32 inverse over a wide exponent range.
        const float inverse=floatFromBits(((1+g()%245)<<23)|(g()&0x7fffffUL));
        const float full=1.0f/inverse;
        if(!positive(full)||!positive(inverse*m))continue;
        float requested=full*float(g()%65537)/65536.0f;
        if(i%5==0)requested=full;
        if(i%5==1)requested=nextafterf(full,0.f);
        if(!finite(requested)||requested<0||requested>full)continue;
        const float factor=requested*inverse;
        if(!finite(factor)||!finite(factor*m))continue;
        const float ref=limitProfileSpeed(0.0f,requested,inverse,m,a,steps);
        uint16_t r1,r2;
        const float one=RestResearch::cap<false>(requested,inverse,m,a,steps,r1);
        const float two=RestResearch::cap<true>(requested,inverse,m,a,steps,r2);
        assert(bits(ref)==bits(one) && bits(ref)==bits(two));
        assert(r1==r2 && r1==quantizedProfileRate(ref,inverse,m));
        const uint64_t energy=2ULL*a*steps;
        assert(uint64_t(r1)*r1<=energy);
        if(ref==requested)++unchanged;
        else {
            ++constrained;
            const uint16_t next=quantizedProfileRate(nextafterf(ref,INFINITY),inverse,m);
            assert(uint64_t(next)*next>energy);
        }
    }
    // Force short-segment limiting, including one-step and threshold neighbors,
    // instead of letting the broad full-width random sample be mostly easy.
    for(unsigned i=0;i<100000;++i) {
        const uint16_t m=uint16_t(1+g()%31250);
        const uint32_t a=62+g()%250000;
        const uint32_t steps=1+g()%16;
        const float full=0.01f+float(g()%1000000)*0.001f;
        const float inverse=1.f/full;
        const float requested=(i&1)?full:nextafterf(full,0.f);
        const float ref=limitProfileSpeed(0.f,requested,inverse,m,a,steps);
        uint16_t r1,r2;
        const float one=RestResearch::cap<false>(requested,inverse,m,a,steps,r1);
        const float two=RestResearch::cap<true>(requested,inverse,m,a,steps,r2);
        assert(bits(ref)==bits(one) && bits(ref)==bits(two));
        assert(r1==r2 && r1==quantizedProfileRate(ref,inverse,m));
        if(ref==requested)++unchanged;
        else {
            ++constrained;
            const uint16_t next=quantizedProfileRate(nextafterf(ref,INFINITY),inverse,m);
            assert(uint64_t(r1)*r1<=2ULL*a*steps && uint64_t(next)*next>2ULL*a*steps);
        }
    }
    assert(constrained>10000 && unchanged>10000);
    printf("rest cap bit-exact/neighbor checks: constrained=%lu unchanged=%lu PASS\n",
           (unsigned long)constrained,(unsigned long)unchanged);
}
#endif
"""

def generate(mode, fw):
    src=(fw/"MotionPlanner.cpp").read_text()
    junction=extract(src,"inline void MotionPlanner::limitJunction(","\nvoid MotionPlanner::updateLookahead(")
    assert junction.count("MotionNumericDomain::limitProfileSpeed(0.0f,")==2
    junction=junction.replace("inline void MotionPlanner::limitJunction(","static inline void junction(",1)
    if mode!="reference":
        start=junction.index("    join=MotionNumericDomain::limitProfileSpeed(0.0f,")
        stop=junction.index("    if (!exitRate || !entryRate)",start)
        wide="true" if mode=="wide" else "false"
        junction=junction[:start]+"""    uint16_t exitRate,entryRate;
    RestResearch::pair<%s>(join,from.invFullSpeed,previous.stepProfile.vMax,from.accelerationPrim,uint32_t(previous.stepsRemaining),
        to.invFullSpeed,next.stepProfile.vMax,to.accelerationPrim,uint32_t(next.stepsRemaining),exitRate,entryRate);
"""%wide+junction[stop:]
    hal=(fw/"HAL.cpp").read_text()
    root=extract(hal,"__attribute__((noinline,noclone)) uint16_t HAL::integerSqrt(","\n// Fixed-rate scan preparation only.")
    return PREFIX+"\n#ifdef __AVR__\nclass HAL { public: static uint16_t integerSqrt(int32_t); };\n"+root+"\n#endif\n"+junction+SUFFIX

def build(mode,fw,out,compiler,avr):
    source=out/(mode+".cpp")
    source.write_text(generate(mode,fw))
    elf=out/(mode+".elf")
    flags=["-Os","-g","-std=gnu++11","-fno-exceptions","-ffunction-sections","-fdata-sections","-flto"]
    if avr: flags+=["-mmcu=atmega2560","-DF_CPU=16000000L","-fno-threadsafe-statics"]
    else: flags+=["-ffp-contract=off","-fno-fast-math","-fsanitize=undefined,float-cast-overflow","-fno-sanitize-recover=all"]
    subprocess.run([compiler,*flags,"-I",str(fw),"-I",str(HERE),str(source),"-Wl,--gc-sections","-o",str(elf)],check=True)
    return elf

def link_image(elf,compiler):
    binpath=Path(compiler).parent
    nm=str(binpath/"avr-nm")
    objdump=str(binpath/"avr-objdump")
    objcopy=str(binpath/"avr-objcopy")
    hx=elf.with_suffix(".hex")
    subprocess.run([objcopy,"-O","ihex","-R",".eeprom",str(elf),str(hx)],check=True)
    archive=elf.with_suffix(".zip")
    symbols=subprocess.check_output([nm,"-C","-n","-S",str(elf)])
    dis=subprocess.check_output([objdump,"-d","-C",str(elf)])
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("RF2000/symbols.txt",symbols)
        z.writestr("RF2000/disassembly.txt",dis)
        z.write(hx,"RF2000/build/Repetier.ino.hex")
    img=Image(archive,"RF2000")
    # These are standalone arithmetic functions; no peripheral operations.
    img.step_pins={}
    assert img.sizes["benchFrom"]==img.sizes["benchTo"]==pl.SLOT_SIZE
    assert img.sizes["benchSettings"]==28
    return img,dict(elfSha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
                    elfBytes=elf.stat().st_size,
                    sectionSizes=subprocess.check_output([str(binpath/"avr-size"),"-A",str(elf)],text=True))

def execute(img,j):
    c=CPU(img)
    for symbol,key in (("benchFrom","previousHex"),("benchTo","nextHex"),("benchSettings","settingsHex")):
        b=bytes.fromhex(j[key])
        addr=img.addr(symbol);assert len(b)==img.sizes[symbol]
        c.mem[addr:addr+len(b)]=b
    c.sreg=128
    c.run(img.symbols["benchmark"],limit=300000)
    assert c.sp==0x21ff and not c.return_stack and c.r[1]==0 and c.flag(7) and not c.edges
    rates=[]
    for symbol,key,off in (("benchFrom","previousHex",pl.V_END),("benchTo","nextHex",pl.V_START)):
        addr=img.addr(symbol)
        old=bytes.fromhex(j[key]);new=bytes(c.mem[addr:addr+len(old)])
        assert old[:off]==new[:off] and old[off+2:]==new[off+2:]
        rates.append(c.get(addr+off,2))
    assert rates==j["expectedRates"],(rates,j["expectedRates"])
    return dict(cycles=c.cy,stackBytes=0x21ff-c.minsp,rates=rates)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-archive",type=Path,required=True)
    p.add_argument("--dense-report",type=Path,required=True)
    p.add_argument("--avr-gxx",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    dense=json.loads(a.dense_report.read_text())
    assert dense["testedMerge"]==BASELINE
    a.out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(a.source_archive) as z:
        fw=a.out/"source"
        fw.mkdir(exist_ok=True)
        for name in SHAS:
            raw=z.read("RF2000/build/sketch/"+name)
            assert hashlib.sha256(raw).hexdigest()==SHAS[name]
            # Arduino sketch copy adds exactly one path-specific line marker.
            marker=('#line 1 "/home/runner/work/Repetier-Firmware/Repetier-Firmware/Repetier/'+name+'"\n').encode()
            assert raw.startswith(marker),name
            original=raw[len(marker):]
            assert original==(ROOT/"Repetier"/name).read_bytes(),name
            (fw/name).write_bytes(original)
    host=build("reference",fw,a.out,"g++",False)
    subprocess.run([str(host)],check=True)
    version=subprocess.check_output([a.avr_gxx,"--version"],text=True)
    assert "7.3.0" in version,version
    modes=("reference","division","wide")
    images={}
    metadata={}
    for mode in modes:
        elf=build(mode,fw,a.out,a.avr_gxx,True)
        images[mode],metadata[mode]=link_image(elf,a.avr_gxx)
    rows=[]
    for board,data in dense["boards"].items():
        for sequence in ("dense","substep"):
            for row in data[sequence]["rows"]:
                j=row["junction"]
                if j is None:continue
                results={mode:execute(images[mode],j) for mode in modes}
                rows.append(dict(board=board,sequence=sequence,line=row["line"],occupancy=row["occupancy"],
                    actualLookaheadCycles=row["lookaheadCycles"],actualRestLimitCycles=j["restLimitCycles"],
                    results=results))
    assert len(rows)>=100
    summary={}
    for mode in modes[1:]:
        differences=[r["results"]["reference"]["cycles"]-r["results"][mode]["cycles"] for r in rows]
        summary[mode]=dict(cases=len(rows),minSaved=min(differences),maxSaved=max(differences),
            meanSaved=statistics.mean(differences),faster=sum(x>0 for x in differences),
            slower=sum(x<0 for x in differences),equal=sum(x==0 for x in differences),
            maxStack=max(r["results"][mode]["stackBytes"] for r in rows))
    result=dict(scope=__doc__,source=BASELINE,compiler=version,metadata=metadata,summary=summary,rows=rows)
    (a.out/"report.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
