// Actual gauge and TWI state machines. Only registers/clock/IRQ are mocked.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define private public // observe/inject test-only boundary state; no layout changes
#include "StrainGauge.h"
#undef private
#include "RMathBounds.h"
constexpr uint8_t TWINT=7,TWEA=6,TWSTA=5,TWSTO=4,TWEN=2;
constexpr uint8_t TW_START=0x08,TW_REP_START=0x10,TW_MT_SLA_ACK=0x18,TW_MT_SLA_NACK=0x20;
constexpr uint8_t TW_MT_DATA_ACK=0x28,TW_MT_ARB_LOST=0x38,TW_MR_SLA_ACK=0x40;
constexpr uint8_t TW_MR_DATA_NACK=0x58;
#define _BV(b) (1<<(b))
#define TW_STATUS (TWSR&0xf8)
constexpr uint32_t F_CPU=16000000;
constexpr int TWI_SDA_PIN=20,TWI_SCL_PIN=21,I2C_ADDRESS_STRAIN_GAUGE=0x49;
namespace Gpio {template<int> struct Pin{static void setInput(){} static void high(){}};}
uint8_t TWSR=0,TWBR=0,TWDR=0;
struct Register {uint8_t value=0;unsigned writes=0,starts=0,resets=0;
    operator uint8_t() const{return value;}
    void operator=(uint8_t v){++writes;starts+=bool(v&_BV(TWSTA));resets+=!v;value=v&~_BV(TWINT);}
} TWCR;
uint32_t millis(){return 0;}
struct InterruptProtectedBlock {~InterruptProtectedBlock(){}};
#include "twi.inc"
#include "gauge.inc"
using P=StrainGauge::Phase;using S=TwiTransfer::State;using A=StrainGauge::Availability;
static void event(TwiTransfer& t,uint32_t now,uint8_t status,uint8_t byte=0){TWSR=status;TWDR=byte;TWCR.value|=_BV(TWINT);t.service(now);}
static void complete(TwiTransfer& t,uint32_t now){TWCR.value&=~_BV(TWSTO);t.service(now);assert(!t.busy());}
static void writeFrame(TwiTransfer& t,uint32_t now){event(t,now,0x08);event(t,now,0x18);event(t,now,0x28);complete(t,now);assert(t.succeeded());}
static void readFrame(TwiTransfer& t,uint32_t now){event(t,now,0x08);event(t,now,0x40);event(t,now,0x50,0x12);event(t,now,0x50,0x34);event(t,now,0x58,0x1c);complete(t,now);assert(t.succeeded());}
static void prime(StrainGauge& g,uint32_t now){
    g.begin(now);g.service(now);writeFrame(g.transfer_,now);
    g.service(now);readFrame(g.transfer_,now);
    g.service(now);writeFrame(g.transfer_,now);
    g.service(now);now+=120;g.service(now);readFrame(g.transfer_,now);
    g.service(now);readFrame(g.transfer_,now);g.service(now,StrainGauge::TriggerMode::Hold);
    StrainGauge::Sample s{};assert(g.latest(now,s)==A::Ready&&s.sequence==1&&s.rawDigits==0x1234&&s.startedAtMs==now-120);
    assert(!g.transfer_.busy()&&g.phase_==P::Trigger);
}
// All moving/STOP phases plus success/NACK/arbitration loss and timeout.
// Targets are reached via genuine hardware status dispatch, not enum assignment.
static void reach(TwiTransfer& t,bool read,unsigned boundary,uint32_t now){
    assert(t.busy());if(boundary==0)return;
    event(t,now,0x08);if(boundary==1)return;
    if(boundary==7||boundary==10){event(t,now,read?0x48:0x20);if(boundary==10)complete(t,now);return;}
    if(boundary==8){event(t,now,0x00);return;}
    if(boundary==11){event(t,now,0x38);return;}
    if(boundary==12){t.service(now+3);return;}
    event(t,now,read?0x40:0x18);if(boundary==2)return;
    if(read){event(t,now,0x50,0x12);if(boundary==3)return;event(t,now,0x50,0x34);if(boundary==4)return;event(t,now,0x58,0x1c);}
    else event(t,now,0x28);
    if(boundary==9)complete(t,now);
}
int main(){unsigned cases=0,activeCases=0,foreignCases=0,completedCases=0;
    for(uint32_t origin:{0u,UINT32_MAX-60u})for(bool prior:{false,true})for(P phase:{P::Configure,P::WaitForIdle,P::Trigger,P::CheckConversion,P::ReadResult}){
        const bool read=phase==P::WaitForIdle||phase==P::CheckConversion||phase==P::ReadResult;
        for(unsigned b:{0u,1u,2u,3u,4u,6u,7u,8u,9u,10u,11u,12u}){
            if(!read&&(b==3||b==4))continue;
            StrainGauge g;if(prior)prime(g,origin);uint32_t now=origin+400;
            g.phase_=phase;g.nextAt_=now;g.busyUntil_=now+200;g.availability_=prior?A::Ready:A::Waiting;
            if(prior)g.startedAt_=now-125;
            g.service(now);assert(g.awaitingTransfer_&&g.transfer_.busy());
            reach(g.transfer_,read,b,now);
            const bool active=b<=8;assert(g.transfer_.busy()==active);
            const S expected=b==0?S::StartPending:b==1?(read?S::ReadAddress:S::WriteAddress):b==2?(read?S::Receive:S::Transmit):b==3||b==4?S::Receive:b==6?S::Stop:b==7?(read?S::StopAfterError:S::StopAfterAddressNack):b==8?S::StopAfterError:b==9?S::Done:b==10&&!read?S::AddressNack:S::Error;
            assert(g.transfer_.state_==expected);
            StrainGauge::Sample old{};assert(g.history(0,old)==prior);const auto count=g.sequence_;
            for(bool foreign:{false,true}){ // second pass after settlement with foreign lease; completed case starts with foreign lease below
                TwiTransfer other;
                if(foreign){assert(other.probe(0x50,now));++foreignCases;}
                const unsigned writes=TWCR.writes,starts=TWCR.starts,resets=TWCR.resets;
                g.settleTerminalTransfer();
                assert(TWCR.writes==writes+(!foreign&&active?2u:0u));
                assert(TWCR.resets==resets+(!foreign&&active?1u:0u));
                assert(TWCR.starts==starts&&!g.transfer_.busy()&&other.busy()==foreign);
                assert(!g.awaitingTransfer_&&!g.triggered_&&g.phase_==P::Off);
                StrainGauge::Sample s{};int16_t d=123;
                assert(g.latest(now,s)==A::Fault&&g.latestForScan(now,s)==A::Fault&&!g.readDigits(now,d)&&d==123);
                assert(g.history(0,s)==prior&&g.sequence_==count);
                if(prior)assert(s.sequence==old.sequence&&s.rawDigits==old.rawDigits&&s.readAtMs==old.readAtMs&&s.startedAtMs==old.startedAtMs);
                for(unsigned n=0;n<3;++n){g.settleTerminalTransfer();g.service(now+n*1000);}
                assert(TWCR.writes==writes+(!foreign&&active?2u:0u)&&g.sequence_==count&&other.busy()==foreign);
                if(foreign)other.cancel();
            }
            // Completed/cancelled own frame not yet consumed, foreign owner already admitted.
            if(!active){StrainGauge h;if(prior)prime(h,origin);h.phase_=phase;h.nextAt_=now;h.busyUntil_=now+200;h.triggered_=false;h.service(now);reach(h.transfer_,read,b,now);assert(h.awaitingTransfer_&&!h.transfer_.busy());TwiTransfer other;assert(other.probe(0x50,now));auto writes=TWCR.writes;h.settleTerminalTransfer();h.service(now+1000);assert(other.busy()&&TWCR.writes==writes&&!h.awaitingTransfer_&&h.phase_==P::Off);other.cancel();++completedCases;}
            activeCases+=active;++cases;
        }
    }
    // Idle/new gauge and pending admission refused by a foreign transfer.
    for(bool begun:{false,true}){StrainGauge g;TwiTransfer other;assert(other.probe(0x50,0));if(begun){g.begin(0);g.service(0);assert(!g.awaitingTransfer_);}auto writes=TWCR.writes;g.settleTerminalTransfer();g.service(1000);assert(other.busy()&&TWCR.writes==writes&&g.phase_==P::Off);other.cancel();++foreignCases;}
    std::printf("DMS %u boundaries (%u active), %u foreign repeats/idle, %u completed-unconsumed foreign PASS\n",cases,activeCases,foreignCases,completedCases);
}
