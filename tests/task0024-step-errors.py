"""Compare actual executor Bresenham state with the former per-slot algorithm."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
header = (ROOT / "Repetier/StepExecutor.h").read_text()
executor = (ROOT / "Repetier/StepExecutor.cpp").read_text()
planner = (ROOT / "Repetier/MotionPlanner.cpp").read_text()
move = (ROOT / "Repetier/Motion.h").read_text()

start = header.index("    struct StepErrors {")
end = header.index("    enum class DirectionOwner", start)
state = header[start:end]
assert "error[4]" not in move
assert "move.error[" not in planner
assert executor.count("stepErrors[FOR_QUEUE].start(queuedPrimarySteps);") == 1
assert executor.count("stepErrors[FOR_DIRECT].start(directPrimarySteps);") == 1
assert executor.count("auto& errors = stepErrors[forQueue];") == 1
assert "template<uint8_t forQueue>\nlong StepExecutor::performMove(PrintLine* move)" in executor
assert executor.count("performMove<FOR_QUEUE>(move)") == 1
assert executor.count("performMove<FOR_DIRECT>(&direct)") == 1
assert executor.count("errors.advance(") == 4
assert executor.count("errors.advanceQueued(") == 4
assert executor.count("errors.account(") == 4
assert "errors.account(X_AXIS, queuedPrimarySteps)" not in executor
assert "errors.account(E_AXIS, queuedPrimarySteps)" not in executor
assert "errors.account(Y_AXIS, queuedPrimarySteps)" not in executor
assert "errors.account(Z_AXIS, queuedPrimarySteps)" not in executor
# Initialize exactly once before first arming. Re-arming a suspended
# queue must not reset its completed Bresenham prefix.
init = executor.index("void StepExecutor::initializeQueuedPath(")
assert "stepErrors[FOR_QUEUE].start(queuedPrimarySteps);" in executor[init:executor.index("uint32_t StepExecutor::finishQueuedSegment", init)]
first = executor.index("initializeQueuedPath(*move);")
resume = executor.index("if (clock.epochs==2 || directionOwner!=DirectionOwner::Queued)", first)
assert first < executor.index("return startQueuedEnergy(*move);", first) < resume
assert "stepErrors" not in executor[resume:executor.index("return performMove<FOR_QUEUE>(move);", resume)]
assert "initializeQueuedPath" not in executor[resume:executor.index("return performMove<FOR_QUEUE>(move);", resume)]
assert executor.count("initializeQueuedPath(*next);") == 1
arm = executor[executor.index("uint32_t StepExecutor::startQueuedEnergy("):executor.index("// Isolate completion from step scheduling.")]
assert "stepErrors" not in arm
init = executor.index("stepErrors[FOR_DIRECT].start(directPrimarySteps);")
assert init < executor.index("return guardedIntervalTicks >> 1;", init)
assert init < executor.index("if (directionOwner !=", init)

def xy_gate(axis):
    a = executor.index(f"if (move->is{axis}Move()) {{", executor.index("long StepExecutor::performMove("))
    a = executor.index("if (forQueue ?", a) + len("if (")
    b = executor.index(") {", a)
    gate = executor[a:b]
    assert f"move->primaryAxis == {axis}_AXIS ||" in gate
    assert executor[b:].lstrip().startswith(") {\n                HAL::allowInterrupts();")
    return gate

program = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <climits>
''' + state + r'''
enum {X_AXIS, Y_AXIS};
struct Line { unsigned primaryAxis; int32_t delta[4]; };
bool xy(StepErrors& errors, const Line* move, unsigned axis, int32_t queuedPrimarySteps, bool forQueue) {
    if (axis == X_AXIS) return ''' + xy_gate("X") + r''';
    return ''' + xy_gate("Y") + r''';
}
struct Reference {
    int32_t value[4];
    void reset(int32_t primary) {
        value[0] = value[1] = value[2] = primary >> 1;
        value[3] = 0;
    }
};
struct Path {
    int32_t primary;
    int32_t delta[4];
    bool active[4];
    Reference reference;
    void start(StepErrors& actual, int32_t p, const int32_t* d) {
        primary = p;
        actual.start(p);
        reference.reset(p);
        for (unsigned a = 0; a < 4; ++a) {
            delta[a] = d[a];
            active[a] = d[a] != 0;
            assert(actual.value[a] == reference.value[a]);
        }
    }
    void tick(StepErrors& actual, bool direct, unsigned stoppedAxis = 4) {
        for (unsigned a = 0; a < 4; ++a) {
            if (!active[a]) continue;
            bool expected = (reference.value[a] -= delta[a]) < 0;
            bool emitted = direct ? actual.advance(a, delta[a]) : actual.advanceQueued(a, delta[a], primary);
            assert(emitted == expected);
            if (emitted) {
                // E always accounts the logical step even if output is inhibited.
                // An XY/Z direct limit can instead clear the axis before accounting.
                if (direct && a != 3 && a == stoppedAxis) active[a] = false;
                else {
                    reference.value[a] += primary;
                    if (direct) actual.account(a, primary);
                }
            }
            assert(actual.value[a] == reference.value[a]);
        }
    }
};
int main() {
    // Both choices of the leading axis, ties, minor components, Z/E
    // leaders and direct execution. Check the actual branch expression
    // against the old subtract-and-account result after every slot.
    for (unsigned leader=0; leader<4; ++leader)
    for (int32_t p=1; p<=129; ++p)
    for (int32_t minor=1; minor<=p; ++minor)
    for (unsigned owner=0; owner<2; ++owner) {
        Line line{leader,{minor,minor,0,0}};
        line.delta[leader]=p;
        StepErrors current, oracle;
        current.start(p); oracle.start(p);
        for (int32_t slot=0; slot<p; ++slot)
        for (unsigned axis=0; axis<2; ++axis) {
            bool due=xy(current,&line,axis,p,owner);
            assert(due==oracle.advanceQueued(axis,line.delta[axis],p));
            if (due && !owner) current.account(axis,p);
            assert(current.value[axis]==oracle.value[axis]);
        }
    }
    StepErrors actual[2] = {};
    Path path[2] = {};
    const int32_t queued[4] = {97, 31, 13, 71};
    const int32_t direct[4] = {5, 17, 7, 9};
    path[1].start(actual[1], 97, queued);
    for (int i = 0; i < 19; ++i) path[1].tick(actual[1], false);
    path[0].start(actual[0], 17, direct);
    for (int i = 0; i < 17; ++i) {
        path[0].tick(actual[0], true, 1);
        path[1].tick(actual[1], false);
    }
    // Direct reuse cannot reset a suspended queued path, and queue wrap/reuse
    // resets a new queued phase rather than carrying the predecessor's errors.
    path[0].start(actual[0], 17, direct);
    for (int i = 0; i < 61; ++i) path[1].tick(actual[1], false);
    for (int slot = 0; slot < 72; ++slot) {
        int32_t p = slot + 3;
        const int32_t d[4] = {p, p/2, p/3, p-1};
        path[1].start(actual[1], p, d);
        for (int i = 0; i < p; ++i) {
            path[1].tick(actual[1], false);
            if (i % 3 == 0) path[0].tick(actual[0], true);
        }
    }
    // Full-width counts, including primary/secondary ties and zero E phase.
    const int32_t wide[4] = {INT32_MAX, INT32_MAX-1, 1, INT32_MAX/2};
    path[1].start(actual[1], INT32_MAX, wide);
    for (int i = 0; i < 10000; ++i) path[1].tick(actual[1], false);
    std::puts("Task0024 step errors: PASS");
}
'''
with TemporaryDirectory(prefix="rfx-step-errors-") as temp:
    root = Path(temp)
    source = root / "replay.cpp"
    source.write_text(program)
    exe = root / "replay"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", str(source), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True, timeout=10)
