#!/usr/bin/env python3
"""CU-040: independent literal boundary oracles against actual UART/framer/report source.

No production substitutions, no private access, no hardware timing claim.
The canonical serial-protocol replay remains responsible for complete admission,
ACK/retry/deadline/terminal/M112 integration, not the extracted framer alone.
"""
from pathlib import Path
import os
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "Repetier"
cpp = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <vector>
#include "ResendEnvelope.h"
#include "ThermalEmergencyReport.h"

#define F_CPU 16000000UL
#define _BV(bit) (1U << (bit))
#define ISR(vector) void vector()
enum { FE0=4, DOR0=3, UPE0=2, TXEN0=3, RXEN0=4, UDRIE0=5, RXCIE0=7 };
enum { UCSZ00=1, UCSZ01=2 };
volatile uint8_t UCSR0C, UCSR0A, UCSR0B, UBRR0H, UBRR0L, UDR0;
volatile uint8_t SREG=0x80;
void cli() { SREG &= 0x7f; }
#include "uart.inc"
#include "frame.inc"

static void put(uint8_t byte) {
    UCSR0A=0;
    UDR0=byte;
    USART0_RX_vect();
}
static void take(uint8_t byte) {
    USART0_UDRE_vect();
    assert(UDR0==byte);
}
static void rx() {
    static_assert(UsbSerial::receiveCapacity==127, "fixed RX usable capacity");
    for(unsigned phase=0;phase<128;++phase) {
        UsbSerial::begin();
        for(unsigned i=0;i<phase;++i) { put(uint8_t(i)); assert(UsbSerial::read()==int(i)); }
        for(unsigned i=0;i<127;++i) put(uint8_t(i+17));
        auto view=UsbSerial::snapshotReceive();
        assert(view.tail==phase && view.size==127 && !UsbSerial::lossFlags());
        for(unsigned i=0;i<127;++i) assert(view[uint8_t(i)]==uint8_t(i+17));
        put(0xee);
        assert(UsbSerial::lossFlags()==1 && UsbSerial::transportFailed());
        for(unsigned i=0;i<127;++i) assert(UsbSerial::read()==uint8_t(i+17));
        put(0xdd);
        assert(UsbSerial::read()==-1 && UsbSerial::lossFlags()==1);
    }
}
static void tx() {
    unsigned cases=0;
    char data[64];
    for(unsigned i=0;i<64;++i) data[i]=char(128+i);
    for(unsigned phase=0;phase<64;++phase) {
        for(unsigned used=0;used<64;++used) {
            for(unsigned n=62;n<=64;++n) {
                UsbSerial::begin();
                for(unsigned i=0;i<phase;++i) { assert(UsbSerial::tryWrite(7)); take(7); }
                assert(UsbSerial::transmitFree()==63);
                for(unsigned i=0;i<used;++i) assert(UsbSerial::tryWrite(uint8_t(i)));
                assert(UsbSerial::transmitFree()==63-used);
                const bool fit=used+n<=63;
                assert(UsbSerial::tryWriteSpan(data,uint8_t(n))==fit);
                assert(UsbSerial::transmitRetired()==phase);
                assert(UsbSerial::transmitFree()==63-used-(fit?n:0));
                for(unsigned i=0;i<used;++i) take(uint8_t(i));
                if(fit) for(unsigned i=0;i<n;++i) take(uint8_t(data[i]));
                USART0_UDRE_vect();
                assert(!(UCSR0B&_BV(UDRIE0)));
                assert(UsbSerial::transmitFree()==63);
                assert(UsbSerial::transmitRetired()==phase+used+(fit?n:0));
                ++cases;
            }
        }
    }
    assert(cases==12288);
    // Retired counts wrap, not physical-wire completion.
    UsbSerial::begin();
    for(unsigned i=0;i<65540;++i) {
        assert(UsbSerial::tryWrite(uint8_t(i)));
        assert(UsbSerial::transmitRetired()==uint16_t(i));
        take(uint8_t(i));
        assert(UsbSerial::transmitRetired()==uint16_t(i+1));
    }
}
static void report() {
    for(unsigned n=60;n<=64;++n) {
        ThermalEmergency::ReportLine line;
        for(unsigned i=0;i<n;++i) line.character('x');
        const bool ok=line.finish();
        assert(ok==(n<=61));
        assert(line.size()==(n<=61?n+2:63));
        if(ok) {
            assert(line.data()[n]=='\r' && line.data()[n+1]=='\n');
            UsbSerial::begin();
            assert(UsbSerial::tryWrite(7));
            assert(UsbSerial::tryWriteSpan(line.data(),line.size())==(n==60));
        }
    }
    ThermalEmergency::ReportLine exact;
    for(unsigned i=0;i<61;++i) exact.character('x');
    assert(exact.finish() && exact.size()==63);
    UsbSerial::begin();
    assert(UsbSerial::tryWriteSpan(exact.data(),exact.size()));
    for(unsigned i=0;i<61;++i) take('x');
    take('\r'); take('\n');
}
// Independent raw V1/V2 flags and a modulo-255 checksum, not generated
// using production masks, size(), textCapacity or receive capacity.
static void finish(std::vector<uint8_t>& b) {
    unsigned a=0,c=0;
    for(auto byte:b) { a=(a+byte)%255; c=(c+a)%255; }
    b.push_back(uint8_t(a)); b.push_back(uint8_t(c));
}
static std::vector<uint8_t> v2(unsigned declared,bool xy) {
    std::vector<uint8_t> b={uint8_t(xy?0x9b:0x83),0x90,0,0,uint8_t(declared),0x34,0x12,117,0};
    if(xy) b.insert(b.end(),8,0);
    // Current clipped wire shape for an invalid declaration >=80.
    b.insert(b.end(),declared<80?declared:79,'Q');
    finish(b);
    return b;
}
static void frameCheck(const std::vector<uint8_t>& b,bool trusted) {
    assert(BinaryFrame::size(b.data())==b.size());
    assert(BinaryFrame::validChecksum(b.data(),uint8_t(b.size())));
    const auto e=ResendEnvelope::binary(b.data(),uint8_t(b.size()));
    assert((e.mode==ResendEnvelope::Mode::Binary)==trusted);
    if(trusted) assert(e.line==0x1234 && !e.verified);
    ReceiveFrame f{};
    // Append itself assumes caller admission. Do not write byte 97 into a
    // 96-byte array. Canonical and preview caller guards tested separately.
    for(unsigned i=0;i<b.size() && i<96;++i)
        assert(f.append(b[i],false)==(i+1==b.size()));
    assert(f.length==(b.size()<=96?b.size():96));
}
static void frames() {
    static_assert(sizeof(frame.bytes)==96,"fixed shared physical frame");
    static_assert(BinaryFrame::textCapacity==80,"independent text field");
    // V2 text + two floats: 19 bytes fixed, text 76..78 -> 95..97.
    for(unsigned n=95;n<=97;++n) {
        auto b=v2(n-19,true);
        assert(b.size()==n);
        frameCheck(b,n<=96);
    }
    for(unsigned n: {0u,78u,79u,80u,255u}) frameCheck(v2(n,false),n<80);
    std::vector<uint8_t> b={0x83,0x80,0x34,0x12,117};
    b.insert(b.end(),16,'Q');finish(b);
    assert(b.size()==23); frameCheck(b,true);
    for(unsigned n=95;n<=97;++n) {
        ReceiveFrame f{};
        for(unsigned i=0;i<n && i<96;++i)
            assert(f.append(i+1==n?'\n':'X',false)==(i+1==n));
        assert(f.length==(n<=96?n:96));
    }
}
int main() {
    rx(); tx(); report(); frames();
    std::puts("CU-040: 128 RX phases, 12288 TX span cases, 65540 retirements, report and V1/V2/ASCII frame boundaries PASS");
}
"""

with tempfile.TemporaryDirectory(prefix="cu040-") as tmp:
    d = Path(tmp)
    uart = (src / "UsbSerial.cpp").read_text(encoding="utf-8")
    (d / "uart.inc").write_text(re.sub(r"^#include <avr/\w+\.h>\n", "", uart, flags=re.M), encoding="utf-8")
    receiver = (src / "GCodeInput.cpp").read_text(encoding="utf-8")
    start = "CommandQueue commandQueue;"
    end = "// Invalidate on every canonical read."
    assert receiver.count(start) == receiver.count(end) == 1
    fragment = receiver.split(start,1)[1].split(end,1)[0]
    assert "struct ReceiveFrame" in fragment and "} frame;" in fragment
    (d / "frame.inc").write_text(fragment, encoding="utf-8")
    (d / "test.cpp").write_text(cpp, encoding="utf-8")
    exe = d / "cu040"
    subprocess.run([os.environ.get("CXX","c++"), "-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-fsanitize=undefined","-fno-sanitize-recover=all",
                    "-I",str(src),"-I",str(d),str(d/"test.cpp"),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True,timeout=30)
