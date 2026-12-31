// RF2000-X44. Host cross-check against the unmodified #2995 headers.
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include "PreparedQueuedProfile.h"

int main() {
    // At least one nominal rate is <= 3764. Include every attained
    // floor root and both ends of the corresponding energy interval.
    int pairs = 0, roots = 0, jump = 0;
    for (int a = 1; a <= 3765; ++a) {
        for (int b = std::max(1, a-1); b <= std::min(3765, a+1); ++b) {
            if (std::min(a,b) > 3764) continue;
            ++pairs;
            for (int r = 0; r <= a; ++r) {
                const int v = PreparedQueuedProfile::continuationRate(b,a,r);
                assert(v == (b*r)/a && std::abs(v-r) <= 1);
                // Entire range with floor root r. A smaller actual
                // exit cap can only remove an endpoint of this range.
                jump = std::max(jump, std::max(v*v-r*r, r*r+2*r-v*v));
                ++roots;
            }
        }
    }
    std::printf("%d %d %d\n", pairs, roots, jump);
}
