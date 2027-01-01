// RF2000-X44. Host reference for planar ECMP samples, no firmware change.
#include <cassert>
#include <cstdio>
#include <initializer_list>
#include "BedCompensation.h"
#include "ExtrusionCompensation.h"
#include "PrintLayers.h"

struct Pair {
    int lo,hi;
};

struct Reading {
    int z,units;
};

Reading sample(int start, int end, int depth, Pair pair, int z) {
    auto r=BedCompensation::calculate({z,start,end,pair.lo,pair.hi,0},
                                      [depth]{return -depth;});
    return {r.zCorrectionSteps,ExtrusionCompensation::prepareRatio(r.extraExtrusionPerStep)};
}

Pair last(const PrintLayers& p) {
    return {p.previousLayerSteps(),p.currentLayerSteps()};
}

void add(PrintLayers& p,int z) {
    p.recordPlannedMove({z,true,false,false},1280);
    p.recordPlannedMove({z,false,true,true},1280);
}

// A sample on a confirmed flat deposition layer. Use the crossing pair
// only at its upper endpoint. The remaining layer history may advance.
Reading reference(int start,int end,int depth,Pair pair,int z) {
    return sample(start,end,depth,z==pair.hi ? pair : Pair{z,z},z);
}

void witness(int lo,int hi,int expected) {
    PrintLayers p(1280);
    add(p,256);
    add(p,lo);
    add(p,hi);
    Pair crossing=last(p);
    if(hi<768) add(p,768);
    assert(sample(256,576,16,last(p),768).units==expected);
    add(p,1024);
    add(p,1280);
    assert(p.currentLayerSteps()==1280 && p.previousLayerSteps()==1024);
    assert(p.fadeStartSteps()==256 && p.fadeEndSteps(0,-16)==576);
    auto stale=sample(256,576,16,last(p),768);
    auto target=reference(256,576,16,crossing,768);
    assert(!stale.z && !stale.units && !target.z && target.units==expected);
    std::printf("crossing %d..%d  nominal 768  actual %d  reference %d\n",
                lo,hi,stale.units,target.units);
}

int main() {
    witness(512,768,104858);
    witness(384,768,209715);
    witness(512,640,0);
    int cases=0,positive=0;
    for(int relief : {1,2,4,8,16,128}) {
        const int start=256,end=start+20*relief;
        for(int lower=start;lower<end;++lower)
        for(int upper=end;upper<=end+320;++upper) {
            PrintLayers p(1280);
            add(p,start);
            if(lower!=start) add(p,lower);
            Pair low=last(p);
            add(p,upper);
            Pair crossing=last(p);
            assert(crossing.lo==lower && crossing.hi==upper);
            assert(p.fadeStartSteps()==start && p.fadeEndSteps(0,-relief)==end);
            add(p,upper+160);
            Pair high=last(p);
            add(p,upper+320);
            for(int depth : {0,relief/2,relief}) {
                auto check=[&](Pair executing) {
                    const int z=executing.hi;
                    auto want=sample(start,end,depth,executing,z);
                    auto got=reference(start,end,depth,crossing,z);
                    auto ahead=sample(start,end,depth,last(p),z);
                    assert(want.units==got.units && want.z==got.z && got.z==ahead.z);
                    assert(got.units>=0 && got.units<=419431);
                    if(want.units!=ahead.units) {
                        ++positive;
                        assert(z==upper && want.units>0 && !ahead.units);
                    }
                    ++cases;
                };
                check(low);
                check(crossing);
                check(high);
            }
        }
    }
    assert(cases==9187020 && positive==2035140);
    std::printf("%d samples  %d positive differences\n",cases,positive);
}
