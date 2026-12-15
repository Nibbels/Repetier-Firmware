#include <initializer_list>

// Scalar queue replay. Project each requested squared speed onto its full
// 64-bit reachable interval, independently of the executor's cache, horizon,
// multiplication shortcuts and period tables. Exercise real arm/retire/join
// and the first arm after suspension. Brake flags are independent inputs
// to the profile test. No restart policy, GPIO or Timer0 model.
static void rampDifferential() {
    struct Leg {
        unsigned length;
        uint32_t exitEnergy;
        bool flat;
    };
    unsigned paths=0, slots=0, resumes=0, joins=0;
    auto root=[](uint64_t n) { return uint64_t(std::sqrt(double(n))); };
    auto path=[&](uint64_t maximum, uint64_t acceleration,
                  std::initializer_list<Leg> legs, unsigned mode) {
        HAL::allowInterrupts();
        q.clear();
        basePulses=0;
        const bool xe=maximum==11428;
        const uint64_t drop=2*acceleration, ceiling=maximum*maximum;
        uint32_t entry=0;
        for (auto leg : legs) {
            auto& m=q.writeSlot();
            m=segment(leg.length,maximum);
            if (xe) deposit(m,64);
            m.lookahead.accelerationPrim=acceleration;
            m.stepProfile.vStart=root(entry);
            m.stepProfile.vEnd=root(leg.exitEnergy);
            m.joinFlags=FLAG_JOIN_HOST|FLAG_JOIN_STEP_PROFILE_READY;
            if (leg.exitEnergy) {
                m.joinFlags|=FLAG_JOIN_GRID;
                m.lookahead.setGridExit(leg.exitEnergy);
            }
            assert(q.publish(true));
            entry=leg.exitEnergy;
        }
        assert(!entry);
        auto& first=*q.activateFront();
        Timer::initializeQueuedPath(first);
        Printer::digitCompensation.scale=maximum==1 ? 20480 : 0;
        uint32_t period=Timer::startQueuedEnergy(first);
        uint64_t before=0;
        uint64_t cachedScale=0, cachedRate=0;
        unsigned index=0, held=0, matching=0;
        bool resumed=false;
        for (auto leg : legs) {
            auto* m=q.active();
            assert(m && m->stepsRemaining==int32_t(leg.length));
            if (index) ++joins;
            for (unsigned left=leg.length; left; --left) {
                const auto& clock=Timer::stepClocks[FOR_QUEUE];
                const uint64_t scale=Printer::digitCompensation.scale;
                const uint64_t rate=scale ? maximum*1024/scale : maximum;
                const bool brake=Printer::printJob.stop || !Printer::pause.run ||
                                 PrintLine::direct.task!=DIRECT_IDLE;
                const uint64_t target=brake ? 0 : rate*rate;
                const uint64_t exit=leg.exitEnergy;
                const uint64_t cap=std::min(exit+drop*(left-1),
                    leg.flat ? std::max(before,exit) : ceiling);
                const uint64_t low=before>drop ? before-drop : 0;
                const uint64_t high=std::min(cap,before+drop);
                assert(low<=high);
                const uint64_t end=std::max(low,std::min(high,target));
                const uint64_t sum=root(before)+root(end);
                const uint64_t expected=sum ? (32000000+sum-1)/sum :
                    std::max((31999999/root(std::min(acceleration,ceiling)))+1,
                             (31250*(scale ? scale : 1024)+maximum-1)/maximum);
                assert(clock.ticks==end && clock.peak==root(end));
                assert(period==expected && Timer::stepIntervalTicks==period);
                assert(Timer::queuedRate==root(before) && !clock.epochs);
                assert(q.active()==m && m->stepsRemaining==int32_t(left));

                // A prior arm on an ordinary descending cap forces the
                // next boundary even when the newly requested rate differs.
                // Derive that case without inspecting the executor latch.
                const bool forced=!leg.flat && left<leg.length &&
                    left<(ceiling+drop-1)/drop && before==exit+drop*left;
                if (forced) {
                    assert(low==high && before>end && sum);
                    held+=cachedScale!=scale;
                    matching+=target==end && end!=0;
                } else {
                    cachedScale=scale;
                    cachedRate=rate;
                }
                assert(Timer::queuedCadenceScale==cachedScale);
                assert(Timer::queuedCadencePeriod==cachedRate);

                // Commands arrive AFTER this arm. Never recalculate it.
                // Let the final leg reach the braking envelope, then change
                // scale and brake while the boundary remains constrained.
                if (mode && (xe || index==3)) {
                    const uint16_t scales[]={0,20480,1025,4096,1024,0};
                    const bool vary=left>1 && (exit || left<=110);
                    Printer::digitCompensation.scale=vary ? scales[(left/3)%6] : 0;
                    if (!exit && left<=110) assert(end==cap);
                }
                if (maximum==10 && index==1 && left<=19)
                    Printer::digitCompensation.scale=left==1 ? 20480 : 1280;
                const bool request=mode>=2 && (xe ?
                    (!index && left<=452 && left>300 && !resumed) ||
                    (!exit && left==104) : (index==3 && left==4));
                Printer::printJob.stop=request && mode==2;
                Printer::pause.run=!(request && mode==3);
                PrintLine::direct.task=request && mode==4 ? DIRECT_PREPARED : DIRECT_IDLE;
                period=Timer::performMove<FOR_QUEUE>(m);
                ++slots;
                if (xe) assert(basePulses==64*index+(leg.length-left)/8+1);
                if (!end && request && left>1) {
                    assert(clock.epochs==2 && !Timer::queuedRate && period==1000);
                    Printer::printJob.stop=false;
                    Printer::pause.run=true;
                    PrintLine::direct.task=DIRECT_IDLE;
                    period=Timer::startQueuedEnergy(*m);
                    resumed=true;
                    ++resumes;
                }
                before=end;
            }
            ++index;
        }
        if (maximum==10) assert(held==18 && matching==1);
        assert(!before && !q.count() && !q.active() && !Timer::queuedRate);
        Printer::digitCompensation.scale=0;
        HAL::allowInterrupts();
        ++paths;
    };
    for (unsigned mode=0;mode<5;++mode) {
        const Leg full={512,11428u*11428u,false};
        path(11428,228570,{full,full,full,full,full,{512,0,false}},mode);
        // The first loaded 0-to-0 X/E leg reaches the horizon before the
        // rising ramp meets the braking cap. No preceding through segment.
        path(11428,228570,{{512,0,false}},mode);
        // Five steps are exactly at the 1/32 cutoff. Six steps allow
        // a hump. Then a flattened fall and rise share the non-square
        // energy 950000 rather than the square of the truncated root.
        path(2000,6250,{{80,1000000,false},{5,1000000,true},{6,1000000,false},
            {6,950000,true},{6,1000000,true},{80,0,false}},mode);
    }
    // Horizon 2. At remaining == 2 a second acceleration would leave
    // insufficient room for the final stop. One more slot permits it.
    path(2000,1000000,{{3,0,false}},0);
    path(2000,1000000,{{4,0,false}},0);
    path(1,1,{{3,0,false}},0);
    path(31250,1023999999,{{7,0,false}},0);
    // The descending middle leg ends exactly at the changed target 8².
    // Activate the last leg with a different scale and a sub-unit rate.
    // Its zero-to-zero suffix must use the new rest-period floor.
    path(10,1,{{50,100,false},{24,64,false},{60,0,false}},0);
    assert(paths==20 && resumes==6);
    std::printf("PASS %u ramp paths, %u slots, %u joins, %u re-arms\n",paths,slots,joins,resumes);
}
