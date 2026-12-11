// Private comparison only. Reuse the qualified geometric tag; one bool
// records whether this selection may still establish its first model layer.
// No ISR, EEPROM, producer counter or per-slot generation is introduced.
#include "task0043-first-layer-policy.inc"
class FirstModelLayer {
    FirstLayerTag layer_;
    bool unused_=true;
public:
    bool unusedOpening()const{return unused_;}
    void loseReference(){layer_.retire();}
    void beginSelection(){layer_.retire();unused_=true;}
    bool publish(PrintLine& move,int32_t z,bool ordinaryHost,bool prime,bool supported){
        move.joinFlags&=~FLAG_JOIN_FIRST_LAYER;
        const bool model=ordinaryHost&&!prime&&move.isXOrYMove()
            &&(move.joinFlags&FLAG_JOIN_EXTRUDING);
        if(!model)return false;
        if(unused_){
            unused_=false;
            if(supported)layer_.reset();else layer_.retire();
        }else if(!supported)layer_.retire();
        return layer_.publish(move,z,ordinaryHost,prime);
    }
    bool eligible(PrintLine* move,int32_t z,bool moving,bool continuous)const{
        return layer_.eligible(move,z,moving,continuous);
    }
};
