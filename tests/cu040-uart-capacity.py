#!/usr/bin/env python3
"""CU-040: independent literal boundary oracles against actual UART/framer/report source.

Actual baseline source is unmodified. Mutations run only in temporary test copies.
No private access, no hardware timing claim.
The canonical serial-protocol replay remains responsible for complete admission,
ACK/retry/deadline/terminal/M112 integration, not the extracted framer alone.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "Repetier"
cpp = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
#include "ResendPolicy.h"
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
    static_assert(UsbSerial::receiveCapacity==255, "fixed RX usable capacity");
    static_assert(UsbSerial::hostReceiveCredit==127 && UsbSerial::receiveVisitLimit==127,
                  "RX storage may not change host credit or foreground budget");
    for(unsigned phase=0;phase<256;++phase) {
        UsbSerial::begin();
        for(unsigned i=0;i<phase;++i) { put(uint8_t(i)); assert(UsbSerial::read()==int(i)); }
        for(unsigned i=0;i<255;++i) {
            put(uint8_t(i+17));
            const auto view=UsbSerial::snapshotReceive();
            assert(view.tail==phase && view.size==i+1 && !UsbSerial::lossFlags());
            assert(view[uint8_t(i)]==uint8_t(i+17));
        }
        auto view=UsbSerial::snapshotReceive();
        assert(view.tail==phase && view.size==255 && !UsbSerial::lossFlags());
        for(unsigned i=0;i<255;++i) assert(view[uint8_t(i)]==uint8_t(i+17));
        put(0xee);
        assert(UsbSerial::lossFlags()==1 && UsbSerial::transportFailed());
        for(unsigned i=0;i<255;++i) assert(UsbSerial::read()==uint8_t(i+17));
        put(0xdd);
        assert(UsbSerial::read()==-1 && UsbSerial::lossFlags()==1);
    }
}
static void tx() {
    static_assert(UsbSerial::transmitCapacity==63, "fixed TX usable capacity");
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
// Compare each folded residue and all block boundaries with ordinary
// modulo arithmetic. A checksum byte of 255 must never stand in for zero.
static void checksums() {
    for(unsigned n=0;n<=64493;++n)
        assert(BinaryFrame::reduce255(n)==n%255);
    for(unsigned length=2;length<=94;++length) {
        for(unsigned seed=0;seed<256;++seed) {
            std::vector<uint8_t> data;
            for(unsigned i=0;i<length;++i)
                data.push_back(seed==255 ? 255 : seed==0 ? 0 : uint8_t(seed*(1+i)+i*i));
            finish(data);
            assert(BinaryFrame::validChecksum(data.data(),uint8_t(data.size())));
            for(unsigned k=length;k<length+2;++k) {
                const auto saved=data[k];
                data[k]=255;
                assert(!BinaryFrame::validChecksum(data.data(),uint8_t(data.size())));
                data[k]=uint8_t((saved+1)%255);
                assert(!BinaryFrame::validChecksum(data.data(),uint8_t(data.size())));
                data[k]=saved;
            }
        }
    }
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
    static_assert(GCodeFields::maxReceiveFrameBytes==96,"fixed shared receive limit");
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

// Exercise the actual caller guards as well as the actual framer. Machine
// admission and emergency classification are explicit observation seams;
// canonical serial-protocol.py tests their real implementations.
using millis_t = uint32_t;
#define PSTR(s) (s)
#include "session.inc"
#include "ack.inc"

struct GCode {};
struct ProbeQueue {
    GCode slot;
    bool full() const { return false; }
    bool empty() const { return true; }
    GCode& writeSlot() { return slot; }
} commandQueue;
namespace Printer {
struct ProbeJob {
    bool thermal=false;
    bool nonThermalEmergency() const { return false; }
    bool emergencyLocked() const { return thermal; }
} printJob;
}
static uint32_t clockMs=0;
static unsigned faultAfter=0;
static bool deferFault=false;
static unsigned timeReads=0, offered=0, offerLen=0, overflows=0, classifications=0;
namespace HAL {
static bool serialByteAvailable() { return UsbSerial::available(); }
static int serialReadByte() {
    const int b=UsbSerial::read();
    if(b<0) return b;
    if(faultAfter && !--faultAfter) {
        UCSR0A=_BV(FE0); UDR0=0; USART0_RX_vect();
    }
    return b;
}
static millis_t timeInMilliseconds() { ++timeReads; return clockMs; }
}
namespace Com {
static constexpr const char* tWait="wait";
static void printFLN(const char*) { assert(false); }
}
static void emergencyReply(ThermalEmergency::ReportLine&) { assert(false); }
class GCodeInput {
public:
    static void readFrame();
    static bool transportFailed();
    static void serviceTransportTx();
private:
    enum { Processing };
    static void keepAlive(int) { assert(false); }
    static void requestResend() { ++overflows; if(!deferFault) recovery.fault(1,false,clockMs); }
    static void processFrame(GCode&) { ++offered; offerLen=frame.length; }
};
enum class WireCommand : uint8_t { Invalid, Ordinary, Emergency };
struct ProbePreview {
    WireCommand classify(const ReceiveFrame& p) {
        ++classifications;
        // A sentinel, NOT a protocol or M112 validity oracle.
        if(p.length==5 && std::memcmp(p.bytes,"M112",4)==0) return WireCommand::Emergency;
        return WireCommand::Ordinary;
    }
};
static ProbePreview previewSession() { return {}; }
#include "callers.inc"

static void resetProbe() {
    UsbSerial::begin();
    frame=ReceiveFrame{};
    markerFreePrefix=0;
    faultAfter=0;
    serialReceive=ReceiveSession{};
    previewedSize=0;
    admittingFrame=false;
    pendingAck=PendingAck{};
    recovery=ResendPolicy{};
    ackDeadline=AckPublicationDeadline{};
    txDeadline=TxRetirementDeadline{};
    checkedStream=ReplayMode::None;
    binarySyncZeros=0;
    Printer::printJob.thermal=false;
    clockMs=0;
    timeReads=offered=offerLen=overflows=classifications=0;
}
static std::vector<uint8_t> boundaryPacket(unsigned n,bool bin) {
    if(bin)return v2(n-19,true);
    std::vector<uint8_t> b(n,' ');
    b[0]='M'; b[1]='1'; b[2]='0'; b[3]='5'; b[n-1]='\n';
    return b;
}
static void callerBoundaries() {
    unsigned reads=0, previews=0;
    for(bool bin: {true,false}) for(unsigned n=95;n<=97;++n) {
        const auto b=boundaryPacket(n,bin);
        assert(b.size()==n);
        for(unsigned cut=0;cut<=n;++cut) {
            resetProbe();
            for(unsigned i=0;i<cut;++i) put(b[i]);
            GCodeInput::readFrame();
            for(unsigned i=cut;i<n;++i) put(b[i]);
            GCodeInput::readFrame();
            assert(offered==(n<=96?1u:0u));
            assert(offerLen==(n<=96?n:0u));
            assert(overflows==(n==97?1u:0u));
            assert(GCodeInput::transportFailed()==(n==97));
            assert(UsbSerial::snapshotReceive().size==(n==97?1:0));
            ++reads;
        }
        // Real pendingEmergency copies any canonical partial frame, then
        // advances a private snapshot. It must not reach a later sentinel
        // beyond an overlong prefix and must not consume live RX.
        for(unsigned cut=0;cut<n && cut<96;++cut) {
            resetProbe();
            for(unsigned i=0;i<cut;++i) put(b[i]);
            GCodeInput::readFrame();
            assert(frame.length==cut && !offered && !overflows);
            for(unsigned i=cut;i<n;++i) put(b[i]);
            for(uint8_t c: {'M','1','1','2','\n'}) put(c);
            const auto view=UsbSerial::snapshotReceive();
            const bool found=pendingEmergency(view);
            if(found!=(n<=96))
                std::fprintf(stderr,"CU040 preview binary=%u size=%u cut=%u\n",unsigned(bin),n,cut);
            assert(found==(n<=96));
            assert(classifications==(n<=96?2u:0u));
            const auto after=UsbSerial::snapshotReceive();
            assert(after.tail==view.tail && after.size==view.size);
            assert(frame.length==cut && !offered && !overflows);
            ++previews;
        }
    }
    assert(reads==582 && previews==574);
}
static void retainedFullFrame() {
    // Isolate the capacity guard from the other reasons to stop. Let the
    // test resend hook leave a full frame in place with no fault yet.
    for(unsigned tail=0;tail<256;++tail) {
        resetProbe();
        for(unsigned i=0;i<tail;++i) { put('x'); assert(UsbSerial::read()=='x'); }
        for(unsigned i=0;i<96;++i) put('M');
        put(';'); // a safe sentinel even in the deliberately faulty variant
        deferFault=true;
        GCodeInput::readFrame();
        deferFault=false;
        assert(!GCodeInput::transportFailed() && overflows==1 && !offered);
        assert(frame.length==96 && !frame.comment && UsbSerial::snapshotReceive().size==1);
        GCodeInput::readFrame();
        assert(overflows==1 && UsbSerial::read()==';');
    }
}
static void emptyAfterByte() {
    // A valid high octet in a partial ASCII command is distinct from
    // read() returning -1 immediately afterwards. Exercise every RX tail.
    for(unsigned tail=0;tail<256;++tail) {
        resetProbe();
        for(unsigned i=0;i<tail;++i) { put('x'); assert(UsbSerial::read()=='x'); }
        put('M'); put(0xff);
        markerFreePrefix=2;
        GCodeInput::readFrame();
        assert(!offered && !overflows && !markerFreePrefix && !UsbSerial::available());
        assert(frame.length==2 && frame.bytes[0]=='M' && frame.bytes[1]==255);
        put('\n');
        GCodeInput::readFrame();
        assert(offered==1 && offerLen==3 && !frame.length && !overflows);
    }
}
static void commentBoundaries() {
    // A previous binary command leaves stale header fields after its
    // length is reset. A standalone ';' must restore an ASCII header.
    resetProbe();
    const auto binary=v2(2,false);
    for(auto byte:binary) put(byte);
    put(';');
    GCodeInput::readFrame();
    assert(offered==1 && frame.binary && !frame.length && frame.expectedLength==binary.size());
    assert(UsbSerial::snapshotReceive().size==1);
    ReceiveFrame header=frame;
    assert(!header.append(';',false));
    GCodeInput::readFrame();
    assert(frame.comment && !frame.binary && !frame.length && !frame.expectedLength);
    assert(header.comment==frame.comment && header.binary==frame.binary && header.expectedLength==frame.expectedLength);
    for(uint8_t c: {'M','1','1','2','\r','\n','G','0','\n'}) put(c);
    GCodeInput::readFrame();
    assert(!UsbSerial::available() && !overflows && offered==2 && offerLen==3);
    assert(!frame.comment && !frame.binary && !frame.length && !frame.expectedLength);
    // All byte values after ';', both with and without a command. Force
    // wrap and compare the ordinary reader to the framer used by preview.
    for (bool partial : {false,true}) for (unsigned b=0;b<256;++b) {
        resetProbe();
        for(unsigned n=0;n<254;++n) { put('x'); assert(UsbSerial::read()=='x'); }
        if(partial) put('G');
        put(';');
        GCodeInput::readFrame();
        assert(frame.comment && !frame.binary && frame.length==unsigned(partial));
        ReceiveFrame expected=frame;
        const bool complete=expected.append(uint8_t(b),false);
        const bool end=!b || b=='\r' || b=='\n';
        assert(complete==(end && partial) && expected.comment==!end);
        put(uint8_t(b));
        GCodeInput::readFrame();
        assert(!UsbSerial::available() && !overflows && offered==unsigned(complete));
        assert(frame.comment==expected.comment && frame.binary==expected.binary);
        if(complete) assert(offerLen==2 && !frame.length);
        else assert(frame.length==expected.length);
        assert(std::memcmp(frame.bytes,expected.bytes,expected.length)==0);
    }
    // Inject sticky FE from the actual RX ISR at every position in a
    // full ring. No second read may follow, even in discarded text.
    for(unsigned n=1;n<=255;++n) {
        resetProbe();
        put(';');
        for(unsigned i=1;i<255;++i) put('x');
        markerFreePrefix=255;
        faultAfter=n;
        for(unsigned seen=0;seen<n;seen+=127) {
            GCodeInput::readFrame();
            if(n>seen+127) {
                assert(!UsbSerial::lossFlags() && faultAfter==n-seen-127);
                assert(UsbSerial::snapshotReceive().size==255-seen-127);
            }
        }
        assert(UsbSerial::lossFlags()==_BV(FE0) && !faultAfter);
        assert(UsbSerial::snapshotReceive().size==255-n && markerFreePrefix==255-n);
        assert(!offered && !overflows && frame.comment && !frame.length);
    }
}
static void terminalAndDeadline() {
    for(unsigned used=0;used<64;++used) {
        resetProbe();
        Printer::printJob.thermal=true;
        for(unsigned i=0;i<used;++i) assert(UsbSerial::tryWrite(uint8_t(i)));
        for(uint8_t c: {'M','1','0','5','\n'}) put(c);
        GCodeInput::readFrame();
        assert(offered==(used==0?1u:0u));
        assert(timeReads==(used==0?1u:0u));
        assert(UsbSerial::snapshotReceive().size==(used==0?0:5));
        for(unsigned i=0;i<used;++i) take(uint8_t(i));
        if(used) GCodeInput::readFrame();
        assert(offered==1 && offerLen==5 && !overflows);

        resetProbe();
        for(unsigned i=0;i<used;++i) assert(UsbSerial::tryWrite(uint8_t(i)));
        GCodeInput::serviceTransportTx();
        clockMs=1999;
        GCodeInput::serviceTransportTx();
        assert(!GCodeInput::transportFailed());
        clockMs=2000;
        GCodeInput::serviceTransportTx();
        assert(GCodeInput::transportFailed()==(used!=0));
        assert(timeReads==(used==0?0u:3u));
    }
    // Empty observation must reset the previous retirement deadline,
    // while an idle ACK intent still publishes before deadline polling.
    resetProbe();
    assert(UsbSerial::tryWrite(42));
    GCodeInput::serviceTransportTx();
    clockMs=1999;
    take(42);
    GCodeInput::serviceTransportTx();
    assert(timeReads==1);
    clockMs=2000;
    assert(UsbSerial::tryWrite(43));
    GCodeInput::serviceTransportTx();
    clockMs=3999;
    GCodeInput::serviceTransportTx();
    assert(!GCodeInput::transportFailed());
    clockMs=4000;
    GCodeInput::serviceTransportTx();
    assert(GCodeInput::transportFailed());

    resetProbe();
    assert(pendingAck.stage(UINT32_MAX));
    ackDeadline.staged(0);
    GCodeInput::serviceTransportTx();
    assert(!pendingAck.pending && timeReads==1);
    const char expected[]="ok 4294967295\r\n";
    for(unsigned i=0;i<15;++i) take(uint8_t(expected[i]));
    assert(UsbSerial::transmitFree()==63 && !GCodeInput::transportFailed());
}

int main() {
    rx(); tx(); report(); checksums(); frames(); callerBoundaries(); retainedFullFrame(); emptyAfterByte(); commentBoundaries(); terminalAndDeadline();
    std::puts("CU-040: 256 RX phases, 12288 TX span cases, 65540 retirements, report and V1/V2/ASCII frame boundaries, 582 read/574 preview splits, 256 retained full-frame stops, 256 empty/0xff splits, 512 comment bytes and 255 FE cuts, 64 terminal/deadline occupancies PASS");
}
"""

def extract_uart(src, d):
    uart = (src / "UsbSerial.cpp").read_text(encoding="utf-8")
    (d / "uart.inc").write_text(re.sub(r"^#include <avr/\w+\.h>\n", "", uart, flags=re.M), encoding="utf-8")


def build_replay(src, d):
    d.mkdir()
    extract_uart(src, d)
    receiver = (src / "GCodeInput.cpp").read_text(encoding="utf-8")
    start = "CommandQueue commandQueue;"
    end = "// Embedded flash commands use the same parser state"
    assert receiver.count(start) == receiver.count(end) == 1
    fragment = receiver.split(start,1)[1].split(end,1)[0]
    assert "struct ReceiveFrame" in fragment and "} frame;" in fragment
    (d / "frame.inc").write_text(fragment, encoding="utf-8")
    def between(a, b):
        assert receiver.count(a) == receiver.count(b) == 1, (a, b)
        i = receiver.index(a)
        j = receiver.index(b, i + len(a))
        return receiver[i:j]
    (d / "session.inc").write_text(between("struct ReceiveSession {", "// Reuse the normal framing and checksum code"), encoding="utf-8")
    (d / "ack.inc").write_text(between("struct PendingAck {", "enum class LineOrder"), encoding="utf-8")
    (d / "callers.inc").write_text(
        between("void GCodeInput::readFrame()", "void GCodeInput::processFrame(")
        + between("bool GCodeInput::transportFailed()", "bool GCodeInput::dispatchDeferred()")
        + between("static __attribute__((noinline)) void serviceActiveTransportTx()", "// Copy only the partial unretired frame.")
        + between("__attribute__((noinline)) static bool pendingEmergency(", "void GCodeInput::serviceEmergencyInput()"),
        encoding="utf-8")
    (d / "test.cpp").write_text(cpp, encoding="utf-8")
    exe = d / "cu040"
    subprocess.run([os.environ.get("CXX","c++"), "-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-fsanitize=undefined","-fno-sanitize-recover=all",
                    "-I",str(src),"-I",str(d),str(d/"test.cpp"),"-o",str(exe)],check=True)
    return exe


def mutate(source, relative, old, new):
    p = source / relative
    content = p.read_text(encoding="utf-8")
    assert content.count(old) == 1, (relative, old)
    p.write_text(content.replace(old, new), encoding="utf-8")


# Deliberate off-by-one errors in the actual callees/callers must compile,
# then fail an independent numeric/behavioral assertion. Never count a
# compile failure as behavioral mutation detection.
runtime_controls = (
    ("full-after-resend", "GCodeInput.cpp", "|| frame.length >= GCodeFields::maxReceiveFrameBytes)",
     "|| frame.length > GCodeFields::maxReceiveFrameBytes)"),
    ("empty-as-data", "GCodeInput.cpp", "if (received < 0)", "if (received < -1)"),
    ("drop-high-octet", "GCodeInput.cpp", "if (received < 0)", "if (int8_t(received) < 0)"),
    ("swallow-comment-end", "GCodeInput.cpp", "if (!ReceiveFrame::asciiEnd(byte))",
     "if (frame.comment)"),
    ("ignore-mid-visit-loss", "GCodeInput.cpp", "UsbSerial::lossFlags() || (waiting &&",
     "false || (waiting &&"),
    ("resend-limit", "ResendEnvelope.h", "length>GCodeFields::maxReceiveFrameBytes",
     "length>=GCodeFields::maxReceiveFrameBytes"),
    ("receive-limit", "GCodeInput.cpp", "frame.length == GCodeFields::maxReceiveFrameBytes",
     "frame.length == GCodeFields::maxReceiveFrameBytes-1"),
    ("preview-limit", "GCodeInput.cpp", "constexpr uint8_t frameLimit = GCodeFields::maxReceiveFrameBytes;",
     "constexpr uint8_t frameLimit = GCodeFields::maxReceiveFrameBytes - 1;"),
    ("terminal-empty", "GCodeInput.cpp",
     "Printer::printJob.emergencyLocked() && UsbSerial::transmitFree()!=UsbSerial::transmitCapacity",
     "Printer::printJob.emergencyLocked() && UsbSerial::transmitFree()<UsbSerial::transmitCapacity-1"),
    ("idle-empty", "GCodeInput.cpp", "!pendingAck.pending && UsbSerial::transmitFree()==UsbSerial::transmitCapacity",
     "!pendingAck.pending && UsbSerial::transmitFree()>=UsbSerial::transmitCapacity-1"),
    ("deadline-nonempty", "GCodeInput.cpp",
     "txDeadline.poll(UsbSerial::transmitRetired(),UsbSerial::transmitFree()!=UsbSerial::transmitCapacity,now)",
     "txDeadline.poll(UsbSerial::transmitRetired(),UsbSerial::transmitFree()<UsbSerial::transmitCapacity-1,now)"),
    ("report-budget", "ThermalEmergencyReport.h", "maxLineBytes = 63", "maxLineBytes = 62"),
)

# Compile actual UART definitions (static member declarations alone need
# not instantiate a Ring specialization) and report independently of the
# fixed-ring golden test. A legal larger ring must not grow the report.
relation_probe = cpp.split('#include "frame.inc"', 1)[0] + r"""
int main() {
    ThermalEmergency::ReportLine full;
    for(unsigned i=0;i<61;++i) full.character('x');
    assert(full.finish() && full.size()==63);
    ThermalEmergency::ReportLine oversized;
    for(unsigned i=0;i<62;++i) oversized.character('x');
    assert(!oversized.finish() && oversized.size()==63);
}
"""
compile_controls = (
    ("non-power-of-two", "UsbSerial.h", "transmitBufferSize = 64",
     "transmitBufferSize = 96", "UART ring size must be a power of two"),
    ("one-slot-ring", "UsbSerial.h", "receiveBufferSize = 256",
     "receiveBufferSize = 1", "UART ring size must be a power of two"),
    ("too-wide-ring", "UsbSerial.h", "receiveBufferSize = 256",
     "receiveBufferSize = 512", "UART ring indices must fit in one byte"),
    ("oversized-report", "ThermalEmergencyReport.h", "maxLineBytes = 63",
     "maxLineBytes = 64", "Emergency line must fit in one TX span"),
    ("larger-ring", "UsbSerial.h", "transmitBufferSize = 64",
     "transmitBufferSize = 128", None),
)

with tempfile.TemporaryDirectory(prefix="cu040-") as tmp:
    d = Path(tmp)
    exe = build_replay(src, d / "actual")
    subprocess.run([str(exe)],check=True,timeout=30,cwd=d)
    for name, file, old, new in runtime_controls:
        mutant = d / name / "source"
        shutil.copytree(src, mutant)
        mutate(mutant, file, old, new)
        exe = build_replay(mutant, mutant.parent / "build")
        result = subprocess.run([str(exe)],capture_output=True,text=True,timeout=30,cwd=mutant.parent)
        assert result.returncode != 0 and "Assertion" in result.stderr, (name,result.returncode,result.stderr)
        if name == "preview-limit":
            assert "CU040 preview binary=1 size=96 cut=0" in result.stderr, result.stderr
            assert "found==(n<=96)" in result.stderr, result.stderr
        print("CU-040 rejected behavioral mutant:", name)
    probe = d / "relation.cpp"
    probe.write_text(relation_probe, encoding="utf-8")
    for name, file, old, new, diagnostic in compile_controls:
        mutant = d / name / "source"
        shutil.copytree(src, mutant)
        mutate(mutant, file, old, new)
        extract_uart(mutant, mutant.parent)
        exe = mutant.parent / "probe"
        result = subprocess.run([os.environ.get("CXX","c++"), "-std=c++11","-O2","-Wall","-Wextra","-Werror",
                                 "-I",str(mutant),"-I",str(mutant.parent),str(probe),"-o",str(exe)],capture_output=True,text=True)
        if diagnostic:
            assert result.returncode != 0 and diagnostic in result.stderr, (name,result.stderr)
            print("CU-040 rejected compile-time mutant:", name)
        else:
            assert result.returncode == 0, result.stderr
            subprocess.run([str(exe)],check=True,timeout=10,cwd=mutant.parent)
            print("CU-040 independent report budget preserved with larger test ring")
