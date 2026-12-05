#include "GestureKey.h"

#include <cassert>
#include <cstdio>

using partfan::GestureKey;
using E = partfan::KeyEvent;
using L = partfan::KeyLevel;

static void ordinaryPressHoldRelease() {
    GestureKey key;
    assert(!key.armed());
    // The opening press and its release must not become an observation.
    assert(key.sample(L::Ok, 10, 300) == E::None);
    assert(key.sample(L::None, 305, 315) == E::None);
    assert(!key.armed());
    assert(key.sample(L::None, 305, 316) == E::None && key.armed());
    assert(key.sample(L::Ok, 400, 410) == E::None);
    assert(key.sample(L::Ok, 400, 411) == E::OkDown && !key.armed());
    for (unsigned now = 412; now < 2000; now += 10)
        assert(key.sample(L::Ok, 400, now) == E::None);
    assert(key.sample(L::None, 2000, 2010) == E::None);
    assert(key.sample(L::None, 2000, 2011) == E::OkUp && key.armed());
    assert(key.sample(L::None, 2000, 2200) == E::None);
}

static void interruptions() {
    GestureKey key;
    assert(key.sample(L::None, 0, 11) == E::None);
    assert(key.sample(L::Ok, 40, 60) == E::OkDown);
    assert(key.sample(L::Other, 70, 81) == E::Interrupted);
    assert(key.sample(L::None, 100, 120) == E::None);
    assert(key.sample(L::Ok, 200, 220) == E::OkDown);
    assert(key.sample(L::Other, 230, 231) == E::None);
    assert(key.sample(L::None, 233, 245) == E::Interrupted);
    assert(key.sample(L::Ok, 260, 275) == E::OkDown);
    // The foreground missed an intervening release. This is a new press
    // identity; synthesizing the absent release would save an unobserved max.
    assert(key.sample(L::Ok, 300, 320) == E::Interrupted);
    assert(key.sample(L::Ok, 300, 400) == E::None);
    assert(key.sample(L::None, 500, 530) == E::None);
    assert(key.sample(L::Ok, 600, 625) == E::OkDown);
    assert(key.sample(L::Back, 650, 655) == E::None);
    assert(key.sample(L::Back, 650, 675) == E::Back);
    assert(key.sample(L::Back, 650, 700) == E::None);
    assert(key.sample(L::None, 705, 720) == E::None);
    key.reset();
    assert(key.sample(L::Back, 730, 741) == E::Back);
}

static void wrapAndMissedTap() {
    GestureKey key;
    assert(key.sample(L::None, 0xffffffc0u, 0xffffffd0u) == E::None);
    assert(key.sample(L::Ok, 0xfffffff8u, 3) == E::OkDown);
    assert(key.sample(L::None, 20, 32) == E::OkUp);
    // A tap both pressed and released between snapshots cannot be replayed.
    assert(key.sample(L::None, 100, 120) == E::None);
    key.reset();
    assert(key.sample(L::Ok, 120, 1000) == E::None);
}

int main() {
    ordinaryPressHoldRelease();
    interruptions();
    wrapAndMissedTap();
    std::puts("PASS: neutral arming, stable press/release, no repeat, Back, ambiguous input and rollover");
}
