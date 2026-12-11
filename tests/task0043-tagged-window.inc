// Reuse the existing time-weighted FreshBlock comparison. This is a
// one-increment observation/commit replay, not a closed-loop plant or a
// new shipping controller. All math stays outside the publication lock.
class TaggedWindow {
    FreshBlock policy;
    ZOffset offset;
    const unsigned profile;
    bool dirty=true,awaitingSettle=false,lateInjected=false,seen=false;
    uint16_t lastSequence=0;
    uint32_t lastRead=0,truthWeight=0;
    unsigned observed=0,decisions=0,requested=0,committed=0,denied=0,held=0;
public:
    explicit TaggedWindow(unsigned p):profile(p){
        assert(p<=3&&offset.setPersistentOffset({0,5},0,1280));
        assert(offset.manualMicrometers()==5&&offset.effectiveSteps()==6);
    }
    int16_t input()const{return profile==2?1500:3000;}
    void boundary(uint8_t mask,bool badInterval){
        if(mask&7)dirty=true;
        // Independent truth comes from executed primary edges and the
        // actual interval label, never from the revocation mask.
        if(badInterval)truthWeight=0;
    }
    void fault(){dirty=true;truthWeight=0;seen=false;}
    bool publication(const StrainGauge::Sample& s,int16_t digits,bool admitted,bool truth,bool endpoint){
        assert(interruptsEnabled&&profile&&digits==input());
        assert(!admitted||truth);
        ++observed;
        if(!admitted){dirty=true;truthWeight=0;seen=false;return false;}
        if(awaitingSettle){++held;return false;}
        const uint32_t dt=s.readAtMs-s.startedAtMs;
        if(!seen||uint16_t(s.sequence-lastSequence)!=1||s.startedAtMs!=lastRead)truthWeight=0;
        seen=true;lastSequence=s.sequence;lastRead=s.readAtMs;
        if(!dt||dt>200)truthWeight=0;
        else truthWeight+=dt;
        // A dirty window may span a break outside the ADC aperture. It
        // must be retired even if the new publication itself is eligible.
        if(dirty){policy.revoke();dirty=false;}
        const auto before=policy.decisions;
        const int request=policy.visit({s.sequence,s.startedAtMs,s.readAtMs,digits,0,true,false},false);
        const bool decision=policy.decisions!=before;
        assert(policy.decisions==before+unsigned(decision));
        assert(policy.weight<=truthWeight);
        assert(request==(decision&&profile!=2?4:0));
        if(!decision)return false;
        assert(truthWeight>=500&&truth&&endpoint);
        truthWeight=0;++decisions;
        if(!request)return false;
        ++requested;
        // Clamp the experimental +4um request to a +3um cap. Retain the
        // manual part. This is the real ZOffset preparation/publication.
        const auto increment=offset.prepareSenseIncrement(uint8_t(request),3,1280);
        const bool lateBreak=profile==3&&!lateInjected;
        if(lateBreak){
            // Supplied context break after numerical preparation, before
            // the final publication; not an observed hardware interrupt.
            lateInjected=true;dirty=true;truthWeight=0;
        }
        {
            InterruptProtectedBlock lock;
            if(!dirty&&endpoint){offset.applySenseIncrement(increment);++committed;awaitingSettle=true;}
            else ++denied;
        }
        if(dirty){policy.revoke();seen=false;}
        assert(committed<=1&&offset.manualMicrometers()==5);
        assert(offset.senseMicrometers()==(committed?3:0));
        assert(offset.effectiveSteps()==(committed?10:6));
        return lateBreak;
    }
    void report(unsigned phase)const{
        assert(profile&&observed==oraclePublications&&requested==committed+denied);
        assert(decisions==policy.decisions&&committed<=1&&denied<=1);
        assert(offset.manualMicrometers()==5&&offset.senseMicrometers()==(committed?3:0));
        assert(profile!=2||(!requested&&!committed&&!held));
        assert(profile!=3||denied==unsigned(requested!=0));
        std::printf("Task0043 tagged window: phase=%u profile=%u publications=%u decisions=%u requests=%u commits=%u denied=%u held=%u PASS\n",
                    phase,profile,observed,decisions,requested,committed,denied,held);
    }
};
