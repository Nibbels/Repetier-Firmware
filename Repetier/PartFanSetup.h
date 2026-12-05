#ifndef RF_PART_FAN_SETUP_H
#define RF_PART_FAN_SETUP_H

#include "PartFanProfile.h"

namespace PartFanControl {

enum class Step : uint8_t { Idle, CarrierTest, Minimum, WaitStopped, Starting, Maximum };

struct Profile {
    Carrier carrier;
    uint8_t minimum, maximum;
};

// Serialized foreground model. The port owns the electrical output. preview()
// delivers each transition in order. Even on entry from an unknown live mode,
// preview(newMode, 0) first drives the pin LOW and resets the pulse generator
// before selecting the new mode. A positive preview never requests a kick.
// The UI owns observations and dwell time. A button can repeat adjust(+/-1).
template<class Port, uint8_t FixedCeiling = 0>
class FanSetup {
public:
    // The eight entries outlive this object and stay fixed during setup. Values
    // below 2 skip a mode. Raw 0=OFF; 255 needs explicit port/mode clearance.
    FanSetup(Port& port, const uint8_t (&ceilings)[8])
        : port_(port), ceilings_(ceilings) {}

    Step step() const { return step_; }
    Carrier carrier() const { return carrier_; }
    uint8_t level() const { return level_; }

    bool begin(Carrier firstChoice) {
        if (step_ != Step::Idle || static_cast<uint8_t>(firstChoice) >= 8) return false;
        rank_ = 0;
        preferred_ = firstChoice;
        step_ = Step::CarrierTest;
        // nextCarrier() takes ownership at OFF, even with no eligible mode.
        carrier_ = firstChoice;
        return nextCarrier();
    }

    bool nextCarrier() {
        if (step_ != Step::CarrierTest) return false;
        static const Carrier order[] = { Carrier::Pdm, Carrier::Pwm1, Carrier::Pwm7,
            Carrier::Pwm3, Carrier::Pwm5, Carrier::Pwm2, Carrier::Pwm4, Carrier::Pwm6 };
        // Rank zero tries the preferred carrier; the remaining ranks skip it.
        while (rank_ <= 8) {
            const uint8_t rank = rank_++;
            const Carrier candidate = rank == 0 ? preferred_ : order[rank - 1];
            if ((rank != 0 && candidate == preferred_) || ceiling(candidate) < 2) continue;
            carrier_ = candidate;
            setLevel(0); // The port turns OFF before switching the carrier.
            return true;
        }
        setLevel(0);
        step_ = Step::Idle;
        return false;
    }

    bool adjust(int8_t direction) {
        if (step_ != Step::CarrierTest && step_ != Step::Minimum &&
            step_ != Step::Starting && step_ != Step::Maximum) return false;
        const uint8_t low = step_ == Step::Maximum ? minimum_ : 0;
        uint8_t high = ceiling(carrier_);
        if (step_ == Step::Minimum || step_ == Step::Starting) --high;
        if (direction == 1 && level_ < high) setLevel(level_ + 1);
        else if (direction == -1 && level_ > low) setLevel(level_ - 1);
        else return false;
        if (step_ == Step::Starting) step_ = Step::Minimum;
        return true;
    }

    // The operator confirms stable, distinguishable slow and fast rotation.
    bool acceptCarrier() {
        if (step_ != Step::CarrierTest || level_ == 0) return false;
        step_ = Step::Minimum;
        const uint8_t highestMinimum = ceiling(carrier_) - 1;
        if (level_ > highestMinimum) setLevel(highestMinimum);
        return true;
    }

    bool stopForStartTest() {
        if (step_ != Step::Minimum || level_ == 0) return false;
        step_ = Step::WaitStopped;
        port_.preview(carrier_, 0); // Keep the selected level for the restart.
        return true;
    }

    // User has observed all rotors at rest and requests the trial.
    bool restartMinimum() {
        if (step_ != Step::WaitStopped) return false;
        step_ = Step::Starting;
        port_.preview(carrier_, level_);
        return true;
    }

    // User observed every rotor starting and continuing to run at this level.
    bool acceptMinimum() {
        if (step_ != Step::Starting) return false;
        minimum_ = level_;
        step_ = Step::Maximum;
        return true;
    }

    // User confirmed the level currently being previewed. Until here the old
    // profile is untouched. EEPROM transaction and normal drive are external.
    bool canSave() const {
        return step_ == Step::Maximum && validRange(minimum_, level_, ceiling(carrier_));
    }

    bool save(Profile& destination) {
        if (!canSave()) return false;
        destination = Profile{carrier_, minimum_, level_};
        cancel();
        return true;
    }

    void cancel() {
        if (step_ != Step::Idle) cancelTo(carrier_);
    }

    // Also restores the normal carrier after an exhausted search or save.
    void cancelTo(Carrier restore) {
        carrier_ = restore;
        setLevel(0);
        step_ = Step::Idle;
    }

private:
    uint8_t ceiling(Carrier carrier) const {
        return FixedCeiling ? FixedCeiling : ceilings_[static_cast<uint8_t>(carrier)];
    }

    void setLevel(uint8_t level) {
        level_ = level;
        port_.preview(carrier_, level);
    }

    Port& port_;
    const uint8_t (&ceilings_)[8];
    Step step_ = Step::Idle;
    Carrier preferred_ = Carrier::Pdm, carrier_ = Carrier::Pdm;
    uint8_t rank_ = 0, level_ = 0, minimum_ = 0;
};

struct PreviewPort { void preview(Carrier carrier, uint8_t raw); };
// All supported X24 carriers currently share this firmware ceiling.
// A future measured per-carrier limit can use the variable-ceiling model.
using SetupSession = FanSetup<PreviewPort, PreviewCeiling>;
SetupSession& setup();
bool cancelSetup();
void endSetup();
} // namespace PartFanControl

#endif
