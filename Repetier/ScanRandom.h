#ifndef SCAN_RANDOM_H
#define SCAN_RANDOM_H

#include <stdlib.h>

// Preserve the historical scan distribution and AVR-libc random() state.
// Callers supply small signed scan coordinates/indices, not arbitrary
// full-width intervals. Empty intervals do not consume a random value.
inline long scanRandomRange(long first, long end) {
    if (end <= first) return first;
    const unsigned long span = static_cast<unsigned long>(end - first);
    return first + static_cast<long>(static_cast<unsigned long>(::random()) % span);
}

#endif
