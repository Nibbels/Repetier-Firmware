// Test-only stage window observer. Retain the original single-rate
// statistics and independent demand/pin/geometry checks.
struct StageWindowCounts {
    uint32_t intervals=0, whole=0, settled=0, both=0, streak=0, longest=0;
    uint64_t continuousTicks=0;
    unsigned qSpan=0;
    uint16_t rateMin=UINT16_MAX,rateMax=0;
    uint32_t periodMin=UINT32_MAX,periodMax=0;
};
StageWindowCounts task0043StageCounts[4]{};
Task0043Stage task0043ContinuousStage=Task0043Stage::Ordinary;
Task0043Stage task0043WindowStage=Task0043Stage::Ordinary;
uint64_t task0043StageSince=0;
uint32_t task0043StageRevocations=0;
bool task0043WholeStage=false,task0043SettledStage=false;

// This fixture has a genuine fixed T1 origin displacement of +160 Y
// steps. Do not confuse that with a direct movement or change its origin.
bool task0043FixedXYFrame() {
    const auto& xy=Printer::xyMotion;
    const auto& x=xy.directPosition(X_AXIS);
    const auto& y=xy.directPosition(Y_AXIS);
    return x.steps()==0 && x.target()==0 && y.steps()==160 && y.target()==160
        && xy.motorSteps(X_AXIS)==xy.nominalSteps(X_AXIS)
        && xy.motorSteps(Y_AXIS)-xy.nominalSteps(Y_AXIS)==160;
}

Task0043Stage task0043ExecutedStage(PrintLine* move,bool motion) {
    if (!task0043StageMode || !motion || !move->isXMove()
        || move->isXPositiveMove() || !task0043FixedXYFrame())
        return Task0043Stage::Ordinary;
    const auto label=task0043StageGeometry.classify(Printer::xyMotion.nominalSnapshot(),true);
    if (label!=Task0043Stage::Ordinary)
        assert(label==task0043SlotStage[PrintLine::queue.readIndex()]);
    return label;
}

void task0043StageInterval(const ContextBefore& before,bool motion,bool clean,uint32_t duration) {
    if (!task0043StageMode) return;
    auto label=Task0043Stage::Ordinary;
    if (motion && clean && before.stage!=Task0043Stage::Ordinary && fixedToolContext()
        && before.revocations==task0043OwnerRevocations && task0043FixedXYFrame()
        && Printer::xyMotion.nominalSteps(X_AXIS)<before.x
        && task0043StageGeometry.classify(Printer::xyMotion.nominalSnapshot(),true)==before.stage)
        label=before.stage;
    if (label!=task0043ContinuousStage || task0043StageRevocations!=before.revocations) {
        task0043ContinuousStage=label;
        task0043StageSince=before.at;
    }
    task0043StageRevocations=task0043OwnerRevocations;
    if (label!=Task0043Stage::Ordinary) {
        auto& counts=task0043StageCounts[unsigned(label)];
        ++counts.intervals;
        counts.continuousTicks+=duration;
    }
    if (!window.ticks) {
        task0043WindowStage=label;
        task0043WholeStage=label!=Task0043Stage::Ordinary;
        // An illustrative elapsed-motion delay, NOT proof of conditioning.
        task0043SettledStage=task0043WholeStage && before.at-task0043StageSince>=F_CPU/4;
    } else if (label!=task0043WindowStage) task0043WholeStage=false;
}

void task0043CloseStageWindow(bool accepted,const SenseOffsetResearch::DemandInterval& evidence) {
    if (!task0043StageMode) return;
    unsigned good=0;
    if (task0043WholeStage) {
        const unsigned stage=unsigned(task0043WindowStage);
        auto& counts=task0043StageCounts[stage];
        ++counts.whole;
        if (accepted && task0043SettledStage) {
            assert(window.cleanSession && window.continuous && stage);
            ++counts.settled;
            // E20 and F15 in the pinned 280-step/mm fixture. Compare both
            // the admitted base and actual signed pin counts, not nominal F.
            const uint32_t lower=stage==2?1350:675,upper=stage==2?1650:825;
            const uint64_t denominator=window.ticks*280;
            const uint64_t base=uint64_t(evidence.baseSteps)*F_CPU*1000;
            const int64_t net=evidence.signedPulses;
            const uint64_t physical=net>0?uint64_t(net)*F_CPU*1000:0;
            if (base>=denominator*lower && base<=denominator*upper
                && physical>=denominator*lower && physical<=denominator*upper) {
                good=stage;
                ++counts.both;
                ++counts.streak;
                counts.longest=std::max(counts.longest,counts.streak);
                counts.qSpan=std::max(counts.qSpan,unsigned(int32_t(evidence.maximumQ)-evidence.minimumQ));
                counts.rateMin=std::min(counts.rateMin,demandAudit.minimumRate);
                counts.rateMax=std::max(counts.rateMax,demandAudit.maximumRate);
                counts.periodMin=std::min(counts.periodMin,demandAudit.minimumPeriod);
                counts.periodMax=std::max(counts.periodMax,demandAudit.maximumPeriod);
            }
        }
    }
    for (unsigned i=1;i<4;++i)
        if (i!=good) task0043StageCounts[i].streak=0;
}

void task0043ReportStageWindows(bool skip,unsigned pauseMode) {
    if (!task0043StageMode) return;
    assert(task0043StageGeometry.valid());
    for (unsigned i=1;i<4;++i) {
        const auto& counts=task0043StageCounts[i];
        assert(counts.both<=counts.settled && counts.settled<=counts.whole
            && counts.longest<=counts.both);
        if (!skip && !pauseMode) {
            assert(counts.intervals && counts.whole);
            assert(task0043PublishedStages[i]==(i==2?task0043StagePlan.high:task0043StagePlan.low));
        }
        std::printf("Task0043 staged window: mode=%u skip=%u pause=%u stage=%u published=%u intervals=%lu ticks=%llu whole=%lu settled=%lu both=%lu longest=%lu qSpan=%u rateMin=%u rateMax=%u periodMin=%lu periodMax=%lu PASS\n",
            task0043StageMode,unsigned(skip),pauseMode,i,task0043PublishedStages[i],
            static_cast<unsigned long>(counts.intervals),static_cast<unsigned long long>(counts.continuousTicks),
            static_cast<unsigned long>(counts.whole),static_cast<unsigned long>(counts.settled),
            static_cast<unsigned long>(counts.both),static_cast<unsigned long>(counts.longest),
            counts.qSpan,counts.both?unsigned(counts.rateMin):0U,unsigned(counts.rateMax),
            counts.both?static_cast<unsigned long>(counts.periodMin):0UL,
            static_cast<unsigned long>(counts.periodMax));
    }
    // Diagnostic window yield only: no pressure, ADC, reference sealing,
    // retry policy, or physical conditioning is authorized by these counts.
}
