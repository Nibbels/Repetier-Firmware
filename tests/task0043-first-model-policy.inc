// Selected private minimum-height policy. Publication records only eligible
// ordinary-host provenance. The minimum changes once at actual segment
// activation, including a segment too short for foreground observation.
// The activation owner handles a Lower result by publishing a sticky reset
// request and revoking old observations. Float/S/ADC work belongs to foreground.
// No per-step work, EEPROM or per-slot generation is introduced here.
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
    bool publish(PrintLine& move,int32_t z,bool ordinaryHost,bool prime,bool supported){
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
    Change activate(PrintLine& move,int32_t executedZ){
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
