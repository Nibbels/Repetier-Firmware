"""Standalone AVR arithmetic study, no downloads or firmware build. Python 3.9+."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from statistics import median
import argparse
import hashlib
import math
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0,str(ROOT / "tools/avr-motion-diagnostics"))
from linked_motion import Image, CPU

BOARD = "RF2000v2"
COMPILER = "54a54bdaed28c0c1581e4d9e19943cd84391167ebd7aeb4eb1944be55b4bf710"


def encode(x):
    return struct.unpack("<I",struct.pack("<f",x))[0]


def decode(x):
    return struct.unpack("<f",struct.pack("<I",x))[0]


def build(tools, directory, symbols=(), defines=(), size_only=False):
    def run(name, *args):
        return subprocess.check_output([tools/("avr-"+name),*args],cwd=HERE)

    elf = Path(directory)/"probe.elf"
    # Compile both original inline helpers without pulling in the board,
    # pin mappings, timers, or a duplicate implementation.
    hal = (ROOT/"Repetier/HAL.h").read_text()
    helpers = hal[hal.index("    static inline int32_t Div4U2U"):
                  hal.index("    static int32_t CPUDivU2")]
    (Path(directory)/"hal_arithmetic.h").write_text("struct ProbeHAL {\n"+helpers+"};\n")
    end = ["-Wl,--gc-sections", *("-Wl,-u,"+s for s in symbols)] if symbols else []
    run("g++","-Os","-flto","-fno-exceptions","-fno-threadsafe-statics","-std=gnu++11",
        "-mmcu=atmega2560","-DNDEBUG","-ffunction-sections","-fdata-sections",
        "-Wall","-Wextra","-Werror","-I../../Repetier","-I"+str(directory),*defines,
        "avr_probe.cpp","-lm",*end,"-o",elf)
    text, data, bss = map(int,run("size",elf).splitlines()[1].split()[:3])
    if size_only:
        return text+data, data+bss
    print("Probe ELF text/data/bss",text,data,bss)
    blob = BytesIO()
    with zipfile.ZipFile(blob,"w") as z:
        z.writestr(BOARD+"/symbols.txt",run("nm","-n","-S","-C",elf))
        z.writestr(BOARD+"/disassembly.txt",run("objdump","-d","-C",elf))
        z.writestr(BOARD+"/build/Repetier.ino.hex",run("objcopy","-O","ihex","-R",".eeprom",elf,"/dev/stdout"))
    return Image(blob,BOARD)


class Trial:
    def __init__(self,img):
        self.img = img
        self.ram = img.initial[:]
        self.stats = defaultdict(list)

    def call(self, name, x=0, label=None):
        c = CPU(self.img)
        c.mem = self.ram
        c.r[22:26] = struct.pack("<I",x)
        c.r[2:18] = bytes(range(2,18))
        c.r[28:30] = b"\x55\xaa"
        c.sreg = 128
        y = c.run(self.img.symbols[name+"44"])
        assert c.r[1] == 0 and c.r[2:18] == bytes(range(2,18))
        assert c.r[28:30] == b"\x55\xaa" and c.flag(7) and not c.edges
        self.stats[label or name].append((c.cy,0x21ff-c.minsp))
        return y

    def put(self, name, data):
        start = self.img.addr(name+"44")
        assert len(data) == self.img.sizes[name+"44"]
        self.ram[start:start+len(data)] = data

    def report(self):
        for label, rows in self.stats.items():
            ticks = [a for a,_ in rows]
            print(f"{label:19} n={len(rows):3} clocks {min(ticks):5}/{median(ticks):7.1f}/"
                  f"{max(ticks):5}   stack {max(b for _,b in rows):3}")


def record(steps, a, peak):
    # Positive X, step scale 160. Explicit binary32 rounding mirrors Scale.
    distance = decode(encode(steps*decode(encode(1/160))))
    speed = encode(distance*decode(encode(peak/steps)))
    return struct.pack("<IIHH8IH5B",steps,a,peak,peak,steps,0,0,0,
                       encode(distance),speed,speed,0,0,0,17,0,0,0)


def elementary(t):
    # Non-reduced powers-of-two aligned squared XY distances from two
    # edges of the prepared circle. Include near-range and tie cases.
    for pair in ((46116861558663424,46297005549126953),
                 (2634605860529111625,2640190246924069120),
                 (2**63-1,2**63-2),(2**62,2**63-1),(2,1),(3,5)):
        for n,d in (pair,pair[::-1]):
            t.put("wide",struct.pack("<QQ",n,d))
            k = ((n<<31)//d) & 0xffffffff
            assert t.call("coefficient") == k
            t.put("entry",struct.pack("<I",k))
            for e in (0,1,15238**2,31250**2,31250**2-1,1<<29,123456789):
                q = e*n//d
                uncertain = k and e*k//2**31 != (e*k+max(0,e-1))//2**31
                kind = "residual" if uncertain else "direct"
                assert t.call("transfer",e,"transfer "+kind) == q
                label = "small" if d<2**32 else ("wide" if d<=2**62 else "other")
                assert t.call("single",e,"single "+label) == q
    for x in (0,1,7,256,15238,31250,32768,65535):
        assert t.call("squareHAL",x) == t.call("squareCpp",x) == x*x
    for d in (1,3,160,511,8192,31250,32768):
        t.put("ratio",struct.pack("<HHI",1,d,0))
        for x in (0,123,65535,65536,16000000,16777215,16777216,31250**2,2147483647):
            width = max(16,(x.bit_length()+7)//8*8)
            for name in ("divideHAL","divideCpp"):
                assert t.call(name,x,f"{name} {width} bit") == x//d
    # A 16-bit intermediate remainder loses a bit on the last shift.
    # Keep the counterexample, allow a future upstream fix to pass too.
    for d in (32768,32769,65535):
        t.put("ratio",struct.pack("<HHI",1,d,0))
        for x in (65535,65536,65537,16777216,31250**2,4294967295):
            assert t.call("guarded",x) == x//d
        if d == 65535:
            print("Div4U2U 65536/65535:",t.call("divideHAL",65536),"reference",65536//d)
    for i in range(16):
        t.put("sample",record(16,152380,15238-i))
        assert t.call("validate")
    err = defaultdict(float)
    inputs = [0.0000390625,0.01,0.02,0.0625,0.125,0.5,1,1.0625,1.5,2,3,3.99999,4,
              16,256,1e4,1e6,1e8,976562500]
    for v in inputs:
        x = encode(v)
        root = math.sqrt(decode(x))
        for name in ("sqrt","upper","inv","upperInv","quake","quake2","table"):
            y = decode(t.call(name,x))
            ref = root if name in ("sqrt","upper") else 1/root
            error = y/ref-1
            err[name] = max(err[name],abs(error))
            assert abs(error) < 0.002
            if name in ("table","upperInv"): assert error <= 1e-7
            if name == "upper": assert error >= 0
    print("Sample max relative errors",dict(err))
    for n in (1,2,4,8,15,16,17,32,63,64,128,255,256,257,65536):
        for a in (152380,8421504,8421505):
            t.put("sample",record(n,a,15238))
            expected = min(31250**2,2*a*n)
            group = "small" if n<=255 and a<=8421504 else "wide"
            for name in ("gain","rawGain"):
                assert t.call(name,label=name+" "+group)==expected
        for v in (16000000,15238):
            raw = t.call("per",encode(v))
            power = n<=256 and not n&(n-1)
            assert t.call("shift",encode(v),"shift "+("hit" if power else "miss")) == raw
            assert raw == encode(v/n)
    for num, den in ((1,2),(2,1),(1,1),(256,481),(481,256),(65521,65519),
                     (65534,65535),(32768,65535),(65535,32768),(3,5),(5,3)):
        fraction = ((num%den)<<32)//den
        t.put("ratio",struct.pack("<HHI",num,den,fraction))
        assert t.call("prep") == fraction
        k = ((num<<31)//den) & 0xffffffff
        t.put("entry",struct.pack("<I",k))
        for e in (6400**2,15238**2,1,0,31250**2,65535,65536):
            exact = e*num//den
            safe = not k or (e*k>>31) == ((e*k+max(0,e-1))>>31)
            assert t.call("certified",e) == (exact if safe else 0xffffffff)
            for name in ("project","split","fixed"):
                assert t.call(name,e) == exact, (num,den,e,name)
            near = t.call("cached",e)
            assert t.call("once",e) == near
            assert 0 <= exact-near <= (e+65535)//65536


def rolling(t, mode, n, length=16):
    assert not t.call("reset")
    # Reach steady state including a full rotation of the physical ring.
    a = 152380
    gain = 2*a*length
    peaks = {"X":1, "feeds":5, "six":6, "inline":127}[mode]
    tag = f"{mode}-{n}x{length}"
    def add(i, label):
        t.put("sample",record(length,a,15238-i%peaks))
        return t.call("append",label=label)
    for i in range(n):
        assert add(i,"prime") == i+1
    assert t.call("seal",label="initial seal") == 2*gain
    for j in range(96):
        mark = "startup" if j < 48 else tag
        assert t.call("pop",label="pop") == n-1
        e = t.call("seal",label="seal "+mark)
        assert e == min(j+3,n-3)*gain, (tag,j,e)
        assert add(n+j,"append "+mark) == n
        if j >= 48:
            # At the plateau both boundaries have the same energy. Use
            # the newly sealed record, not the one appended to the tail.
            t.put("sample",record(length,a,15238-(j+2)%peaks))
            t.put("entry",struct.pack("<I",e))
            t.put("exit",struct.pack("<I",e))
            assert t.call("target",label="target plateau") == e
            labels = ("pop","seal "+mark,"append "+mark,"target plateau")
            cycles, stack = zip(*(t.stats[key][-1] for key in labels))
            t.stats["total "+tag].append((sum(cycles),max(stack)))
    # Equal entry and exit on the plateau. No ISR, receive, frame
    # handling, G1 preparation or foreground work is subtracted here.
    r = math.isqrt(e)
    span = length*((16000000+r-1)//r)
    costs = [v for v,_ in t.stats["total "+tag]]
    print(f"{tag:16} nominal {span:5} clocks, {sum(v>span for v in costs)}/48 over, "
          f"smallest difference {span-max(costs)}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--avr-bin",required=True,type=Path)
    args = parser.parse_args()
    tools = args.avr_bin.resolve()
    assert hashlib.sha256((tools/"avr-g++").read_bytes()).hexdigest() == COMPILER
    with tempfile.TemporaryDirectory() as tmp:
        t = Trial(build(tools,tmp))
        elementary(t)
        t.report()
        for selected in ("main","sqrt44","upper44","inv44","quake44","table44"):
            print("Isolated flash/static",selected,build(tools,tmp,(selected,),size_only=True))
        # Measure the exact same linked images used for the size comparison.
        commands = ("reset44","pop44","seal44","append44","target44")
        hal = ("-DTASK44_HAL_SQUARE",)
        for defines in ((),hal,hal+("-DTASK44_POWER_STEPS",),hal+("-DTASK44_KEYS=5",),
                        hal+("-DTASK44_KEYS=5","-DTASK44_WIDTH=4"),
                        hal+("-DTASK44_KEYS=3","-DTASK44_WIDTH=4")):
            print("Rolling probe",defines)
            t = Trial(build(tools,tmp,commands,defines))
            for scenario in (("X",24),("X",48),("feeds",48),("six",48),("inline",48),
                             ("X",48,4),("inline",48,4),("inline",48,15)):
                rolling(t,*scenario)
            t.report()
