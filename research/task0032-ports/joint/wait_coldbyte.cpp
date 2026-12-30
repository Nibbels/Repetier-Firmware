// RF2000-X44. Host storage policy on a 4096-byte synthetic linked-AVR seed.
// Enumerate any number of completed repair bytes, then one torn byte.
#define NUM_EXTRUDER 1
#include "EepromZoneRecovery.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <set>
#include <vector>

#ifdef NDEBUG
#error Assertions required
#endif
using namespace EepromZones;
using Bank = std::array<uint8_t, End-Base>;
constexpr uint16_t Profile = 0x0e10;

struct Device {
    Bank bank;
    std::vector<Bank> writes;
    uint8_t read(uint16_t at) const { return bank.at(at-Base); }
    void update(uint16_t at, uint8_t value) {
        assert(read(at) != value);
        bank.at(at-Base) = value;
        writes.push_back(bank);
    }
};

struct Source {
    Bank bank;
    bool operator()(uint8_t id, uint8_t *out, uint8_t n) const {
        assert(n == length(id));
        memcpy(out, &bank.at(address(id) + PayloadOffset - Base), n);
        return true;
    }
};
using Engine = Storage<Device>;
static Source defaults;
static Bank accepted, saved;
static unsigned trials, ordinaryCleared, autoRecords;

static uint32_t verify(Engine &store, const Device &d) {
    auto state = store.inspect();
    assert(state.clean && state.headerValid && state.masterValid && state.alertsValid);
    assert(!state.uncertain && !state.invalid && !state.eligible(BedSafety));
    assert(d.read(address(BedSafety)+PayloadOffset) == 0);
    return state.alerts;
}

static void interrupt(const Bank &before, const Bank &after, bool menu) {
    size_t index = before.size();
    for (size_t i = 0; i < before.size(); ++i)
        if (before[i] != after[i]) {
            assert(index == before.size());
            index = i;
        }
    assert(index < before.size());
    Device cut;
    Engine reboot(cut, Profile);
    for (unsigned raw = 0; raw < 256; ++raw) {
        ++trials;
        cut.bank = before;
        cut.bank[index] = raw;
        cut.writes.clear();
        const bool acknowledged = cut.bank == accepted;
        const bool autoMode = cut.bank == saved;
        assert(recover(reboot, defaults));
        const auto alerts = verify(reboot, cut);
        if (alerts == blockBit(BedSafety)) {
            assert(menu && (acknowledged || autoMode) && cut.writes.empty());
            ++ordinaryCleared;
        } else {
            assert(!autoMode && !acknowledged && (alerts & ~blockBit(BedSafety)));
        }
        autoRecords += autoMode;
        const auto &expected = autoMode ? saved : defaults.bank;
        // Exact feature records, including the port byte, and directory CRC.
        for (size_t i = 0; i < expected.size(); ++i)
            if (i < 14 || i >= 32) assert(cut.bank[i] == expected[i]);
    }
}

int main() {
    std::array<uint8_t, 4096> input;
    assert(fread(input.data(), 1, input.size(), stdin) == input.size() && getchar() == EOF);
    memcpy(defaults.bank.data(), input.data()+Base, defaults.bank.size());
    Device device;
    device.bank = defaults.bank;
    Engine store(device, Profile);
    assert(verify(store, device) == AllAlerts);
    assert(acknowledgeOrdinary(store, AllAlerts) && device.writes.size() == 6);
    accepted = device.bank;
    Source next = defaults;
    auto &mode = next.bank.at(address(Ports)+PayloadOffset+2-Base);
    assert(mode == 0);
    mode = 2;
    assert(store.commit(blockBit(Ports), next) && device.writes.size() == 21);
    saved = device.bank;
    // Only the two completed user operations clear ordinary warnings.
    // They are controls, not seeds for interrupted recovery.
    std::set<Bank> seen, pending{defaults.bank};
    Bank previous = defaults.bank;
    for (const auto &bank : device.writes) {
        interrupt(previous, bank, true);
        if (bank != accepted && bank != saved) pending.insert(bank);
        previous = bank;
    }
    assert(pending.size() == 20);
    unsigned repairs = 0;
    while (!pending.empty()) {
        seen.insert(pending.begin(), pending.end());
        std::set<Bank> todo;
        for (const auto &bank : pending) {
            device.bank = bank;
            device.writes.clear();
            assert(recover(store, defaults));
            assert(verify(store, device) != blockBit(BedSafety));
            previous = bank;
            for (const auto &snapshot : device.writes) {
                interrupt(previous, snapshot, false);
                if (!seen.count(snapshot)) todo.insert(snapshot);
                previous = snapshot;
                ++repairs;
            }
        }
        printf("COLD_BYTE states %zu new %zu repairs %u trials %u\n", pending.size(), todo.size(), repairs, trials);
        fflush(stdout);
        pending.swap(todo);
    }
    assert(seen.size() == 315 && repairs == 2505 && trials == 256 * (repairs+21));
    // ACK final byte = accepted, first Port byte = unchanged,
    // Port final byte = saved. No interrupted repair may clear the alert.
    assert(ordinaryCleared == 3 && autoRecords == 1);
    printf("COLD_BYTE ordinaryCleared %u Auto %u releaseProof=False\n", ordinaryCleared, autoRecords);
}
