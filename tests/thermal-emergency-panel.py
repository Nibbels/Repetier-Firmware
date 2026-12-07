#!/usr/bin/env python3
"""Primary live emergency notice; full secondary details remain in serial report."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
code=r"""
#include "ThermalEmergencyPanel.h"
#include "ThermalEmergencyReport.h"
#include "ThermalEventSource.h"
#include "EventLogText.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <string>
#include <cmath>
#include <limits>
using namespace ThermalEmergency;
// Independent decimal oracle (standard host conversion). Check exact bytes,
// not just the visible text: the terminator and every byte outside the
// written prefix must retain their original contract.
template<uint8_t C> struct NumericRow {
    char left='L';
    char out[C+1];
    char right='R';
    NumericRow(){std::memset(out,'#',sizeof(out));}
    void check(const std::string& expected) const {
        assert(left=='L' && right=='R');
        assert(expected.size()<=C);
        assert(std::memcmp(out,expected.data(),expected.size())==0);
        assert(out[expected.size()]==0);
        for(unsigned i=expected.size()+1;i<sizeof(out);++i)assert(out[i]=='#');
    }
};
template<uint8_t C> void integerContract() {
    unsigned cases=0;
    for(uint32_t value=0;value<=UINT16_MAX;++value) {
        const auto digits=std::to_string(value);
        for(unsigned prefix=0;prefix<=C;++prefix) {
            NumericRow<C> buffer;
            PanelLine<C> line(buffer.out);
            for(unsigned i=0;i<prefix;++i)line.character('p');
            line.integer(uint16_t(value));
            const std::string expected=(std::string(prefix,'p')+digits).substr(0,C);
            buffer.check(expected);
            // The row cursor must advance by the actual written length,
            // including the full-line and partially clipped cases.
            line.character(':');
            buffer.check((expected+":").substr(0,C));
            ++cases;
        }
    }
    printf("Emergency LCD %u cols: %u exhaustive uint16_t/prefix cases PASS\n",unsigned(C),cases);
}
static std::string expectedTemperature(bool valid,float value) {
    if(!valid || !std::isfinite(value) || value<-9999.f || value>9999.f)return "?";
    // Deliberately round in binary32 as the original panel did, not in
    // double or with a different tie policy. Negative zero has no sign.
    const float rounded=std::fabs(value)+0.5f;
    return std::string(value<0?"-":"")+std::to_string(uint32_t(std::floor(rounded)));
}
template<uint8_t C> void temperatureContract() {
    unsigned cases=0;
    auto compare=[&](bool valid,float value) {
        const auto number=expectedTemperature(valid,value);
        for(unsigned prefix=0;prefix<=C;++prefix) {
            NumericRow<C> buffer;
            PanelLine<C> line(buffer.out);
            for(unsigned i=0;i<prefix;++i)line.character('p');
            line.temperature(valid,value);
            const auto expected=(std::string(prefix,'p')+number).substr(0,C);
            buffer.check(expected);
            line.character('/');
            buffer.check((expected+"/").substr(0,C));
            ++cases;
        }
    };
    for(int half=-19998;half<=19998;++half) {
        const float value=float(half)*0.5f;
        compare(true,value);
        compare(true,std::nextafter(value,-std::numeric_limits<float>::infinity()));
        compare(true,std::nextafter(value,std::numeric_limits<float>::infinity()));
    }
    for(float value : {-0.f,0.f,-10000.f,10000.f,
                       -std::numeric_limits<float>::infinity(),std::numeric_limits<float>::infinity(),
                       std::numeric_limits<float>::quiet_NaN()}) {
        compare(true,value);
        compare(false,value);
    }
    assert(expectedTemperature(true,-0.f)=="0");
    assert(expectedTemperature(true,-0.25f)=="-0");
    assert(expectedTemperature(true,-9999.f)=="-9999");
    assert(expectedTemperature(true,9999.f)=="9999");
    printf("Emergency LCD %u cols: %u temperature/prefix cases PASS\n",unsigned(C),cases);
}
template<uint8_t C,uint8_t R,uint8_t N>
std::string row(const Ledger<N>& l,uint8_t r,bool valid=true,float value=145) {
    char text[C+1];
    panelRow<C,R>(text,r,l,valid,value);
    assert(std::strlen(text)<=C);
    return text;
}
struct Sink {
    std::string text;
    bool tryWriteSpan(const char* p,uint8_t n){assert(n<=63);text.append(p,n);return true;}
};
template<uint8_t C,uint8_t R,uint8_t N> void test(){
    Ledger<N> l;
    Evidence e{};e.targetC=210;e.valid=Evidence::Target;
    assert(l.record(0,Cause::NoRise,e));
    assert((row<C,R>(l,0)=="THERMAL ERROR"));
    assert((row<C,R>(l,1)=="E0:NO RISE"));
    assert((row<C,R>(l,3)=="CHECK SERIAL LOG"));
    assert((row<C,R>(l,2)=="E0:145/210 C"));
    assert((row<C,R>(l,2,false)=="E0:?/210 C"));
    // Fire escalation always replaces the primary notice immediately.
    e.targetC=90;
    assert(l.record(N-1,Cause::OverTemperature,e));
    assert((row<C,R>(l,0)=="FIRE WARNING"));
    assert((row<C,R>(l,1)=="BED:OVER TEMP"));
    assert((row<C,R>(l,3)=="POWER OFF! CHECK"));
    assert((row<C,R>(l,2)=="BED:145/90 C"));
    // Later secondary reasons cannot displace the first fire warning.
    assert(l.record(0,Cause::SensorInvalid,Evidence{}));
    assert((row<C,R>(l,1)=="BED:OVER TEMP"));
    assert(l.first().cause==Cause::NoRise);
    assert(l.reasons(0)&causeBit(Cause::SensorInvalid));
    // The existing full serial report remains the source of all affected
    // reasons, including those no longer cycled on the live LCD.
    ReportCursor<N> report;Sink sink;
    for(unsigned i=0;i<200;++i) {
        const auto p=report.service(l,sink);
        assert(p!=ReportProgress::Blocked&&p!=ReportProgress::Overflow);
        if(p==ReportProgress::Idle)break;
    }
    assert(sink.text.find("Thermal first E0 NO RISE\r\n")!=std::string::npos);
    assert(sink.text.find("Thermal fire BED OVER TEMP\r\n")!=std::string::npos);
    assert(sink.text.find("Thermal affected E0 SENSOR INVALID\r\n")!=std::string::npos);
    // Each reason/channel as the primary, including all system causes.
    for(uint8_t ch=0;ch<=N;++ch)for(uint8_t k=1;k<uint8_t(Cause::Count);++k){
        Ledger<N> x;assert(x.record(ch,Cause(k),Evidence{}));
        assert(primaryFault(x).channel==ch&&primaryFault(x).cause==Cause(k));
        const auto reason=row<C,R>(x,1);
        const auto prefix=ch==N?"SYS:":ch==N-1?"BED:":ch==0?"E0:":"E1:";
        assert(reason.find(prefix)==0&&reason.size()>std::strlen(prefix));
        for(uint8_t r=0;r<R;++r){
            assert((row<C,R>(x,r).size()<=C));
            assert((row<C,R>(x,r,false).size()<=C));
        }
    }
    Ledger<N> mixed;Evidence summary{};summary.valid=Evidence::Uptime;
    summary.valid|=uint16_t(N==2?5:7)<<12;
    mixed.recordSharedFault(summary);
    const char* names=N==2?"E0+BED":"E0+E1+BED";
    assert((row<C,R>(mixed,0)=="THERMAL ERROR"));
    assert((row<C,R>(mixed,1)=="SYS:MIXED FAULTS"));
    assert((row<C,R>(mixed,2)==names));
    ReportCursor<N> mixedReport;Sink mixedSink;
    for(unsigned i=0;i<200 && mixedReport.service(mixed,mixedSink)!=ReportProgress::Idle;++i){}
    assert(mixedSink.text.find(std::string("Thermal first SYSTEM SHARED FAULT COUNT ")+names+"\r\n")!=std::string::npos);
    assert(mixedSink.text.find(std::string("Thermal affected SYSTEM SHARED FAULT COUNT ")+names+"\r\n")!=std::string::npos);
    assert(mixedSink.text.find("Thermal affected BED")==std::string::npos);
    assert(mixedSink.text.find("Thermal first raw_ADC: unknown\r\n")!=std::string::npos);
    if(N==3) {
        // A later mixed episode may involve a different group while a report
        // is in flight. Its participant list must not overwrite the first.
        Ledger<N> later;ReportCursor<N> cursor;Sink lines;
        summary.valid=Evidence::Uptime | (uint16_t(3)<<12);
        later.recordSharedFault(summary);
        assert(cursor.service(later,lines)==ReportProgress::Sent);
        summary.valid=Evidence::Uptime | (uint16_t(6)<<12);
        later.recordSharedFault(summary);
        for(unsigned i=0;i<200 && cursor.service(later,lines)!=ReportProgress::Idle;++i){}
        assert((row<C,R>(later,2)=="E0+E1"));
        assert(std::string(channelNames(6))=="E1+BED");
        assert(lines.text.find("Thermal affected SYSTEM SHARED FAULT COUNT E0+E1\r\n")!=std::string::npos);
        assert(lines.text.find("Thermal affected SYSTEM SHARED FAULT COUNT E0+E1+BED\r\n")!=std::string::npos);
    }
    Ledger<N> reset;
    assert(reset.record(N,Cause::WatchdogReset,Evidence{}));
    assert((row<C,R>(reset,0)=="WATCHDOG RESET"));
    assert((row<C,R>(reset,1)=="SYS:WDT RESET"));
    Ledger<N> interrupted;
    assert(interrupted.record(N,Cause::InterruptedHeating,Evidence{}));
    assert((row<C,R>(interrupted,0)=="THERMAL ERROR"));
    Ledger<N> empty;
    assert((row<C,R>(empty,1)=="SYS:LOCKED"));
}
// Frozen pre-refactor contract, deliberately independent of THERMAL_FAULTS.
// Verify the raw ordinal, severity, both text renderers and persisted wire
// mapping together. Unknown enum/wire values retain their old fallback.
struct FaultExpectation {
    Cause cause;
    uint8_t ordinal, wire;
    Severity severity;
    const char* host;
    const char* panel;
};
constexpr FaultExpectation faultContract[] = {
    {Cause::SensorInvalid,        1,  1, Severity::ThermalError, "SENSOR INVALID",       "SENSOR"},
    {Cause::StaleSample,          2,  2, Severity::ThermalError, "STALE SAMPLE",         "STALE ADC"},
    {Cause::NoRise,               3,  3, Severity::ThermalError, "NO RISE",              "NO RISE"},
    {Cause::ExcessiveRise,        4,  4, Severity::FireWarning,  "EXCESSIVE RISE",       "FAST RISE"},
    {Cause::HoldFailure,          5,  5, Severity::ThermalError, "HOLD FAILURE",         "HOLD FAIL"},
    {Cause::OverTemperature,      6,  6, Severity::FireWarning,  "OVER TEMP",            "OVER TEMP"},
    {Cause::HeatingWhileOff,      7,  7, Severity::FireWarning,  "HEATING WHILE OFF",    "HEAT STUCK"},
    {Cause::LeaseExpired,         8,  8, Severity::ThermalError, "LEASE EXPIRED",        "LEASE"},
    {Cause::WatchdogReset,        9,  9, Severity::ThermalError, "WATCHDOG RESET",       "WDT RESET"},
    {Cause::CalibrationMismatch, 10, 10, Severity::ThermalError, "CALIBRATION MISMATCH", "CALIBRATION"},
    {Cause::InterruptedHeating,  11, 11, Severity::ThermalError, "HEATING INTERRUPTED",  "INTERRUPTED"},
    {Cause::SharedFaultCount,     12, 32, Severity::ThermalError, "SHARED FAULT COUNT",   "MIXED FAULTS"}
};
static_assert(uint8_t(Cause::None)==0 && uint8_t(Cause::Count)==13,"stable fault mask/cursor domain");
// Exercise the generic encoder's non-identity branch independently.
enum class PermutedCause : uint8_t {
    None=0, SensorInvalid=101, StaleSample, NoRise, ExcessiveRise, HoldFailure,
    OverTemperature, HeatingWhileOff, LeaseExpired, WatchdogReset,
    CalibrationMismatch, InterruptedHeating, SharedFaultCount
};
void testFaultContract() {
    for(const auto& f:faultContract) {
        assert(uint8_t(f.cause)==f.ordinal);
        assert(severity(f.cause)==f.severity);
        assert(causeBit(f.cause)==uint16_t(1u<<(f.ordinal-1)));
        assert(EventLog::thermalReason(f.cause)==f.wire);
        assert(EventLog::thermalReason(PermutedCause(100+f.ordinal))==f.wire);
        for(uint8_t ch=0;ch<=3;++ch) {
            Record record{Evidence{},f.cause,ch};
            const EventLog::ThermalSource<Record,3> source(record);
            assert(source.byte(25)==uint8_t((uint8_t(ch==3?3:ch==2?2:ch)<<6)|f.wire));
        }
    }
    for(unsigned raw=0;raw<256;++raw) {
        const FaultExpectation* byCause=nullptr;
        const FaultExpectation* byWire=nullptr;
        for(const auto& f:faultContract) {
            if(raw==f.ordinal)byCause=&f;
            if(raw==f.wire)byWire=&f;
        }
        const Cause cause=Cause(raw);
        assert(severity(cause)==(byCause?byCause->severity:Severity::None));
        assert(causeBit(cause)==(byCause?uint16_t(1u<<(byCause->ordinal-1)):0));
        assert(EventLog::thermalReason(cause)==(byCause?byCause->wire:0));
        assert(EventLog::thermalReason(PermutedCause(raw))==
               (raw>=101&&raw<=112?faultContract[raw-101].wire:0));
        ReportLine hostLine;hostLine.cause(cause);
        assert(std::string(hostLine.data(),hostLine.size())==(byCause?byCause->host:"unknown"));
        char panel16[17],panel20[21];
        PanelLine<16> small(panel16);small.cause(cause);
        PanelLine<20> large(panel20);large.cause(cause);
        assert(std::string(panel16)==(byCause?byCause->panel:"LOCKED"));
        assert(std::string(panel20)==(byCause?byCause->panel:"LOCKED"));
        ReportLine logLine;EventLog::reasonText<ReportLine,Cause>(logLine,uint8_t(raw));
        const std::string expected=byWire?std::string(byWire->host):"REASON:"+std::to_string(raw);
        assert(std::string(logLine.data(),logLine.size())==expected);
    }
    std::puts("Thermal fault catalogue: 12 frozen mappings, all 256 enum/wire values, both LCD widths and non-identity encoder PASS");
}
template<uint8_t C,uint8_t N> void channelCauseContract() {
    for(const auto& f:faultContract) {
        for(uint8_t ch=0;ch<=N;++ch) {
            Ledger<N> ledger;
            assert(ledger.record(ch,f.cause,Evidence{}));
            const std::string prefix=ch==N?"SYS:":ch==N-1?"BED:":ch==0?"E0:":"E1:";
            const std::string expected=prefix+f.panel;
            assert(expected.size()<=C);
            assert((row<C,4>(ledger,1)==expected));
            assert((row<C,4>(ledger,3)==(f.severity==Severity::FireWarning?"POWER OFF! CHECK":"CHECK SERIAL LOG")));
        }
    }
}
int main(){
    integerContract<16>();integerContract<20>();
    temperatureContract<16>();temperatureContract<20>();
    channelCauseContract<16,2>();channelCauseContract<20,3>();channelCauseContract<20,2>();
    testFaultContract();
    test<16,4,2>();test<20,4,3>();test<20,4,2>();
    std::puts("Emergency LCD: primary severity, all 16x4/20x4 causes/channels, secondary serial evidence PASS");
}
"""
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"panel.cpp";exe=Path(d)/"panel"
    p.write_text(code)
    subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror","-I",str(root/"Repetier"),str(p),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
