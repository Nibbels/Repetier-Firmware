// Host-only byte interruption replay. Compile against the matching firmware
// checkout. Other features carry deterministic storage data, not live settings.
#include "EepromZoneRecovery.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>

#ifdef NDEBUG
#error Assertions required
#endif
using namespace EepromZones;
using Record = std::array<uint8_t, 5>;
constexpr uint16_t profile = PORT_PROFILE;
constexpr bool compact = profile == 0x0d10;
static_assert((NUM_EXTRUDER == 1 && (compact || profile == 0x0e10)) ||
              (NUM_EXTRUDER == 2 && (profile == 0x0e20 || profile == 0x0f20)), "unexpected profile");

struct Data {
    Record ports;
    bool operator()(uint8_t id, uint8_t* out, uint8_t size) const {
        assert(size == length(id));
        if (id == Ports) {
            assert(size == ports.size());
            memcpy(out, ports.data(), size);
        } else {
            memset(out, id, size);
        }
        return true;
    }
};
static Data defaults = {{{0, 0, 0, compact ? 0 : 2, 0}}};

struct Device {
    std::array<uint8_t, End-Base> bytes;
    unsigned writes = 0, stuck = 0;
    bool tracking = false;
    struct Write { uint16_t position; uint8_t value; } log[64]{};

    Device() {
        for (size_t i = 0; i < bytes.size(); ++i) bytes[i] = uint8_t(17*i+73);
    }
    uint8_t read(uint16_t p) const {
        assert(Base <= p && p < End);
        assert(!(0x0a60 <= p && p < 0x0a80) && !(0x0ac0 <= p && p < 0x0ae0));
        return bytes[p-Base];
    }
    void update(uint16_t p, uint8_t v) {
        assert(read(p) != v);
        if (tracking) {
            assert(blockOf(p) == Admin || blockOf(p) == Ports);
            assert(writes < 64);
            log[writes++] = {p, v};
            if (writes == stuck) return;
        }
        bytes[p-Base] = v;
    }
};
using Engine = Storage<Device>;

static Record restored(Engine& engine) {
    Record out;
    assert(engine.readBlock(Ports, out.data(), out.size()));
    return out;
}

static unsigned long interrupted, repaired, stuck, changes, revoked;
static uint8_t initialCutoff;

static void checkCutoff(Engine& boot, const Inspection& state) {
    if (!state.eligible(BedSafety)) return;
    uint8_t value = 0;
    assert(initialCutoff && boot.readBlock(BedSafety, &value, 1));
    assert(value == initialCutoff);
}
static void checkBoot(Device& dev, const Data& old, const Data& next) {
    Engine boot(dev, profile);
    const auto state = boot.inspect();
    checkCutoff(boot, state);
    const auto plan = recoveryPlan(state);
    assert(plan.kind != RecoveryKind::Reset);
    if (state.eligible(Ports)) {
        const auto value = restored(boot);
        assert(value == old.ports || value == next.ports);
    }
    if (plan.kind == RecoveryKind::Repair) {
        ++repaired;
        assert(recover(boot, defaults));
    }
    const auto after = plan.kind == RecoveryKind::None ? state : boot.inspect();
    assert(after.clean && after.headerValid && after.masterValid && after.alertsValid);
    assert(!after.uncertain && !after.invalid);
    checkCutoff(boot, after);
    if (initialCutoff && !after.eligible(BedSafety)) ++revoked;
    const auto value = restored(boot);
    if (plan.mask & blockBit(Ports)) {
        assert(!after.eligible(Ports) && (after.alerts & blockBit(Ports)));
        assert(value == defaults.ports);
    } else {
        assert(value == old.ports || value == next.ports);
    }
}

static void transition(const Device& base, const Data& old, Data next) {
    Device finished = base;
    Engine store(finished, profile);
    assert(store.commit(blockBit(Ports), next));
    assert(finished.writes && store.inspect().eligible(Ports) && restored(store) == next.ports);
    assert(store.inspect().eligible(BedSafety) == bool(initialCutoff));
    checkCutoff(store, store.inspect());
    ++changes;
    Device prefix = base;
    for (unsigned i = 0; i < finished.writes; ++i) {
        const auto w = finished.log[i];
        // At this write the EEPROM can still contain the original byte,
        // the intended byte, or any of the other 254 possible values.
        for (unsigned torn = 0; torn < 256; ++torn) {
            Device cut = prefix;
            cut.tracking = false;
            cut.bytes[w.position-Base] = torn;
            checkBoot(cut, old, next);
            ++interrupted;
        }
        Device failed = base;
        failed.stuck = i+1;
        Engine retry(failed, profile);
        assert(!retry.commit(blockBit(Ports), next));
        assert(failed.bytes == prefix.bytes);
        failed.tracking = false;
        checkBoot(failed, old, next);
        ++stuck;
        prefix.bytes[w.position-Base] = w.value;
    }
    assert(prefix.bytes == finished.bytes);
}

static void exercise(uint8_t cutoff) {
    initialCutoff = cutoff;
    interrupted = repaired = stuck = changes = revoked = 0;
    const unsigned combinations = compact ? 6 : 162;
    const unsigned counts[] = {3, compact ? 1U : 3U, compact ? 1U : 3U, compact ? 1U : 3U, 2};
    for (unsigned i = 0; i < combinations; ++i) {
        Data old = defaults;
        unsigned digits = i;
        for (unsigned field = 0; field < 5; ++field) {
            old.ports[field] = digits % counts[field];
            digits /= counts[field];
        }
        assert(!digits);
        Device base;
        Engine store(base, profile);
        assert(store.initialize(old) && store.inspect().eligible(Ports) && restored(store) == old.ports);
        if (profile == 0x0e10) {
            Device previous;
            Engine cooler(previous, 0x0e11);
            assert(cooler.initialize(old));
            Engine shared(previous, profile);
            assert(recoveryPlan(shared.inspect()).kind == RecoveryKind::Reset);
            assert(recover(shared, defaults));
            assert(restored(shared) == defaults.ports && !shared.inspect().eligible(BedSafety));
        }
        if (initialCutoff) assert(commissionBed(store, initialCutoff));
        assert(store.inspect().eligible(BedSafety) == bool(initialCutoff));
        base.tracking = true;
        assert(store.commit(blockBit(Ports), old) && !base.writes);
        for (unsigned field = 0; field < 5; ++field)
            for (unsigned value = 0; value < counts[field]; ++value) {
                if (old.ports[field] == value) continue;
                Data next = old;
                next.ports[field] = value;
                transition(base, old, next);
            }
    }
    assert(changes == combinations * (compact ? 3U : 9U) && interrupted == 256 * stuck);
    printf("%04x cutoff %u initial %u changes %lu interrupted %lu stuck %lu repairs %lu revoked %lu PASS\n",
           unsigned(profile), unsigned(initialCutoff), combinations, changes, interrupted, stuck, repaired, revoked);
}

int main() {
    exercise(0);
    exercise(85);
}
