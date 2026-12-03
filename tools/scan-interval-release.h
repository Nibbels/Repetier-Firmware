// Host-only observation and stride policy, injected into the research fixture.
// All lengths are in steps at the fixture's 1280 steps/mm. Time is ms.
#include <vector>
#include <limits>
#include <cmath>

struct ResearchRelease {
    struct Sample { long z; int q; uint32_t start; };
    std::vector<Sample> samples;
    double lower = -std::numeric_limits<double>::infinity();
    double upper = std::numeric_limits<double>::infinity();
    bool inconsistent = false;

    void observe(long z, int q, uint32_t start, uint32_t end) {
        for (const Sample& previous : samples) {
            const long dz = z - previous.z;
            assert(dz > 0);
            const double envelope = 22 + 0.005 * uint32_t(end - previous.start);
            const double minTravel = std::max(0., (q - previous.q - envelope) / 102.4);
            const double maxTravel = std::min(double(dz), (q - previous.q + envelope) / 25.6);
            if (minTravel > maxTravel) inconsistent = true;
            if (minTravel > 0) lower = std::max(lower, previous.z + minTravel);
            if (maxTravel < dz) upper = std::min(upper, previous.z + maxTravel);
        }
        samples.push_back({z, q, start});
    }

    bool estimate(long z, long& height) const {
        if (inconsistent || lower > upper || z <= upper || !std::isfinite(lower))
            return false;
        height = long(std::floor(0.5 * (lower + upper) + 0.5));
        return std::max(height - lower, upper - height) <= 1.;
    }

    long stride(int idle, int q, uint32_t sinceStart) const {
        // The baseline conversions began after the start of this single-point
        // experiment. Maximum stiffness gives a lower bound on penetration.
        const double loadLower = idle - q - 22 - 0.005 * sinceStart;
        return std::max(1L, std::min(32L, long(std::floor(loadLower / 102.4))));
    }
};
