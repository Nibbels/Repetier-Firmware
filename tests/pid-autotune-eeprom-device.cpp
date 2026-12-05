// Real EEPROM session, validation, defaults and recovery, with only the byte
// device simulated. Separate TU keeps board configuration out of the thermal
// replay's synthetic pin map.
#include <cassert>
#include <array>
#include <cstdint>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneSession.h"

namespace PidEepromReplay {
using namespace EepromZones;
namespace {
bool busy;
struct Device {
    std::array<uint8_t,4096> bytes;
    uint32_t clock=0, readyAt=0;
    bool stuck=false, fired=false;
    unsigned mode=0;
    uint16_t verifyPos=0;
    Device(){bytes.fill(0xff);}
    bool foreground() const {return true;}
    bool ready() const {return !stuck && clock>=readyAt;}
    uint32_t now() const {return clock;}
    void service(){assert(busy);++clock;}
    uint8_t readReady(uint16_t pos){
        assert(ready() && pos>=Base && pos<End);
        if(pos==verifyPos){verifyPos=0;return bytes[pos]^1;}
        return bytes[pos];
    }
    void updateReady(uint16_t pos,uint8_t v){
        assert(ready() && busy && pos>=Base && pos<End && bytes[pos]!=v);
        // Only fault the first changed PID payload byte, AFTER the durable
        // Writing marker. Mode 1 never finishes programming; mode 2 returns
        // a single wrong verification byte after the programming completed.
        if(mode && !fired && blockOf(pos)==Hotend0 && pos>=address(Hotend0)+PayloadOffset){
            fired=true;
            if(mode==1){stuck=true;return;}
            verifyPos=pos;
        }
        bytes[pos]=v;readyAt=clock+4;
    }
} device;
Session<Device> session(){return Session<Device>(device,busy,configuredProfile());}
}
void seed(){
    FactoryDefaults defaults(1.0f,5,true,false);
    Inspection state;
    auto s=session();
    assert(s.restore(defaults,state,true)==Result::Ok);
    assert(s.acknowledge(AllAlerts & ~blockBit(BedSafety))==Result::Ok);
    assert(s.commission(110)==Result::Ok);
}
void arm(unsigned mode){assert(!busy);device.mode=mode;device.fired=false;}
bool faultFired(){return device.fired;}
void reboot(){assert(!busy);device.mode=0;device.stuck=false;device.verifyPos=0;device.readyAt=device.clock;}
uint8_t save(uint32_t mask,void* context,bool(*provide)(void*,uint8_t,uint8_t*,uint8_t)){
    auto p=[&](uint8_t id,uint8_t* d,uint8_t n){return provide(context,id,d,n);};
    return uint8_t(session().save(mask,p));
}
uint8_t restore(Inspection& state,bool reset,bool fold){
    FactoryDefaults defaults(1.0f,5,true,false);
    return uint8_t(session().restore(defaults,state,reset,fold));
}
uint8_t load(Inspection& state,void* context,bool(*consume)(void*,uint8_t,const uint8_t*,uint8_t,uint32_t)){
    auto c=[&](uint8_t id,const uint8_t* d,uint8_t n,uint32_t alerts){return consume(context,id,d,n,alerts);};
    return uint8_t(session().load(c,state));
}
bool valid(uint8_t id,const uint8_t* data,uint8_t n){return validBlock(id,data,n);}
void defaultGains(float* values){
    FactoryDefaults defaults(1.0f,5,true,false);
    uint8_t data[MaxPayload];
    assert(defaults(Hotend0,data,length(Hotend0)));
    BlockDecoder d(Hotend0,data,length(Hotend0));
    values[0]=d.f32(Field::F_E0_PID_PGAIN);
    values[1]=d.f32(Field::F_E0_PID_IGAIN);
    values[2]=d.f32(Field::F_E0_PID_DGAIN);
}
}
