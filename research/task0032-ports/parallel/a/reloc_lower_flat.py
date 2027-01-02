"""X44 host. Last segment releases lead before M400, flat compensation.
Same arguments as reloc_lower_resume.
"""
from pathlib import Path
import sys
import reloc_lower_resume as sim

TEST=r'''
static unsigned mode,pumps,visits,delayZ,rejected;
'''+sim.TEST[sim.TEST.index('static void serviceE'):sim.TEST.index('void Commands::checkForPeriodicalActions')]+r'''
void Commands::checkForPeriodicalActions(FirmwareState state){
    assert(state==Processing&&Printer::inactivity.waitActive()&&interruptsEnabled);
    assert(++pumps<1100&&"drain never resumed");
    auto& out=Printer::extrusionOutput;
    if(pumps==1){
        assert(!Printer::needsCMPwait()&&out.pendingSteps()==-1&&timerMask&&dir==1&&"missing renewal");
        // 0 restart, 1 old clock before DIR, 2 after DIR, 3 after step,
        // 4 no periodic publication before waitForMotion returns.
        if(mode!=1)serviceE();
        if(mode>=3)serviceE();
        assert(writes==1+(mode!=1)&&edges==3+(mode>=3));
        if(mode!=4){
            recalculateZCompensation();
            assert(Printer::needsCMPwait());
        }
    }else if(Printer::needsCMPwait()){
        if(timerMask){
            const int p=out.pendingSteps(),before=dir;
            serviceE();
            if(p==-1&&before==1){
                assert(!timerMask&&out.pendingSteps()==-1&&"not revoked");
                ++rejected;
            }else if(p==-1){
                assert(!out.pendingSteps()&&physicalE==2&&"lost aligned pulse");
            }
        }
        if(++visits%delayZ==0)workZ();
    }else{
        assert(mode==1&&timerMask&&out.pendingSteps()==-1&&"missing renewal");
        serviceE();
    }
    Commands::serviceStrainGauge();
    assert(physicalE+out.nominalBalanceLocked()==2&&"lost ledger");
}
static void resume(){
    unsigned count=0,maxPumps=0;
    for(int period=36;period<=40;++period)for(int offset:{13,25,100,180})
    for(unsigned delay:{1,3})for(mode=0;mode<5;++mode){
        reset();
        auto& out=Printer::extrusionOutput;
        auto& z=Printer::zMotion;
        assert(Printer::zOffset.setPersistentOffset({0,0},offset,SCALE));
        activate(192,true);
        assert(segment.stepsRemaining==2&&segment.delta[E_AXIS]==2);
        recalculateZCompensation();settleZ();
        const int old=z.correctionTarget();
        z.setMotorReference(192+old);physicalZ=z.motorSteps();
        assert(Printer::senseOffsetMinimum.resetPending());
        physicalE=dir=writes=edges=0;timerMask=0;TCNT0=253;target0=TCNT0;
        out.setAdvanceEnabled(true);out.setStepInterval(period);
        baseStep(false);--segment.stepsRemaining;
        assert(out.pendingSteps()==1&&!timerMask);
        StepExecutor::updateAdvanceSteps(segment,256);
        assert(out.pendingSteps()==2&&timerMask);
        for(int guard=0;out.pendingSteps();++guard){assert(guard<6);serviceE();}
        assert(physicalE==2&&dir==1&&!out.pendingSteps());
        // The foreground may consume Lower between activation and the last slot.
        Commands::serviceStrainGauge();
        assert(!Printer::senseOffsetMinimum.resetPending()&&!Printer::zOffset.effectiveSteps());
        assert(z.correctionTarget()==old&&old&&z.correctionSettledLocked());
        baseStep(false);
        serviceE();
        assert(!out.pendingSteps()&&!out.nominalDebtLocked());
        assert(physicalE==3&&writes==1&&out.nominalBalanceLocked()==-1);
        --segment.stepsRemaining;assert(!segment.stepsRemaining);
        {InterruptProtectedBlock lock;Printer::senseOffsetControl.revokeObservationLocked();}
        StepExecutor::updateAdvanceSteps(segment,0);
        assert(out.pendingSteps()==-1&&out.nominalBalanceLocked()==-1&&"lead not released");
        {InterruptProtectedBlock lock;PrintLine::selectForFixture(nullptr);moving=false;}
        if(mode==0){serviceE();assert(!timerMask&&out.pendingSteps()==-1&&dir==1);}
        delayZ=delay;pumps=visits=rejected=0;
        finishMotion();
        assert(interruptsEnabled&&!Printer::inactivity.waitActive());
        assert(physicalE==2&&edges==4&&writes==2&&dir==-1&&"wrong E end");
        assert(out.pendingSteps()==0&&!out.nominalBalanceLocked()&&"debt at M400");
        assert(rejected==(mode==1)&&"not revoked");
        assert(visits&&!Printer::needsCMPwait()&&z.correctionSettledLocked());
        assert(physicalZ==z.motorSteps()&&physicalZ==192&&!z.correctionTarget()&&"wrong Z end");
        if(timerMask)serviceE();
        assert(!timerMask&&physicalE==2&&edges==4);
        if(pumps>maxPumps)maxPumps=pumps;
        ++count;
    }
    assert(count==200);
    std::printf("M400 flat %u max-pumps %u\n",count,maxPumps);
}
'''


def source(fw):
    cpp,files=sim.source(fw)
    step=(fw/'Repetier/StepExecutor.cpp').read_text()
    assert step.count('queuedExitEnergy=0;\n    updateAdvanceSteps(move,0);\n    finishMove(move,true);\n    return 1000;')==1
    update=step[step.index('inline void StepExecutor::updateAdvanceSteps'):step.index('void StepExecutor::stepSlowedZCompensation')]
    assert cpp.count('oneStep?1:100')==2
    cpp=cpp.replace('oneStep?1:100','oneStep?2:100')
    for old,new in [
        ('struct PrintLine {','struct PrintLine { struct {uint16_t advanceL=256;} stepProfile;'),
        ('struct StepExecutor {','struct StepExecutor { static void updateAdvanceSteps(const PrintLine&,uint16_t);'),
        ('namespace HAL {','namespace HAL { void forbidInterrupts(){assert(interruptsEnabled);interruptsEnabled=false;}'
         'void allowInterrupts(){assert(!interruptsEnabled);interruptsEnabled=true;}'),
        ('bool bedMeshAvailable(){return true;}','bool bedMeshAvailable(){return false;}'),
        ('{return meshShape;}','{assert(false);return meshShape;}'),
        (sim.TEST,update+TEST)]:
        assert cpp.count(old)==1,old[:32]
        cpp=cpp.replace(old,new)
    return cpp,files


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:raise SystemExit(__doc__)
    sim.host(sim.verify(*map(Path,sys.argv[1:])),source)
    print('releaseProof=False')
