// Research only: compare demand and pin-pulse evidence on the SAME
// already-qualified scalar force blocks. No new controller or rate gate.
struct TaggedDemandInterval {
    unsigned marked,base,reverse,forwardPulses,reversePulses;
    int32_t beforeQ,afterQ;
};
class TaggedDemandComparison {
    FreshBlock policy;
    bool open=false,dirty=true,marked=false,haveRow=false,ledgerContinuous=true;
    unsigned base=0,reverse=0,forwardPulses=0,reversePulses=0;
    int32_t beforeQ=0,afterQ=0;
    bool blockMarked=false,every=true,seen=false;
    unsigned blockBase=0,blockForward=0,blockReverse=0,weight=0;
    int32_t blockBefore=0,blockAfter=0;
    uint16_t lastSequence=0;
    uint32_t lastRead=0;
    void resetBlock(){
        policy.revoke();weight=blockBase=blockForward=blockReverse=0;
        blockMarked=seen=false;every=true;
    }
public:
    unsigned publications=0,admitted=0,empty=0,blocks=0,positive=0,allPositive=0;
    unsigned nonpositiveNet=0,positiveWithoutNet=0,reverseBlocks=0,maxDebtChange=0;
    void interval(const TaggedDemandInterval& e,uint8_t mask){
        if(mask&7)dirty=true;
        if(!open)return;
        assert(e.marked<=1);
        if(!haveRow)beforeQ=e.beforeQ;
        else ledgerContinuous=ledgerContinuous&&afterQ==e.beforeQ;
        haveRow=true;afterQ=e.afterQ;marked|=bool(e.marked);
        base+=e.base;reverse+=e.reverse;
        forwardPulses+=e.forwardPulses;reversePulses+=e.reversePulses;
    }
    void fault(){open=false;dirty=true;resetBlock();}
    void start(){
        assert(!open);open=true;marked=haveRow=false;ledgerContinuous=true;
        base=reverse=forwardPulses=reversePulses=0;
    }
    void publication(const StrainGauge::Sample& s,bool accepted,bool truth){
        assert(interruptsEnabled&&open);open=false;++publications;
        if(!accepted){dirty=true;resetBlock();return;}
        assert(truth&&haveRow&&ledgerContinuous&&!reverse&&marked==(base!=0));
        const int64_t net=int64_t(forwardPulses)-reversePulses;
        assert(net==int64_t(base)-(int64_t(afterQ)-beforeQ));
        ++admitted;empty+=!base;
        const uint32_t dt=s.readAtMs-s.startedAtMs;
        if(dirty||(seen&&(uint16_t(s.sequence-lastSequence)!=1||s.startedAtMs!=lastRead)))resetBlock();
        dirty=false;
        if(!dt||dt>200){resetBlock();return;}
        if(!weight)blockBefore=beforeQ;
        else assert(blockAfter==beforeQ);
        blockAfter=afterQ;weight+=dt;seen=true;lastSequence=s.sequence;lastRead=s.readAtMs;
        blockMarked|=marked;every=every&&marked;
        blockBase+=base;blockForward+=forwardPulses;blockReverse+=reversePulses;
        const auto prior=policy.decisions;
        const int request=policy.visit({s.sequence,s.startedAtMs,s.readAtMs,3000,0,true,false},false);
        const bool decision=policy.decisions!=prior;
        assert(decision==(weight>=500)&&request==(decision?4:0));
        assert(policy.weight==(decision?0:weight));
        if(!decision)return;
        assert(blockMarked==(blockBase!=0));
        const int64_t blockNet=int64_t(blockForward)-blockReverse;
        const int64_t debt=int64_t(blockAfter)-blockBefore;
        assert(blockNet==int64_t(blockBase)-debt);
        ++blocks;positive+=blockMarked;allPositive+=every;
        nonpositiveNet+=blockNet<=0;positiveWithoutNet+=blockMarked&&blockNet<=0;
        reverseBlocks+=blockReverse!=0;
        const unsigned delta=unsigned(debt<0?-debt:debt);
        if(delta>maxDebtChange)maxDebtChange=delta;
        resetBlock();
    }
    void report(unsigned phase)const{
        assert(publications==oraclePublications&&blocks==policy.decisions);
        assert(empty<=admitted&&admitted<=publications&&allPositive<=positive&&positive<=blocks);
        assert(positiveWithoutNet<=nonpositiveNet&&nonpositiveNet<=blocks&&reverseBlocks<=blocks);
        std::printf("Task0043 tagged demand: phase=%u published=%u admitted=%u empty=%u blocks=%u positive=%u every=%u nonpositiveNet=%u positiveWithoutNet=%u reverse=%u maxDebtDelta=%u PASS\n",
            phase,publications,admitted,empty,blocks,positive,allPositive,nonpositiveNet,positiveWithoutNet,reverseBlocks,maxDebtChange);
    }
};

// Directed controls are deliberately not motion evidence. A genuine
// addition can remain in nominal debt; an old debt can produce a pulse
// without a new addition. Reject an interrupted or discontinuous block.
static void taggedDemandControls(){
    for(bool wrap:{false,true})for(unsigned scenario=0;scenario<8;++scenario){
        TaggedDemandComparison d;
        uint32_t at=wrap?UINT32_MAX-400:1000;
        uint16_t seq=UINT16_MAX-2;int32_t q=scenario==2?4:0;
        for(unsigned n=0;n<8;++n){
            d.start();
            unsigned b=scenario==1?unsigned(n%4==0):scenario==2?0:scenario==7?unsigned(n<4):1;
            unsigned f=scenario==2?unsigned(n<4):scenario==3||scenario==4?0:b;
            unsigned r=scenario==4?1:0;
            const int32_t next=q+int32_t(b)-int32_t(f)+int32_t(r);
            const bool reject=scenario==5&&n==2;
            d.interval({unsigned(b!=0),b,0,f,r,q,next},reject?1:0);
            d.publication({at,at+129,uint16_t(++seq),3000},!reject,!reject);
            q=next;at+=129;
            if(scenario==6&&n==2)++at;
        }
        assert(d.blocks==(scenario==5||scenario==6?1U:2U));
        assert(d.positive==(scenario==2?0:scenario==7?1U:d.blocks));
        assert(d.allPositive==(scenario==1||scenario==2?0:scenario==7?1U:d.blocks));
        assert(d.positiveWithoutNet==(scenario==3||scenario==4?2U:0U));
        assert(d.nonpositiveNet==(scenario==2||scenario==7?1U:scenario==3||scenario==4?2U:0U));
        assert(d.reverseBlocks==(scenario==4?2U:0U));
        assert(d.maxDebtChange==(scenario==4?8U:scenario==2||scenario==3?4U:0U));
    }
    std::puts("Task0043 tagged demand controls: 16 supplied block/ledger/gap/wrap cases PASS");
}
