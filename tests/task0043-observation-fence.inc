// A single block owns the sticky state until discard or commit. Every
// operation uses the same IRQ exclusion as the effect/observation owner.
// This is a test-only protocol, NOT installed in any production owner.
class Fence {
    enum class Phase : uint8_t { Idle, Collecting, Prepared, Revoked };
    volatile Phase phase_=Phase::Idle;
public:
    bool beginLocked(){assert(!interruptsEnabled);if(phase_!=Phase::Idle)return false;phase_=Phase::Collecting;return true;}
    bool prepareLocked(){assert(!interruptsEnabled);if(phase_!=Phase::Collecting)return false;phase_=Phase::Prepared;return true;}
    void revokeLocked(){assert(!interruptsEnabled);if(phase_!=Phase::Idle)phase_=Phase::Revoked;}
    bool takeLocked(){assert(!interruptsEnabled);bool valid=phase_==Phase::Prepared;phase_=Phase::Idle;return valid;}
    void discardLocked(){assert(!interruptsEnabled);phase_=Phase::Idle;}
};
static_assert(sizeof(Fence)==1,"test fence is a single byte");
