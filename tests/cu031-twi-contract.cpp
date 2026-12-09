// CU-031 independent protocol oracle; actual TwiTransfer source is included
// by cu031-twi-contract.py. No private firmware fields or enum ordinals read.
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <vector>
#include <algorithm>
#include "TwiTransfer.h"

constexpr uint8_t TWINT=7, TWEA=6, TWSTA=5, TWSTO=4, TWEN=2, TWIE=0;
constexpr uint8_t TW_START=0x08, TW_REP_START=0x10, TW_MT_SLA_ACK=0x18, TW_MT_SLA_NACK=0x20;
constexpr uint8_t TW_MT_DATA_ACK=0x28, TW_MT_DATA_NACK=0x30, TW_MT_ARB_LOST=0x38, TW_MR_SLA_ACK=0x40;
constexpr uint8_t TW_MR_SLA_NACK=0x48, TW_MR_DATA_ACK=0x50, TW_MR_DATA_NACK=0x58;
#define _BV(bit) (1 << (bit))
#define TW_STATUS (TWSR & 0xf8)
constexpr uint32_t F_CPU=16000000;
constexpr uint8_t TWI_SDA_PIN=20, TWI_SCL_PIN=21;
namespace Gpio { template<int N> struct Pin { static void setInput() {} static void high() {} }; }
uint8_t TWSR=0, TWBR=0, TWDR=0;
struct ControlRegister {
    uint8_t value=0, command=0;
    unsigned writes=0;
    operator uint8_t() const { return value; }
    void operator=(uint8_t bits) {
        if (bits & _BV(TWIE)) std::abort();
        command=bits;
        value=bits & ~_BV(TWINT); // TWINT W1C; retain other control bits
        ++writes;
    }
} TWCR;
uint32_t clockNow=0;
uint32_t millis() { return clockNow++; }
#include "twi-transfer-firmware.inc"

// Oracle uses wire values and independent legal-prefix construction, never the
// driver's state or counters. Each frame has START, address, then N data events.
enum class Mode { OwnedWrite, OwnedRead, BorrowedWrite, BorrowedRead, Probe };
const std::array<Mode,5> modes{{Mode::OwnedWrite,Mode::OwnedRead,Mode::BorrowedWrite,Mode::BorrowedRead,Mode::Probe}};
bool reading(Mode m) { return m==Mode::OwnedRead || m==Mode::BorrowedRead; }
bool borrowed(Mode m) { return m==Mode::BorrowedWrite || m==Mode::BorrowedRead; }
unsigned maxLen(Mode m) { return m==Mode::Probe ? 0 : borrowed(m) ? 66 : 3; }
const char* name(Mode m) {
    switch(m) {
        case Mode::OwnedWrite:return "owned-write"; case Mode::OwnedRead:return "owned-read";
        case Mode::BorrowedWrite:return "borrowed-write"; case Mode::BorrowedRead:return "borrowed-read";
        default:return "probe";
    }
}
struct Check { explicit Check(const char* label):name(label) {} const char* name; unsigned long checks=0, failures=0; };
Check admission{"admission"}, valid{"valid-wire"}, lease{"lease"}, faults{"fault-termination"},
      witnesses{"concrete-witness"},
      immutable{"invalid-event-buffer"}, timeout{"timeout"}, alias{"busy-rejected-unchanged"};
void check(Check& c,bool pass,Mode m=Mode::Probe,unsigned n=0,unsigned prefix=0,unsigned status=0) {
    ++c.checks;
    if(pass) return;
    if(++c.failures<=4) std::cerr<<c.name<<" "<<name(m)<<" n="<<n<<" prefix/address="<<prefix<<" status="<<status<<"\n";
}
constexpr uint8_t proceed=0x84, receiveAck=0xc4, startCmd=0xa4, stopCmd=0x94;
uint8_t pattern(unsigned i) { return static_cast<uint8_t>(0x51u+29u*i); }
uint8_t incoming(unsigned i) { return static_cast<uint8_t>(0xb7u-13u*i); }
void event(TwiTransfer& t,uint8_t status,uint8_t byte=0,uint32_t now=0) {
    // External status injection, not a physical bus model. The real TWCR
    // retains TWEA/TWSTA until overwritten by software; STOP is separate.
    TWCR.value |= 0x80;
    TWSR=status;
    TWDR=byte;
    t.service(now);
}
bool start(TwiTransfer& t,Mode m,uint8_t addr,unsigned len,uint8_t* p,uint32_t now=0) {
    switch(m) {
        case Mode::OwnedWrite:return t.write(addr,p,len,now);
        case Mode::OwnedRead:return t.read(addr,len,now);
        case Mode::BorrowedWrite:return t.writeBuffer(addr,p,len,now);
        case Mode::BorrowedRead:return t.readBuffer(addr,p,len,now);
        default:return t.probe(addr,now);
    }
}
std::vector<uint8_t> sequence(Mode m,unsigned n) {
    std::vector<uint8_t> v{0x08,static_cast<uint8_t>(reading(m)?0x40:0x18)};
    for(unsigned i=0;i<n;++i) v.push_back(reading(m)?(i+1==n?0x58:0x50):0x28);
    return v;
}
void completeStop(TwiTransfer& t,uint32_t now=0) { TWCR.value &= ~0x10; t.service(now); }
void assertLease(TwiTransfer& t,TwiTransfer& other) {
    const auto writes=TWCR.writes;
    const uint8_t data=TWDR, reg=TWCR.value;
    std::array<uint8_t,66> buf{};
    for(auto m:modes) {
        check(lease,!start(other,m,0x50,m==Mode::Probe?0:1,buf.data()));
        check(lease,!start(t,m,0x49,m==Mode::Probe?0:1,buf.data()));
    }
    other.cancel(); other.service(100);
    check(alias,t.busy() && !other.busy() && TWCR.writes==writes && TWCR.value==reg && TWDR==data);
}
void allAdmissions() {
    std::array<uint8_t,66> buf{};
    TwiTransfer t;
    for(auto m:modes) for(unsigned a=0;a<256;++a) for(unsigned n=0;n<=(m==Mode::Probe?0u:255u);++n) {
        const bool takesPointer=m==Mode::OwnedWrite||borrowed(m);
        for(unsigned null=0;null<=(takesPointer?1u:0u);++null) {
            const bool expected=a<128 && (m==Mode::Probe || (n>0 && n<=maxLen(m) && !null));
            const auto writes=TWCR.writes;
            const bool accepted=start(t,m,a,n,null?nullptr:buf.data());
            check(admission,accepted==expected,m,n,a,null);
            check(admission,t.busy()==accepted && (accepted?TWCR.command==startCmd:TWCR.writes==writes),m,n,a,null);
            t.cancel();
        }
    }
}
void allValidFrames() {
    TwiTransfer t,other;
    for(auto m:modes) for(unsigned n=(m==Mode::Probe?0:1);n<=maxLen(m);++n) for(unsigned a=0;a<128;++a) {
        // Exact-size heap buffer (ASan), no spare bytes. Owned write must copy.
        std::vector<uint8_t> buf(std::max(1u,n));
        for(unsigned i=0;i<buf.size();++i) buf[i]=pattern(i);
        check(valid,start(t,m,a,n,buf.data()),m,n,a);
        if(m==Mode::OwnedWrite) std::fill(buf.begin(),buf.end(),0);
        assertLease(t,other);
        const auto seq=sequence(m,n);
        for(unsigned k=0;k<seq.size();++k) {
            event(t,seq[k],k>=2?incoming(k-2):0);
            check(valid,t.busy() && !t.succeeded() && !t.addressNacked(),m,n,k,seq[k]);
            if(k==0) check(valid,TWCR.command==proceed && TWDR==2*a+reading(m),m,n,k);
            else if(k+1==seq.size()) check(valid,TWCR.command==stopCmd,m,n,k);
            else if(reading(m)) check(valid,TWCR.command==(k+2<seq.size()?receiveAck:proceed),m,n,k);
            else check(valid,TWCR.command==proceed && TWDR==pattern(k-1),m,n,k);
        }
        assertLease(t,other);
        completeStop(t);
        check(valid,!t.busy() && t.succeeded() && !t.addressNacked(),m,n,a);
        for(unsigned i=0;i<n;++i) {
            if(m==Mode::OwnedRead) check(valid,t.byteAt(i)==incoming(i),m,n,i);
            if(m==Mode::BorrowedRead) check(valid,buf[i]==incoming(i),m,n,i);
            if(m==Mode::BorrowedWrite) check(valid,buf[i]==pattern(i),m,n,i);
        }
        // Rejected calls must not erase the previous result or drive the bus.
        const auto writes=TWCR.writes;
        check(alias,!t.read(0x49,0,0) && t.succeeded() && TWCR.writes==writes);
    }
}
void allFaultPrefixes() {
    TwiTransfer t;
    for(auto m:modes) for(unsigned n=(m==Mode::Probe?0:1);n<=maxLen(m);++n) {
        const auto seq=sequence(m,n);
        // Every proper prefix, every one of the 32 AVR status codes. The
        // normal expected next code and the previously accepted REP_START
        // at the initial START are excluded and verified as positive cases.
        for(unsigned k=0;k<seq.size();++k) for(unsigned s=0;s<256;s+=8) {
            if(s==seq[k] || (k==0 && s==0x10)) continue;
            std::vector<uint8_t> buf(std::max(1u,n),0x6d);
            if(!start(t,m,0x50,n,buf.data())) std::abort();
            for(unsigned j=0;j<k;++j) event(t,seq[j],j>=2?incoming(j-2):0);
            const auto snapshot=buf;
            const bool arb=s==0x38;
            // Only SLA+W NACK at the address phase can request EEPROM retry.
            const bool retry=!reading(m)&&k==1&&s==0x20;
            event(t,s,0xda);
            const bool stopped=t.busy() && TWCR.command==stopCmd;
            check(faults,arb?(!t.busy()&&TWCR.command==proceed):stopped,m,n,k,s);
            check(faults,!t.succeeded() && !t.addressNacked(),m,n,k,s);
            if(stopped) {
                completeStop(t);
                check(faults,!t.busy() && !t.succeeded() && t.addressNacked()==retry,m,n,k,s);
            }
            // Never mutate borrowed write data. A failed read is not published;
            // early NACK may retain an in-range partial byte (legacy behavior).
            if(m==Mode::BorrowedWrite || (m==Mode::BorrowedRead && !(k>=2 && s==0x58)))
                check(immutable,buf==snapshot,m,n,k,s);
            t.cancel();
        }
    }
}
// Preserve short, explicit witnesses separately from the exhaustive matrix.
void concreteWitnesses() {
    TwiTransfer t;
    uint8_t byte=0x6d;
    bool accepted=t.probe(0xc9,0);
    if(accepted) { event(t,0x08); std::cerr<<"alias wire address="<<unsigned(TWDR)<<"\n"; }
    check(witnesses,!accepted); t.cancel();
    if(!t.read(0x49,1,0)) std::abort();
    event(t,0x08); event(t,0x18); // wrong direction address ACK
    if(TWCR.command!=stopCmd) event(t,0x28);
    if(TWCR.command==stopCmd) completeStop(t);
    check(witnesses,!t.succeeded()&&!t.addressNacked()&&!t.busy(),Mode::OwnedRead,1,1,0x18);
    t.cancel();
    if(!t.writeBuffer(0x50,&byte,1,0)) std::abort();
    event(t,0x08); event(t,0x40); // wrong direction address ACK
    if(TWCR.command!=stopCmd) event(t,0x58,0xda);
    if(TWCR.command==stopCmd) completeStop(t);
    check(witnesses,!t.succeeded()&&!t.addressNacked()&&!t.busy()&&byte==0x6d,Mode::BorrowedWrite,1,1,0x40);
    t.cancel();
    if(!t.probe(0x50,0)) std::abort();
    event(t,0x28); // data ACK before START
    if(TWCR.command==stopCmd) completeStop(t);
    check(witnesses,!t.succeeded()&&!t.addressNacked()&&!t.busy(),Mode::Probe,0,0,0x28);
    t.cancel();
    if(!t.writeBuffer(0x50,&byte,1,0)) std::abort();
    event(t,0x08); event(t,0x18); event(t,0x20); // address NACK after data launch
    if(TWCR.command==stopCmd) completeStop(t);
    check(witnesses,!t.succeeded()&&!t.addressNacked()&&!t.busy(),Mode::BorrowedWrite,1,2,0x20);
    t.cancel();
    // Ordinary read address NACK remains a nonretryable error; while STOP
    // is pending, stray TWINT cannot override the recorded result or lease.
    if(!t.read(0x49,1,0)) std::abort();
    event(t,0x08); event(t,0x48);
    const auto writes=TWCR.writes;
    event(t,0x18,0,2);
    check(witnesses,t.busy()&&TWCR.writes==writes&&!t.succeeded()&&!t.addressNacked());
    completeStop(t,2);
    check(witnesses,!t.busy()&&!t.succeeded()&&!t.addressNacked());
    t.cancel();
}
void repeatedStartAndTime() {
    TwiTransfer t,other;
    constexpr uint32_t wrap=UINT32_MAX-1;
    check(timeout,t.probe(0x50,wrap));
    t.service(0); check(timeout,t.busy());
    event(t,0x10,0,1); // progress wins even at timeout and across wrap
    check(timeout,TWDR==0xa0 && t.busy());
    t.service(3); check(timeout,t.busy());
    event(t,0x18,0,4); check(timeout,TWCR.command==stopCmd && t.busy());
    assertLease(t,other);
    completeStop(t,50); check(timeout,t.succeeded()); // STOP completion wins
    for(uint8_t sla:{uint8_t(0x18),uint8_t(0x20)}) {
        check(timeout,t.probe(0x50,wrap)); event(t,0x08,0,wrap); event(t,sla,0,wrap);
        t.service(0); check(timeout,t.busy());
        t.service(1); check(timeout,!t.busy() && !t.succeeded() && !t.addressNacked() && TWCR.command==0x04);
    }
    check(timeout,t.read(0x49,3,wrap)); t.service(0); check(timeout,t.busy());
    t.service(1); check(timeout,!t.busy() && !t.succeeded());
    check(timeout,t.read(0x49,3,0)); event(t,0x08,0,10); event(t,0x40,0,20);
    t.service(22); check(timeout,t.busy()); t.service(23); check(timeout,!t.busy()&&!t.succeeded());
    check(timeout,t.read(0x49,1,0)); t.cancel(); check(timeout,!t.busy()&&!t.succeeded());
    check(timeout,t.probe(0x50,100)); clockNow=100; TwiTransfer::finishActive();
    check(timeout,!t.busy()&&!t.succeeded());
    check(timeout,other.probe(0x50,0)); other.cancel();
}
int main() {
    TwiTransfer::beginBus();
    allAdmissions(); allValidFrames(); allFaultPrefixes(); concreteWitnesses(); repeatedStartAndTime();
    unsigned long errors=0;
    for(auto c:{admission,valid,lease,faults,immutable,witnesses,timeout,alias}) {
        std::cout<<c.name<<" checks="<<c.checks<<" failures="<<c.failures<<"\n";
        errors+=c.failures;
    }
    return errors?1:0;
}
