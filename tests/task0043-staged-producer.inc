// Test-only declarations inserted after StartLine's global instance.
// The stage tag belongs to the test oracle, never to shipping MoveQueue.
#include "../research/task0043/PrimeStageGeometry.h"
using Task0043Stage = SenseOffsetResearch::PrimeSchedule::Stage;
unsigned task0043StageMode = 0; // 0 original, 1 two ordinary lines, 2 staged A100, 3 staged A0, 4 prime-local zero gain
// Additional mode-4 cases start with genuine E-owner effects, after
// the ordinary G1/fractional-carry prehistory. Never change shipping state.
unsigned task0043EntryDebt=0;
void task0043EntryDrained();
void task0043TraceEntry();
void task0043CapturePrimeExit(bool settled,bool skipped);
SenseOffsetResearch::PrimeSchedule task0043StagePlan{};
SenseOffsetResearch::PrimeStageGeometry task0043StageGeometry{};
Task0043Stage task0043ProducingStage = Task0043Stage::Ordinary;
Task0043Stage task0043SlotStage[MoveQueue::capacity]{};
unsigned task0043PublishedStages[4]{};

void task0043PrepareGeometry(SenseOffsetResearch::PrimeSchedule schedule,
                              float startX, float startY, float endX, float endY) {
    assert(schedule.active());
    task0043StagePlan = schedule;
    float lastProgress = 0;
    for (unsigned i=0; i<SenseOffsetResearch::PrimeSchedule::segments; ++i)
        lastProgress += 0.0025f;
    const float previousX = endX + (startX-endX)*lastProgress;
    const XYMotion::Steps queued{Printer::cartesianPlanner.lastQueuedSteps(X_AXIS),
                                 Printer::cartesianPlanner.lastQueuedSteps(Y_AXIS)};
    // Use the real checked projection on copies of the live owners. Also
    // require equality with independent unclipped requested coordinates.
    const auto project = [](float x,float y,XYMotion::Steps& p) {
        MoveTarget draft=Printer::moveTarget;
        WobbleCorrection correction=Printer::wobbleCorrection;
        draft.setMachineMM(X_AXIS,x);
        draft.setMachineMM(Y_AXIS,y);
        correction.clearAxis(X_AXIS);
        correction.clearAxis(Y_AXIS);
        int32_t px=0,py=0;
        return MotionNumericDomain::roundStep(x*Printer::stepsPerMm(X_AXIS),px)
            && MotionNumericDomain::roundStep(y*Printer::stepsPerMm(Y_AXIS),py)
            && Printer::prepareDestinationSteps(X_AXIS,draft,correction,p.x)
            && Printer::prepareDestinationSteps(Y_AXIS,draft,correction,p.y)
            && p.x==px && p.y==py;
    };
    assert(task0043StageGeometry.prepare(schedule,queued,previousX,startX,startY,
                                         endX,endY,false,0.0f,project));
    std::printf("Task0043 stage plan: mode=%u low=%u high=%u anchor=%u geometry=(%ld,%ld)..(%ld,%ld) PASS\n",
        task0043StageMode,unsigned(schedule.low),unsigned(schedule.high),unsigned(schedule.low),
        long(task0043StageGeometry.edges[0].x),long(task0043StageGeometry.edges[0].y),
        long(task0043StageGeometry.edges[3].x),long(task0043StageGeometry.edges[3].y));
}
