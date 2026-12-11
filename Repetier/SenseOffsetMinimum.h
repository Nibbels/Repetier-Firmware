#pragma once

// SenseOffset's selected executed-height policy. Include after the prepared
// move representation (PrintLine, QueueTask, join flags, axis constants).
// The owner supplies calibrated steps for 1 mm; never derive the bound
// from a fixed board-specific step count.
// Publication only marks provenance. The minimum changes at actual slot
// activation; the caller must publish a sticky reset and revoke observations
// immediately on Lower. ADC, floating-point and S work stay in foreground.
constexpr uint8_t FLAG_JOIN_FIRST_LAYER = 32;

class FirstModelLayer {
    // INT32_MIN retires the reference; zero means no executed eligible height.
    // Step activation and foreground share this word. Callers hold the short
    // observation transaction for publication, activation and snapshots.
    volatile int32_t minimum_=INT32_MIN;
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
    void loseReference(){minimum_=INT32_MIN;}
    void beginSelection(){minimum_=INT32_MIN;unused_=true;}
    bool publish(PrintLine& move,int32_t z,bool ordinaryHost,bool prime,bool supported,int32_t oneMM){
        move.joinFlags&=~FLAG_JOIN_FIRST_LAYER;
        const bool model=ordinaryHost&&!prime&&move.isXOrYMove()
            &&(move.joinFlags&FLAG_JOIN_EXTRUDING);
        if(!model)return false;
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
    Change activate(PrintLine& move,int32_t executedZ,int32_t oneMM){
        if(minimum_<0||!candidate(&move)||executedZ<=0||executedZ>=oneMM)return Change::None;
        if(!minimum_){minimum_=executedZ;return Change::First;}
        if(executedZ<minimum_){minimum_=executedZ;return Change::Lower;}
        return Change::None;
    }
    bool eligible(PrintLine* move,int32_t z,bool moving,bool continuous)const{
        return moving&&continuous&&minimum_>0&&z==minimum_&&candidate(move)
            &&move->primaryAxis<=Y_AXIS&&move->stepsRemaining>0
            &&move->stepsRemaining<move->delta[move->primaryAxis];
    }
};
