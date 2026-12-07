#!/usr/bin/env python3
"""Exhaustive FastIO MMIO replay plus optional real AVR instruction comparison.

No hardware access. The pin-order oracle is transcribed from the pre-template
FastIO map (5fcc257c), by physical port bit, independently of the new header.
The AVR probe uses avr-libc PINx/DDRx/PORTx names as an independent address oracle.
The production linked images and timing gates remain mandatory.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"
HOST = os.environ.get("CXX", "c++")
# Row index is the physical bit number. PG6/PG7 are not GPIO pins.
PORTS = {
    "A": (0x20, [22,23,24,25,26,27,28,29]),
    "B": (0x23, [53,52,51,50,10,11,12,13]),
    "C": (0x26, [37,36,35,34,33,32,31,30]),
    "D": (0x29, [21,20,19,18,92,93,94,38]),
    "E": (0x2c, [0,1,91,5,2,3,97,90]),
    "F": (0x2f, [54,55,56,57,58,59,60,61]),
    "G": (0x32, [41,40,39,95,96,4]),
    "H": (0x100,[17,16,86,6,7,8,9,85]),
    "J": (0x103,[15,14,80,98,81,82,83,84]),
    "K": (0x106,[62,63,64,65,66,67,68,69]),
    "L": (0x109,[49,48,47,46,45,44,43,42]),
}
PINS = [(n,p,addr,b) for p,(addr,nums) in PORTS.items()
        for b,n in enumerate(nums)]
assert len(PINS)==len({p[0] for p in PINS})==86

IO = r"""
#pragma once
#include <stdint.h>
extern volatile uint8_t mmio[0x110];
#define _SFR_MEM8(address) (mmio[(address)])
"""
HOST_CODE = r"""
#include <cassert>
#include <cstdint>
#include "FastIO.h"

volatile uint8_t mmio[0x110];
uint8_t expected[0x110];

void seed(unsigned value) {
    for (unsigned i=0;i<sizeof mmio;++i)
        mmio[i]=expected[i]=uint8_t(value+i*37);
}
void equal() {
    for (unsigned i=0;i<sizeof mmio;++i)
        assert(mmio[i]==expected[i]);
}
template<int Number, uint16_t Address, uint8_t Bit>
void check() {
    using P = Gpio::Pin<Number>;
    static_assert(P::bit==Bit && P::mask==(1u<<Bit),"wrong GPIO bit");
    static_assert(P::inputAddress==Address && P::outputAddress==Address+2
                  && P::ioAddress==Address+2-0x20,"wrong GPIO address");
    assert(&P::inputRegister()==&mmio[Address]);
    assert(&P::directionRegister()==&mmio[Address+1]);
    assert(&P::outputRegister()==&mmio[Address+2]);
    constexpr uint8_t bit=1u<<Bit;
    for (unsigned v=0;v<256;++v) {
        seed(v); assert(P::read()==bool(expected[Address]&bit)); equal();
        seed(v); P::high(); expected[Address+2]|=bit; equal();
        seed(v); P::low(); expected[Address+2]&=~bit; equal();
        seed(v); P::setInput(); expected[Address+1]&=~bit; equal();
        seed(v); P::setOutput(); expected[Address+1]|=bit; equal();
        seed(v); P::write(false); expected[Address+2]&=~bit; equal();
        seed(v); P::write(true); expected[Address+2]|=bit; equal();
        const uint16_t raw = v ? 0x8000u : 0u;
        seed(v); P::write(raw);
        if(v) expected[Address+2]|=bit; else expected[Address+2]&=~bit;
        equal();
    }
}
int main() {
"""
def no_legacy_production_gpio():
    # Ignore comments and literals; the retired API must not survive as a
    # fallback or a second implementation. Historical evidence is not scanned.
    comments = r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
    legacy = re.compile(r'\b(?:DIO\d+_(?:PIN|RPORT|WPORT|DDR)|_?(?:READ|WRITE|SET_INPUT|SET_OUTPUT|PULLUP|IO_PORT|IO_BIT|STEP_WITH_COUNT)|LCD_WRITE|PANEL_AXIS_KEY|UI_KEYS_INIT_BUTTON_LOW|UI_KEYS_BUTTON_LOW|DRV8711_SET_SELECT|DRV8711_INIT_SELECT|MASK)\b')
    for path in FW.iterdir():
        if path.suffix not in (".h", ".cpp", ".ino", ".c", ".S"):
            continue
        code = re.sub(comments, " ", path.read_text())
        assert not legacy.search(code), (path, legacy.search(code).group())
    print("FastIO production token-pasting and legacy GPIO macros absent")

def host_probe():
    with TemporaryDirectory(prefix="rfx-fastio-host-") as directory:
        tmp=Path(directory)
        (tmp/"avr").mkdir()
        (tmp/"avr/io.h").write_text(IO)
        src=tmp/"probe.cpp"
        src.write_text(HOST_CODE+"".join(
            f"check<{n},{addr},{b}>();\n" for n,p,addr,b in PINS)+"}\n")
        flags=[HOST,"-std=c++11","-O2","-Wall","-Wextra","-Werror",
               "-D__AVR_ATmega2560__","-I",str(tmp),"-I",str(FW)]
        exe=tmp/"probe"
        subprocess.run(flags+[str(src),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
        invalid=sorted(set(range(99))-{n for n,p,a,b in PINS})+[-1,99]
        for n in invalid:
            src.write_text(f'#include "FastIO.h"\nvoid fail() {{ Gpio::Pin<{n}>::high(); }}\n')
            res=subprocess.run(flags+["-fsyntax-only",str(src)],
                               capture_output=True,text=True)
            assert res.returncode and "incomplete" in res.stderr.lower(),(n,res.stderr)
        print(f"FastIO: {len(PINS)} pins x 256 register patterns x 8 operations PASS; "
              f"{len(invalid)} invalid pin instantiations rejected")

def avr_code(typed):
    rows=['#include <avr/io.h>', '#include <stdint.h>', '#include "FastIO.h"']
    for n,p,addr,b in PINS:
        pin=f"Gpio::Pin<{n}>"
        mask=f"_BV({b})"
        raw=[
            ("high","void","",f"PORT{p} |= {mask};"),
            ("low","void","",f"PORT{p} &= ~{mask};"),
            ("read","bool","",f"return bool(PIN{p} & {mask});"),
            ("input","void","",f"DDR{p} &= ~{mask};"),
            ("output","void","",f"DDR{p} |= {mask};"),
            ("write","void","uint16_t v",f"if(v) PORT{p} |= {mask}; else PORT{p} &= ~{mask};"),
            ("masked","void","uint16_t v",f"if(v & 0x8000u) PORT{p} |= {mask}; else PORT{p} &= ~{mask};"),
            ("address","uint16_t","",f"return _SFR_MEM_ADDR(PORT{p});"),
            ("ioaddress","uint16_t","",f"return _SFR_IO_ADDR(PORT{p});"),
        ]
        operations=[
            f"{pin}::high();",f"{pin}::low();",f"return {pin}::read();",
            f"{pin}::setInput();",f"{pin}::setOutput();",f"{pin}::write(v);",
            f"{pin}::write(v & 0x8000u);",f"return {pin}::outputAddress;",
            f"return {pin}::ioAddress;",
        ]
        for (name,result,args,body),new in zip(raw,operations):
            rows.append(f'extern "C" {result} probe_{n}_{name}({args}) '
                        f'{{ {new if typed else body} }}')
    return "\n".join(rows)+"\n"

def disassembly(text):
    functions={}
    current=None
    for line in text.splitlines():
        label=re.match(r"^[0-9a-f]+ <(probe_\w+)>:$",line)
        if label:
            current=label[1]
            functions[current]=[]
        elif line.startswith("Disassembly of section"):
            current=None
        elif current is not None:
            op=re.match(r"^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2}\s+)+)\s*(\w+)\b(.*)$",line)
            if op:
                functions[current].append((op[1].split(),op[2],op[3].split(";")[0].strip()))
    return functions

def avr_probe():
    cli=shutil.which("arduino-cli")
    if not cli:
        print("FastIO AVR comparison skipped: arduino-cli not installed (host-only)")
        return
    props=subprocess.check_output([cli,"compile","--fqbn","arduino:avr:mega:cpu=atmega2560",
                                    "--show-properties=expanded",str(FW)],text=True)
    bindir=Path(dict(s.split("=",1) for s in props.splitlines() if "=" in s)["compiler.path"])
    suffix=".exe" if os.name=="nt" else ""
    cxx=bindir/("avr-g++"+suffix)
    objdump=bindir/("avr-objdump"+suffix)
    results=[]
    with TemporaryDirectory(prefix="rfx-fastio-avr-") as directory:
        tmp=Path(directory)
        src=tmp/"probe.cpp"
        obj=tmp/"probe.o"
        for typed in (False,True):
            src.write_text(avr_code(typed))
            subprocess.run([str(cxx),"-mmcu=atmega2560","-std=gnu++11","-Os",
                            "-ffunction-sections","-fno-ipa-icf","-Wall","-Wextra","-Werror",
                            "-I",str(FW),"-c",str(src),"-o",str(obj)],check=True)
            results.append(disassembly(subprocess.check_output([str(objdump),"-d","-z",str(obj)],text=True)))
    old,new=results
    assert old.keys()==new.keys() and len(old)==86*9,(len(old),len(new))
    diffs=[]
    for n,p,addr,b in PINS:
        for op in ("high","low","read","input","output","write","masked","address","ioaddress"):
            key=f"probe_{n}_{op}"
            if old[key]!=new[key]:
                diffs.append(key)
                print(key,"legacy:",old[key],"typed:",new[key])
            # Constant bit operations must remain the exact original machine code.
            if op in ("high","low","input","output","address","ioaddress"):
                assert old[key]==new[key],key
            if addr<0x100 and op in ("high","low","input","output"):
                expected="sbi" if op in ("high","output") else "cbi"
                assert [x[1] for x in new[key]]==[expected,"ret"],(key,new[key])
            assert not any(x[1] in ("call","rcall","icall","eicall") for x in new[key]),key
    print(f"FastIO AVR -Os object comparison: {len(old)-len(diffs)}/{len(old)} identical instruction sequences; "
          f"{len(diffs)} variable/read differences reported for linked review")
    # This is not a full-image LTO/latency comparison.

if __name__=="__main__":
    no_legacy_production_gpio()
    host_probe()
    avr_probe()
