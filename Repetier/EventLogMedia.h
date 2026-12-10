#pragma once

#include "EventLogPage.h"
#include "TwiTransfer.h"

namespace EventLog {
// Private diagnostic adapter, not a second general-purpose EEPROM driver.
// A single caller owns PageTransaction and this adapter in the foreground.
// No wait(), finishActive(), clock sampling, ISR or machine fault authority.
// While excludesDispatch() holds, the caller must service only permitted
// non-dispatching work and must exclude other 0x50 address/pointer owners.
class DiagnosticMedia {
public:
    enum class Fault : uint8_t {
        None, Transport, FrameDeadline, AddressNack, RetryWindowExpired,
        Contract, Canceled
    };
private:
    using Unit = EventLogPage::Unit;
    using Operation = EventLogPage::Operation;
    enum class Phase : uint8_t { Idle, Admission, Setup, RetrySetup, Read, Ready, Probe };
    EventLogPage::Transaction& page_;
    TwiTransfer transfer_;
    Unit unit_{};
    Phase phase_ = Phase::Idle;
    Fault fault_ = Fault::None;
    uint32_t frameAt_ = 0;
    uint32_t windowAt_ = 0;
    static constexpr uint8_t device_ = 0x50;
    // Same pending-after-service / retry-admission windows as the current
    // synchronous ExternalEeprom owner. No change to its code or budgets.
    static constexpr uint8_t frameTimeoutMs_ = 12;
    static constexpr uint8_t readyTimeoutMs_ = 10;

    bool validUnit() const {
        return unit_.data && unit_.length && unit_.length <= EventLogPage::bytes &&
               unit_.address <= EventLogPage::regionBytes - unit_.length &&
               (unit_.address % EventLogPage::pageBytes) + unit_.length <= EventLogPage::bytes &&
               (unit_.operation == Operation::Read || unit_.operation == Operation::Write);
    }
    void finish(Fault fault) {
        // Never retire the logical lease while a physical transfer owns it.
        if (transfer_.busy()) transfer_.cancel();
        phase_ = Phase::Idle;
        fault_ = fault;
        if (!page_.complete(fault == Fault::None)) fault_ = Fault::Contract;
    }
    bool startSetup(uint32_t now) {
        // Unit.data is element 2 of the actual contiguous PageTransaction
        // frame, not a separate array or an untrusted caller's pointer.
        uint8_t* const frame = unit_.data - 2;
        frame[0] = uint8_t(unit_.address >> 8);
        frame[1] = uint8_t(unit_.address);
        const uint8_t n = unit_.operation == Operation::Write ? uint8_t(unit_.length + 2) : 2;
        if (!transfer_.writeBuffer(device_, frame, n, now)) return false;
        frameAt_ = now;
        phase_ = Phase::Setup;
        return true;
    }
    void retryOrFail(uint32_t now, Phase retry) {
        // Only a completed SLA+W NACK and STOP permit a retry. A timeout,
        // arbitration loss, uncertain data write or read NACK does not.
        if (!transfer_.addressNacked()) finish(Fault::Transport);
        else if (now - windowAt_ >= readyTimeoutMs_) finish(Fault::AddressNack);
        else phase_ = retry;
    }
public:
    explicit DiagnosticMedia(EventLogPage::Transaction& page) : page_(page) {}
    DiagnosticMedia(const DiagnosticMedia&) = delete;
    DiagnosticMedia& operator=(const DiagnosticMedia&) = delete;
    bool pending() const { return phase_ != Phase::Idle; }
    bool ownsFrame() const { return transfer_.busy(); }
    // An initial denied admission has not touched the bus/pointer. Once
    // admitted, hold the outer dispatch exclusion through the media unit.
    // The physical bus is free between ready probes, so DMS may progress.
    bool excludesDispatch() const { return pending() && phase_ != Phase::Admission; }
    Fault fault() const { return fault_; }

    void cancel() {
        if (pending()) finish(Fault::Canceled);
    }

    // One foreground visit: at most one TWI service event and one new frame
    // admission. allowNew only governs initial admission; it may never
    // strand an already admitted unit. Caller handles terminal precedence.
    void service(uint32_t now, bool allowNew) {
        if (fault_ != Fault::None) return;
        if (phase_ == Phase::Idle) {
            if (!allowNew || !page_.request(unit_)) return;
            if (!validUnit()) { finish(Fault::Contract); return; }
            phase_ = Phase::Admission;
        }
        if (phase_ == Phase::Admission) {
            if (allowNew && startSetup(now)) windowAt_ = now;
            return;
        }
        if (phase_ == Phase::RetrySetup || phase_ == Phase::Ready) {
            // No new retry after the established window, including if a
            // foreign transfer consumed it. Do not label such a missed
            // admission as observed physical address NACK at the deadline.
            if (now - windowAt_ >= readyTimeoutMs_) {
                finish(Fault::RetryWindowExpired); return;
            }
            if (phase_ == Phase::RetrySetup) startSetup(now);
            else if (transfer_.probe(device_, now)) {
                frameAt_ = now;
                phase_ = Phase::Probe;
            }
            return;
        }
        transfer_.service(now);
        if (transfer_.busy()) {
            if (now - frameAt_ >= frameTimeoutMs_) finish(Fault::FrameDeadline);
            return;
        }
        // A physically completed STOP wins over elapsed-time observation,
        // consistent with the existing synchronous owner. No new frame is
        // launched after failure except completed address-NACK retries.
        switch (phase_) {
        case Phase::Setup:
            if (!transfer_.succeeded()) { retryOrFail(now, Phase::RetrySetup); return; }
            if (unit_.operation == Operation::Write) {
                // STOP started programming. Yield the bus during tWR;
                // core completion is forbidden until a ready probe ACKs.
                windowAt_ = now;
                phase_ = Phase::Ready;
            } else {
                // No dispatch or unrelated 0x50 setup between pointer
                // STOP and read admission. Foreground-only owner.
                if (!transfer_.readBuffer(device_, unit_.data, unit_.length, now)) {
                    finish(Fault::Contract); return;
                }
                frameAt_ = now;
                phase_ = Phase::Read;
            }
            return;
        case Phase::Read:
            finish(transfer_.succeeded() ? Fault::None : Fault::Transport);
            return;
        case Phase::Probe:
            if (transfer_.succeeded()) finish(Fault::None);
            else retryOrFail(now, Phase::Ready);
            return;
        default:
            finish(Fault::Contract);
            return;
        }
    }
};
} // namespace EventLog
