// Actual deposition-context owners in the existing numerical session.
// Reuse the independent preflight's generated owner fragments and events.
// Storage verification, physical queue, pressure and timing remain fixtures.
#define COMPENSATION_MESH_MAX_X 5
#define COMPENSATION_MESH_MAX_Y 5
#include "BedMesh.h"
#include "BedMeshProfileStore.h"
#include "UiSettingIncrement.h"
#define private public
#include "BedMeshState.h"
#undef private
namespace Printer {
struct Protection {struct Limits{int16_t maximum;};Limits pauseLimits()const{return {11000};}} pressureProtection;
}
namespace Commands {
void changeFeedrateMultiply(int32_t);
void changeFlowrateMultiply(int32_t);
}
#include "deposition-owners.inc"
struct DepositionExit {
    bool captured=false,settled=false;
    float position=0,remainder=0,steps=0;
    ExtrusionCompensation::Units ecmp=0;
};
static DepositionExit depositionExit{};
static void resetDeposition(){
    depositionExit=DepositionExit{};
    assert(!Printer::startLine.active()&&interruptsEnabled);
    Printer::digitCompensation.setFlowProfile({2000,6100,0,-30});
    Printer::digitCompensation.resetFlow();
    Printer::feedrate=20;Printer::feedrateMultiply=100;Printer::menuExtrusionFactor=1;
}
static void assertPrimeSetup(Flow p){
    using namespace Printer;
    assert(startLine.active()&&interruptsEnabled&&equal(digitCompensation.flowProfile(),p));
    assert(!gcodeModes.relativeEOverride()&&!moveTarget.machineMM(E_AXIS)&&!moveTarget.remainderMM(E_AXIS));
    // The true E-position owner must reflect the logical reset, not just
    // a matching MoveTarget value. Preview zero movement without committing.
    ExtrusionPlanner::Prepared probe{};
    assert(extrusionPlanner.prepareSteps({0,0},1.0f,280.0f,probe));
    assert(!probe.steps&&!probe.requestedSteps&&probe.remainder==0.125f);
}
static void captureDepositionExit(bool settled){
    using namespace Printer;
    assert(!depositionExit.captured&&interruptsEnabled&&startLine.active());
    depositionExit.captured=true;depositionExit.settled=settled;
    depositionExit.position=moveTarget.machineMM(E_AXIS);
    depositionExit.remainder=moveTarget.remainderMM(E_AXIS);
    depositionExit.steps=extrusionPlanner.stepRemainder();
    depositionExit.ecmp=extrusionCompensation.remainderUnits();
}
static void assertDepositionRestored(bool expectedSettled){
    using namespace Printer;
    assert(!startLine.active()&&interruptsEnabled);
    assert(equal(digitCompensation.flowProfile(),{2000,6100,0,-30}));
    assert(digitCompensation.extrusionFactor()==1.0f&&digitCompensation.feedrateFactor()==1.0f&&!digitCompensation.intervalScale());
    assert(mesh.profileReady()&&mesh.payloadCrc_==original.payloadCrc);
    assert(zOffset.persistentOffset().referenceFine==original.header.offset.referenceFine);
    assert(depositionExit.captured&&depositionExit.settled==expectedSettled);
    const float position=expectedSettled?10.0f:depositionExit.position;
    const float remainder=expectedSettled?0.25f:depositionExit.remainder;
    const float steps=expectedSettled?0.125f:depositionExit.steps;
    const auto ecmp=expectedSettled?ExtrusionCompensation::Units(77):depositionExit.ecmp;
    assert(moveTarget.machineMM(E_AXIS)==position&&moveTarget.remainderMM(E_AXIS)==remainder);
    assert(extrusionPlanner.stepRemainder()==steps&&extrusionCompensation.remainderUnits()==ecmp);
    ExtrusionPlanner::Prepared probe{};
    assert(extrusionPlanner.prepareSteps({position,remainder},1.0f,280.0f,probe));
    assert(!probe.steps&&!probe.requestedSteps&&probe.remainder==steps);
}
static_assert(sizeof(DepositionEvents::variants)/sizeof(DepositionEvents::variants[0])==17,"retain all independent deposition events");
