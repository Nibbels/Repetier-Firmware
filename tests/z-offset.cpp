#include "../Repetier/ZOffset.h"

#include <assert.h>

namespace {

constexpr float stepsPerMm = 1280.0f;
constexpr int16_t senseLimit = 300;
constexpr int32_t manualLimit = 10000;
constexpr int16_t buttonStep = 5;

void learn(ZOffset& offset, uint8_t increment, int16_t limit = senseLimit) {
    offset.applySenseIncrement(offset.prepareSenseIncrement(increment, limit, stepsPerMm));
}

void reloadPreservesSenseOffset() {
    ZOffset offset;
    const int32_t savedManual = 50;
    offset.setManualMicrometers(savedManual, stepsPerMm);
    assert(offset.effectiveSteps() == 64);

    learn(offset, 30);
    assert(offset.effectiveSteps() == 102);

    offset.setManualMicrometers(savedManual, stepsPerMm);
    assert(offset.manualMicrometers() == 50);
    assert(offset.senseMicrometers() == 30);
    assert(offset.effectiveSteps() == 102);

    offset.setManualMicrometers(70, 640.0f);
    assert(offset.manualMicrometers() == 70);
    assert(offset.senseMicrometers() == 30);
    assert(offset.effectiveSteps() == 64);
}

void bedButtonsTransferLiveOffset() {
    ZOffset offset;
    learn(offset, 200);
    const int32_t initialSteps = offset.effectiveSteps();

    for (int16_t transferred = buttonStep; transferred <= 200; transferred += buttonStep) {
        offset.adjustWithBedButton(buttonStep, manualLimit, stepsPerMm);
        assert(offset.effectiveSteps() > initialSteps);
        offset.adjustWithBedButton(-buttonStep, manualLimit, stepsPerMm);
        assert(offset.manualMicrometers() == transferred);
        assert(offset.senseMicrometers() == 200 - transferred);
        assert(offset.effectiveSteps() == initialSteps);
    }

    offset.setManualMicrometers(10, stepsPerMm);
    learn(offset, 2);
    offset.adjustWithBedButton(-buttonStep, manualLimit, stepsPerMm);
    assert(offset.manualMicrometers() == 7);
    assert(offset.senseMicrometers() == 0);

    offset.setManualMicrometers(-2, stepsPerMm);
    offset.adjustWithBedButton(buttonStep, manualLimit, stepsPerMm);
    assert(offset.manualMicrometers() == 0);
    offset.setManualMicrometers(2, stepsPerMm);
    learn(offset, 2);
    offset.adjustWithBedButton(-buttonStep, manualLimit, stepsPerMm);
    assert(offset.manualMicrometers() == 2);
    assert(offset.senseMicrometers() == 0);

    offset.setManualMicrometers(manualLimit, stepsPerMm);
    offset.adjustWithBedButton(buttonStep, manualLimit, stepsPerMm);
    assert(offset.manualMicrometers() == manualLimit);
    offset.setManualMicrometers(-manualLimit, stepsPerMm);
    offset.adjustWithBedButton(-buttonStep, manualLimit, stepsPerMm);
    assert(offset.manualMicrometers() == -manualLimit);
}

void clearAndTransferUseTheExpectedPortion() {
    ZOffset offset;
    offset.setManualMicrometers(50, stepsPerMm);
    learn(offset, 100, 30);
    assert(offset.senseMicrometers() == 30);
    int32_t manualOnly;
    assert(offset.persistentOffset().effectiveSteps(0,stepsPerMm,manualOnly) && manualOnly == 64);

    // M3902 transfers the visible part to the calibrated reference without
    // changing the physical target or the transient SenseOffset.
    auto next=offset.persistentOffset();
    assert(next.normalize() && offset.setPersistentOffset(next,stepsPerMm));
    assert(offset.senseMicrometers() == 30 && !offset.manualMicrometers());
    assert(offset.effectiveSteps() == 102);

    assert(offset.setPersistentOffset({0,50},stepsPerMm));
    offset.clearSenseOffset(stepsPerMm);
    assert(offset.manualMicrometers() == 50);
    assert(offset.senseMicrometers() == 0);
    assert(offset.effectiveSteps() == 64);
}

void reducedCapPreservesAppliedClearance() {
    ZOffset offset;
    const BedMeshProfile::Offset saved{-123456, 5};
    assert(offset.setPersistentOffset(saved, 180, stepsPerMm));
    const int32_t before = offset.effectiveSteps();

    // A settings edit can lower the cap below clearance already applied.
    // Neither a zero request nor any later positive request may lower Z.
    for (int16_t cap = 1; cap <= 180; ++cap) {
        for (uint16_t request = 0; request <= UINT8_MAX; ++request) {
            learn(offset, uint8_t(request), cap);
            assert(offset.senseMicrometers() == 180);
            assert(offset.effectiveSteps() == before);
            assert(offset.manualMicrometers() == 5);
            assert(offset.persistentOffset().referenceFine == saved.referenceFine);
        }
    }

    // Raising the cap admits only new positive increments; saturation must
    // still work and the reference/manual components stay independent.
    learn(offset, 10, 185);
    assert(offset.senseMicrometers() == 185);
    learn(offset, 1, 185);
    assert(offset.senseMicrometers() == 185);
    learn(offset, UINT8_MAX, 300);
    assert(offset.senseMicrometers() == 300);
    assert(offset.manualMicrometers() == 5);
    assert(offset.persistentOffset().referenceFine == saved.referenceFine);
    int32_t expected;
    assert(saved.effectiveSteps(300, stepsPerMm, expected));
    assert(offset.effectiveSteps() == expected);
}

void scaleChangesConvertFromMicrometers() {
    ZOffset offset;
    offset.setManualMicrometers(-7, stepsPerMm);
    assert(offset.effectiveSteps() == -9);
    offset.refreshSteps(2560.0f);
    assert(offset.effectiveSteps() == -18);
    offset.refreshSteps(stepsPerMm);
    assert(offset.effectiveSteps() == -9);
}

// The actual live owner must retain the common fine-unit sum, even
// when the operator folds after each click with live SenseOffset present.
void foldReferenceExactly() {
    ZOffset folded, accumulated;
    assert(folded.setPersistentOffset({-123456, 0}, stepsPerMm));
    assert(accumulated.setPersistentOffset({-123456, 0}, stepsPerMm));
    learn(folded, 33);
    learn(accumulated, 33);
    for (int i=0; i<2000; ++i) {
        const int16_t delta = i<1000 ? buttonStep : -buttonStep;
        assert(folded.setManualMicrometers(delta, stepsPerMm));
        assert(accumulated.setManualMicrometers(accumulated.manualMicrometers()+delta, stepsPerMm));
        auto next=folded.persistentOffset();
        const int32_t before=folded.effectiveSteps();
        assert(next.normalize());
        assert(folded.setPersistentOffset(next, stepsPerMm));
        assert(folded.effectiveSteps()==before && before==accumulated.effectiveSteps());
        assert(!folded.manualMicrometers() && folded.senseMicrometers()==33);
    }
    assert(folded.persistentOffset().referenceFine==-123456);

    // All rejected candidates preserve both live components and the target.
    const auto old=folded.persistentOffset();
    const auto before=folded.effectiveSteps();
    assert(!folded.setPersistentOffset({INT32_MAX,0},stepsPerMm));
    assert(!folded.setManualMicrometers(10001,stepsPerMm));
    assert(!folded.refreshSteps(0));
    assert(folded.persistentOffset().referenceFine==old.referenceFine
        && folded.manualMicrometers()==old.manualMicrometers
        && folded.senseMicrometers()==33 && folded.effectiveSteps()==before);
    assert(folded.clearSenseOffset(stepsPerMm));
    int32_t expected;
    assert(old.effectiveSteps(0,stepsPerMm,expected) && folded.effectiveSteps()==expected);
}

} // namespace

int main() {
    reloadPreservesSenseOffset();
    bedButtonsTransferLiveOffset();
    clearAndTransferUseTheExpectedPortion();
    reducedCapPreservesAppliedClearance();
    scaleChangesConvertFromMicrometers();
    foldReferenceExactly();
}
