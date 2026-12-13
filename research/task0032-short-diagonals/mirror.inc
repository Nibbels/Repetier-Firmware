// Research only. A nonzero cap certifies a short diagonal request, before
// motor rounding, or a deliberately blind negative control (mode 3).
static uint16_t mirrorCap(unsigned n, float mm, float jerk) {
    // At common primary rate U, the two signed jumps each cost U/n.
    // Use the ordinary six-step/s reserve plus one for float truncation.
    const float top=(jerk/mm-7.f)*(0.5f*n);
    return top>=31250.f ? 31250 : top>=1.f ? uint16_t(top) : 0;
}
// -- intent --
    stepProfile.mirror=0;
    if (studyMode && ordinaryHost && draft && move.primaryAxis<=Y_AXIS &&
        !move.isZMove() && primarySteps>=2 && primarySteps<=64 &&
        (move.delta[1-move.primaryAxis]==int32_t(primarySteps)-1 ||
         ((studyMode==5 || studyMode==7) && move.delta[0]==move.delta[1]))) {
        const auto& prior=Printer::moveTarget;
        const float dx=draft->machineMM(X_AXIS)-prior.machineMM(X_AXIS);
        const float dy=draft->machineMM(Y_AXIS)-prior.machineMM(Y_AXIS);
        // Strict variants have no angular tolerance. Require unchanged
        // fractional carries and unmodified Z. Signed step masks still apply.
        const bool same=fabsf(dx)==fabsf(dy);
        // 5 and 7 test transitions into equal-axis chords. 6 isolates sensitivity
        // to an approximate input match on mirrors alone. Never ship this epsilon.
        const bool near=studyMode>=5 && fabsf(fabsf(dx)-fabsf(dy))<=0.000031f;
        if (studyMode==3 || (dx!=0 && (same || near) &&
            (dx>0)==bool(move.dir&1) && (dy>0)==bool(move.dir&2) &&
            draft->remainderMM(X_AXIS)==prior.remainderMM(X_AXIS) &&
            draft->remainderMM(Y_AXIS)==prior.remainderMM(Y_AXIS) &&
            draft->machineMM(Z_AXIS)==prior.machineMM(Z_AXIS) &&
            draft->remainderMM(Z_AXIS)==prior.remainderMM(Z_AXIS)))
            stepProfile.mirror=move.delta[0]==move.delta[1] ? 31250 : mirrorCap(primarySteps, Printer::mmPerStep(X_AXIS), Printer::xyJerkLimit());
    }
// -- edge --
    const bool swapped=a.primaryAxis!=b.primaryAxis;
    const bool bridge=(studyMode==5 || studyMode==7) && a.stepProfile.mirror && b.stepProfile.mirror &&
        !(a.flags&FLAG_REPEAT) && a.stepProfile.advanceL==b.stepProfile.advanceL &&
        ((a.delta[0]==a.delta[1])!=(b.delta[0]==b.delta[1]));
    if (swapped && !bridge) {
        // Keep signs, direction/mask, host, step readiness, E and pair checks.
        // Repeated left slots lack a separate witness for their second half.
        if (!a.stepProfile.mirror || !b.stepProfile.mirror ||
            a.primaryAxis>Y_AXIS || b.primaryAxis>Y_AXIS || (a.flags&FLAG_REPEAT) ||
            ((a.dir|b.dir)&(16<<Z_AXIS)) || a.delta[X_AXIS]!=b.delta[Y_AXIS] ||
            a.delta[Y_AXIS]!=b.delta[X_AXIS] ||
            a.stepProfile.advanceL!=b.stepProfile.advanceL) return false;
        if (studyMode==1 && a.stepProfile.vMax>a.stepProfile.mirror &&
            b.stepProfile.vMax>a.stepProfile.mirror) return false;
    }
