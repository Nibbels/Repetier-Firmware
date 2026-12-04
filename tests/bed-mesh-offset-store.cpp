// Physical-byte adapter for the real internal settings transaction paired with
// the separate, word-addressed mesh EEPROM in bed-mesh.cpp.
#include <array>
#include <cassert>
#include <cstdint>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneSession.h"

void writePhysicalByte(uint8_t&,uint8_t,bool,unsigned);

namespace InternalFoldTest {
using namespace EepromZones;
struct Device {
    std::array<uint8_t,4096> bytes;
    bool foreground() const { return true; }
    bool ready() const { return true; }
    uint32_t now() const { return 0; }
    void service() {}
    uint8_t readReady(uint16_t p) const { return bytes.at(p); }
    void updateReady(uint16_t p,uint8_t v) { writePhysicalByte(bytes.at(p),v,true,p); }
};
static Device device;
static bool owner;
static FactoryDefaults defaults(1.0f,5,true,false);
static Session<Device> session() { return Session<Device>(device,owner,configuredProfile()); }

bool set(int32_t offset) {
    const Patch edit=Patch::dword(Field::F_RF_Z_OFFSET,uint32_t(offset));
    return session().patch(&edit,1)==Result::Ok;
}
void initialize(int32_t offset) {
    device.bytes.fill(0xff);
    ReadyByteIO<Device> io(device);
    Storage<ReadyByteIO<Device>> store(io,configuredProfile());
    assert(store.initialize(defaults,0) && set(offset));
}
int32_t restore(bool foldPending,bool& geometryInvalid) {
    Inspection state;
    assert(session().restore(defaults,state,false,foldPending)==Result::Ok);
    geometryInvalid=(state.alerts&blockBit(Geometry))!=0;
    uint8_t data[4];uint32_t alerts;
    assert(session().read(ZOffset,data,sizeof(data),alerts)==Result::Ok);
    return int32_t(BlockDecoder(ZOffset,data,sizeof(data)).u32(Field::F_RF_Z_OFFSET));
}
static std::array<uint8_t,4096> interrupted;
void checkpoint() { interrupted=device.bytes; }
void resetToCheckpoint() { device.bytes=interrupted; }
void corruptIndependentGeometry() { device.bytes.at(address(Field::F_XAXIS_STEPS_PER_MM))^=1; }
}
