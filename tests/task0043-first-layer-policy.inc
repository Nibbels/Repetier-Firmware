// One retained geometric witness: positive=admitting first flat height,
// negative=closed but retain that height for older queued tags, zero=unseen.
// INT32_MIN closes an unsupported first deposition with no admitted height.
// Foreground publication/explicit reset only. No new ISR or per-step work.
class FirstLayerTag {
    int32_t height_=0;
public:
    void reset(){height_=0;}
    bool publish(PrintLine& move,int32_t z,bool ordinaryHost,bool prime){
        move.joinFlags &= ~FLAG_JOIN_FIRST_LAYER;
        if(!ordinaryHost||prime||!move.isXOrYMove()||!(move.joinFlags&FLAG_JOIN_EXTRUDING)||height_<0)return false;
        if(move.isZMove()||z<=0||z>=oneMM||(height_&&height_!=z)){
            height_=height_?-height_:INT32_MIN;
            return false;
        }
        height_=z;
        if(!move.isEPositiveMove())return false; // fractional E intent may round to zero
        move.joinFlags|=FLAG_JOIN_FIRST_LAYER;
        return true;
    }
    bool eligible(PrintLine* move,int32_t executedZ,bool moving,bool continuous)const{
        if(!move||!moving||!continuous||move->queueTaskId()!=QueueTask::None||move->isWarmUp()
           ||!(move->joinFlags&FLAG_JOIN_FIRST_LAYER)||!move->isEPositiveMove()||!move->isXOrYMove()||move->isZMove()
           ||move->primaryAxis>Y_AXIS||move->stepsRemaining<=0||move->stepsRemaining>=move->delta[move->primaryAxis]
           ||executedZ<=0)return false;
        return height_==executedZ||height_==-executedZ;
    }
};
