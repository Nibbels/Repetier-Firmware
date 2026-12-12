// Separate value error from the error in differences of squared speeds.
// No timer, direction, path geometry or real ISR is inferred from this test.
#include "arithmetic.h"
#include "combined.h"
#include <random>
#include "FastRoot98.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <inttypes.h>
#include <vector>
#ifdef NDEBUG
#error Run the study with assertions
#endif
using namespace math44;

static void bounds() {
    // All 12288 cells of normalized [1,4). The output is constant on
    // each. Compare y^2*x to 1 at both ends using integer arithmetic.
    // The top edge is excluded, so checking it is conservative.
    uint32_t previous = 32750;
    double worst = 0;
    for (unsigned j = 0; j < 3*4096; ++j) {
        const float x = 1.f + float(j)/4096;
        const float right = 1.f + float(j+1)/4096;
        const float y = invTable(x);
        const uint32_t q = uint32_t(y*32768.f);
        assert(q <= previous && q*1.f == y*32768.f);
        assert(y == invTable(std::nextafter(right,x)));
        previous = q;
        const uint64_t scale = uint64_t(32768)*32768*4096;
        const uint64_t square = uint64_t(q)*q;
        assert(square*(4097+j) <= scale);
        // Relative underestimate at most 0.1%.
        assert(square*(4096+j)*1000000ULL >= scale*998001ULL);
        worst = std::max(worst,1-y*std::sqrt(double(x)));
    }
    assert(invTable(4.f) == 0.5f*invTable(1.f));
    for (unsigned e=1; e<255; ++e) {
        for (unsigned m : {0u, 1u, 1234567u, 0x7fffffu}) {
            const float x = value((e<<23)|m);
            const double z = invTable(x)*std::sqrt(double(x));
            assert(z >= 0.999 && z <= 1);
            for (unsigned k=0; k<=8; ++k)
                assert(bits(perSteps(x,1u<<k)) == bits(x/float(1u<<k)));
        }
    }
    std::printf("PASS inverse table 12288 intervals, worst underestimate %.7f%%\n",100*worst);
}

struct Error {
    double value = 0, slope = 0, window = 0, change = 0;
    unsigned inversions = 0, above = 0;
};

template<class Speed> static Error ramp(const char* label, uint32_t drop, Speed speed) {
    // A one-step distance increment changes exact energy by drop=2*a.
    // Stop before clipping, which would change the reference derivative.
    const unsigned n=uint32_t(15238)*15238/drop;
    std::vector<double> sq(n+1);
    Error err;
    double prior=0;
    for (unsigned i=1; i<=n; ++i) {
        const uint32_t energy=i*drop;
        const double v=speed(energy);
        sq[i]=v*v;
        err.value=std::max(err.value,std::abs(v/std::sqrt(double(energy))-1));
        if (sq[i]>energy+1e-6) ++err.above;
        const double acceleration=(sq[i]-sq[i-1])/drop;
        if (acceleration<0) ++err.inversions; // inverted slope during acceleration
        err.slope=std::max(err.slope,std::abs(acceleration-1));
        if (i>=16)
            err.window=std::max(err.window,std::abs((sq[i]-sq[i-16])/(16.*drop)-1));
        if (i>1) err.change=std::max(err.change,std::abs(acceleration-prior));
        prior=acceleration;
    }
    std::printf("drop=%u %-11s speed %.6f%% slope %.4f%% 16-step %.4f%% "
                "change %.4f%% negative %u above %u/%u\n",drop,label,err.value*100,
                err.slope*100,err.window*100,err.change*100,err.inversions,err.above,n);
    return err;
}

static void integerBounds() {
    std::mt19937 rnd(440048);
    uint32_t nearWorst=0, corrected=0, fallback=0;
    for (unsigned j=0; j<200000; ++j) {
        const uint16_t d=1+rnd()%65535;
        const uint32_t minN=(d+1)/2;
        const uint16_t n=minN+rnd()%(std::min(65535u,2u*d)-minN+1);
        Ratio ratio{n,d,0};
        ratio.fraction=ratio.prepare();
        const uint32_t e=rnd()%976562501;
        const uint32_t expected=uint64_t(e)*n/d;
        assert(ratio.split(e)==expected && ratio.exact(e)==expected);
        const uint32_t k=uint32_t((uint64_t(n)<<31)/d);
        // Inflate to large equivalent fractions. The reference stays
        // independent and uses only the original small factors.
        const uint64_t scale = (uint64_t(1)<<(32+j%16))-1-j;
        const WideRatio w{n*scale,d*scale};
        assert(w.prepare()==k && w.exact(e,k)==expected && w.once(e)==expected);
        const uint32_t candidate=certified(e,k);
        if (candidate == UINT32_MAX) ++fallback;
        else assert(candidate == expected);
        const uint32_t lower=ratio.floor16(e,ratio.fraction>>16);
        assert(ratio.once16(e)==lower && lower<=expected);
        assert(expected-lower<=(e+65535u)/65536u);
        if (!ratio.twice() && ratio.base(e)+(uint64_t(e)*ratio.fraction>>32) < expected)
            ++corrected;
        nearWorst=std::max(nearWorst,expected-lower);

        // Independent equality against the unoptimized peak test,
        // including the largest allowed positive steps and accelerations.
        study::Move m{uint32_t(j%3 ? 2+rnd()%254 : 0x7fffffffu),
                      uint32_t(j%3 ? 1+rnd()%1000000 : 1023999999u),31250,31250};
        const uint32_t high=1+e%976562500;
        const uint32_t diff=rnd()%high;
        const uint64_t g=study::gain(m);
        const uint32_t low=high-uint32_t(std::min<uint64_t>(diff,g));
        const auto want=(g-(high-low))/2 <= (high>>5) ? high : 976562500;
        assert(study::peakTarget(m,low,high)==want);
    }
    // Right endpoint excluded. The next energy value requires fallback.
    assert(certified(1u<<29,0x80000003u) == 1u<<29);
    assert(certified((1u<<29)+1,0x80000003u) == UINT32_MAX);
    // The truncated projection is 1953124994. A single correction fails.
    const WideRatio two{4611686015945892020ULL,2305843012695312500ULL};
    assert(two.once(976562500)==1953124996);
    assert(corrected>0 && nearWorst>0 && fallback>0 && fallback<200000);
    std::printf("PASS 200000 ratio and peak checks, corrected %u, Q16 max deficit %u, "
                "Q31 fallbacks %u\n",corrected,nearWorst,fallback);
}

int main(int argc, char** argv) {
    if (argc==2 && !strcmp(argv[1],"--grid")) {
        WideRatio w;
        uint32_t e,expected;
        unsigned rows=0, ambiguous=0;
        int fields;
        while ((fields=std::scanf("%" SCNu64 " %" SCNu64 " %" SCNu32 " %" SCNu32,
                                  &w.n,&w.d,&e,&expected)) != EOF) {
            assert(fields==4);
            const uint32_t k=w.prepare();
            ambiguous += certified(e,k)==UINT32_MAX;
            assert(w.exact(e,k)==expected && w.once(e)==expected);
            ++rows;
        }
        assert(rows && ambiguous && !std::ferror(stdin));
        std::printf("PASS %u prepared transfers in both kernels, %u residual tests\n",
                    rows,ambiguous);
        return 0;
    }
    assert(argc==1);
    integerBounds();
    bounds();
    for (uint32_t drop : {304760u,30476u}) {
        const Error exact=ramp("sqrt",drop,[](double e){return std::sqrt(e);});
        assert(exact.slope < 1e-9);
        ramp("floor",drop,[](double e){return std::floor(std::sqrt(e));});
        const Error up=ramp("upper",drop,[](float e){return fastGeometryUpperRoot(e);});
        const Error q=ramp("Quake1",drop,[](float e){return e*invNewton<1>(e);});
        ramp("Quake2",drop,[](float e){return e*invNewton<2>(e);});
        const Error t=ramp("E*table",drop,[](float e){return e*invTable(e);});
        ramp("1/table",drop,[](float e){return 1.f/invTable(e);});
        assert(q.value < .01 && up.value < .01 && t.value < .01);
        assert(q.slope > .01 && up.slope > .01 && t.slope > .01);
    }
}
