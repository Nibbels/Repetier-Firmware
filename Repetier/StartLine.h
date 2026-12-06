#ifndef START_LINE_H
#define START_LINE_H

class GCode;

class StartLine {
public:
    bool active() const { return phase_ != Phase::Idle; }
    bool skipRequested() const { return phase_ == Phase::SkipRequested; }
    // Only the foreground's accepted Play action may request a skip.
    // The pause owner handles Resume before calling this method.
    bool requestSkip() {
        if (!active()) return false;
        phase_ = Phase::SkipRequested;
        return true;
    }
    void run(GCode& command);

private:
    void runPrepared(GCode& command);
    enum class Phase : unsigned char { Idle, Running, SkipRequested };
    Phase phase_ = Phase::Idle;
};

#endif
