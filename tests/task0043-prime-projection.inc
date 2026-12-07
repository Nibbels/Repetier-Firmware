// Cold projection test, included by task0043-prime-schedule.cpp.
// No new producer: run() below is the existing extracted StartLine fixture.
#include "MotionNumericDomain.h"

struct CheckedProjection {
    float sx, sy;
    int32_t maxX, maxY;
    unsigned* calls;

    bool operator()(float x, float y, XYMotion::Steps& p) const {
        ++*calls;
        // Scope: explicit XY, no direct displacement, no Wobble correction.
        // Reuse the production rounding/domain function. Reject rather than
        // reproduce any target clamp; this is NOT the whole planner transform.
        return MotionNumericDomain::roundStep(x*sx, p.x)
            && MotionNumericDomain::roundStep(y*sy, p.y)
            && p.x >= 0 && p.y >= 0 && p.x <= maxX && p.y <= maxY;
    }
};

void coldProjectionWitness() {
    unsigned cases = 0, accepted = 0, rejected = 0, wrongProduct = 0;
    for (unsigned g = 0; g < 5; ++g) {
        const float lengths[] = {170, 180, 230, 245, 72.25f};
        const float offsets[] = {33.6f, 33.9f, 0, 0, 11.25f};
        const float length = lengths[g] - 30.0f - (NUM_EXTRUDER > 1 ? offsets[g] : 0.0f);
        const float diagonal = NUM_EXTRUDER > 1 ? 5.0f : 0.0f;
        const float xStart = 15.0f + length;
        const float xEnd = xStart - length;
        const float yStart = (23.0f + diagonal + 1.5f) + float(NUM_EXTRUDER-1);
        const float yEnd = yStart - diagonal;
        float laterY = yEnd;
        laterY += 1.5f; laterY += float(NUM_EXTRUDER-1);
        laterY += diagonal;
        laterY += 1.5f; laterY += float(NUM_EXTRUDER-1);
        laterY -= diagonal;
        float progress = 0;
        for (unsigned k=0;k<PrimeSchedule::segments;++k) progress += 0.0025f;
        const float previousX = 15.0f + (xStart - 15.0f)*progress;
        for (uint8_t feed : {5,15,50}) {
            const auto plan = PrimeSchedule::plan(length,feed,1726,true);
            if (!plan.active()) continue;
            const auto path = run(true,lengths[g],offsets[g],feed,20,5,true,Fault::None,0);
            assert(path.records.size()==1+5*401);
            for (float sx : {5.0f,80.0f,80.25f,160.0f,655350.0f})
                for (float sy : {5.0f,100.5f,160.0f}) {
                    ++cases;
                    unsigned calls = 0;
                    CheckedProjection project{sx,sy,INT32_MAX,INT32_MAX,&calls};
                    const auto queued = xyPoint(path.records[401],sx,sy);
                    PrimeStageGeometry geometry{};
                    const bool ok = geometry.prepare(plan,queued,previousX,xStart,yStart,
                                                     xEnd,yEnd,true,laterY,project);
                    if (!ok) {
                        ++rejected;
                        assert(!geometry.valid());
                        continue;
                    }
                    ++accepted;
                    assert(calls==5 && geometry.valid());
                    const uint16_t indices[]{0,plan.low,uint16_t(plan.low+plan.high),
                                            uint16_t(2u*plan.low+plan.high)};
                    for (unsigned i=0;i<4;++i) {
                        const auto expected = xyPoint(path.records[401+indices[i]],sx,sy);
                        assert(geometry.edges[i].x==expected.x && geometry.edges[i].y==expected.y);
                        if (!i) continue;
                        const float naiveProgress = float(indices[i])*0.0025f;
                        int32_t naiveX=0;
                        assert(MotionNumericDomain::roundStep(
                            (xStart+(xEnd-xStart)*naiveProgress)*sx,naiveX));
                        if (naiveX!=expected.x) ++wrongProduct;
                    }
                    assert(geometry.laterReverseY<=xyPoint(path.records[1603],sx,sy).y);
                    // An unaccepted/transformed prefix cannot arm a reference.
                    auto mismatch=queued; --mismatch.x;
                    assert(!geometry.prepare(plan,mismatch,previousX,xStart,yStart,
                                             xEnd,yEnd,true,laterY,project));
                    assert(!geometry.valid());
                    project.maxX = queued.x-1;
                    assert(!geometry.prepare(plan,queued,previousX,xStart,yStart,
                                             xEnd,yEnd,true,laterY,project));
                    assert(!geometry.valid());
                }
        }
    }
    assert(cases==accepted+rejected && accepted && wrongProduct);
    std::printf("Task0043 cold geometry: tools=%d cases=%u projected=%u unsupported=%u multiplication-mismatches=%u PASS\n",
                NUM_EXTRUDER,cases,accepted,rejected,wrongProduct);
}
