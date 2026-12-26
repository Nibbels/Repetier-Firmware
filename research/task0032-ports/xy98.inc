// Host overlay. All ordered absolute planar counts up to exchange of X/Y,
// no Z, nonzero E below primary (ties go to E), 100% feed. Ties in X/Y
// have X primary. All domains use the same per-axis calibration.
static void shortXY() {
    float feed=0;
    assert(MotionNumericDomain::scaleFeedrate(5880.f, 100, 0, feed) && feed==98.f);
    unsigned long count=0;
    for (unsigned xy : {16u,32u,64u}) {
        const float mm=1.f / (XYAXIS_STEPS_PER_MM * (float(xy)/32.f));
        for (int n=2; n<=64; ++n) {
            uint32_t smallest=UINT32_MAX;
            const float dx=float(n)*mm;
            for (int m=0; m<=n; ++m) {
                const float dy=float(m)*mm;
                const float sum=dx*dx + dy*dy;
                const float exact=sqrtf(sum), fast=fastGeometryUpperRoot(sum);
                for (int e=1; e<n; ++e) {
                    for (int steps : {128,140,256,280,512,560}) {
                        const float de=float(e)*(1.f/steps);
                        for (int q=0; q<=40; ++q) {
                            float len=q<MOVE_CACHE_LOW ? exact : fast;
                            if (de>len) len=de;
                            const float time=paceShortMove(16000000.f*len/feed,q);
                            int32_t d;
                            assert(MotionNumericDomain::timerTicks(time/n,d) && d>=512);
                            if (uint32_t(d)<smallest) smallest=d;
                            ++count;
                        }
                    }
                }
            }
            assert(smallest<=65535);
            const uint16_t speed=uint16_t(16000000UL/smallest);
            const uint32_t t=queuedEnergyPeriod(uint16_t(2*speed));
            assert((t-1)*speed<16000000UL && t*speed>=16000000UL);
            printf("XY %u %d %u %u %u\n",xy,n,unsigned(smallest),unsigned(speed),unsigned(t));
        }
    }
    assert(count==3UL*6*41*((64*65*129)/6-64));
}
