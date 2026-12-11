// Actual XY/DirectPosition owners, small independent endpoint controls.
// A restored endpoint is explicitly NOT uninterrupted motion evidence.
void stageFrameWitness() {
    unsigned cases = 0;
    for (int32_t ox : {-3, 0, 4}) for (int32_t oy : {-3, 0, 4})
        for (int32_t bx : {-13, 0, 17}) for (int32_t by : {-13, 0, 17}) {
            XYMotion xy;
            const XYMotion::Steps bias{bx, by}, origin{ox, oy};
            const auto check = [&](bool expected) {
                assert(primeXYConsistentLocked(xy, bias, origin) == expected);
                ++cases;
            };
            for (uint8_t axis = 0; axis < 2; ++axis) {
                const int32_t offset = axis ? oy : ox;
                xy.requestDirect(axis, offset);
                for (int32_t i = 0; i < (offset < 0 ? -offset : offset); ++i)
                    xy.advanceDirect(axis, offset < 0 ? -1 : 1);
                xy.setNominalSteps(axis, 100);
                xy.setMotorSteps(axis, 100 + (axis ? by : bx));
            }
            check(true);
            assert(primeXYConsistentLocked(xy, bias) == (!ox && !oy));
            for (uint8_t axis = 0; axis < 2; ++axis) {
                xy.requestDirect(axis, 1);
                check(false); // pending movement at unchanged motor position
                xy.advanceDirect(axis, 1);
                xy.recordMotorStep(axis, 1);
                check(false); // changed settled origin
                xy.requestDirect(axis, -1);
                check(false);
                xy.advanceDirect(axis, -1);
                xy.recordMotorStep(axis, -1);
                check(true); // A->B->A: separate sticky witness mandatory
                xy.recordMotorStep(axis, 1);
                check(false); // inconsistent motor/nominal ledger
                xy.recordMotorStep(axis, -1);
                xy.advanceNominal(axis, -1);
                xy.recordSkippedStep(axis, -1);
                check(false); // clipped nominal step
                assert(xy.repayQueuedOvertravel(axis, 1));
                xy.advanceNominal(axis, 1);
                check(true); // clip and repayment can also restore endpoints
                xy.advanceNominal(axis, 1);
                xy.recordMotorStep(axis, 1);
                check(true); // legitimate queued movement in same frame
            }
        }
    // Exact fixed Y displacement used by the real staged dual-tool replay.
    XYMotion tool;
    tool.requestDirect(1, 160);
    for (unsigned i = 0; i < 160; ++i) tool.advanceDirect(1, 1);
    tool.setNominalSteps(1, 5040);
    tool.setMotorSteps(1, 5200);
    assert(!primeXYConsistentLocked(tool, {0, 160}));
    assert(primeXYConsistentLocked(tool, {0, 160}, {0, 160}));
    assert(!primeXYConsistentLocked(tool, {0, 0}, {0, 160}));
    std::printf("Task0043 fixed XY frame: %u endpoint comparisons, T1 +160, pending/changed origin, clip/repay and restore controls PASS\n", cases);
}
