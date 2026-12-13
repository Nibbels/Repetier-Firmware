// Pre-admitted planar slots only. Synthetic calibration and rates are
// explicit. This fixture uses no physical extrusion, UART or machine.
#include <vector>
#include <cstdint>
#include <cstring>
static bool metric;
static bool normalized;
static constexpr double S=152.38;
static unsigned pitch(const PrintLine& m) {
    if (!metric) return 512;
    assert(m.primaryAxis<=1);
    const unsigned n=m.delta[m.primaryAxis], b=m.delta[1-m.primaryAxis];
    assert(n && n>=b && n<=256);
    if (n<=64) return normalized ? 512-xyDiscount(n,b) : 512+xyExcess(n,b);
    // Wide host oracle only. No proposal to run this inside an interrupt.
    const uint64_t rad=(uint64_t(n)*n+uint64_t(b)*b)<<(normalized ? 17 : 18);
    return 1+unsigned(std::sqrt(double(rad-1)))/n;
}
static uint32_t studyPeriod(const PrintLine& m, uint16_t d) {
    if (!metric) return queuedEnergyPeriod(d);
    if (normalized) return normalizedPeriod(d,uint8_t(512-pitch(m)));
    return xyPeriod(d,uint8_t(pitch(m)-512));
}
static int signedSteps(const PrintLine& m, unsigned axis) {
    return (m.dir & (1<<axis)) ? m.delta[axis] : -m.delta[axis];
}
// -- section --
// Independent of pair-rate truncation. Use exact rational projections
// and separate XY / E budgets, only for this fixture's settings.
uint16_t MoveQueue::gridLimit(const PrintLine& a, const PrintLine& b) {
    if (a.queueTaskId()!=QueueTask::None || b.queueTaskId()!=QueueTask::None ||
        ((a.flags|b.flags)&(FLAG_WARMUP|FLAG_QUEUE_TASK|FLAG_ABORT_AT_ENDSTOPS|FLAG_BLOCKED)) ||
        !(a.joinFlags & b.joinFlags & FLAG_JOIN_HOST) ||
        !a.isStepProfileReady() || !b.isStepProfileReady() ||
        !a.stepProfile.vEnd || !b.stepProfile.vStart || a.primaryAxis>1 || b.primaryAxis>1 ||
        (a.dir|b.dir)&(16<<Z_AXIS) || a.stepProfile.advanceL || b.stepProfile.advanceL ||
        ((a.joinFlags^b.joinFlags)&(FLAG_JOIN_EXTRUDING|FLAG_JOIN_RETRACTING))) return 0;
    const int64_t da=int64_t(a.delta[a.primaryAxis])*pitch(a);
    const int64_t db=int64_t(b.delta[b.primaryAxis])*pitch(b);
    auto difference=[&](unsigned i) {
        return uint64_t(std::abs(signedSteps(a,i)*db-signedSteps(b,i)*da));
    };
    const uint64_t xy=difference(X_AXIS)+difference(Y_AXIS);
    const uint64_t e=difference(E_AXIS);
    uint64_t limit=std::min(a.stepProfile.vMax,b.stepProfile.vMax);
    if (xy) limit=std::min(limit,uint64_t(8*15238-600)*da*db/(51200*xy));
    if (e) limit=std::min(limit,uint64_t(6*256-3)*da*db/(512*e));
    return uint16_t(limit);
}
// -- section --
struct Chord { int x,y,e; };
struct Plan { const char* name; std::vector<Chord> path; unsigned speed, copies; };
static constexpr unsigned accel=228570; // 1500 mm/s^2 at 152.38
static PrintLine make(const Chord& c, unsigned feed, bool depositing) {
    PrintLine m{};
    const int t[]={c.x,c.y,0,c.e};
    for (unsigned i=0;i<4;i++) {
        m.delta[i]=std::abs(t[i]);
        if (t[i]>0) m.dir|=1<<i;
        if (t[i]) m.dir|=16<<i;
    }
    if (depositing) { m.dir|=8; m.joinFlags|=FLAG_JOIN_EXTRUDING; }
    m.primaryAxis=m.delta[1]>m.delta[0];
    const unsigned n=m.stepsRemaining=m.delta[m.primaryAxis];
    assert(n>unsigned(c.e) && n<=256);
    const double length=std::hypot(c.x,c.y);
    const unsigned k=pitch(m);
    // Match the physical major-axis acceleration in both coordinates.
    m.lookahead.accelerationPrim=uint32_t(uint64_t(accel)*k*k/262144);
    const double primary=std::min(31250.,feed*S*n/length);
    m.stepProfile.vMax=uint16_t(std::min(31250.,primary*k/512));
    assert(m.stepProfile.vMax && uint64_t(m.stepProfile.vMax)*512<=31250u*k);
    const double perSecond=double(m.stepProfile.vMax)*512/(n*k);
    m.lookahead.distance=length/S;
    m.fullSpeed=float(length*perSecond/S);
    m.lookahead.speedX=float(c.x*perSecond/S);
    m.lookahead.speedY=float(c.y*perSecond/S);
    m.lookahead.speedE=float(c.e*perSecond/256);
    m.lookahead.invFullSpeed=1.f/m.fullSpeed;
    return m;
}
static unsigned countSteps(const Plan& p) {
    unsigned steps=0;
    for (const auto& c:p.path) steps+=std::max(std::abs(c.x),std::abs(c.y));
    return steps*p.copies;
}
static void prepare(const Plan& p) {
    assert(p.path.size()<=37 && p.copies<=2);
    const bool e=std::any_of(p.path.begin(),p.path.end(),[](Chord c){return c.e;});
    Printer::printJob.stop=false;
    Printer::pause.run=true;
    PrintLine::direct.task=DIRECT_IDLE;
    Printer::digitCompensation.scale=0;
    basePulses=0;
    eJerk=6;
    HAL::allowInterrupts();
    q.clear();
    q.publishTask(QueueTask::PauseAndPark);
    q.activateFront();
    q.retireFront();
    HAL::allowInterrupts();
    for (unsigned i=0;i<2;++i) q.publishTask(QueueTask::Pause);
    for (const auto& c:p.path) {
        for (unsigned copy=0;copy<p.copies;++copy) {
            auto& m=q.writeSlot();
            m=make(c,p.speed,e);
            MotionPlanner::updateLookahead(q);
            m.joinFlags|=FLAG_JOIN_HOST;
            if (copy) assert(q.storeRepeat());
            else q.publish(true);
            q.extendLookahead();
        }
    }
    auto& end=q.writeSlot();
    end=make({24,24,0},p.speed,e);
    end.block();
    q.publish(true);
    q.extendLookahead();
    for (unsigned i=0;i<2;i++) {
        q.activateFront(); q.retireFront(); HAL::allowInterrupts();
    }
    assert(q.count()==p.path.size()+1);
}
static unsigned checkedPitch(const PrintLine& m) {
    const unsigned n=m.delta[m.primaryAxis];
    const double length=std::hypot(m.delta[0],m.delta[1]);
    return metric ? unsigned(std::ceil(512*length/(n*(normalized ? std::sqrt(2.) : 1.))-1e-10)) : 512;
}
static uint64_t credit(const PrintLine& m) {
    const uint64_t k=checkedPitch(m);
    const uint64_t a=uint64_t(accel)*k*k/262144;
    assert(m.lookahead.accelerationPrim==a);
    return 2*a;
}
static void checkJump(const PrintLine& a,const PrintLine& b,unsigned rate) {
    const auto projection=[&](const PrintLine& m,unsigned i) {
        return double(signedSteps(m,i))*512/(checkedPitch(m)*m.delta[m.primaryAxis]);
    };
    const auto diff=[&](unsigned i){return std::abs(projection(a,i)-projection(b,i))*rate;};
    assert(diff(0)+diff(1)+6<=8*S+1e-8 && diff(3)+3<=6*256+1e-8);
}
struct Sample { uint32_t energy, period; };
static std::vector<Sample> reference;
static unsigned crossings, mirrors, joins, triangles;
static uint64_t run(const Plan& p,unsigned cut,unsigned reason) {
    prepare(p);
    const auto total=countSteps(p);
    const bool normal=cut==total;
    if (normal) reference.clear();
    auto& first=*q.activateFront();
    Timer::initializeQueuedPath(first);
    auto delay=Timer::startQueuedEnergy(first);
    uint64_t elapsed=0, prior=0;
    unsigned expectedE=0;
    for (unsigned i=0;i<total;++i) {
        auto* m=q.active();
        assert(m && !m->isBlocked());
        const auto& clock=Timer::stepClocks[FOR_QUEUE];
        if (normal) reference.push_back({clock.ticks, delay});
        else if (i<=cut) {
            assert(clock.ticks==reference[i].energy && delay==reference[i].period);
        }
        const uint64_t end=clock.ticks, drop=credit(*m);
        const uint64_t peak=m->stepProfile.vMax;
        assert(end<=peak*peak && end<=prior+drop && prior<=end+drop);
        if (i>cut) assert(end==(prior>drop ? prior-drop : 0));
        assert(clock.peak==unsigned(std::sqrt(double(end))));
        unsigned d=unsigned(std::sqrt(double(prior)))+clock.peak;
        if (!d) {
            ++triangles;
            d=unsigned(std::sqrt(double(std::min(drop/2,peak*peak))));
            assert(d);
        }
        const unsigned k=checkedPitch(*m);
        const uint64_t t=(32000000ULL+d-1)/d;
        const uint64_t expected=d<489 ? (62500ULL*k+d-1)/d : (t*k+511)/512;
        assert(expected>=512 && expected*d*512>=32000000ULL*k);
        assert(delay==expected);
        elapsed+=delay;
        if (i==cut) {
            if (!reason) Printer::printJob.stop=true;
            else if (reason==1) Printer::pause.run=false;
            else PrintLine::direct.task=DIRECT_PREPARED;
        }
        const bool boundary=m->stepsRemaining==1;
        if (m->delta[E_AXIS] && m->stepsRemaining==m->delta[m->primaryAxis]) ++expectedE;
        const bool grid=m->joinFlags&FLAG_JOIN_GRID;
        const bool repeated=(m->flags & (FLAG_REPEAT|FLAG_REPEAT_DONE))==FLAG_REPEAT;
        const auto old=*m;
        delay=Timer::performMove<FOR_QUEUE>(m);
        assert(basePulses==expectedE);
        if (!end && (!normal || boundary)) {
            assert(!Timer::queuedRate && (!q.active() || clock.epochs==2));
            if (normal) assert(i+1==total);
            return elapsed;
        }
        prior=end;
        if (boundary) {
            auto* next=q.active();
            assert(next && !next->isBlocked());
            if (grid || repeated) {
                if (normal) {
                    ++joins;
                    mirrors+=old.primaryAxis!=next->primaryAxis;
                }
                checkJump(old,*next,Timer::queuedRate);
                assert(Timer::queuedRate==unsigned(std::sqrt(double(end))));
            } else {
                assert(!metric && normal);
                prior=uint64_t(Timer::queuedRate)*Timer::queuedRate;
            }
            if (i>=cut) ++crossings;
        }
    }
    assert(false);
    return 0;
}
static void compare(const char* label, std::vector<Chord> path, unsigned speed=60, unsigned copies=1) {
    const Plan p={label,path,speed,copies};
    const auto total=countSteps(p);
    metric=false;
    normalized=false;
    const auto baseline=run(p,total,0);
    metric=true;
    for (bool diagonalUnit : {false,true}) {
        normalized=diagonalUnit;
        crossings=joins=mirrors=triangles=0;
        const auto candidate=run(p,total,0);
        assert(reference.size()==total);
        assert(joins+1==p.path.size()*copies);
        // Keep the rate-cap counterexample visible. The axis unit loses
        // >2% here, the diagonal unit must retain the exact control time.
        if (!std::strcmp(label,"fastCruise")) {
            if (normalized) assert(candidate==baseline);
            else assert(100*candidate>102*baseline);
        }
        if (!std::strcmp(label,"straight")) assert(candidate*1000<=baseline*1001);
        if (!std::strcmp(label,"swap")) assert(mirrors==36 && candidate<baseline);
        for (unsigned cut=0;cut<total;++cut)
            for (unsigned cause=0;cause<3;++cause) run(p,cut,cause);
        std::printf("%s %s %u %u %u %u %u %u %llu %llu %.4f\n", label,normalized?"diag":"axis",total,joins,mirrors,
                    total*3,crossings,triangles,(unsigned long long)baseline,
                    (unsigned long long)candidate,100.*(double(candidate)/baseline-1));
        std::fflush(stdout);
    }
}
int main() {
    std::puts("case unit pulses joins swaps cuts brakeCrossings triangles primaryTicks metricTicks deltaPercent");
    std::vector<Chord> x, diagonal, switches, mixed, varying, corners, extruding;
    for(int i=0;i<37;++i) {
        x.push_back({8,0,0});
        diagonal.push_back({6,6,0});
        switches.push_back(i%2 ? Chord{6,5,0}:Chord{5,6,0});
        mixed.push_back(i%3 ? Chord{6,6,0}:switches.back());
        varying.push_back(i%5 ? mixed.back():Chord{96,95,0});
        extruding.push_back({mixed.back().x,mixed.back().y,i%2});
        corners.push_back(i<12 ? Chord{8,0,0}: i<24 ? Chord{0,8,0}:Chord{-8,0,0});
    }
    compare("straight",x);
    compare("diagonal",diagonal);
    compare("swap",switches);
    compare("mixed",mixed);
    compare("long",varying);
    compare("baseE",extruding);
    compare("corner",corners);
    compare("repeat",mixed,60,2);
    compare("reverse",{{-10,1,0},{-10,-1,0},{10,-1,0},{-10,1,0},{1,10,0}});
    compare("fast",std::vector<Chord>(12,{96,96,0}),240);
    compare("fastCruise",std::vector<Chord>(13,{256,256,0}),240);
    compare("triangle",{{1,1,0}});
}
