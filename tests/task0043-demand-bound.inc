// Research only. A saturating count of independently observed positive
// queued base-add effects is a lower bound, not a velocity estimate.
// The independent no-discard/reverse/owner and coherent Q endpoints are
// premises; never use this to infer material output or peak pressure.
class DemandLowerBound {
    uint8_t count_=0;
public:
    void clear(){count_=0;}
    void note(bool positive){if(positive&&count_!=UINT8_MAX)++count_;}
    void merge(const DemandLowerBound& other){
        const uint16_t sum=uint16_t(count_)+other.count_;
        count_=sum>UINT8_MAX?UINT8_MAX:uint8_t(sum);
    }
    uint8_t count()const{return count_;}
    bool positiveNet(int64_t debt,bool bitOnly)const{
        return count_&&int64_t(bitOnly?1:count_)>debt;
    }
};

static void demandBoundControls(){
    unsigned cases=0,exact=0,bit=0,byte=0;
    for(unsigned total:{0U,1U,2U,14U,15U,16U,254U,255U,256U,512U})
    for(unsigned split:{0U,total/2,total})
    for(int32_t debt:{-98000,-2,-1,0,1,2,14,15,16,253,254,255,256,511,512,98000}){
        DemandLowerBound first,second;
        for(unsigned n=0;n<total;++n){
            auto& target=n<split?first:second;
            target.note(false);target.note(true);
        }
        assert(first.count()==std::min(split,255U));
        assert(second.count()==std::min(total-split,255U));
        first.merge(second);
        assert(first.count()==std::min(total,255U));
        const bool truth=total&&int64_t(total)>debt;
        const bool small=first.positiveNet(debt,true),large=first.positiveNet(debt,false);
        assert(small==(total&&debt<1));
        assert(large==(total&&int64_t(std::min(total,255U))>debt));
        assert(!small||large);assert(!large||truth);
        exact+=truth;bit+=small;byte+=large;++cases;
        first.clear();assert(!first.count()&&!first.positiveNet(-1,false));
    }
    assert(cases==480&&bit<byte&&byte<exact);
    std::printf("Task0043 demand lower-bound controls: cases=%u exact=%u bit=%u byte=%u PASS (supplied ledger bounds)\n",cases,exact,bit,byte);
}
