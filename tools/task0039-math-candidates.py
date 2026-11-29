#!/usr/bin/env python3
"""Isolated binary32 lower-root and positive-rounding candidates; never a motion gate.

Reuse the project's historical Task0032 Q14 root table, but retain fractional
precision by mapping the binary32 exponent rather than truncating to an
integer input. No vendor library implementation is copied.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import runpy
import statistics
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "research/task0032-step-output/inverse-root-research.py"
RUNNER = ROOT / "research/task0032-planner-queue/simavr-trace.c"

def run(args):
    p = subprocess.run(list(map(str, args)), text=True, capture_output=True)
    if p.returncode:
        print(p.stdout[-3000:]); print(p.stderr)
        p.check_returncode()
    return p.stdout

def bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]

def unbits(x):
    return struct.unpack("<f", struct.pack("<I", x))[0]

def table(step):
    # Reuse the already investigated concave chord table.
    historical = runpy.run_path(str(HISTORY))["ROOT"]
    if step >= 1024:
        return historical[::step//1024]
    return [math.isqrt(m << 14) for m in range(16384, 65537, step)]

def root_q14(m, step, entries, byte_fraction=False):
    i, f = divmod(m-16384, step)
    if byte_fraction:
        f, step = f*256//step, 256
    return entries[i] + (entries[i+1]-entries[i])*f//step

def bound(step, entries, byte_fraction=False):
    worst, where = 0, None
    # Every positive normal binary32 reduces to one of these 49152
    # buckets. n/2^23 is in [1,4). The mathematical root is monotone;
    # every result is constant inside its bucket. Check with integer
    # squares, not rounding the real root to binary32 before comparison.
    for m in range(16384, 65536):
        r = root_q14(m, step, entries, byte_fraction)
        lo, hi = m*512, m*512+511
        assert r*r <= lo*32
        if step <= 2048:
            assert r*r*10000**2 >= hi*32*9990**2
        e = 1-r/math.sqrt(hi*32)
        if e > worst:
            worst, where = e, m
    return dict(bytes=2*len(entries), buckets=49152, fractionBits=8 if byte_fraction else step.bit_length()-1, max_relative_shortfall=worst,
                worst_bucket=where, one_sided=True,
                proof="all positive normal binary32; zero exact; exceptional/subnormal use sqrtf")

def directional_bound(step, entries):
    # Reuse the lower table, not a second nearly identical table.
    # An upper result is min(lower+pad, 32768) in Q14; the endpoint
    # 32768 packs as the next power of two. Integer squares prove the
    # bound for every mantissa bucket, including both exponent parities.
    pad=0
    lower_bound=0.0
    for m in range(16384,65536):
        r=root_q14(m,step,entries,True)
        hi=(m*512+511)*32
        pad=max(pad,math.isqrt(hi-1)+1-r)
        lower_bound=max(lower_bound,1-r/math.sqrt(hi))
    over=0.0
    for m in range(16384,65536):
        r=root_q14(m,step,entries,True)
        upper=min(r+pad,32768)
        lo,hi=m*16384,(m*512+511)*32
        assert r*r<=lo and upper*upper>=hi
        over=max(over,upper/math.sqrt(lo)-1)
    assert pad==(13 if step==2048 else 6)
    return dict(tableBytes=2*len(entries),upperQ14Pad=pad,
                maxUpperRelativeExcess=over,
                maxReciprocalRelativeExcess=1/(1-lower_bound)-1,
                maxSquaredReciprocalRelativeExcess=1/(1-lower_bound)**2-1,
                scope="exact-real inequalities for normalized positive binary32; not a composed motion or compiled upper-root proof")


def root_bits(b, step, entries, byte_fraction=False):
    e = (b >> 23) & 255
    assert 0 < e < 255 and b < 0x80000000
    m = (0x800000 | (b & 0x7fffff)) >> (8 if not e&1 else 9)
    r = root_q14(m, step, entries, byte_fraction)
    return (((e+127)>>1)<<23) | ((r-16384)<<9)

def transition_effects(step, entries):
    # The owner's speed tolerance is a quality budget, not permission to
    # violate hardware/service limits, physical step counts or acceleration.
    # Work in squared speed (energy). A small absolute root error does not
    # bound the derivative of that error, especially after rate quantization.
    roots=[root_q14(m,step,entries,True) for m in range(16384,65536)]+[32768]
    jumps=[b-a for a,b in zip(roots,roots[1:])]
    assert roots[0]==16384 and roots[-1]==32768 and min(jumps)>=0
    assert max(jumps)==(4 if step==2048 else 2)
    # Includes the exponent seam. Ratio per full normalized mantissa
    # bucket, not per arbitrary binary32 ULP or actual physical step.
    shape=dict(tableBytes=2*len(entries),monotone=True,
               zeroJumpBuckets=jumps.count(0),maxJumpQ14=max(jumps),
               maxRelativeAdjacentRootJump=max(d/a for d,a in zip(jumps,roots)),
               maxBucketSquaredRateIncrementRatio=max((b*b-a*a)/16384 for a,b in zip(roots,roots[1:])))
    def rate(energy):
        if not energy:return 0
        return int(unbits(root_bits(bits(energy),step,entries,True)))
    # This is why the binary32 lower bound is not automatically a lower
    # bound after converting an integer energy into binary32.
    above=8192**2-1
    assert math.isqrt(above)==8191 and rate(above)==8192
    assert rate(81)==8 and math.isqrt(81)==9
    shape["integerConversionCounterexamples"]=[
        dict(energy=81,exactFloor=9,candidateFloor=rate(81)),
        dict(energy=above,exactFloor=8191,candidateFloor=rate(above))]
    # Representative local ramp transitions. Rates/accelerations drawn
    # from Task0032's prepared direct reference fixtures, not a claim of
    # feasible final production schedules. Stress acceleration=1 is
    # intentionally retained. Compare integer floor roots, ceil group
    # periods, and squared-rate increment; no actual pulses simulated.
    rows=[]
    for accel in (1,25600,128000,228570):
        count=unsafe=0
        slow=fast=worst=baseline=0.0
        for v in (9,192,3048,11520,15238,31250):
            for k in (1,2,4,8):
                for direction in (-1,1):
                    for n in range(64):
                        e=v*v+direction*2*accel*k*n
                        f=e+direction*2*accel*k
                        if min(e,f)<=0 or max(e,f)>2147483647:continue
                        u,w=math.isqrt(e),math.isqrt(f)
                        a,b=rate(e),rate(f)
                        if not (a+b and u+w):continue
                        exact=(32000000*k+u+w-1)//(u+w)
                        candidate=(32000000*k+a+b-1)//(a+b)
                        slow=max(slow,1-exact/candidate)
                        fast=max(fast,exact/candidate-1)
                        worst=max(worst,abs((b*b-a*a)*direction/(2*k*accel)-1))
                        baseline=max(baseline,abs((w*w-u*u)*direction/(2*k*accel)-1))
                        unsafe+=a*a>e or b*b>f
                        count+=1
        rows.append(dict(accelerationStepsPerS2=accel,transitions=count,
                         maxGroupAverageSpeedShortfallVsFloor=slow,
                         maxGroupAverageSpeedExcessVsFloor=fast,
                         maxSquaredRateIncrementRelativeError=worst,
                         exactFloorSquaredRateIncrementRelativeError=baseline,
                         aboveEnergyWitnesses=unsafe))
    shape["localRampExamples"]=rows
    shape["scope"]="mathematical and quantized reference only; not composed pulse/acceleration/jerk or admission proof"
    return shape


def generated(step):
    entries = table(step)
    suffix = str(step)
    return """
static const uint16_t roots%s[] PROGMEM = {%s};
static float lower%s(float input) {
    uint32_t b;
    memcpy(&b, &input, 4);
    uint8_t e = uint8_t(b >> 23);
    if ((b & 0x80000000UL) || e == 0 || e == 255)
        return sqrtf(input); // exact special/subnormal behavior
    const uint16_t m = uint16_t((0x800000UL | (b & 0x7fffffUL)) >> ((e&1) ? 9 : 8));
    const uint8_t i = uint8_t((m-16384U) >> %d);
    const uint16_t a = pgm_read_word(roots%s+i);
    const uint16_t delta = pgm_read_word(roots%s+i+1) - a;
    const uint16_t r = a + uint16_t((uint32_t(delta)*(m&%dU)) >> %d);
    b = (uint32_t((uint16_t(e)+127U)>>1)<<23) | (uint32_t(r-16384U)<<9);
    memcpy(&input, &b, 4);
    return input;
}
""" % (suffix, ",".join(map(str,entries)),suffix,step.bit_length()-1,
       suffix,suffix,step-1,step.bit_length()-1)

def generated_byte(step):
    suffix=str(step)
    # Byte-oriented operations use the existing AVR hardware multiply.
    # No variable shift loops and only eight fraction bits.
    return """
static float lowerByte%s(float input) {
    uint32_t b;
    memcpy(&b, &input, 4);
    const uint8_t high=uint8_t(b>>24), middle=uint8_t(b>>16);
    const uint8_t e=uint8_t((high<<1)|(middle>>7));
    if ((high&0x80) || e==0 || e==255) return sqrtf(input);
    uint16_t m=uint16_t(b>>8)|0x8000U;
    if (e&1) m >>= 1;
    const uint8_t i=uint8_t((m-16384U)>>%d);
    const uint16_t a=pgm_read_word(roots%s+i);
    const uint16_t delta=pgm_read_word(roots%s+i+1)-a;
    const uint8_t fraction=uint8_t(m>>%d);
    const uint16_t r=a+uint16_t((uint32_t(delta)*fraction)>>8);
    const uint8_t outE=(e>>1)+63+(e&1);
    const uint8_t outMiddle=uint8_t((r>>7)&0x7f)|uint8_t(outE<<7);
    b=(uint32_t(outE>>1)<<24)|(uint32_t(outMiddle)<<16)|(uint32_t(uint8_t(r<<1))<<8);
    memcpy(&input,&b,4);
    return input;
}
""" % (suffix,step.bit_length()-1,suffix,suffix,step.bit_length()-1-8)

def generated_shared():
    # Keep one 98-byte table and one body. The only caller-selectable
    # directions are lower (pad=0) and upper (pad=6); no generic API.
    source=generated_byte(1024)
    source=source.replace("static float lowerByte1024(float input)",
        "static __attribute__((noinline,noclone)) float shared98(float input, bool upper)")
    source=source.replace("const uint16_t r=a+uint16_t", "uint16_t r=a+uint16_t")
    source=source.replace("const uint8_t outE=(e>>1)+63+(e&1);", """uint8_t outE=(e>>1)+63+(e&1);
    if (upper) {
        r+=6;
        if (r>=32768U) { r=16384U; ++outE; }
    }""")
    return source

PREFIX = r"""
#include <stdint.h>
#include <math.h>
#include <string.h>
#include <avr/pgmspace.h>
#include <avr/interrupt.h>
extern "C" { volatile uint8_t phase=0, fixture_id=0, queue_depth=0; }
volatile float input, output;
volatile long rounded;
static void mark(uint8_t p) { asm volatile("" ::: "memory"); phase=p; asm volatile("" ::: "memory"); }
static void require(bool ok) { if(!ok){ mark(254); mark(255); while(true){} } }
static uint32_t asBits(float x) {uint32_t b; memcpy(&b,&x,4); return b;}
static float fromBits(uint32_t b) {float x; memcpy(&x,&b,4); return x;}

// Research only: exact half-away rounding for finite nonnegative binary32
// through 2^23 (ECMP fixed-grid preparation). Preserve every half boundary;
// do not use float(x+0.5), which can double-round below a half.
static long positiveRound(float x) {
    const uint32_t b=asBits(x);
    const uint8_t e=uint8_t(b>>23);
    if(e<126) return 0;
    if(e>=150) return 8388608L; // maximum admissible input is exactly 2^23
    const uint8_t shift=149-e;
    return long((((0x800000UL|(b&0x7fffffUL))>>shift)+1)>>1);
}
"""

def fixture():
    # Normal roots at exponent extremes and around each parity transition,
    # including the worst bucket and small positive physical quantities.
    normals = sorted({bits(x) for x in (0.00000001,0.000001,0.0001,0.01,0.1,0.25,0.5,1,1.1,2,3,4,10,100,10000,1e9)}
                     | {(e<<23)|m for e in (1,2,63,126,127,128,149,150,253,254)
                        for m in (0,1,0x123456,0x7fffff)})
    assert len(normals)<256
    rows = ["{%s}" % ",".join(hex(x)+"UL" for x in (b,root_bits(b,2048,table(2048)),root_bits(b,1024,table(1024)),root_bits(b,2048,table(2048),True),root_bits(b,1024,table(1024),True))) for b in normals]
    rounds = sorted({bits(x) for x in (0,0.1,0.5,1,1.5,2.5,255.5,32767.5,65535.5,1048575.5,4194303.5,8388607.5,8388608)}
                    | {bits(x)+d for x in (0.5,1.5,2.5,127.5,32767.5,1048575.5,4194303.5,8388607.5) for d in (-1,1)})
    rows2=["{%s,%s}" % (hex(b)+"UL",math.floor(unbits(b)+0.5)) for b in rounds if unbits(b)<=8388608]
    return PREFIX+generated(2048)+generated(1024)+generated_byte(2048)+generated_byte(1024)+"""
static const uint32_t rootsFixture[][5] PROGMEM={%s};
static const uint32_t roundFixture[][2] PROGMEM={%s};
int main(){
    cli();
    fixture_id=0;
    for(uint8_t i=0;i<sizeof(rootsFixture)/sizeof(rootsFixture[0]);++i){
        queue_depth=i; input=fromBits(pgm_read_dword(&rootsFixture[i][0]));
        float x=input; mark(1); output=sqrtf(x); mark(129);
        x=input; mark(2); output=lower2048(x); mark(130);
        require(asBits(output)==pgm_read_dword(&rootsFixture[i][1]));
        x=input; mark(3); output=lower1024(x); mark(131);
        require(asBits(output)==pgm_read_dword(&rootsFixture[i][2]));
        x=input; mark(6); output=lowerByte2048(x); mark(134);
        require(asBits(output)==pgm_read_dword(&rootsFixture[i][3]));
        x=input; mark(7); output=lowerByte1024(x); mark(135);
        require(asBits(output)==pgm_read_dword(&rootsFixture[i][4]));
    }
    const uint32_t exceptional[]={0,0x80000000UL,1,0x7fffffUL,0x7f800000UL,0xbf800000UL};
    for(uint8_t i=0;i<6;++i){
        input=fromBits(exceptional[i]); float x=input;
        float ref=sqrtf(x), a=lower2048(x), b=lower1024(x);
        require(isnan(ref)?isnan(a)&&isnan(b):asBits(ref)==asBits(a)&&asBits(ref)==asBits(b));
        a=lowerByte2048(x); b=lowerByte1024(x);
        require(isnan(ref)?isnan(a)&&isnan(b):asBits(ref)==asBits(a)&&asBits(ref)==asBits(b));
    }
    fixture_id=1;
    for(uint8_t i=0;i<sizeof(roundFixture)/sizeof(roundFixture[0]);++i){
        queue_depth=i; input=fromBits(pgm_read_dword(&roundFixture[i][0]));
        float x=input; mark(4); rounded=lroundf(x); mark(132);
        require(uint32_t(rounded)==pgm_read_dword(&roundFixture[i][1]));
        x=input; mark(5); rounded=positiveRound(x); mark(133);
        require(uint32_t(rounded)==pgm_read_dword(&roundFixture[i][1]));
    }
    mark(255);while(true){}
}
""" % (",".join(rows),",".join(rows2))

def exhaustive_fixture():
    # Use a Python-generated independent expected result for each distinct
    # interpolation fraction, not a second copy of the tested C++ routine.
    # Both expected arrays together fit in near Flash. The fixture is NOT
    # linked into the shipping firmware.
    arrays = []
    for step in (2048,1024):
        stride=step//256
        entries=table(step)
        expected=[root_q14(m,step,entries,True)
                  for m in range(16384,65536,stride)]
        arrays.append("static const uint16_t expected%d[] PROGMEM={%s};" %
                      (step,",".join(map(str,expected))))
    return PREFIX+generated(2048)+generated(1024)+generated_byte(2048)+generated_byte(1024)+"\n".join(arrays)+r"""
static void check(uint32_t b) {
    // Independent integer indexing of the oracle generated on the host.
    const uint8_t exponent=uint8_t((b>>23)&255);
    const uint32_t significand=0x800000UL|(b&0x7fffffUL);
    const uint16_t m=uint16_t(exponent%2 ? significand/512 : significand/256);
    const uint32_t e=uint32_t((uint16_t(exponent)+127)/2)<<23;
    const uint32_t a=e+uint32_t(pgm_read_word(expected2048+(m-16384U)/8)-16384U)*512UL;
    const uint32_t c=e+uint32_t(pgm_read_word(expected1024+(m-16384U)/4)-16384U)*512UL;
    input=fromBits(b);
    require(asBits(lowerByte2048(input))==a);
    require(asBits(lowerByte1024(input))==c);
}
int main() {
    cli();
    fixture_id=2;
    queue_depth=0;
    mark(1);
    // For exponent 127, 16384 buckets with 512 inputs each. For
    // exponent 128, 32768 buckets with 256 inputs each. Test BOTH ends
    // of every bucket; no interior floating value is inferred tested.
    for(uint32_t m=16384;m<65536;++m) {
        const bool odd=m<32768;
        const uint32_t b=(uint32_t(odd?127:128)<<23)
                         +m*(odd?512UL:256UL)-0x800000UL;
        check(b);
        check(b+(odd?511UL:255UL));
    }
    queue_depth=1;
    // Cover the exponent encoding for every legal normal exponent
    // independently, including worst buckets, exact powers and end bits.
    const uint32_t mantissas[]={0,1,255,256,511,512,0x123456,0x7ffffe,0x7fffff};
    for(uint16_t e=1;e<255;++e)
        for(uint8_t j=0;j<sizeof(mantissas)/sizeof(mantissas[0]);++j)
            check((uint32_t(e)<<23)|mantissas[j]);
    mark(129);mark(255);while(true){}
}
"""


def run_exhaustive(cc,out,runner):
    src=out/"exhaustive.cpp";src.write_text(exhaustive_fixture())
    elf=out/"exhaustive.elf"
    run([cc,"-mmcu=atmega2560","-Os","-flto","-std=gnu++11",
         "-ffunction-sections","-fdata-sections",src,"-Wl,--gc-sections","-lm","-o",elf])
    symbols={}
    for line in run([cc.with_name("avr-nm"),"-S","-n",elf]).splitlines():
        m=re.match(r"^([0-9a-f]+)\s+[0-9a-f]+\s+\w\s+(phase|fixture_id|queue_depth)$",line)
        if m:symbols[m[2]]=int(m[1],16)-0x800000
    assert len(symbols)==3
    trace=run([runner,elf,*[hex(symbols[k]) for k in ("phase","fixture_id","queue_depth")]])
    events=[list(map(int,l.split(",")[1:])) for l in trace.splitlines() if l.startswith("E,")]
    assert [row[-1] for row in events]==[1,129,255],events
    (out/"exhaustive-markers.csv").write_text(trace)
    (out/"exhaustive-disassembly.txt").write_text(run([cc.with_name("avr-objdump"),"-d","-z",elf]))
    (out/"exhaustive-size.txt").write_text(run([cc.with_name("avr-size"),"-A",elf]))
    return dict(bucketEndpointInputs=98304,allExponentInputs=254*9,
                checkedRootResults=2*(98304+254*9),elfSha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
                simulationCycles=events[-1][0],scope="compiled AVR endpoints and exponent samples; mathematical bucket proof remains separate")


def shared_fixture():
    entries=table(1024)
    expected=[root_q14(m,1024,entries,True) for m in range(16384,65536,4)]
    normals=sorted({bits(x) for x in (1e-8,1e-6,0.01,0.1,0.25,0.5,1,1.1,2,3,4,10,100,10000,1e9)}
        | {(e<<23)|m for e in (1,2,63,126,127,128,149,150,253,254)
           for m in (0,1,0x123456,0x7fffff)})
    return PREFIX+generated(1024)+generated_shared()+"""
static const uint16_t expected[] PROGMEM={%s};
static const uint32_t samples[] PROGMEM={%s};
""" % (",".join(map(str,expected)),",".join(hex(b)+"UL" for b in normals))+r"""
static void check(uint32_t b) {
    const uint8_t exponent=uint8_t((b>>23)&255);
    const uint32_t sig=0x800000UL|(b&0x7fffffUL);
    const uint16_t m=uint16_t(exponent%2 ? sig/512 : sig/256);
    const uint32_t e=uint32_t((uint16_t(exponent)+127)/2)<<23;
    const uint16_t r=pgm_read_word(expected+(m-16384U)/4);
    const uint32_t lo=e+uint32_t(r-16384U)*512UL;
    const uint16_t u=r+6U>32768U?32768U:r+6U;
    const uint32_t hi=e+uint32_t(u-16384U)*512UL;
    input=fromBits(b);
    require(asBits(shared98(input,false))==lo);
    require(asBits(shared98(input,true))==hi);
}
int main() {
    cli();fixture_id=3;queue_depth=0;
    for(uint8_t i=0;i<sizeof(samples)/sizeof(samples[0]);++i) {
        queue_depth=i;input=fromBits(pgm_read_dword(samples+i));
        float x=input;mark(1);output=shared98(x,false);mark(129);
        x=input;mark(2);output=shared98(x,true);mark(130);
    }
    const uint32_t exceptional[]={0,0x80000000UL,1,0x7fffffUL,0x7f800000UL,0xbf800000UL,0x7fc00000UL};
    for(uint8_t i=0;i<sizeof(exceptional)/sizeof(exceptional[0]);++i) {
        input=fromBits(exceptional[i]);float x=input;
        float ref=sqrtf(x),a=shared98(x,false),b=shared98(x,true);
        require(isnan(ref)?isnan(a)&&isnan(b):asBits(ref)==asBits(a)&&asBits(ref)==asBits(b));
    }
    fixture_id=4;queue_depth=0;mark(3);
    for(uint32_t m=16384;m<65536;++m) {
        const bool odd=m<32768;
        const uint32_t b=(uint32_t(odd?127:128)<<23)+m*(odd?512UL:256UL)-0x800000UL;
        check(b);check(b+(odd?511UL:255UL));
    }
    const uint32_t mantissas[]={0,1,255,256,511,512,0x123456,0x7ffffe,0x7fffff};
    for(uint16_t e=1;e<255;++e)
        for(uint8_t j=0;j<sizeof(mantissas)/sizeof(mantissas[0]);++j)
            check((uint32_t(e)<<23)|mantissas[j]);
    mark(131);mark(255);while(true){}
}
"""


def run_shared(cc,out,runner):
    src=out/"shared-root.cpp";src.write_text(shared_fixture())
    elf=out/"shared-root.elf"
    run([cc,"-mmcu=atmega2560","-Os","-flto","-std=gnu++11",
         "-ffunction-sections","-fdata-sections",src,"-Wl,--gc-sections","-lm","-o",elf])
    nm=run([cc.with_name("avr-nm"),"-S","-n",elf])
    symbols={}
    for line in nm.splitlines():
        m=re.match(r"^([0-9a-f]+)\s+[0-9a-f]+\s+\w\s+(phase|fixture_id|queue_depth)$",line)
        if m:symbols[m[2]]=int(m[1],16)-0x800000
    assert len(symbols)==3
    # One physical table, one non-cloned body; the large oracle is fixture-only.
    table_symbols=[l for l in nm.splitlines() if "roots1024" in l]
    body_symbols=[l for l in nm.splitlines() if "shared98" in l]
    assert len(table_symbols)==len(body_symbols)==1,(table_symbols,body_symbols)
    assert int(table_symbols[0].split()[1],16)==98
    trace=run([runner,elf,*[hex(symbols[k]) for k in ("phase","fixture_id","queue_depth")]])
    events=[list(map(int,l.split(",")[1:])) for l in trace.splitlines() if l.startswith("E,")]
    assert [r[-1] for r in events[-3:]]==[3,131,255]
    stats={1:[],2:[]}
    assert len(events[:-3])%2==0
    for a,b in zip(events[:-3:2],events[1:-3:2]):
        assert a[1:3]==b[1:3] and a[3] in stats and b[3]==a[3]+128
        stats[a[3]].append(b[0]-a[0])
    assert all(stats.values())
    (out/"shared-root-markers.csv").write_text(trace)
    (out/"shared-root-disassembly.txt").write_text(run([cc.with_name("avr-objdump"),"-d","-z",elf]))
    (out/"shared-root-symbols.txt").write_text(nm)
    (out/"shared-root-size.txt").write_text(run([cc.with_name("avr-size"),"-A",elf]))
    return dict(bucketEndpointInputs=98304,allExponentInputs=2286,
                checkedRootResults=201180,exceptionalInputs=7,tableBytes=98,
                sharedBodyBytes=int(body_symbols[0].split()[1],16),
                cycles={name:dict(n=len(v),minimum=min(v),median=statistics.median(v),maximum=max(v))
                        for name,v in zip(("lower","upper"),stats.values())},
                elfSha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
                simulationCycles=events[-1][0],scope="isolated compiled shared function, not a planner gate")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--compiler",type=Path)
    a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    report={"scope":"isolated research; no production call site or motion qualification",
            "rootBounds":[bound(step,table(step)) for step in (4096,2048,1024,512)],
            "byteFractionBounds":[bound(step,table(step),True) for step in (2048,1024)],
            "directionalBounds":[directional_bound(step,table(step)) for step in (2048,1024)],
            "transitionEffects":[transition_effects(step,table(step)) for step in (2048,1024)],
            "historicalSourceSha256":hashlib.sha256(HISTORY.read_bytes()).hexdigest()}
    if a.compiler:
        cc=a.compiler.resolve()
        assert "7.3.0" in run([cc,"--version"]).splitlines()[0]
        src=out/"fixture.cpp";src.write_text(fixture())
        elf=out/"fixture.elf"
        run([cc,"-mmcu=atmega2560","-Os","-flto","-std=gnu++11","-ffunction-sections",
             "-fdata-sections",src,"-Wl,--gc-sections","-lm","-o",elf])
        symbols={}
        for line in run([cc.with_name("avr-nm"),"-S","-n",elf]).splitlines():
            m=re.match(r"^([0-9a-f]+)\s+[0-9a-f]+\s+\w\s+(phase|fixture_id|queue_depth)$",line)
            if m:symbols[m[2]]=int(m[1],16)-0x800000
        assert len(symbols)==3
        with tempfile.TemporaryDirectory() as d:
            runner=Path(d)/"simavr"
            run(["cc","-O2",RUNNER,"-lsimavr","-lelf","-o",runner])
            trace=run([runner,elf,*[hex(symbols[k]) for k in ("phase","fixture_id","queue_depth")]])
            report["compiledEndpointSweep"]=run_exhaustive(cc,out,runner)
            report["compiledShared98"]=run_shared(cc,out,runner)
        (out/"markers.csv").write_text(trace)
        (out/"disassembly.txt").write_text(run([cc.with_name("avr-objdump"),"-d","-z",elf]))
        (out/"size.txt").write_text(run([cc.with_name("avr-size"),"-A",elf]))
        stats={i:[] for i in range(1,8)}; pending=None; done=False
        for line in trace.splitlines():
            if not line.startswith("E,"): continue
            t,f,i,m=map(int,line.split(",")[1:])
            assert m!=254,(f,i)
            if m==255:done=True;break
            if m<128:
                assert pending is None
                pending=(t,f,i,m)
            else:
                assert pending and pending[1:]==(f,i,m-128)
                stats[m-128].append(t-pending[0]);pending=None
        assert done and pending is None and all(stats.values())
        report["cycles"]={name:dict(n=len(v),minimum=min(v),median=statistics.median(v),maximum=max(v))
                          for name,v in zip(("sqrtf","lower50B","lower98B","lroundf","positiveRound","byteLower50B","byteLower98B"),stats.values())}
        report["elfSha256"]=hashlib.sha256(elf.read_bytes()).hexdigest()
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
