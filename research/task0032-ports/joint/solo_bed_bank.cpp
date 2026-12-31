// Simulated commissioning only. The caller supplies the pinned PID test bank.
#include "EepromZoneRecovery.h"
#include <cassert>
using namespace EepromZones;

struct BedRam {
    uint8_t* bytes;
    uint8_t read(uint16_t a) {
        assert(a>=Base && a<End);
        return bytes[a];
    }
    void update(uint16_t a,uint8_t v) {
        assert(blockOf(a)==BedSafety || blockOf(a)==Admin);
        bytes[a]=v;
    }
};

extern "C" void bedFixture(uint8_t* bank) {
    BedRam ram{bank};
    Storage<BedRam> store(ram,0x0e10);
    assert(store.inspect().alerts==blockBit(BedSafety));
    assert(commissionBed(store,120));
    assert(!store.inspect().alerts && store.inspect().eligible(BedSafety));
    uint8_t value=0;
    assert(store.readBlock(BedSafety,&value,1) && value==120);
}
