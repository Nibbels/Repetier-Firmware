#pragma once

// SenseOffset's selected executed-height policy. Include after the prepared
// move representation (PrintLine, QueueTask, join flags, axis constants).
// The owner supplies calibrated steps for 1 mm; never derive the bound
// from a fixed board-specific step count.
// Publication only marks provenance. Actual slot activation changes the
// minimum and publishes a sticky reset on Lower. The caller revokes in the
// same short transaction on Lower. ADC, floating-point and S stay foreground.
constexpr uint8_t FLAG_JOIN_FIRST_LAYER = 32;

class FirstModelLayer {
    // INT32_MIN retires the reference; zero means no executed eligible height.
    // Step activation and foreground share this word. Callers hold the short
    // observation transaction for publication, activation and snapshots.
    volatile int32_t minimum_=INT32_MIN;
    volatile int32_t oneMillimeter_=0;
    volatile bool resetPending_=false;
    bool unused_=true;
    static bool candidate(PrintLine* move){
        return move&&move->queueTaskId()==QueueTask::None&&!move->isWarmUp()
            &&(move->joinFlags&FLAG_JOIN_FIRST_LAYER)&&move->isEPositiveMove()
            &&move->isXOrYMove()&&!move->isZMove();
    }
public:
    enum class Change {None,First,Lower};
    bool unusedOpening()const{return unused_;}
    int32_t minimumHeight()const{return minimum_;}
    bool resetPending()const{return resetPending_;}
    // Take at the START of foreground reset work, under the observation lock.
    // Another lower activation during that work must retain its own request.
    bool takeResetLocked(){const bool pending=resetPending_;resetPending_=false;return pending;}
    // Reference/selection boundaries never erase an unconsumed lower reset.
    void loseReference(){minimum_=INT32_MIN;}
    void beginSelection(){minimum_=INT32_MIN;unused_=true;}
    static bool hasModelIntent(PrintLine& move,bool ordinaryHost,bool prime){
        return ordinaryHost&&!prime&&move.isXOrYMove()&&(move.joinFlags&FLAG_JOIN_EXTRUDING);
    }
    bool publish(PrintLine& move,int32_t z,bool ordinaryHost,bool prime,bool supported,int32_t oneMM){
        move.joinFlags&=~FLAG_JOIN_FIRST_LAYER;
        const bool model=hasModelIntent(move,ordinaryHost,prime);
        if(!model)return false;
        oneMillimeter_=oneMM;
        if(unused_){
            unused_=false;
            minimum_=supported?0:INT32_MIN;
        }else if(!supported)loseReference();
        // A high/XYZ prefix is geometrically ineligible, not a permanent close.
        // Fractional E intent without an actual E step cannot execute a reset.
        if(minimum_<0||move.isZMove()||z<=0||z>=oneMM||!move.isEPositiveMove())return false;
        move.joinFlags|=FLAG_JOIN_FIRST_LAYER;
        return true;
    }
    Change activate(PrintLine& move,int32_t executedZ){
        if(minimum_<0||!candidate(&move)||executedZ<=0||executedZ>=oneMillimeter_)return Change::None;
        if(!minimum_){minimum_=executedZ;return Change::First;}
        if(executedZ<minimum_){minimum_=executedZ;resetPending_=true;return Change::Lower;}
        return Change::None;
    }
    // At a seamless activation the new slot has not emitted its first step.
    // Its immutable geometry can preserve an existing continuous observation.
    bool continuesAtMinimum(PrintLine* move,int32_t z)const{
        return !resetPending_&&minimum_>0&&z==minimum_&&candidate(move)&&move->primaryAxis<=Y_AXIS;
    }
    bool eligible(PrintLine* move,int32_t z,bool moving,bool continuous)const{
        return moving&&continuous&&continuesAtMinimum(move,z)&&move->stepsRemaining>0
            &&move->stepsRemaining<move->delta[move->primaryAxis];
    }
    // Foreground callers hold the observation lock. The existing friend owns
    // this query; callers never receive the mutable active queue slot.
    bool activeAtMinimum(int32_t z,bool requireExecuted)const;
};
