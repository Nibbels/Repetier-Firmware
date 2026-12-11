// Research only: turn the previously qualified monotone tracking
// envelope into an age limit and check it at observation boundaries.
// Rate bounds and enclosing timestamps are premises, not firmware clocks.
namespace {
constexpr uint32_t maximumWitnessAge=0x7fffffffUL;
struct AgeLimit {
    bool admitted;
    uint32_t maximum;
};
static AgeLimit expiry(const TrackingSlope& slope,uint32_t vx,uint32_t vy,
                       uint32_t debt,uint32_t tolerance) {
    if(debt>tolerance)return {false,0};
    const uint32_t room=tolerance-debt;
    if(room>=slope.relief)return {true,maximumWitnessAge};
    const uint64_t rateX=uint64_t(slope.x)*vx,rateY=uint64_t(slope.y)*vy;
    if(!rateX&&!rateY)return {true,maximumWitnessAge};
    if(room<=3)return {true,0};
    const uint64_t budget=uint64_t(room-3)*trackingQ;
    // Avoid a potentially overflowing sum of two full-domain products.
    if(rateX>budget||rateY>budget)return {true,0};
    const uint64_t rate=rateX+rateY;
    return {true,uint32_t(std::min(uint64_t(maximumWitnessAge),budget/rate))};
}
static uint32_t saturatingTravel(uint32_t velocity,uint32_t age) {
    return uint32_t(std::min(uint64_t(UINT32_MAX),uint64_t(velocity)*age));
}
static bool directAge(const TrackingSlope& slope,uint32_t vx,uint32_t vy,
                      uint32_t debt,uint32_t tolerance,uint32_t age) {
    return age<=maximumWitnessAge && uint64_t(debt)+
        driftBound(slope,saturatingTravel(vx,age),saturatingTravel(vy,age))<=tolerance;
}
struct PublicationWitness {
    bool present=false,violated=false;
    uint32_t snapshot=0;
    AgeLimit limit{false,0};
    bool at(uint32_t now) const {
        return present&&limit.admitted&&uint32_t(now-snapshot)<=limit.maximum;
    }
    void check(uint32_t now) {if(!at(now))violated=true;}
    void replace(uint32_t now,uint32_t nextSnapshot,AgeLimit next,bool active) {
        // Close old held target, then install new target's original XY
        // snapshot time (not publication time), check its initial debt.
        if(active)check(now);
        snapshot=nextSnapshot;limit=next;present=true;
        if(active)check(now);
    }
    void begin(uint32_t now) {violated=false;check(now);}
};
static void task0043PublicationExpiry() {
    const uint32_t values[]={0,1,3,7,655,65536,65537,UINT32_MAX};
    const uint32_t speeds[]={0,1,17,100,UINT32_MAX};
    const uint32_t reliefs[]={0,1,3,4,10,65535};
    const uint32_t debts[]={0,1,3,5,UINT32_MAX};
    const uint32_t tolerances[]={0,1,3,4,5,10,100,UINT32_MAX};
    uint64_t domains=0,checks=0;
    for(auto x:values)for(auto y:values)for(auto vx:speeds)for(auto vy:speeds)
    for(auto relief:reliefs)for(auto debt:debts)for(auto tolerance:tolerances) {
        // A nonzero slope with zero relief is not a real profile, but
        // the relief cap must still be well defined for this arithmetic.
        TrackingSlope slope;slope.x=x;slope.y=y;slope.relief=uint16_t(relief);
        const auto limit=expiry(slope,vx,vy,debt,tolerance);
        assert(limit.admitted==(debt<=tolerance));
        for(uint32_t age:{0UL,1UL,2UL,16UL,129UL,500UL,0x7fffffffUL,0x80000000UL,0xffffffffUL,
                static_cast<unsigned long>(limit.maximum),static_cast<unsigned long>(limit.maximum+1),
                static_cast<unsigned long>(limit.maximum?limit.maximum-1:0)}) {
            assert((limit.admitted&&age<=limit.maximum)==directAge(slope,vx,vy,debt,tolerance,age));
            ++checks;
        }
        ++domains;
    }
    // Independent dense millisecond oracle over irregular closed intervals.
    // Each tuple uses a new snapshot delay and publication debt. A block
    // begins mid-interval and remains live through a delayed final commit.
    // Both old and new envelopes are checked at the shared boundary.
    TrackingSlope slope;slope.x=upperSlope(100,10000);slope.relief=100;
    const uint32_t starts[]={0,1,15,129,250};
    const uint32_t delays[]={0,3,17,80,250};
    const uint32_t lengths[]={1,16,130,220,350};
    const uint32_t endDelays[]={0,1,16,150};
    const uint32_t origins[]={0,UINT32_MAX-31};
    unsigned timelines=0,hidden=0,stampErrors=0,lateErrors=0;
    for(auto origin:origins)for(auto start:starts)for(auto d0:delays)
    for(auto length:lengths)for(auto d1:delays)for(auto debt0:{0U,1U,3U})
    for(auto debt1:{0U,1U,3U})for(auto late:endDelays) {
        const uint32_t publish0=250,publish1=publish0+start+length;
        const uint32_t snap0=publish0-d0,snap1=publish1-d1;
        const uint32_t begin=publish0+start,end=publish1+16,commit=end+late;
        // This is a sequential foreground publication schedule: a new
        // snapshot cannot precede the previous publication. It can overlap
        // collection, and all timestamps may cross uint32 wrap.
        if(snap1<publish0)continue;
        constexpr uint32_t tolerance=5;
        const auto ok=[&](uint32_t t,uint32_t stamp,uint32_t debt) {
            // Independent exact scalar envelope (one axis at 1 step/tick).
            const uint32_t age=t-stamp;
            const uint64_t q=uint64_t(slope.x)*age;
            const uint64_t g=q?std::min(uint64_t(100),(q+65535)/65536+3):0;
            return uint64_t(debt)+g<=tolerance;
        };
        bool dense=true;
        for(uint32_t t=begin;t<=commit;++t) {
            if(t<=publish1)dense=dense&&ok(t,snap0,debt0);
            if(t>=publish1)dense=dense&&ok(t,snap1,debt1);
        }
        PublicationWitness w;
        w.replace(origin+publish0,origin+snap0,expiry(slope,1,0,debt0,tolerance),false);
        w.begin(origin+begin);
        w.replace(origin+publish1,origin+snap1,expiry(slope,1,0,debt1,tolerance),true);
        w.check(origin+end);w.check(origin+commit);
        assert(!w.violated==dense);
        // Negative controls: only begin/end/commit, no check before old
        // target replacement; reset age at publication; omit final check.
        const bool endpoint=ok(begin,snap0,debt0)&&ok(end,snap1,debt1)&&ok(commit,snap1,debt1);
        const bool resetStamp=ok(begin,publish0,debt0)&&ok(publish1,publish0,debt0)&&
            ok(publish1,publish1,debt1)&&ok(commit,publish1,debt1);
        const bool noFinal=ok(begin,snap0,debt0)&&ok(publish1,snap0,debt0)&&
            ok(publish1,snap1,debt1)&&ok(end,snap1,debt1);
        assert(!dense||endpoint);
        assert(!dense||resetStamp);
        assert(!dense||noFinal);
        hidden+=endpoint&&!dense;stampErrors+=resetStamp&&!dense;lateErrors+=noFinal&&!dense;
        ++timelines;
    }
    assert(hidden&&stampErrors&&lateErrors);
    // A prepared decision does not become valid again after the stale
    // interval is replaced. Only an explicit new acquisition clears it.
    PublicationWitness w;
    w.replace(0,0,expiry(slope,1,0,0,5),false);w.begin(1);
    w.replace(300,300,expiry(slope,1,0,0,5),true);
    assert(w.at(300)&&w.violated);w.check(301);assert(w.violated);
    w.begin(301);assert(!w.violated);
    std::printf("Task0043 mesh expiry: domains=%llu checks=%llu timelines=%u hidden=%u snapshotAge=%u finalAge=%u PASS\n",
        static_cast<unsigned long long>(domains),static_cast<unsigned long long>(checks),timelines,hidden,stampErrors,lateErrors);
}
} // namespace
