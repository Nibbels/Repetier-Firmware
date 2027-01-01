// RF2000-X44. Host arithmetic of directed XYZ slots, queued E and settled mesh targets.
// Source headers are selected by contour_long.py. No edge or service timing.
#include <algorithm>
#include <cassert>
#include <cfenv>
#include <cstdio>
#include <cstdlib>
#include "CartesianPlanner.h"
#include "MoveTarget.h"
#include "StepExecutor.h"
#include "ExtrusionPlanner.h"
#include "ExtrusionCompensation.h"
#include "PrintLayers.h"
#include "BedCompensation.h"

constexpr int perLayer = 32, layers = 1024, unit = 1 << 23;
constexpr int dx[] = {2,-1,-2,1}, dy[] = {1,2,-1,-2};

// Exact mm in 1/32 units, XY pitch 152.38 independent of binary32.
int32_t expected(int32_t coordinate) {
    return (coordinate*7619+800)/1600;
}

void replay(bool high, bool relative, bool changing, bool ahead) {
    const int origin = high ? 32768 : 0;
    MoveTarget target;
    CartesianPlanner planner;
    PrintLayers plane(1280);
    ExtrusionPlanner e;
    ExtrusionCompensation cmp;
    e.setLogicalPosition({float(origin),0});
    target.setMachineMM(3, origin);
    int xy[2] = {65*32,40*32}, emitted[3] = {};
    for(int a=0;a<2;a++) {
        emitted[a] = expected(xy[a]);
        planner.setAxisSteps(a,emitted[a]);
        target.setMachineMM(a,xy[a]/32.f);
    }
    int base = 0, extra = 0, requested = 0, encoded = 0, missing = 0;
    int64_t weighted = 0;
    auto confirm = [&plane](int z) {
        plane.recordPlannedMove({z,true,false,false},1280);
        plane.recordPlannedMove({z,false,true,true},1280);
    };
    confirm(160);
    for(int l=1;l<=layers;l++) {
        const int z = 160*l;
        if(l>1 && !ahead) confirm(z);
        if(ahead && l<layers) confirm(z+160);
        const auto result = BedCompensation::calculate(
            {z,plane.fadeStartSteps(),plane.fadeEndSteps(0,-128),
             plane.previousLayerSteps(),plane.currentLayerSteps(),0}, [] {return -128;});
        const int correction = std::min(0,8*(l-17));
        const int ratio = l>=2 && l<=17-int(ahead) ? 419430 : 0;
        assert(result.zCorrectionSteps==correction);
        assert(ExtrusionCompensation::prepareRatio(result.extraExtrusionPerStep)==ratio);
        cmp.publishRatio(ratio);
        target.addMM(2,0.125f);
        int32_t zSteps;
        assert(MotionNumericDomain::roundStep(target.machineMM(2)*1280,zSteps));
        assert(planner.queueTarget(2,zSteps)==160);
        StepExecutor::StepErrors phase;
        phase.start(160);
        for(int t=0;t<160;t++) emitted[2] += phase.advanceQueued(2,160,160);
        const int zAtRest = emitted[2] + result.zCorrectionSteps;
        assert(emitted[2]==z && zAtRest==z+correction);

        for(int j=0;j<perLayer;j++) {
            const int k = (l-1)*perLayer+j;
            int delta[2];
            for(int a=0;a<2;a++) {
                int step = (a==0 ? dx : dy)[j/8];
                xy[a] += step;
                target.addMM(a,step/32.f);
                int32_t value;
                assert(MotionNumericDomain::roundStep(target.machineMM(a)*152.38f,value));
                delta[a] = planner.queueTarget(a,value);
            }
            const int halves = changing && (j%4==1 || j%4==2) ? 1 : 2;
            if(relative) target.addMM(3,1/512.f);
            else target.setMachineMM(3,float(origin+(k+1)/512.0));
            ExtrusionPlanner::Prepared proposal;
            bool ok = e.prepareSteps({target.machineMM(3), target.remainderMM(3)},
                                     halves*0.5f,280,proposal);
            assert(ok);
            e.commitPrepared(proposal);
            // At 32768 mm an absolute field has twice the intended pitch.
            // Ties to even produce differences 0,2,2,0 in each block.
            const int delivered = high && !relative ? (j%4==1 || j%4==2 ? 2 : 0) : 1;
            assert(proposal.requestedSteps==delivered*halves*280/1024.f);
            missing += delivered==0;
            requested += halves*280;
            encoded += delivered*halves*280;
            const int n = std::max(std::abs(delta[0]),std::abs(delta[1]));
            assert(n>=9 && n<=10 && proposal.steps>=0 && proposal.steps<=2);
            phase.start(n);
            for(int t=0;t<n;t++) {
                for(int a=0;a<2;a++)
                    if(phase.advanceQueued(a,std::abs(delta[a]),n))
                        emitted[a] += delta[a]>0 ? 1 : -1;
                if(phase.advanceQueued(3,proposal.steps,n)) {
                    base++;
                    weighted += ratio;
#ifdef DEPOSITION_ONLY
                    if(cmp.addDepositionStep()) extra++;
#else
                    if(cmp.addBaseStep(true)) {
                        extra++;
                        cmp.consumeExtraStep(true);
                    }
#endif
                }
            }
            for(int a=0;a<2;a++) assert(emitted[a]==expected(xy[a]));
            assert(base==(encoded+512)/1024 && base*1024+e.stepRemainder()*1024==encoded);
            assert(extra==weighted/unit && cmp.remainderUnits()==weighted%unit);
            if(!changing) assert(std::abs(requested-encoded)<=560);
            if(!high || relative) assert(requested==encoded);
        }
        assert(xy[0]==65*32 && xy[1]==40*32);
        assert(emitted[0]==9905 && emitted[1]==6095);
    }
    assert(base==(changing ? (high && !relative ? 8960 : 13440) : 17920));
    assert(missing==(high && !relative ? 16384 : 0));
    std::printf("origin=%i relative=%i variable=%i ahead=%i inputZero=%i reference=%i booked=%i extra=%i rem=%i\n",
                origin,relative,changing,ahead,missing,requested/1024,base,extra,cmp.remainderUnits());
}

int main() {
    assert(std::fegetround()==FE_TONEAREST);
    for(int i=0;i<16;i++) replay(i&8,i&4,i&2,i&1);
}
