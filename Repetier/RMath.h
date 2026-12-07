#pragma once

#undef min
#undef max

#include "RMathBounds.h"

namespace RMath {
    inline float min(float a, float b) {
        if (a < b)
            return a;
        return b;
    } // min

    inline float max(float a, float b) {
        if (a < b)
            return b;
        return a;
    } // max

    inline long min(long a, long b) {
        if (a < b)
            return a;
        return b;
    } // min

    inline long max(long a, long b) {
        if (a < b)
            return b;
        return a;
    } // max

    inline int min(int a, int b) {
        if (a < b)
            return a;
        return b;
    } // min

    inline int max(int a, int b) {
        if (a < b)
            return b;
        return a;
    } // max

    inline unsigned int min(unsigned int a, unsigned int b) {
        if (a < b)
            return a;
        return b;
    } // min

    inline unsigned int max(unsigned int a, unsigned int b) {
        if (a < b)
            return b;
        return a;
    } // max

    inline long sqr(long a) {
        return a * a;
    } // sqr

    inline float sqr(float a) {
        return a * a;
    } // sqr
} // namespace RMath

