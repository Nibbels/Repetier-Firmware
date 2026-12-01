#include "../../Repetier/PreparedQueuedProfile.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <initializer_list>
#include <random>
using namespace PreparedQueuedProfile;
static uint16_t root(uint32_t x){return uint16_t(std::sqrt(double(x)));}
static unsigned long cases,limited,steps,zeroTriangles;

// Independent wide oracle intersects the complete interval directly.
// No prepared horizon or production overflow shortcut is reused.
static uint32_t oracle(uint32_t ceiling,uint32_t exit,uint32_t before,
                       uint32_t drop,uint32_t left,uint32_t target) {
    if(!drop || before>ceiling)return invalidEnergy;
    const uint64_t reach=uint64_t(drop)*left;
    const uint64_t low=std::max<uint64_t>(exit>reach?exit-reach:0,
                                          before>drop?before-drop:0);
    const uint64_t high=std::min({uint64_t(ceiling),uint64_t(exit)+reach,
                                 uint64_t(before)+drop});
    if(low>high)return invalidEnergy;
    return uint32_t(std::max(low,std::min(high,uint64_t(target))));
}
static void check(const Limits& lim,uint32_t before,uint32_t left,uint32_t target){
    const auto want=oracle(lim.ceiling,lim.exitEnergy,before,lim.drop,left,target);
    const auto got=nextEnergy(lim,before,left,target);
    assert(got==want);
    ++cases;
    if(got!=invalidEnergy && got!=target)++limited;
    if(left==UINT32_MAX)return; // arm accepts remaining, not remaining-1
    const auto a=arm(lim,before,root(before),left+1,target,root);
    if(got==invalidEnergy){assert(!a.steps&&!a.ticks&&a.energy==before);return;}
    assert(a.steps==1&&a.energy==got&&a.root==root(got));
    const uint32_t difference=before>got?before-got:got-before;
    assert(difference<=lim.drop);
    assert(a.ticks>=512 && a.ticks<=32000000);
    if(before||got){
        const double ideal=32000000.0/(sqrt(double(before))+sqrt(double(got)));
        assert(double(a.ticks)>=ideal);
        const uint32_t denom=root(before)+root(got);
        assert(a.ticks==(32000000UL+denom-1)/denom);
    }else{
        const auto peak=root(std::min(lim.ceiling,lim.drop/2));
        assert(a.ticks==(32000000UL+peak-1)/peak);
        ++zeroTriangles;
    }
}
// Independent flexible-exit chain: arbitrary pressure changes at every
// boundary, including the final slot. A nominal acceleration profile
// starts with a feasible pair, but its actual entry may be reduced by
// the previous move. No forced recovery to the nominal exit.
static void reducedJoinReplay(){
    std::mt19937 rng(3201578);
    uint16_t previousNominal=0,previousActual=0;
    unsigned long count=0,joins=0,lowerExits=0;
    for(unsigned n=0;n<20000;++n){
        const uint16_t max=1+rng()%31250;
        const uint16_t entry=rng()%(uint32_t(max)+1);
        const uint32_t length=1+rng()%128;
        const uint32_t accel=1+rng()%1000000;
        const uint32_t e0=uint32_t(entry)*entry;
        const uint64_t reach=uint64_t(2)*accel*length;
        const uint32_t vmax2=uint32_t(max)*max;
        const uint32_t low=e0>reach?uint32_t(e0-reach):0;
        const uint32_t high=uint32_t(std::min<uint64_t>(vmax2,uint64_t(e0)+reach));
        // Pick a feasible integer nominal exit, or retain the entry.
        const uint16_t exit=root(low+uint32_t(rng()%(high-low+1)));
        const uint16_t nominalExit=uint32_t(exit)*exit<low?entry:exit;
        const uint16_t actualEntry=continuationRate(entry,previousNominal,previousActual);
        assert(actualEntry<=entry);
        if(previousNominal){
            assert(uint32_t(actualEntry)*previousNominal<=uint32_t(entry)*previousActual);
            assert(uint32_t(entry)*previousActual-uint32_t(actualEntry)*previousNominal<previousNominal);
        }
        const auto lim=prepare<false>(max,nominalExit,accel);
        uint32_t energy=uint32_t(actualEntry)*actualEntry;
        for(uint32_t left=length;left;--left){
            const uint16_t scale=rng()%5==0?0:1024+rng()%19457;
            const uint32_t target=targetEnergy(max,scale);
            const uint64_t referenceRate=scale?uint64_t(max)*1024/scale:max;
            assert(target==referenceRate*referenceRate && target<=vmax2);
            const uint64_t reachAfter=uint64_t(lim.drop)*(left-1);
            const uint64_t lo=energy>lim.drop?energy-lim.drop:0;
            const uint64_t hi=std::min({uint64_t(vmax2),uint64_t(energy)+lim.drop,
                                        uint64_t(lim.exitEnergy)+reachAfter});
            assert(lo<=hi);
            const uint32_t restFloor=reductionRestFloor(max,scale);
            const uint64_t numerator=32000000ULL*(scale?scale:1024U);
            const uint64_t denom=uint64_t(max)*1024;
            assert(restFloor==(numerator+denom-1)/denom && restFloor<=640000000UL);
            const auto group=arm<false>(lim,energy,root(energy),left,target,root,restFloor);
            assert(group.steps==1&&group.ticks>=512&&group.ticks<=640000000UL);
            if(!energy&&!group.energy)assert(group.ticks>=restFloor);
            assert(group.energy==std::max(lo,std::min(hi,uint64_t(target))));
            if(target<=energy)assert(group.energy<=energy);
            energy=group.energy;
            ++count;
        }
        assert(energy<=lim.exitEnergy);
        if(energy<lim.exitEnergy)++lowerExits;
        previousNominal=nominalExit;
        previousActual=root(energy);
        ++joins;
    }
    assert(count>1000000&&lowerExits>1000);
    printf("reduced join arithmetic: %lu slots, %lu joins, %lu reduced exits PASS\\n",
           count,joins,lowerExits);
}
static void quotientHintReplay(){
    uint64_t cases=0,accepted=0;
    for(uint32_t d=8192;d<=65535;++d){
        const uint32_t expected=(32000000UL+d-1)/d;
        for(uint32_t h=1;h<=4096;++h){
            const auto got=PreparedDirectProfile::tryHintedEnergyPeriod(uint16_t(d),uint16_t(h));
            assert(!got || got==expected);
            ++cases;accepted+=bool(got);
        }
    }
    assert(cases==234881024ULL && accepted==172032ULL);
    for(uint32_t d=0;d<=65535;++d){
        const uint32_t q=d?(32000000UL+d-1)/d:0;
        for(uint32_t h:{0u,1u,65535u,65534u,q?q-1:0,q,q+1,q+2}){
            if(h>65535)continue;
            const auto got=PreparedDirectProfile::tryHintedEnergyPeriod(uint16_t(d),uint16_t(h));
            assert(bool(got)==(d>=489 && h+1>=q && h<=q+1));
            assert(!got || got==q);
            ++cases;
        }
    }
    std::mt19937 rng(320039);
    for(unsigned i=0;i<1000000;++i){
        const uint16_t d=rng(),h=rng();
        const auto got=PreparedDirectProfile::tryHintedEnergyPeriod(d,h);
        assert(!got || (d && got==(32000000UL+d-1)/d));
        ++cases;
    }
    assert(cases==236403360ULL);
    printf("%llu exact quotient hint pairs, %llu accepted, no mismatch\\n",
           (unsigned long long)cases,(unsigned long long)accepted);
}
int main(){
    quotientHintReplay();
    reducedJoinReplay();
    const auto slow=prepare<false>(1,0,1);
    assert(targetEnergy(1,20480)==0 && reductionRestFloor(1,20480)==640000000UL);
    assert(arm<false>(slow,0,0,1,0,root,reductionRestFloor(1,20480)).ticks==640000000UL);
    assert(!prepare(0,0,1).drop&&!prepare(31251,1,1).drop);
    assert(!prepare(10,11,1).drop&&!prepare(10,0,0).drop);
    assert(!prepare(10,0,1024000000UL).drop);
    const auto forward=prepare(1151,779,100000);
    assert(arm(forward,639UL*639,639,1,0,root).energy==779UL*779);
    const auto backward=prepare(1151,639,100000);
    assert(arm(backward,779UL*779,779,1,UINT32_MAX,root).energy==639UL*639);
    assert(!arm(prepare(1151,780,100000),639UL*639,639,1,UINT32_MAX,root).steps);

    for(uint16_t max:{uint16_t(1),uint16_t(10),uint16_t(639),uint16_t(31250)})
      for(uint16_t exit:{uint16_t(0),uint16_t(max/2),max})
        for(uint32_t accel:{uint32_t(1),uint32_t(62),uint32_t(100000),uint32_t(1023999999)}){
          auto lim=prepare(max,exit,accel);
          for(uint32_t left:{uint32_t(0),uint32_t(1),lim.horizon-1,lim.horizon,lim.horizon+1,
                             uint32_t(INT32_MAX),UINT32_MAX})
            for(uint32_t before:{uint32_t(0),lim.exitEnergy,lim.ceiling})
              for(uint32_t target:{uint32_t(0),lim.exitEnergy,lim.ceiling,UINT32_MAX})
                check(lim,before,left,target);
        }
    std::mt19937 rng(3201577);
    for(unsigned i=0;i<1000000;++i){
        const uint16_t max=1+rng()%31250,exit=rng()%(uint32_t(max)+1);
        const uint32_t a=1+rng()%((1UL<<(7+rng()%23))-1);
        const auto lim=prepare(max,exit,a);
        const uint32_t left=i&1?rng()%16:rng()>>1;
        check(lim,rng()%(lim.ceiling+1),left,rng()%(lim.ceiling+1));
    }
    // Complete ordinary moves with arbitrary live target changes, even
    // exactly at the braking horizon. A zero-progress admission retry
    // must return the identical arm for the identical inputs.
    for(unsigned n=0;n<20000;++n){
        const uint16_t max=1+rng()%31250,exit=rng()%(uint32_t(max)+1);
        const auto lim=prepare(max,exit,1+rng()%1000000);
        const uint32_t length=1+rng()%256;
        uint32_t energy=uint32_t(rng()%(lim.ceiling+1));
        if(oracle(lim.ceiling,lim.exitEnergy,energy,lim.drop,length-1,0)==invalidEnergy)
            continue;
        for(uint32_t left=length;left;--left){
            const uint32_t target=rng()%(lim.ceiling+1);
            const auto group=arm(lim,energy,root(energy),left,target,root);
            const auto retry=arm(lim,energy,root(energy),left,target,root);
            assert(group.steps&&group.energy==retry.energy&&group.ticks==retry.ticks);
            check(lim,energy,left-1,target);
            energy=group.energy;
            ++steps;
        }
        assert(energy==lim.exitEnergy);
    }
    assert(steps>1000000&&limited>100000&&zeroTriangles);
    printf("queued exact two-sided corridor: %lu probes, %lu limited, %lu completed slots, %lu rest triangles PASS\n",
           cases,limited,steps,zeroTriangles);
}
