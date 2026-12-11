// Test-only observation of the actual publication index/availability owner.
// A completed TWI result is supplied. The aggregate store is split into
// modeled field writes, not claimed to be the linked AVR store chronology.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#define private public
#include "StrainGauge.h"
#undef private
#include "RMathBounds.h"
#define I2C_ADDRESS_STRAIN_GAUGE 0x49
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
// No bus effects are exercised here. Existing real-driver, scan and CU062
// TWI regressions are separate and unchanged.
TwiTransfer* TwiTransfer::active_=nullptr;
bool TwiTransfer::read(uint8_t,uint8_t,uint32_t){assert(false);return false;}
bool TwiTransfer::write(uint8_t,const uint8_t*,uint8_t,uint32_t){assert(false);return false;}
void TwiTransfer::service(uint32_t){assert(false);}
void TwiTransfer::cancel(){assert(!busy());}
using Sample=StrainGauge::Sample;
using A=StrainGauge::Availability;
static Sample expected[8]{};
static unsigned count=0,checks=0;
static A oldStatus=A::Fault;
static uint32_t visitNow=0,ageLimit=0;
static bool scanWaiting=false;
static int16_t corrected(int16_t raw){return -27768<raw&&raw<27767?int16_t(raw-37):raw;}
static bool same(const Sample& a,const Sample& b){
    return a.startedAtMs==b.startedAtMs&&a.readAtMs==b.readAtMs&&a.sequence==b.sequence&&a.rawDigits==b.rawDigits;
}
static void check(const StrainGauge& g){
    // Simulated ISR reader preempts an unmasked foreground store. Never
    // enter a reader inside the index/size/availability publication lock.
    assert(interruptsEnabled);
    InterruptProtectedBlock lock;
    Sample s{};
    for(unsigned age=0;age<count;++age){assert(g.history(uint8_t(age),s)&&same(s,expected[age]));}
    assert(!g.history(uint8_t(count),s)&&!g.history(255,s));
    const A status=oldStatus==A::Ready&&(!count||visitNow-expected[0].startedAtMs>ageLimit)?A::Fault:oldStatus;
    assert(g.latest(visitNow,s)==status);
    if(status==A::Ready)assert(same(s,expected[0]));
    assert(g.latestForScan(visitNow,s)==(status==A::Fault&&scanWaiting?A::Waiting:status));
    if(status==A::Ready)assert(same(s,expected[0]));
    int16_t digits=1234;
    assert(g.readDigits(visitNow,digits)==(status==A::Ready));
    assert(digits==(status==A::Ready?corrected(expected[0].rawDigits):1234));
    ++checks;
}
#include "publication.inc"
int main(){
    constexpr unsigned capacity=StrainGauge::historyCapacity;
    unsigned pubs=0;
    for(bool wrapClock:{false,true})for(bool wrapSequence:{false,true})for(uint8_t hz:{uint8_t(1),uint8_t(8)}){
        StrainGauge g;count=0;const uint32_t start=wrapClock?UINT32_MAX-400:1000;
        g.begin(start);g.setSampleRateHz(hz);assert(g.setZeroFromAverage(37));
        g.sequence_=wrapSequence?UINT16_MAX-1:0;
        ageLimit=(1000U+hz-1)/hz+200U;
        visitNow=start+125;
        for(unsigned n=0;n<1024;++n){
            // Supply a new finished conversion and the prior availability
            // cases. Time, byte-store boundaries and fault timing modeled.
            if(n)visitNow+=uint32_t(1000/hz)+(n%13==0?400:0);
            if(n%7==0){g.retry(visitNow);oldStatus=A::Fault;}
            else if(n%11==0){g.settleTerminalTransfer();g.begin(visitNow);oldStatus=A::Waiting;}
            scanWaiting=oldStatus==A::Ready&&n%3==0;
            g.phase_=scanWaiting?StrainGauge::Phase::ReadResult:StrainGauge::Phase::Trigger;
            g.busyUntil_=visitNow+10;
            g.startedAt_=visitNow-125;
            const int16_t raw=n%17==0?INT16_MIN:n%17==1?INT16_MAX:int16_t(1800+int(n)*3);
            const uint16_t bits=uint16_t(raw);
            g.transfer_.bytes_[0]=uint8_t(bits>>8);g.transfer_.bytes_[1]=uint8_t(bits);
            const Sample next{g.startedAt_,visitNow,uint16_t((wrapSequence?UINT16_MAX-1:0)+n+1),raw};
            check(g);g.publish(visitNow);
            if(count<capacity)++count;
            for(unsigned k=count-1;k>0;--k)expected[k]=expected[k-1];
            expected[0]=next;oldStatus=A::Ready;scanWaiting=false;
            check(g);++pubs;
        }
    }
    assert(pubs==8192&&checks==pubs*7&&interruptsEnabled);
    std::printf("Task0043 history publication: capacity=%u spare=1 publications=%u coherent reader checks=%u PASS\n",capacity,pubs,checks);
}
