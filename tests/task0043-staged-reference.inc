// Research-only fixture adapter. Uses the real collector and pressure
// evaluator, not another production collector. The independent expectation
// is deliberately limited to constant synthetic digits and four samples.
class StagedReference {
    using State = PrimeReference::State;
public:
    enum class Profile { Off, Normal, BadAnchor, Overload, RevokeAfterSeal };
    // Independent writer events on the same captured motion/ADC sequence.
    // These are directed host-test interventions, not a claim of panel
    // reachability or measured interrupt ordering during the physical prime.
    enum class Edit { None, EntryABA, MeasuringABA, SealedABA, PreparedABA, PreparedManual, PreparedRead };
    explicit StagedReference(Profile profile,Edit edit=Edit::None):profile_(profile),edit_(edit) {}
    bool enabled() const { return profile_!=Profile::Off; }
    int16_t digits(unsigned stage) const {
        if(profile_==Profile::Overload && stage==1)return 2800;
        if(stage==2)return 1000;
        if(stage==3)return profile_==Profile::BadAnchor?700:610;
        return 600;
    }

    // Bind context at actual Running admission, not at the first plateau.
    void enter(uint32_t owner) {
        assert(enabled()&&!entered_&&!began_);
        entered_=true;owner_=owner;
        assert(target_.publishStoredLimits(1000,90));
        assert(target_.setThresholdDigits(1200));
        {InterruptProtectedBlock lock;assert(target_.beginObservationLocked());}
        applyEdit(Edit::EntryABA);
    }
    void checkEntryControl(bool owned,bool changedOwner) {
        if(owned&&!changedOwner)assert(began_&&!stopped_&&reference_.state()==State::Measuring);
        else assert(stopped_&&!std::strcmp(reason_,changedOwner?"context":"baseline"));
        InterruptProtectedBlock lock;
        assert(!target_.takeObservationLocked());
        assert(target_.beginObservationLocked()&&!target_.takeObservationLocked());
    }

    // Visit immediately after actual gauge.service(), with the closed
    // aperture belonging to the old conversion in a combined event.
    // The full-width owner generation is checked before narrowing anything.
    void visit(const StrainGauge& gauge,uint32_t now,unsigned label,uint32_t owner,
               uint8_t event,const StrainGauge::Sample& sample,unsigned apertureStage,bool latestOwned) {
        if(!enabled()||stopped_||!entered_)return;
        if(event&StrainGauge::Failed){reject("adc-fault");return;}
        if(owner!=owner_ || (profile_==Profile::RevokeAfterSeal && sealed_)) {
            reject("context");return;
        }
        if(!began_) {
            if(!label)return;
            if(label!=1){reject("missing-low");return;}
            began_=true;beganAt_=now;
            if(!latestOwned||!reference_.begin(gauge,now,1,{2500,350,250,3000,20000,30,40,1000})) {
                reject("baseline");return;
            }
            start(now,1);
            // Any publication here is the baseline; never count it as a
            // conversion that began after plateau admission.
            return;
        }
        // Once armed, a later non-owned publication cannot be collected.
        if(!latestOwned){reject("ownership");return;}
        if(label && label<plateau_) {reject("stage-order");return;}
        const State before=reference_.state();
        const bool published=event&StrainGauge::Published;
        const bool same=label==plateau_;
        const bool admitted=apertureStage==plateau_;
        State expected=before;
        const char* cause="none";
        if(before!=State::Ready && now-beganAt_>20000) {
            expected=State::Rejected;cause="session-timeout";
        } else if(before==State::Measuring && (!same || now-plateauAt_>3000)) {
            expected=State::Rejected;cause="plateau-interrupted";
        } else if(published) {
            // Profile digits are injected at the trigger, not publication.
            // Every required aperture must be continuous and in both bands.
            // Before settling, even an inadmissible aperture must not hide
            // excessive force. During the rest of the prime, a late
            // overload revokes a sealed result via the external contract.
            const int32_t d=gauge.correctedDigits(sample);
            if(d>=2500 || d<=-2500 || sample.rawDigits<=-27768 || sample.rawDigits>=27767) {
                if(before==State::Ready){reject("late-overload");return;}
                expected=State::Rejected;cause="overload";
                if(before==State::Measuring && accepted_[plateau_]==0 &&
                   static_cast<int32_t>(sample.startedAtMs-(plateauAt_+251))<0)
                    earlyOverload_=true;
            } else if(before==State::Measuring &&
                      static_cast<int32_t>(sample.startedAtMs-(plateauAt_+251))>=0) {
                if(!admitted) {
                    expected=State::Rejected;cause="aperture";
                } else {
                    assert(d==digits(plateau_));
                    assert(accepted_[plateau_]<4);
                    if(++accepted_[plateau_]==4) {
                        if(plateau_<3)expected=State::Between;
                        else if(profile_==Profile::BadAnchor) {
                            expected=State::Rejected;cause="anchor";
                        } else expected=State::Ready;
                    }
                }
            }
        }
        const State actual=reference_.poll(gauge,now,1,same,admitted);
        // Independent expected transition; repeated foreground polls cannot
        // advance accepted_ and must not complete the actual measurement.
        if(actual!=expected) {
            std::fprintf(stderr,"collector transition: now=%lu stage=%u label=%u old=%u expected=%u actual=%u accepted=%u cause=%s\n",
                static_cast<unsigned long>(now),plateau_,label,unsigned(before),unsigned(expected),
                unsigned(actual),accepted_[plateau_],cause);
            assert(actual==expected);
        }
        if(actual==State::Rejected){reject(cause);return;}
        const unsigned expectedKnots=unsigned(accepted_[1]==4)+unsigned(accepted_[2]==4);
        assert(reference_.knotCount()==expectedKnots);
        // Inject a writer only after the actual numerical collector has
        // accepted its first measurement, or just sealed the two knots.
        if(actual==State::Measuring&&plateau_==1&&accepted_[1]==1&&!edited_)
            applyEdit(Edit::MeasuringABA);
        if(actual==State::Ready&&!sealed_){
            sealed_=true;
            applyEdit(Edit::SealedABA);
        }
        // A stage change after a completed batch is allowed; a change
        // during measurement above is not. Start only once per stage,
        // never restart or search a later group.
        if(actual==State::Between && label>plateau_) {
            if(label!=plateau_+1){reject("stage-order");return;}
            start(now,label);
        }
    }

    void report(unsigned delay) {
        if(!enabled())return;
        const bool ready=reference_.state()==State::Ready;
        int16_t estimate=-17;
        if(ready) {
            assert(sealed_ && accepted_[1]==4 && accepted_[2]==4 && accepted_[3]==4);
            assert(reference_.knotCount()==2);
            PrimeReference::Knot a{},b{};
            assert(reference_.knot(0,a)&&reference_.knot(1,b));
            assert(a.rate==750 && a.digits==600 && b.rate==1500 && b.digits==1000);
            assert(reference_.estimate(750,estimate)&&estimate==600);
            assert(reference_.estimate(1125,estimate)&&estimate==800);
            assert(reference_.estimate(1500,estimate)&&estimate==1000);
            assert(!reference_.estimate(749,estimate)&&estimate==1000);
            assert(!reference_.estimate(1501,estimate)&&estimate==1000);
        } else {
            if(!stopped_)reject("incomplete");
            assert(!reference_.estimate(1125,estimate)&&estimate==-17);
            assert(reference_.knotCount()==0);
        }
        std::printf("Task0043 staged collector: delayMs=%u ready=%u sealed=%u accepted=%u,%u,%u earlyOverload=%u reason=%s PASS\n",
            delay,unsigned(ready),unsigned(sealed_),accepted_[1],accepted_[2],accepted_[3],
            unsigned(earlyOverload_),ready?"none":reason_);
    }

    // The target has been owned by this replay since actual Running entry.
    // Compute a proposal outside the final lock, then retire exactly once.
    // No production mutation or fictitious post-exit ADC service.
    void reportPreset(const StrainGauge& gauge,const PrimeTraceExit& exit,
                      uint64_t originTicks,uint64_t lastTicks,uint32_t originMs,bool latestOwned) {
        if(!enabled())return;
        assert(exit.captured);
        const bool ready=reference_.state()==State::Ready;
        const bool complete=completeTraceExit(exit,803); // actual two-line fixture
        const bool sameOwner=exit.owner==owner_;
        const bool fresh=latestOwned&&traceExitFresh(gauge,exit,originTicks,lastTicks,originMs,350,2500);
        PresetProposal proposal{};
        const bool eligible=proposeTracePreset(reference_,exit,803,owner_,fresh,true,1500,10999,proposal);
        bool prepared;
        {InterruptProtectedBlock lock;prepared=eligible&&target_.prepareObservationLocked();}
        if(edit_==Edit::PreparedABA||edit_==Edit::PreparedManual||edit_==Edit::PreparedRead){
            assert(prepared&&ready);
            applyEdit(edit_); // deliberately no ADC service before commit
        }
        // Every injected edit is evaluated with an otherwise eligible
        // numerical result; a rejected reference cannot hide a missed veto.
        if(edit_!=Edit::None)assert(edited_&&eligible&&ready&&complete&&sameOwner&&fresh);
        const bool revoked=edit_!=Edit::None&&edit_!=Edit::PreparedRead;
        const bool early=edit_==Edit::EntryABA||edit_==Edit::MeasuringABA||edit_==Edit::SealedABA;
        assert(prepared==(eligible&&!early));
        bool applied;
        {
            InterruptProtectedBlock lock;
            assert(!interruptsEnabled);
            const bool authorized=target_.takeObservationLocked();
            applied=prepared&&eligible&&authorized;
            if(applied)assert(target_.setThresholdDigits(proposal.digits));
            assert(!target_.takeObservationLocked()); // never apply twice
        }
        assert(interruptsEnabled);
        const auto active=target_.limits(),saved=target_.storedLimits();
        assert(applied==(ready&&complete&&sameOwner&&fresh&&!revoked));
        assert(active.thresholdDigits==(applied?1500:edit_==Edit::PreparedManual?1600:1200)&&active.maxMicrometers==90);
        {InterruptProtectedBlock lock;assert(target_.beginObservationLocked());assert(!target_.takeObservationLocked());}
        assert(target_.limitsMatch(active));
        assert(saved.thresholdDigits==1000&&saved.maxMicrometers==90);
        std::printf("Task0043 staged preset: ready=%u exit=%u ownerMatch=%u fresh=%u applied=%u P=%d PASS\n",
                    unsigned(ready),unsigned(complete),unsigned(sameOwner),unsigned(fresh),unsigned(applied),int(active.thresholdDigits));
    }

private:
    void applyEdit(Edit point) {
        if(edit_==Edit::None||edit_!=point)return;
        assert(!edited_&&interruptsEnabled);
        edited_=true;
        if(point==Edit::PreparedRead){
            assert(target_.limitsMatch(target_.limits()));
            assert(target_.storedLimits().thresholdDigits==1000);
            return;
        }
        assert(target_.setThresholdDigits(1600));
        if(point!=Edit::PreparedManual)assert(target_.setThresholdDigits(1200));
        assert(target_.limits().thresholdDigits==(point==Edit::PreparedManual?1600:1200));
    }
    void start(uint32_t now,unsigned stage) {
        assert(stage>=1&&stage<=3&&stage==plateau_+1);
        assert(reference_.startPlateau(now,stage==2?1500:750));
        plateau_=stage;plateauAt_=now;
    }
    void reject(const char* reason) {
        reference_.invalidate();stopped_=true;reason_=reason;
    }
    const Profile profile_;
    const Edit edit_;
    SenseOffsetControl target_{180};
    PrimeReference reference_;
    unsigned plateau_=0,accepted_[4]{};
    uint32_t owner_=0,beganAt_=0,plateauAt_=0;
    bool entered_=false,began_=false,stopped_=false,sealed_=false,earlyOverload_=false,edited_=false;
    const char* reason_="none";
};
