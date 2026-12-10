#pragma once
#include "EventLogPage.h"
#include "ThermalEventSource.h"
#include "ThermalEmergency.h"
#include "CompactEvent.h"

namespace EventLog {
static_assert(Format::PayloadBytes == EventLogPage::payloadBytes, "page evidence geometry");

// Identity uses stable diagnostic reason/channel plus discrete context, never
// timestamps, measurements or rendered strings. Unknown identities are not
// eligible for repeat coalescing, even when their bytes happen to match.
struct RunKey {
    uint8_t id = 0, qualifier = 0;
    bool matches(RunKey other) const {
        return id && id == other.id && qualifier == other.qualifier;
    }
};
inline RunKey runKey(uint8_t id, uint8_t operation, uint8_t contributors) {
    RunKey k;
    const uint8_t reason = id & 63;
    if (reason >= 1 && reason <= 11) k.id = id;
    else if (isScanReason(reason) && Channel(id >> 6) == Channel::System &&
             (operation == uint8_t(ScanContext::HeatBed) || operation == uint8_t(ScanContext::ZOffset))) {
        k.id = id; k.qualifier = operation;
    } else if (reason == sharedThermalFaultReason && Channel(id >> 6) == Channel::System &&
               (contributors == 3 || contributors == 5 || contributors == 6 || contributors == 7)) {
        k.id = id; k.qualifier = contributors;
    }
    return k;
}
template<class Source> RunKey sourceKey(const Source& s) {
    return runKey(s.byte(Format::Id), s.byte(Format::Context + Format::ScanOperation),
                  s.byte(Format::Valid + 1) >> 4);
}
// Caller has already verified the full page via Transaction::readRecord.
inline RunKey payloadKey(const uint8_t* p) {
    return runKey(p[Format::Id], p[Format::Context + Format::ScanOperation], p[Format::Valid + 1] >> 4);
}
template<class Source> void copyEvidence(const Source& s, uint8_t (&p)[Format::PayloadBytes]) {
    for (uint8_t i = 0; i < Format::PayloadBytes; ++i) p[i] = s.byte(i);
}

// One compact pending run, not a general event queue. The original source
// survives while any accepted occurrence in that run remains uncommitted.
// A different unadmitted event is a known gap, not an invitation to merge
// later repeats across it. Drop count is RAM-only diagnostic evidence.
class ScanRun {
    CompactEvent first_;
    uint32_t count_ = 0, leased_ = 0, lost_ = 0;
    bool forceNew_ = false, gapAfter_ = false, failed_ = false;
public:
    bool pending() const { return count_ != 0; }
    bool failed() const { return failed_; }
    uint32_t pendingCount() const { return count_; }
    uint32_t leasedCount() const { return leased_; }
    uint32_t lostCount() const { return lost_; }
    bool forceNew() const { return forceNew_; }
    const CompactEvent& source() const { return first_; }

    // Known intervening event (e.g. distinct admitted thermal evidence).
    // Already accepted occurrences still belong to their original run.
    void breakSequence() {
        if (pending()) gapAfter_ = true;
        else forceNew_ = true;
    }
    bool submit(ScanAbort reason, ScanContext operation, uint32_t now) {
        CompactEvent incoming;
        if (failed_ || !incoming.admitScan(reason, operation, now)) return false;
        if (!pending()) {
            first_ = incoming; count_ = 1; return true;
        }
        if (!gapAfter_ && first_.id == incoming.id && first_.context == incoming.context) {
            count_ = EventLogPage::satAdd(count_, 1); return true;
        }
        lost_ = EventLogPage::satAdd(lost_, 1);
        gapAfter_ = true;
        return false;
    }
    // The writer selects 1 for a new base or the currently accepted batch
    // for a same-run checkpoint. No mutation of the in-flight write count.
    bool lease(uint32_t count) {
        if (failed_ || leased_ || !count || count > count_) return false;
        leased_ = count; return true;
    }
    // Only after verified media completion (or an already saturated durable
    // count). Failure stays terminal; never blindly replay an uncertain write.
    bool complete(bool ok) {
        if (!leased_) return false;
        if (!ok) { failed_ = true; leased_ = 0; return true; }
        count_ -= leased_; leased_ = 0;
        forceNew_ = false;
        if (!count_) {
            first_.clear(); forceNew_ = gapAfter_; gapAfter_ = false;
        }
        return true;
    }
};

// Preserve the existing first/first-fire ledger capture contract. No sensor
// reads, no ledger mutation, no repeated polling of a latched event counted
// as a new occurrence. This cursor is retired only by the media owner.
template<uint8_t HeaterCount> class ThermalRun {
    enum class Capture : uint8_t { First, Fire, Done };
    Capture phase_ = Capture::First;
    bool leased_ = false, failed_ = false;
    using Ledger = ThermalEmergency::Ledger<HeaterCount>;
    using Record = ThermalEmergency::Record;
    const Record* selected(const Ledger& ledger) const {
        if (!ledger.active() || phase_ == Capture::Done) return nullptr;
        if (phase_ == Capture::First) return &ledger.first();
        return thermalReason(ledger.firstFire().cause) ? &ledger.firstFire() : nullptr;
    }
public:
    bool pending(const Ledger& ledger) const { return !failed_ && selected(ledger); }
    bool leased() const { return leased_; }
    bool failed() const { return failed_; }
    bool lease(const Ledger& ledger, uint8_t (&payload)[Format::PayloadBytes]) {
        if (failed_ || leased_) return false;
        const auto* r = selected(ledger);
        if (!r) return false;
        ThermalSource<Record, HeaterCount> source(*r);
        if (!validId(source.byte(Format::Id))) return false;
        copyEvidence(source, payload); leased_ = true; return true;
    }
    bool complete(const Ledger& ledger, bool ok) {
        if (!leased_) return false;
        leased_ = false;
        if (!ok) { failed_ = true; return true; }
        const auto& first = ledger.first();
        const auto& fire = ledger.firstFire();
        phase_ = phase_ == Capture::Fire ||
            (first.channel == fire.channel && first.cause == fire.cause) ? Capture::Done : Capture::Fire;
        return true;
    }
};
} // namespace EventLog
