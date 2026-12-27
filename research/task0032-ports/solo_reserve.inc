// Arithmetic at a fixed path and depth with no active refill cap. The
// production time interpolation, defaults and Sample fixture are prepended.
static void boundaries(unsigned long budget) {
    const float one=budget==LOW_TICKS_PER_MOVE ? float(budget) : float(budget/2);
    for (float center : {float(LOW_TICKS_PER_MOVE), one, float(budget)}) {
        const float left=std::nextafter(center, 0.f);
        const float right=std::nextafter(center, 2.f*center);
        assert(left<center && center<right);
        for (int q=0;q<=10;q++) {
            const auto time=[&](float t) { return startupReserve(t,q,budget); };
            assert(time(left)<=time(center) && time(center)<=time(right));
            for (float t : {left, center, right}) {
                assert(time(t)>=t);
                if (q<2) assert(time(t)==std::max(t,q ? one : float(budget)));
                else assert(time(t)==paceShortMove(t,q));
                if (q) assert(time(t)<=startupReserve(t,q-1,budget));
            }
        }
        // Treat F as continuous here. The exact geometric threshold feed
        // need not fall on an integral G-code F or a binary32 number.
        for (int n=2; n<=64; n++) for (int y : {0,n}) {
            const float dx=n*(1.f/xy), dy=y*(1.f/xy);
            const float length=std::sqrt(dx*dx+dy*dy);
            const float edge=cpu*length/center;
            const auto ticks=[&](float speed,int q) {
                return startupReserve(cpu*length/speed,q,budget);
            };
            for (int q=0;q<=10;q++) {
                assert(ticks(std::nextafter(edge,0.f),q)>=ticks(edge,q));
                assert(ticks(std::nextafter(edge,2.f*edge),q)<=ticks(edge,q));
            }
        }
    }
}

static void rates(unsigned long budget, bool diagonal) {
    unsigned slower[2]={}, faster[2]={}, equal[2]={}, positive[2]={};
    unsigned boundary=0, feeds=0;
    int fall=0;
    double quant[2]={}, gain[2]={}, loss[2]={};
    for (int n=2;n<=64;n++) {
        int prior[11]={};
        for (int f=1;f<=9000;f++) {
            int last=0;
            for (int q=0;q<=10;q++) {
                const Sample s=sample(n,diagonal ? n : 0,f,q);
                const float t=startupReserve(s.request,q,budget);
                assert(t>=s.request);
                int32_t ticks;
                assert(MotionNumericDomain::timerTicks(t/n,ticks));
                // s.unpaced is an integer rate. Reconstruct the rate cap
                // directly, never invert an already rounded quotient.
                const int rate=std::min(s.unpaced,int(cpu/ticks));
                assert(rate>=prior[q]);
                prior[q]=rate;
                if (q<10) assert(rate>=last);
                else if (rate<last) {
                    ++boundary;
                    fall=std::max(fall,last-rate);
                }
                last=rate;
                if (q>1) {
                    assert(rate==s.rate);
                    continue;
                }
                ++feeds;
                faster[q]+=rate>s.rate;
                equal[q]+=rate==s.rate;
                slower[q]+=rate<s.rate;
                const double excess=rate*double(t)/(double(cpu)*n)-1;
                positive[q]+=excess>0;
                quant[q]=std::max(quant[q],excess);
                gain[q]=std::max(gain[q],double(rate)/s.rate-1);
                loss[q]=std::max(loss[q],1-double(rate)/s.rate);
            }
        }
    }
    assert(feeds==2*567000);
    for (int q=0;q<2;q++) {
        assert(faster[q]+equal[q]+slower[q]==567000);
        if (budget==full) assert(faster[q]==0);
        std::printf("rate %lu %s q%d faster %u equal %u slower %u gain %.7f loss %.7f positive %u excess %.7f\n",
                    budget,diagonal ? "xy" : "x",q,faster[q],equal[q],slower[q],
                    100*gain[q],100*loss[q],positive[q],100*quant[q]);
    }
    std::printf("geometry switch %lu %s %u %d\n",budget,diagonal ? "xy" : "x",boundary,fall);
}

int main() {
    static_assert(full==750000 && relaxed==703125,"RF2000-X44 defaults");
    for (unsigned long budget : {LOW_TICKS_PER_MOVE+0UL,full,relaxed}) {
        boundaries(budget);
        rates(budget,false);
        rates(budget,true);
    }
}
