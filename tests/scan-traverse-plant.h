// Host geometry in Z steps (100 steps/mm), XY lattice units (20 mm each).
// The path oracle evaluates the continuous surface, including between cells.
#pragma once
#include <limits>

struct TraversePlant {
    enum class Shape { Flat, Rising, Falling, Saddle, Ridge };
    Shape shape = Shape::Flat;
    bool enabled = false;
    bool partialLift = false;
    bool failedLift = false;
    unsigned movesAtFailure = 0;
    unsigned segments = 0, contacts = 0, diagonals = 0;
    unsigned long zTravel = 0;
    double minimum = std::numeric_limits<double>::infinity();

    double height(double x, double y) const {
        switch (shape) {
        case Shape::Rising: return -240 + 18 * y;
        case Shape::Falling: return -80 - 18 * y;
        case Shape::Saddle: return -200 + 2 * (x - 4) * (y - 4);
        case Shape::Ridge: return -123 + 30 * std::max(0., 1 - 2 * std::abs(y - 0.5));
        default: return -123;
        }
    }

    static double lattice(int32_t motor) { return (motor - 100) / 100.; }

    void evaluate(int32_t x0, int32_t y0, int32_t dx, int32_t dy, double z) {
        if (!dx && !dy) return;
        ++segments;
        if (dx && dy) ++diagonals;
        double x = lattice(x0), y = lattice(y0), u = dx / 100., v = dy / 100.;
        const auto surface = [&](double t) { return height(x + t * u, y + t * v); };
        double peak = std::max(surface(0), surface(1));
        if (shape == Shape::Ridge && v) {
            double t = (0.5 - y) / v;
            if (t > 0 && t < 1) peak = std::max(peak, surface(t));
        }
        if (shape == Shape::Saddle && u * v < 0) {
            double t = -((x - 4) * v + (y - 4) * u) / (2 * u * v);
            if (t > 0 && t < 1) peak = std::max(peak, surface(t));
        }
        const double gap = z - peak;
        minimum = std::min(minimum, gap);
        contacts += gap <= 0;
    }
};
