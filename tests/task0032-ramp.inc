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
        const bool plateau=maximum==9142;
        unsigned forced=0, matched=0, atRest=0;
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
        unsigned index=0;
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

                if (maximum==10) {
                    if (index==1 && left<=18) {
                        // The live target changed. Only one energy is
                        // reachable and it equals the target just at exit.
                        assert(scale==1280 && rate==8 && low==high && before>end);
                        ++forced;
                        matched+=end==target;
                    }
                    if (index==2) {
                        assert(scale==20480 && !rate);
                        atRest+=!sum;
                    }
                }

                // Commands arrive AFTER this arm. Never recalculate it.
                // Let the final leg reach the braking envelope, then change
                // scale and brake while the boundary remains constrained.
                if (plateau && index==1) {
                    // G1 43 in the 48-line credit trace. After 23 unchanged
                    // periods at the exit limit, the live scale must win.
                    if (left==41) {
                        assert(before==end && end==exit && end==83576164);
                        Printer::digitCompensation.scale=1034;
                    }
                    if (left==40) assert(clock.peak==9116);
                    if (left==26) Printer::digitCompensation.scale=0;
                } else if (maximum==1024) {
                    // Both endpoints of the first arm after the join have
                    // root 1000. Reusing its period must not freeze energy.
                    if (!index && left==1) Printer::digitCompensation.scale=1048;
                    if (index==1 && left==16) assert(before==1001280 && end==1000440);
                    if (index==1 && left==15) assert(end==1000000);
                } else if (mode && !plateau && (xe || index==3)) {
                    const uint16_t scales[]={0,20480,1025,4096,1024,0};
                    const bool vary=left>1 && (exit || left<=110);
                    Printer::digitCompensation.scale=vary ? scales[(left/3)%6] : 0;
                    if (!exit && left<=110) assert(end==cap);
                }
                if (maximum==10 && index==1 && left<=19)
                    Printer::digitCompensation.scale=left==1 ? 20480 : 1280;
                const bool request=mode>=2 && (plateau ?
                    (index==2 && left<=480 && !resumed) : xe ?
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
        if (maximum==10) assert(forced==18 && matched==1 && atRest==28);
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
    // Enter at full speed, change scale, brake from steady cruise and
    // re-arm from rest. The last leg only permits reuse above the horizon.
    for (unsigned mode=2;mode<=4;++mode)
        path(9142,228570,{{512,83576164,false},{64,83576164,false},
            {512,83576164,false},{512,0,false}},mode);
    path(1024,420,{{1192,1001280,false},{16,1001280,true},{1192,0,false}},0);
    // Horizon 2. At remaining == 2 a second acceleration would leave
    // insufficient room for the final stop. One more slot permits it.
    path(2000,1000000,{{3,0,false}},0);
    path(2000,1000000,{{4,0,false}},0);
    path(1,1,{{3,0,false}},0);
    path(31250,1023999999,{{7,0,false}},0);
    // Change scale on a forced descent to 8 squared, then activate
    // a sub-unit target. Zero-to-zero slots use the new period floor.
    path(10,1,{{50,100,false},{24,64,false},{60,0,false}},0);
    assert(paths==24 && slots==26186 && joins==63 && resumes==9);
    std::printf("PASS %u ramp paths, %u slots, %u joins, %u re-arms\n",paths,slots,joins,resumes);
}
