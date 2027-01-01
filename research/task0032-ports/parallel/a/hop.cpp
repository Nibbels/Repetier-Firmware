// RF2000-X44. Isolate upper and lower pressure recovery using real headers.
// C++11 with assertions. Argument "before" for 1f6acee1, "after" for XY gate.
#include <cassert>
#include <cstring>
#include <initializer_list>
#include "PrintLayers.h"
#include "BedCompensation.h"
#include "ExtrusionCompensation.h"
struct InterruptProtectedBlock { InterruptProtectedBlock() {} ~InterruptProtectedBlock() {} };
#include "DigitCompensation.h"

struct Trial {
    PrintLayers layers{1280};
    void move(int z, bool mz, bool xy, bool e) {
        layers.recordPlannedMove({z, mz, xy, e}, 1280);
    }
    void layer(int z) {
        move(z, true, false, false);
        move(z, false, true, true);
    }
    void check(int z, int start, int previous, int shape, int ratio) {
        const int end = layers.fadeEndSteps(0, -16);
        assert(start == layers.fadeStartSteps() && end == start + 320);
        assert(layers.currentLayerSteps() == z && layers.previousLayerSteps() == previous);
        const auto result = BedCompensation::calculate({z, start, end, previous, z, 0}, [] { return -16; });
        assert(result.zCorrectionSteps == shape);
        assert(ExtrusionCompensation::prepareRatio(result.extraExtrusionPerStep) == ratio);
        DigitCompensation flow(1000, 2000);
        flow.setFlowProfile({1000, 2000, -50, -50});
        // Same height predicate as updateDigitCompensation outside M3912.
        const volatile char enabled = 1;
        for (int i = 0; i < 64; ++i) flow.observe(2500, enabled, [&] { return z > start; });
        const float factor = z > start ? 0.5f : 1.0f;
        assert(flow.extrusionFactor() == factor && flow.feedrateFactor() == factor);
    }
};

int main(int argc, char **argv) {
    assert(argc == 2);
    const bool old = !std::strcmp(argv[1], "before");
    assert(old || !std::strcmp(argv[1], "after"));
    for (int mode : {0, 1, 2}) {
        Trial t;
        t.layer(256);
        t.layer(512);
        t.move(512, false, false, false);  // negative E
        t.move(768, true, false, mode == 2);
        if (mode == 1) t.move(768, false, false, true);
        t.move(512, true, false, false);
        if (mode == 0) t.move(512, false, false, true);
        t.move(512, false, true, true);
        if (old && mode) {
            t.check(512, 512, 0, -16, 0);
            t.layer(768);
            t.check(768, 512, 512, -3, 419430);
        } else {
            t.check(512, 256, 256, -3, 419430);
            t.layer(768);
            t.check(768, 256, 512, 0, 104858);
        }
    }
    Trial x;
    x.layer(256);
    x.move(512, true, true, true);        // XYZ deposition
    x.check(512, 256, 256, -3, 419430);
    x.layer(384);                         // real near-bed descent
    x.check(384, 384, 0, -16, 0);
}
