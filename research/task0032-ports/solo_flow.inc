// Compiled against the exact motion and extrusion helpers from #2992.
static int carryControl(bool resetFraction, bool overcompensate) {
    // At 1.5 steps/line the normal base stream alternates 2,1. A
    // deliberately erased carry changes this to 2,2 forever. Probe
    // the whole-line inequality, not physical overload of the printer.
    ExtrusionPlanner e;
    ExtrusionCompensation extra;
    extra.publishRatio(overcompensate ? 8388608 : 419431);
    int emitted=0;
    for (int i=0; i<32; ++i) {
        e.setLogicalPosition({0,0}); // keep the motor-step remainder intact
        if (resetFraction) e.restoreStepRemainder(0);
        ExtrusionPlanner::Prepared r{};
        assert(e.prepareSteps({1.5f/280,0},1,280,r));
        assert(r.requestedSteps==1.5f && r.steps==((resetFraction || !(i&1)) ? 2 : 1));
        e.commitPrepared(r);
        for (int j=0; j<r.steps; ++j) {
            ++emitted;
            if (extra.addBaseStep(true)) {
                ++emitted;
                extra.consumeExtraStep(true);
            }
        }
    }
    return emitted;
}

static void signedStreams() {
    const int unit=ExtrusionCompensation::unitsPerStep;
    const int lengths[]={100,125,220,400}; // units of 0.0005 mm
    const int shortest[]={7,9,16,30};
    int steps=0, flips=0, zero=0, previous=0;
    ExtrusionPlanner e;
    ExtrusionCompensation extra;
    for (int i=0; i<65536; ++i) {
        const int c=(i/8+i/101)%4;
        const int sign=(i%7<3 ? 1 : -1);
        const float delta=sign*lengths[c]/32000.0f;
        const float flow=float((i*73)%131)/100;
        const float before=e.stepRemainder();
        e.setLogicalPosition({0,0});
        ExtrusionPlanner::Prepared r{};
        assert(e.prepareSteps({flow ? delta : 0.0f,0},flow ? flow : 1.0f,280,r));
        e.commitPrepared(r);
        const double a=double(r.requestedSteps);
        assert(fabs(a)<=double(lengths[c])*280*130/3200000 + 1.0/256);
        assert(fabs(a+before-r.remainder-r.steps)<=1.0/1048576);
        if (!r.steps) ++zero;
        else {
            assert(sign*r.steps>0);
            if (previous && sign!=previous) ++flips;
            previous=sign;
        }
        int net=r.steps;
        const int prior=extra.remainderUnits();
        int weight=0;
        for (int j=0; j<sign*r.steps; ++j) {
            const int ratio=(i*12819+j*7)%419432;
            extra.publishRatio(ratio);
            weight+=sign*ratio;
            if (extra.addBaseStep(sign>0)) {
                net+=sign;
                extra.consumeExtraStep(sign>0);
            }
            ++steps;
        }
        assert(net*unit==r.steps*unit+weight+prior-extra.remainderUnits());
        const int clocks=(shortest[c]-1)*(r.steps ? 1568 : 1480);
        for (int s : {-1,1}) {
            const double cost=s*(net+(extra.remainderUnits()-prior)/double(unit));
            const double carry=(1.0+419431.0/unit)*s*(double(before)-r.remainder);
            assert(10*6657*(cost-carry)<=9*clocks);
        }
    }
    assert(zero>0 && flips>0);
    printf("SIGNED %d %d %d\n",steps,flips,zero);
}

int main() {
    assert(MOVE_CACHE_LOW == 10 && LOW_TICKS_PER_MOVE == 250000);
    assert(PhysicalEClock::prepareInterval(25, 280) == 36);
    assert(ExtrusionCompensation::unitsPerStep == 8388608);
    const float mm = 1.0f / XYAXIS_STEPS_PER_MM;
    assert(MotionNumericDomain::bits(mm) == 0x3bd70a95);
    // Include no E, with either XY primary. Swapping the two planar
    // distances does not change the sum. Ties with E are excluded.
    for (unsigned speed : {98u, 45u}) {
        unsigned cases=0, rate=0;
        uint32_t period=UINT32_MAX;
        float feed=0;
        assert(MotionNumericDomain::scaleFeedrate(float(60*speed), 100, 0, feed) && feed==speed);
        for (int n=2; n<=64; ++n) {
            for (int m=0; m<=n; ++m) {
                const float dx=n*mm, dy=m*mm, sum=dx*dx+dy*dy;
                const float exact=sqrtf(sum), fast=fastGeometryUpperRoot(sum);
                for (int e=0; e<n; ++e) {
                    const float de=float(e)*(1.0f/280);
                    for (int depth=0; depth<=40; ++depth) {
                        float len=depth<MOVE_CACHE_LOW ? exact : fast;
                        if (de>len) len=de;
                        const float ticks=paceShortMove(16000000.0f*len/feed, depth);
                        int32_t d;
                        assert(MotionNumericDomain::timerTicks(ticks/n,d) && d>=512);
                        const unsigned v=16000000u/unsigned(d);
                        if (v>rate) rate=v;
                        const uint32_t t=queuedEnergyPeriod(uint16_t(2*v));
                        assert((t-1)*v<16000000u && t*v>=16000000u);
                        if (t<period) period=t;
                        ++cases;
                    }
                }
            }
        }
        printf("PERIOD %u %u %u %u\n",speed,rate,unsigned(period),cases);
    }
    unsigned phases=0;
    for (int n=2; n<=64; ++n)
        for (int e=0; e<n; ++e) {
            StepErrors phase;
            phase.start(n);
            int steps=0;
            for (int j=1; j<=n; ++j) {
                steps+=phase.advanceQueued(3,e,n);
                assert(steps==(e*j+n-1)/n);
                ++phases;
            }
        }
    printf("PHASE %u\n",phases);
    // At request 6 the common short stream needs two bookings in
    // only nine primary slots, after rounding both coordinates.
    ExtrusionPlanner planner;
    int x=0, net=0, pairs=0;
    for (int i=1; i<=256; ++i) {
        ExtrusionPlanner::Prepared r{};
        assert(planner.prepareSteps({float(i)/256,0},1,280,r));
        assert(r.requestedSteps==1.09375f);
        const int to=int(lroundf((float(i)/16)*XYAXIS_STEPS_PER_MM));
        assert(to-x==9 || to-x==10);
        assert(r.steps==1 || r.steps==2);
        if (to-x==9 && r.steps==2) ++pairs;
        if (i==6) assert(to-x==9 && r.steps==2);
        x=to;
        net+=r.steps;
        planner.commitPrepared(r);
    }
    assert(net==280 && pairs>0);
    printf("SHORT %d %d %d\n",x,net,pairs);
    signedStreams();
    printf("CONTROLS %d %d %d\n",carryControl(false,false),carryControl(true,false),carryControl(false,true));
}
