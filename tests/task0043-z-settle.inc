// Research only: publication/applied chronology on the real Z owner.
// This diagnostic requires externally continuous first-layer context;
// it is not a selected controller, a hardware settlement time or a limit.
#include "ZOffset.h"
#include <cstdio>

namespace {
struct SettleFence {
    enum class State { Idle, Publish, Apply, Fresh, Revoked };
    State state=State::Idle;
    int32_t expected=0;
    uint32_t settledAt=0;
    void arm(int32_t steps) {
        assert(state==State::Idle || state==State::Fresh || state==State::Revoked);
        expected=steps;state=State::Publish;
    }
    void publication(int32_t steps) {
        if(state==State::Publish && steps==expected)state=State::Apply;
    }
    void observe(uint32_t now,bool context) {
        if(!context){state=State::Revoked;return;}
        if(state==State::Apply&&zMotion.task0043CorrectionSettled()) {
            settledAt=now;state=State::Fresh;
        }
    }
    bool fresh(uint32_t startedAt) const {
        // Equal millisecond timestamps do not establish time order.
        // The enclosing research session is bounded below 2^31 ms.
        const uint32_t after=startedAt-settledAt;
        return state==State::Fresh&&after&&after<0x80000000UL;
    }
} task0043Fence;
unsigned task0043Publications=0;
}

// Private scratch BedMesh.cpp calls this at the actual target publication.
void task0043CmpPublication(int32_t offset) {
    assert(!interruptsEnabled);
    ++task0043Publications;
    task0043Fence.publication(offset);
}

static void task0043Settlement() {
    using State=SettleFence::State;
    auto& fence=task0043Fence;
    const auto setup=[&](int32_t position) {
        fence=SettleFence{};
        reset(position);
        Printer::meshAvailable=false; // commissioned Off profile
        Printer::zOffset.steps=0;
        recalculateZCompensation();
        assert(zMotion.task0043CorrectionSettled()&&zMotion.correctionTarget()==0);
        assert(!pulseCount);
    };
    const auto request=[&](ZOffset& actual,uint8_t um) {
        // Shared fixture deliberately stubs the offset owner. Use real
        // ZOffset conversion here, pass only its actual whole-step value
        // to the existing compensation fixture.
        actual.applySenseIncrement(actual.prepareSenseIncrement(um,300,100.0f));
        Printer::zOffset.steps=actual.effectiveSteps();
        fence.arm(actual.effectiveSteps());
    };
    setup(50);
    ZOffset normal;
    request(normal,20);
    assert(normal.senseMicrometers()==20&&normal.effectiveSteps()==2);
    const auto before=task0043Publications;
    assert(zMotion.task0043CorrectionSettled()&&!StepExecutor::needCmpWait());
    // Old equality immediately after logical commit is not settlement.
    fence.observe(UINT32_MAX-4,true);
    assert(fence.state==State::Publish&&!fence.fresh(UINT32_MAX-3));
    recalculateZCompensation();
    assert(task0043Publications==before+1&&fence.state==State::Apply);
    assert(zMotion.correctionTarget()==2&&!zMotion.task0043CorrectionSettled());
    // The existing queue wait tolerates small outstanding corrections.
    assert(!StepExecutor::needCmpWait()&&zMotion.correctionCanMove());
    tick();fence.observe(UINT32_MAX-2,true);
    assert(pulseCount==1&&motorPosition==51&&fence.state==State::Apply);
    tick();fence.observe(UINT32_MAX-1,true);
    assert(pulseCount==2&&motorPosition==52&&zMotion.motorOffsetSteps()==2);
    assert(fence.state==State::Fresh&&zMotion.task0043CorrectionSettled());
    assert(!fence.fresh(UINT32_MAX-2)&&!fence.fresh(UINT32_MAX-1));
    assert(fence.fresh(UINT32_MAX)&&fence.fresh(0));
    // Operator transfer can restore the same endpoint after a transient
    // change. An independent context invalidation remains mandatory.
    assert(normal.adjustWithBedButton(5,10000,100.0f));
    fence.observe(1,false);
    assert(normal.adjustWithBedButton(-5,10000,100.0f));
    assert(normal.manualMicrometers()==5&&normal.senseMicrometers()==15);
    assert(normal.effectiveSteps()==2&&zMotion.task0043CorrectionSettled());
    assert(!fence.fresh(2)&&fence.state==State::Revoked);

    setup(999);
    ZOffset blocked;
    request(blocked,20);
    recalculateZCompensation();tick();tick();
    assert(pulseCount==1&&motorPosition==1000&&zMotion.correctionTarget()==2);
    assert(!zMotion.correctionCanMove()&&!StepExecutor::needCmpWait());
    fence.observe(100,true);
    assert(fence.state==State::Apply&&!fence.fresh(101));

    setup(50);
    ZOffset noProfile;
    request(noProfile,20);profileReady=false;
    const auto rejected=task0043Publications;
    recalculateZCompensation();fence.observe(200,false);
    assert(task0043Publications==rejected&&fence.state==State::Revoked);
    assert(zMotion.task0043CorrectionSettled()&&!fence.fresh(201));

    setup(50);
    ZOffset rounded;
    request(rounded,1);
    assert(rounded.senseMicrometers()==1&&rounded.effectiveSteps()==0);
    fence.observe(300,true);assert(fence.state==State::Publish);
    recalculateZCompensation();fence.observe(301,true);
    assert(fence.state==State::Fresh&&!pulseCount);
    assert(!fence.fresh(301)&&fence.fresh(302));

    setup(50);
    ZOffset opposing;
    request(opposing,20);recalculateZCompensation();
    // A nominal Z move can absorb correction debt without a Z edge.
    // The proposed first-layer XY-only scope does not admit this case.
    assert(step(Path::Queued,-1)&&step(Path::Queued,-1));
    assert(!pulseCount&&motorPosition==50&&zMotion.nominalSteps()==48);
    assert(zMotion.task0043CorrectionSettled()&&zMotion.motorOffsetSteps()==2);
    fence.observe(400,false);
    assert(!fence.fresh(401)&&fence.state==State::Revoked);
    std::puts("Task0043 Z settlement: stale publication, small debt, clipped debt, context, wrap, quantization, opposing Z PASS");
}
