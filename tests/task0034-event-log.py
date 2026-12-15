#!/usr/bin/env python3
"""CU066: preserve independent Task0034 payload, producer and history-text oracles.

The retired v1 byte-store protocol is not instantiated. Its pinned original
fixture remains at 3373f704; transaction/recovery/ownership and first/fire
arbitration also have dedicated actual-source replays. Here the four frozen
v1 *payloads* are embedded in independently generated v3 page goldens (zlib
CRC32, explicit LE fields, no production codec used for expectations).
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
source = r'''
#include "EventLogRead.h"
#include "EventLogText.h"
#include "ThermalEventSource.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
using namespace EventLog;
using Cause = ThermalEmergency::Cause;
using Evidence = ThermalEmergency::Evidence;
using namespace EventLogPage;

struct Line {
    std::string buffer;
    void character(char c){buffer+=c;}
    void text(const char* s){buffer+=s;}
    void number(uint32_t n){buffer+=std::to_string(n);}
    void unknown(){text("unknown");}
    void cause(Cause c){
        switch(c){
        case Cause::SensorInvalid:text("SENSOR INVALID");break;
        case Cause::StaleSample:text("STALE SAMPLE");break;
        case Cause::NoRise:text("NO RISE");break;
        case Cause::ExcessiveRise:text("EXCESSIVE RISE");break;
        case Cause::HoldFailure:text("HOLD FAILURE");break;
        case Cause::OverTemperature:text("OVER TEMP");break;
        case Cause::HeatingWhileOff:text("HEATING WHILE OFF");break;
        case Cause::LeaseExpired:text("LEASE EXPIRED");break;
        case Cause::WatchdogReset:text("WATCHDOG RESET");break;
        case Cause::CalibrationMismatch:text("CALIBRATION MISMATCH");break;
        case Cause::InterruptedHeating:text("HEATING INTERRUPTED");break;
        case Cause::SharedFaultCount:text("SHARED FAULT COUNT");break;
        default:text("OTHER THERMAL ERROR");break;
        }
    }
    bool finish(){text("\r\n");return buffer.size()<=63;}
    const char* data()const{return buffer.data();}
    uint8_t size()const{return uint8_t(buffer.size());}
};
void expectLine(const EntryView& v,uint8_t row,const char* expected){
    Line line;entryLine<Line,Cause>(line,v,row);
    assert(line.buffer==expected&&line.finish());
}
void bounded(const EntryView& v){
    for(uint8_t row=0;row<rows(v);++row){
        Line line;entryLine<Line,Cause>(line,v,row);assert(line.finish());
    }
}
struct Serial {
    bool blocked=false;
    std::string all;
    unsigned lines=0;
    bool tryWriteSpan(const char* data,uint8_t size){
        if(blocked)return false;
        assert(size<=63);all.append(data,size);++lines;return true;
    }
};
// Actual page transaction, only media completions modeled. A page starts
// filled with 0xff; its eight unassigned bytes must not change.
struct Media {
    uint8_t data[4][64];
    Media(){std::memset(data,0xff,sizeof(data));}
    void readFull(Transaction& tx,uint8_t slot){
        assert(tx.readPage(slot,bytes));
        Unit unit{};assert(tx.request(unit));
        assert(unit.operation==Operation::Read&&unit.address==uint16_t(slot)*64&&unit.length==56);
        assert(unit.address+unit.length<=sizeof(data));
        std::memcpy(unit.data,data[slot],unit.length);
        assert(tx.complete(true)&&tx.status()==Status::ReadReady);
    }
    void pump(Transaction& tx){
        unsigned units=0;
        while(tx.status()==Status::Active){
            Unit unit{};assert(tx.request(unit));
            assert(++units<=6&&unit.address+unit.length<=sizeof(data));
            const unsigned slot=unit.address/64,off=unit.address%64;
            assert(off+unit.length<=56);
            if(unit.operation==Operation::Write)
                std::memcpy(data[slot]+off,unit.data,unit.length);
            else {assert(unit.operation==Operation::Read);std::memcpy(unit.data,data[slot]+off,unit.length);}
            assert(tx.complete(true));
        }
        assert(tx.status()==Status::Committed);
    }
};
// Independent goldens: marker a7 58 69 96, d6 03, explicit sequence,
// original 26 payload bytes, CRC32(slot LE16 || bytes[4..35]), two clear
// count cells. Literal bytes are not built using EventLog offsets or CRC.
constexpr const char* goldens[]={
    "a7586996d6030100000078563412efcdab8983ff6509000000800000a1b2c3d403ff0f86e492f52e00000000000000000000000000000000",
    "a7586996d6030200000044332211000000000000000000000000000002000000000001dfcdfe860600000000000000000000000000000000",
    "a7586996d60303000000000000000000000000000000000000000000000000000010004161b5b98900000000000000000000000000000000",
    "a7586996d6030400000000000000000000000000000000000000000000000000000070e09704d18a00000000000000000000000000000000"
};
uint8_t hex(char c){return uint8_t(c<='9'?c-'0':c-'a'+10);}
void decodeHex(const char* s,uint8_t* out,size_t n){
    assert(std::strlen(s)==2*n);
    for(size_t i=0;i<n;++i)out[i]=uint8_t(hex(s[2*i])*16+hex(s[2*i+1]));
}
template<class Source> EntryView checkWire(Media& m,Transaction& tx,uint8_t slot,const Source& s){
    uint8_t expected[56],payload[26];decodeHex(goldens[slot],expected,56);
    for(uint8_t i=0;i<26;++i){payload[i]=s.byte(i);assert(payload[i]==expected[10+i]);}
    assert(tx.append(uint32_t(slot)+1,payload));m.pump(tx);
    assert(std::memcmp(m.data[slot],expected,56)==0);
    for(uint8_t i=56;i<64;++i)assert(m.data[slot][i]==0xff);
    EventLogPage::Record r;assert(decodePage(slot,m.data[slot],56,r));
    assert(r.seq==uint32_t(slot)+1&&r.count==1);
    return EntryView{m.data[slot]+10,r.seq,r.count};
}
void temperatureAndIdentity(){
    int16_t v=0;
    assert(deciC(-3276.8f,v)&&v==-32768);
    assert(deciC(3276.7f,v)&&v==32767);
    assert(deciC(-12.35f,v)&&v==-124);
    assert(!deciC(std::numeric_limits<float>::quiet_NaN(),v));
    assert(!deciC(std::numeric_limits<float>::infinity(),v));
    ThermalEmergency::Record r{};r.cause=Cause::SensorInvalid;r.channel=0;
    auto& e=r.evidence;
    e.targetC=240.3f;e.measuredC=std::numeric_limits<float>::quiet_NaN();
    e.deltaC=5000.f;e.threshold=-20.f;e.admittedDuty=217;e.rawAdc=0;
    e.uptimeMs=0x12345678;e.valid=Evidence::Target|Evidence::Measured|Evidence::Delta|
        Evidence::Threshold|Evidence::Admitted|Evidence::Raw|Evidence::Uptime;
    ThermalSource<ThermalEmergency::Record,2> src(r);
    uint8_t p[26];for(uint8_t i=0;i<26;++i)p[i]=src.byte(i);
    assert(p[25]==1&&p[23]==0x5a&&p[24]==1);
    EntryView first{p,1,1};
    assert(first.value(0)==0&&first.value(1)==2403&&first.value(2)==0&&first.value(3)==-200);
    assert(first.uptime()==0x12345678&&first.raw()==0&&first.context(1)==217);
    assert((first.valid()&Evidence::Raw)&&!(first.valid()&Evidence::Measured));
    expectLine(first,0,"LOG #1 E0 SENSOR INVALID");
    expectLine(first,2,"measured_C:unknown target_C:240.3");
    expectLine(first,4,"raw_ADC:0 req_PWM:unknown admitted_PWM:217");
    r.cause=Cause::OverTemperature;r.channel=1;r.evidence.measuredC=280.f;r.evidence.valid=Evidence::Measured;
    for(uint8_t i=0;i<26;++i)p[i]=src.byte(i);
    EntryView fire{p,2,1};assert(fire.channel()==Channel::Bed&&fire.reason()==6&&fire.value(0)==2800);
    expectLine(fire,0,"LOG #2 BED OVER TEMP");
    r.cause=Cause::LeaseExpired;r.channel=3;
    assert((ThermalSource<ThermalEmergency::Record,3>(r).byte(25)==0xc8));
    r.channel=1;assert((ThermalSource<ThermalEmergency::Record,3>(r).byte(25)==0x48));
    r.channel=2;assert((ThermalSource<ThermalEmergency::Record,3>(r).byte(25)==0x88));
    // Freeze thermal IDs independently of the catalogue's ordinal/layout.
    const Cause causes[]={Cause::SensorInvalid,Cause::StaleSample,Cause::NoRise,Cause::ExcessiveRise,
        Cause::HoldFailure,Cause::OverTemperature,Cause::HeatingWhileOff,Cause::LeaseExpired,
        Cause::WatchdogReset,Cause::CalibrationMismatch,Cause::InterruptedHeating,Cause::SharedFaultCount};
    for(unsigned i=0;i<12;++i)assert(thermalReason(causes[i])==(i==11?32:i+1));
    assert(!thermalReason(Cause::None)&&!thermalReason(Cause(255)));
}
void scanMappings(){
    ScanSession session;session.armRetries(1);
    session.requestRetryOrAbort(ScanAbort::AveragePressure);
    assert(!session.aborting()&&session.takeRetryRequest()&&session.consumeRetry());
    session.requestAbort(ScanAbort::Canceled);session.requestAbort(ScanAbort::DmsUnavailable);
    assert(ScanSession::retreatOnly(ScanAbort::DmsUnavailable));
    assert(session.takeAbort()==ScanAbort::DmsUnavailable);
    assert(!ScanSession::retreatOnly(ScanAbort::HeaterTargetRejected));
    assert(ScanSession::retreatOnly(ScanAbort::PositioningFailed));
    CompactEvent denied;
    assert(!denied.admitScan(ScanAbort::None,ScanContext::HeatBed,1));
    assert(!denied.admitScan(ScanAbort::Canceled,ScanContext::HeatBed,2));
    assert(!denied.admitScan(ScanAbort(255),ScanContext::HeatBed,3));
    assert(!denied.admitScan(ScanAbort::DmsOverload,ScanContext(0),4));
    // Independent literal text goldens, rather than a second expansion of
    // the same macro that generates the renderer.
    const char* hints[]={"Bad start force","Bad idle force","Bad force signal","Z above start",
        "Probe travel limit","Invalid Mesh Dimensions","Uneven bed","Min Endstop","Max Endstop",
        "Reached limit max compensation","Reached endstop protection limit","Missing or Invalid Mesh",
        "Correction would overflow mesh","Bed too high Check Z screw","DMS read failed","DMS overload",
        "Bed target not admitted","Bed target changed","XY move failed","Relax or wait DMS keeps moving"};
    uint32_t seen=0;
#define RF_TEST_SCAN(name, enumValue, code, shortText, hint) \
    { static_assert(uint8_t(ScanAbort::name)==enumValue,"scan enum changed"); \
      static_assert(scanFaultCode(ScanAbort::name)==code,"wire code changed"); \
      assert(!(seen&(1UL<<(code-12))));seen|=1UL<<(code-12); \
      CompactEvent event;assert(event.admitScan(ScanAbort::name,ScanContext::ZOffset,0xffffffffu)); \
      uint8_t p[26];for(uint8_t k=0;k<26;++k)p[k]=event.byte(k); \
      EntryView v{p,0xffffffffu,0xffffffffu}; \
      assert(rows(v)==4&&v.reason()==code&&v.uptime()==0xffffffffu); \
      expectLine(v,1,hints[code-12]);expectLine(v,2,"uptime_ms:4294967295"); \
      expectLine(v,3,"count:4294967295+");bounded(v); }
    RF_SCAN_FAULTS(RF_TEST_SCAN)
#undef RF_TEST_SCAN
    assert(seen==((1UL<<20)-1));
    static_assert(uint8_t(ScanAbort::Drift)==22,"drift enum is stable");
    static_assert(scanFaultCode(ScanAbort::Drift)==31,"drift wire code is stable");
    for(unsigned raw=0;raw<256;++raw){
        const bool known=raw>=12&&raw<=31;
        assert(isScanReason(uint8_t(raw))==known);
        Line line;
        scanReasonText(line,uint8_t(raw));
        assert(line.buffer==(known?hints[raw-12]:"unknown"));
    }
}
void wireFormatOracle(){
    Media m;Transaction tx;
    ThermalEmergency::Record record{};record.cause=Cause::OverTemperature;record.channel=2;
    auto& e=record.evidence;
    e.uptimeMs=0x12345678;e.windowMs=0x89abcdef;
    e.measuredC=-12.5f;e.targetC=240.5f;e.deltaC=0;e.threshold=-3276.8f;
    e.rawAdc=0;e.requestedDuty=0xa1;e.admittedDuty=0xb2;
    e.sensorType=0xc3;e.powerLimit=0xd4;e.profile=3;e.valid=0x0fff;
    ThermalSource<ThermalEmergency::Record,3> thermal(record);
    auto v=checkWire(m,tx,0,thermal);
    assert(v.sequence()==1&&v.uptime()==0x12345678&&v.window()==0x89abcdef);
    assert(v.value(0)==-125&&v.value(1)==2405&&v.value(2)==0&&v.value(3)==-32768);
    assert(v.raw()==0&&v.valid()==0x0fff&&v.channel()==Channel::Bed&&v.reason()==6);
    assert(v.context(0)==0xa1&&v.context(1)==0xb2&&v.context(2)==0xc3&&v.context(3)==0xd4&&v.context(4)==3);
    const char* fullText[]={"LOG #1 BED OVER TEMP","uptime_ms:305419896 window_ms:2309737967",
        "measured_C:-12.5 target_C:240.5","delta_C:0.0 threshold:-3276.8",
        "raw_ADC:0 req_PWM:161 admitted_PWM:178","sensor_type:195 power_limit:212 profile:3","count:1"};
    assert(rows(v)==7);
    for(uint8_t i=0;i<7;++i)expectLine(v,i,fullText[i]);
    // Retain original text backpressure contract, including the new count row.
    Serial serial;TextSink<Line,Cause,Serial> output(serial);
    for(uint8_t i=0;i<7;++i){
        serial.blocked=true;assert(!output.tryEntry(v)&&serial.lines==i);
        serial.blocked=false;assert(output.tryEntry(v)==(i==6));
        assert(serial.lines==unsigned(i)+1&&!output.failed());
    }
    std::string all;for(auto line:fullText)all+=std::string(line)+"\r\n";
    assert(serial.all==all);
    CompactEvent scanEvent;
    assert(scanEvent.admitScan(ScanAbort::Drift,ScanContext::ZOffset,0x11223344));
    auto sv=checkWire(m,tx,1,scanEvent);
    assert(sv.uptime()==0x11223344&&sv.valid()==256&&sv.reason()==31&&sv.context(0)==2&&rows(sv)==4);
    expectLine(sv,0,"LOG #2 ZOS CODE:31");expectLine(sv,2,"uptime_ms:287454020");expectLine(sv,3,"count:1");
    record.cause=Cause::SensorInvalid;record.channel=1;
    e.valid=0x0011;e.measuredC=std::numeric_limits<float>::quiet_NaN();
    auto pv=checkWire(m,tx,2,thermal);
    assert(pv.raw()==0&&pv.valid()==0x10);
    expectLine(pv,4,"raw_ADC:0 req_PWM:unknown admitted_PWM:unknown");
    record.cause=Cause::SharedFaultCount;record.channel=3;e.valid=0xf000;
    auto sh=checkWire(m,tx,3,thermal);
    assert(sh.valid()==0x7000&&sh.reason()==32&&rows(sh)==3);bounded(sh);
    expectLine(sh,2,"count:1");
    for(unsigned i=26;i<256;++i)assert(!thermal.byte(uint8_t(i))&&!scanEvent.byte(uint8_t(i)));
    for(unsigned i=4;i<256;++i)assert(!v.value(uint8_t(i)));
    for(unsigned i=5;i<256;++i)assert(!v.context(uint8_t(i)));
    // Count-only change: frozen CRC cell; original base/other cell unchanged.
    uint8_t expected[56];std::memcpy(expected,m.data[0],56);
    decodeHex("ffffffff1a0282c0",expected+40,8);
    m.readFull(tx,0);
    EventLogPage::Record before;assert(tx.readRecord(before)&&before.seq==1&&before.count==1);
    assert(tx.repeatRead(0xffffffffu)==Repeat::Started);m.pump(tx);
    assert(std::memcmp(m.data[0],expected,56)==0);
    EventLogPage::Record saturated;assert(decodePage(0,m.data[0],56,saturated));
    assert(saturated.seq==1&&saturated.count==0xffffffffu);
    EntryView maxCount{m.data[0]+10,saturated.seq,saturated.count};
    expectLine(maxCount,6,"count:4294967295+");bounded(maxCount);
    uint8_t worst[26];std::memset(worst,255,sizeof(worst));worst[25]=0xca;
    for(uint8_t i=0;i<4;++i){worst[8+2*i]=0;worst[9+2*i]=128;}
    EntryView w{worst,0xffffffffu,0xffffffffu};bounded(w);
    worst[25]=0xff;assert(rows(w)==2);expectLine(w,0,"LOG #4294967295 SYSTEM REASON:63");bounded(w);
}
int main(){
    assert(eventId(Channel::System,0)==0&&eventId(Channel::System,64)==0);
    assert(slotOf(0)==255&&slotOf(0xffffffffu)==254&&slotOf(1)==0);
    temperatureAndIdentity();scanMappings();wireFormatOracle();
    std::puts("CU066: four frozen page goldens, 20 scan mappings, 12 thermal IDs, payload/validity, temperature boundaries, count and blocked TX PASS");
}
'''
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"event-log.cpp"
    exe=Path(d)/"event-log"
    p.write_text(source)
    subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror","-I",
                    str(root/"Repetier"),str(p),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
