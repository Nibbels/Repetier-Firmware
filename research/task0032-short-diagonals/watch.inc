// Feed a fixed waveform by logical command index, with warm simulated ADC.
// The real DigitCompensation filter, slew, gain publication and both consumers run.
    unsigned pressure=0;
    assert(std::scanf("%d%u",&studyMode,&pressure)==2);
    assert(studyMode>=0 && studyMode<=7 && pressure<=3 && n<=1100);
    auto& flow=Printer::digitCompensation;
    Printer::zMotion.enableCompensation();
    auto sample=[&](int digits) {
        flow.observe(digits,Printer::zMotion.compensationEnabled(),[]{return true;});
    };
    if (pressure) {
        if (pressure==2) flow.setFlowProfile({1000,2000,0,-95});
        else flow.setFlowProfile({1000,2000,-50,-50});
        for (int i=0;i<110;++i) sample(pressure==3 ? 0 : 3000);
    }
    const auto xyScale=XYAXIS_STEPS_PER_MM;
    double px[1101]={x0},py[1101]={y0}, maxError=0,maxCross=0,expectedE=carry;
    unsigned opened=0,swaps=0,first=0,maxPending=0,clocks=0;
    unsigned lowScale=UINT16_MAX,highScale=0,places=0;
    uint64_t geometry=14695981039346656037ULL,periods=geometry;
    auto mix=[](uint64_t& h,int32_t val) { h=(h^uint32_t(val))*1099511628211ULL; };
    auto scaleCheck=[&] {
        unsigned s=flow.intervalScale();
        lowScale=std::min(lowScale,s);
        highScale=std::max(highScale,s);
    };
    scaleCheck();
// -- admission --
        px[i+1]=c.X;
        py[i+1]=c.Y;
        expectedE+=(double(c.E)-lastE)*flow.extrusionFactor()*256.;
        const float coef=flow.extrusionFactor();
        assert(coef>=.30f && coef<=1.f);
        if (pressure==1) assert(coef==.5f && flow.intervalScale()==2048);
        if (pressure==2) assert(coef==1.f && flow.intervalScale()==20480);
        places=std::max(places,unsigned(ring.count()));
// -- pulse --
                mix(geometry,xyPulseBalance[0]);
                mix(geometry,xyPulseBalance[1]);
                mix(periods,int32_t(elapsedCpu));
                ++clocks;
                const double mx=(x0step+xyPulseBalance[0])/double(xyScale);
                const double my=(y0step+xyPulseBalance[1])/double(xyScale);
                const double ax=px[retired],ay=py[retired];
                const double vx=px[retired+1]-ax,vy=py[retired+1]-ay;
                const double t=std::max(0.,std::min(1.,((mx-ax)*vx+(my-ay)*vy)/(vx*vx+vy*vy)));
                maxCross=std::max(maxCross,std::hypot(mx-ax-vx*t,my-ay-vy*t));
                maxPending=std::max(maxPending,unsigned(std::abs(int(Printer::extrusionOutput.pendingSteps()))));
// -- logical boundary --
                    const auto sx=std::lround(float(px[retired+1])*xyScale);
                    const auto sy=std::lround(float(py[retired+1])*xyScale);
                    assert(sx==x0step+xyPulseBalance[0] && sy==y0step+xyPulseBalance[1]);
                    maxError=std::max(maxError,std::hypot(mx-px[retired+1],my-py[retired+1]));
                    if (pressure==3 && (retired%2)==0) {
                        sample(retired<n/2 ? 3000 : 0);
                        scaleCheck();
                    }
// -- junction --
        if (ring.count()) {
            const auto& b=ring.slot(ring.readIndex());
            const bool swap=m.primaryAxis!=b.primaryAxis;
            swaps+=swap;
            if (swap && (m.joinFlags&FLAG_JOIN_GRID)) {
                if (!opened++) first=retired;
                assert(((studyMode==5 || studyMode==7) && ((m.delta[0]==m.delta[1])!=(b.delta[0]==b.delta[1]))) ||
                       (m.delta[0]==b.delta[1] && m.delta[1]==b.delta[0]));
                assert(m.stepProfile.advanceL==b.stepProfile.advanceL);
                assert(m.stepProfile.mirror && b.stepProfile.mirror);
                assert(studyMode);
            }
            {
                const auto signedPart=[](const PrintLine& a,int j) {
                    return (a.dir&(1<<j) ? 1. : -1.)*a.delta[j]/a.delta[a.primaryAxis];
                };
                const auto actual=[&](int j) {
                    return std::abs(signedPart(m,j)*armedRoot-signedPart(b,j)*StepExecutor::queuedRate);
                };
                assert(actual(0)+actual(1)<=Printer::xyJerkLimit()*xyScale+.001);
                assert(actual(3)<=Extruder::motionJerk()*256.+.001);
                if (m.joinFlags&FLAG_JOIN_GRID) {
                    const auto jump=[&](int j) {
                        return std::abs(signedPart(m,j)-signedPart(b,j));
                    };
                    const double u=std::sqrt(double(m.lookahead.gridExit()));
                    assert(StepExecutor::queuedRate<=u);
                    assert((jump(0)+jump(1))*u+6<=8*double(xyScale)+1e-5);
                    assert(jump(3)*u+3<=Extruder::motionJerk()*256.+1e-5);
                }
            }
        }
// -- report --
    assert(!omitted && empty==1 && !Printer::extrusionOutput.pendingSteps());
    assert(!Printer::extrusionOutput.leadSteps_ && !StepExecutor::queuedRate);
    assert((Printer::senseOffsetMinimum.minimumHeight()==448)==(e>0));
    assert(maxError<.00466);
    std::printf("obs %u %u %u %u %u %u %.7f %.7f %d %u %llu %llu %u %u %u %u %u %d %.8f\n",
        limit,opened,swaps,first,clocks,places,maxError*1000,maxCross*1000,peakLead,maxPending,
        (unsigned long long)geometry,(unsigned long long)periods,lowScale,highScale,
        leadChanges,zeroE,unsigned(Printer::senseOffsetMinimum.minimumHeight()),e,
        double(Printer::extrusionPlanner.stepRemainder()));
