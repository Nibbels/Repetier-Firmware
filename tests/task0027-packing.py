"""Single-slot executor source fence; old packing replay at #1580/406f049b.
Actual pulse/ledger replay and linked IRQ proof are separate mandatory gates.
"""
from pathlib import Path
root = Path(__file__).resolve().parents[1]
source = (root / "Repetier" / "StepExecutor.cpp").read_text()
header = (root / "Repetier" / "StepExecutor.h").read_text()
for retired in ("legacyPackingIntervalTicks", "stepsPerTimerCall",
                "armQueuedCadence", "consumeQueuedCadence", "distanceCandidate(",
                "packingInterval_", "setPackingInterval"):
    assert retired not in source + header, retired
assert "const fast8_t max_loops = 1;" in source
assert "constexpr bool energyQueued = forQueue == FOR_QUEUE;" in source
assert "for (; completed < max_loops;)" in source
assert source.count("++completed;") == 1
assert source.count("move->stepsRemaining--;") == 1
assert "return retry; // preserve the armed profile and all slot state" in source
assert source.index("ZMotion::physicalRetryAt") < source.index("move->stepsRemaining--;")
assert source.index("canAcceptBaseSteps") < source.index("move->stepsRemaining--;")
assert source.count("return startQueuedEnergy(*move);") == 2
assert "return performMove<FOR_QUEUE>(move);" in source
print("Single-slot execution source fence PASS; linked timing not established")
