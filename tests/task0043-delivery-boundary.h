// Component boundary for delivery/session replays. The actual Commands body
// brackets its actual driver call; the full observer runs in fresh-runtime.
// No movement or learning authority is supplied by this narrow fixture.
#include "PressureFeatures.h"
namespace DeliveryBoundary {
struct State {
    bool active=false;
    uint32_t enteredAt=0;
    unsigned visits=0,starts=0,published=0,failed=0,confirmed=0;
};
static State state;
}
SenseOffsetService beginSenseOffsetService(uint32_t now) {
    auto& b=DeliveryBoundary::state;
    assert(!b.active);b.active=true;b.enteredAt=now;
    b.visits=oracleVisits;b.starts=oracleStarts;b.published=oraclePublications;
    b.failed=oracleRetries;b.confirmed=oracleConfirmations;
    return {0,false};
}
void finishSenseOffsetService(const SenseOffsetService& before,uint32_t now,uint8_t events) {
    auto& b=DeliveryBoundary::state;
    assert(b.active&&now==b.enteredAt&&!before.eligible&&!before.positiveSteps);
    assert(oracleVisits==b.visits+1);
    assert(oracleStarts<=b.starts+1&&oraclePublications<=b.published+1);
    assert(oracleRetries<=b.failed+1&&oracleConfirmations<=b.confirmed+1);
    const uint8_t expected=(oracleStarts!=b.starts?StrainGauge::Started:0)
        |(oraclePublications!=b.published?StrainGauge::Published:0)
        |(oracleRetries!=b.failed?StrainGauge::Failed:0)
        |(oracleConfirmations!=b.confirmed?StrainGauge::Confirmed:0);
    assert(events==expected);b.active=false;
}
