// CU059: actual TWI driver + synchronous external EEPROM + board entrypoint.
// The physical register events and two slave presence/busy/fault behaviors
// are independent of firmware policy. No data bytes may follow a board probe.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "TwiTransfer.h"
#include "ExternalEeprom.h"
#include "Eeprom.h"

constexpr uint8_t TWINT=7,TWEA=6,TWSTA=5,TWSTO=4,TWEN=2,TWIE=0;
constexpr uint8_t TW_START=0x08,TW_REP_START=0x10,TW_MT_SLA_ACK=0x18,TW_MT_SLA_NACK=0x20;
constexpr uint8_t TW_MT_DATA_ACK=0x28,TW_MT_DATA_NACK=0x30,TW_MT_ARB_LOST=0x38,TW_MR_SLA_ACK=0x40;
constexpr uint8_t TW_MR_DATA_ACK=0x50,TW_MR_DATA_NACK=0x58;
#define _BV(bit) (1 << (bit))
#define TW_STATUS (TWSR & 0xf8)
constexpr uint32_t F_CPU=16000000;
constexpr uint8_t TWI_SDA_PIN=20,TWI_SCL_PIN=21;
constexpr int DEVICE_TYPE_RF1000=1,DEVICE_TYPE_RF2000=2,DEVICE_TYPE_RF2000v2=3;
constexpr uint8_t I2C_ADDRESS_EXTERNAL_EEPROM=0x50,I2C_ADDRESS_TYPE_EEPROM=0x51;
static unsigned outputInit,alarmLow,serialInit,wrongFirmware,resetPwm,watchdogStop,irqAllow;
// Independent logical pin IDs for the startup prefix. This fixture has no
// runtime shutdown or position-report API before serial ownership.
constexpr int THERMAL_ALARM_PIN=0;
constexpr int X_STEP_PIN=1,Y_STEP_PIN=2,Z_STEP_PIN=3;
constexpr int X_DIR_PIN=4,Y_DIR_PIN=5,Z_DIR_PIN=6;
constexpr int X_ENABLE_PIN=7,Y_ENABLE_PIN=8,Z_ENABLE_PIN=9;
constexpr int X_ENABLE_ON=1,Y_ENABLE_ON=1,Z_ENABLE_ON=1;
constexpr unsigned enableMask=7u<<X_ENABLE_PIN;
constexpr unsigned outputMask=(1u<<(Z_ENABLE_PIN+1))-1;
static unsigned inactive;
namespace Gpio {template<int N> struct Pin{
    static void setInput(){}static void high(){}
    static void low(){assert(N==THERMAL_ALARM_PIN);++alarmLow;}
    static void write(bool value){
        static_assert(N>=X_ENABLE_PIN&&N<=Z_ENABLE_PIN,"axis enable only");
        assert(!value && !(outputInit & (1u<<N)));
        inactive |= 1u<<N;
    }
    static void setOutput(){
        static_assert(N>=THERMAL_ALARM_PIN&&N<=Z_ENABLE_PIN,"startup output");
        const unsigned bit=1u<<N;
        assert(alarmLow==1 && !(outputInit&bit));
        if (enableMask&bit) assert(inactive&bit);
        outputInit |= bit;
    }
};}
enum Mode {Ack,Nack,BusyThenAck,ArbitrationLost,BusError,StuckAddress,StuckStopAck,StuckStopNack};
enum Phase {Idle,Address,Reply,NoAddressProgress};
static Phase phase=Idle;
static Mode mode[2]={Ack,Ack};
static unsigned busyLeft[2],addressed[2],stops,dataBytes;
static unsigned ticks;
static uint32_t clockBase;
static bool stuckStart,holdStop;
uint8_t TWSR=0,TWBR=0,TWDR=0;
struct Control {
    uint8_t value=0;
    operator uint8_t()const{return value;}
    void operator=(uint8_t bits){
        assert(!(bits&_BV(TWIE)));
        if(!bits){phase=Idle;holdStop=false;}
        value=bits&~_BV(TWINT);
    }
} TWCR;
static void hardwareStep(){
    if(TWCR.value&_BV(TWSTA)){
        if(stuckStart)return;
        TWCR.value=_BV(TWEN)|_BV(TWINT);TWSR=TW_START;phase=Address;return;
    }
    if(phase==Address){
        assert(TWDR==0xa0||TWDR==0xa2);
        const unsigned device=(TWDR-0xa0)/2;
        ++addressed[device];const auto m=mode[device];
        if(m==StuckAddress){phase=NoAddressProgress;return;}
        TWCR.value=_BV(TWEN)|_BV(TWINT);
        holdStop=m==StuckStopAck||m==StuckStopNack;
        if(m==ArbitrationLost){TWSR=TW_MT_ARB_LOST;phase=Idle;return;}
        if(m==BusError)TWSR=0;
        else if(m==Nack||m==StuckStopNack||(m==BusyThenAck&&busyLeft[device])){
            TWSR=TW_MT_SLA_NACK;
            if(m==BusyThenAck)--busyLeft[device];
        } else TWSR=TW_MT_SLA_ACK;
        phase=Reply;return;
    }
    if(phase==Reply){
        // A data write/read, rather than address-only START/SLA+W/STOP,
        // is forbidden here, even if it would not program a cell.
        if(!(TWCR.value&_BV(TWSTO))){++dataBytes;assert(false);}
        if(!holdStop){
            ++stops;TWCR.value&=~_BV(TWSTO);phase=Idle;
        }
    }
}
uint32_t millis(){hardwareStep();return clockBase+ticks++/16;}
namespace HAL {
uint32_t timeInMilliseconds(){return millis();}
void stopWatchdog(){++watchdogStop;}
void resetPwmOutputs(){assert(watchdogStop==1);++resetPwm;}
void allowInterrupts(){assert(resetPwm==1);++irqAllow;}
void initializeSerial(){assert(!outputInit);++serialInit;}
}
namespace Com {void printErrorFLN(const char*){assert(serialInit==1&&!outputInit);++wrongFirmware;}}
#define PSTR(x) x
#define UI_TEXT_WRONG_FIRMWARE "wrong firmware"
struct StartupHalted {};
struct Printer {static void setup();};
bool EEPROM::serviceMeshIO(bool){assert(false);return false;}
#include "twi.inc"
#include "board.inc"
#include "startup.inc"

static void reset(Mode common,Mode identity,uint32_t base=0,bool noStart=false){
    phase=Idle;holdStop=false;mode[0]=common;mode[1]=identity;
    busyLeft[0]=busyLeft[1]=4;addressed[0]=addressed[1]=stops=dataBytes=ticks=0;
    clockBase=base;stuckStart=noStart;
    inactive=outputInit=alarmLow=serialInit=wrongFirmware=resetPwm=watchdogStop=irqAllow=0;
    TwiTransfer::beginBus();
}
static ExternalEeprom::Result expected(Mode m){
    switch(m){
    case Ack:case BusyThenAck:return ExternalEeprom::Result::Ok;
    case Nack:return ExternalEeprom::Result::AddressNack;
    default:return ExternalEeprom::Result::TransportFault;
    }
}
int main(){
    const bool rf1000=MOTHERBOARD==DEVICE_TYPE_RF1000;
    unsigned cases=0;
    const Mode modes[]={Ack,Nack,BusyThenAck,ArbitrationLost,BusError,StuckAddress,StuckStopAck,StuckStopNack};
    for(uint32_t base:{uint32_t(0),UINT32_MAX-3}){
        for(auto m:modes){
            reset(Ack,m,base);
            assert(ExternalEeprom::probe(0x51)==expected(m));
            assert(!addressed[0]&&addressed[1]&&!dataBytes&&ticks<400);
            if(m==BusyThenAck)assert(addressed[1]==5&&!busyLeft[1]);
            if(m==Nack)assert(addressed[1]>1&&stops==addressed[1]);
            ++cases;
        }
        // Every combination of common-chip and family-chip responses.
        for(auto common:modes)for(auto identity:modes){
            reset(common,identity,base);
            const bool want=rf1000?identity==Nack&&expected(common)==ExternalEeprom::Result::Ok
                                 :expected(identity)==ExternalEeprom::Result::Ok;
            assert(hardwareTypeMatches()==want);
            assert(addressed[1]&&!dataBytes&&ticks<800);
            const bool second=rf1000&&identity==Nack;
            assert(bool(addressed[0])==second);
            ++cases;
            reset(common,identity,base);
            bool halted=false;
            try {Printer::setup();}catch(const StartupHalted&){halted=true;}
            assert(halted==!want&&alarmLow==unsigned(want));
            assert(outputInit==(want?outputMask:0u));
            assert(inactive==(want?enableMask:0u));
            assert(serialInit==unsigned(!want)&&wrongFirmware==unsigned(!want));
            assert(watchdogStop==1&&resetPwm==1&&irqAllow==1&&!dataBytes);
            ++cases;
        }
        reset(Ack,Ack,base,true);
        assert(!hardwareTypeMatches()&&!addressed[0]&&!addressed[1]&&ticks<100);++cases;
        reset(Ack,Ack,base);
        assert(ExternalEeprom::probe(0x80)==ExternalEeprom::Result::TransportFault&&!addressed[0]&&!addressed[1]);++cases;
    }
    std::printf("%u actual TWI/board-probe/startup-prefix cases, zero data bytes PASS\n",cases);
}
