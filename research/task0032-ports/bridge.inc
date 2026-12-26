// Pin ownership at the two electrical endpoints of the E writer. The
// register model advances at accesses and explicit interrupt injections.
// No estimate of UI, offset travel, persistence or wall time follows.
#ifdef NDEBUG
#error E bridge requires enabled assertions
#endif

namespace Bridge {
enum Scenario { Normal, Queued, Cancel, PauseDuring, PauseAfterDir, Resume,
                Stop, StopAfterDir, StopThenFault, StopAfterDirThenFault,
                Sleeping, ScanStarted, Terminal, Offset, ClipX, ClipY, ClipBoth };
Scenario scenario;
unsigned phase, iterations, nested, pulses, reversals, attempts, late, firstOwner, currentOwner;
unsigned directionOwner, stopped, preempted, afterDir, withoutLead;
bool stopPresentation;
bool stopping(Scenario mode) { return mode >= Stop && mode <= StopAfterDirThenFault; }
void startJob() {
    if (stopPresentation) assert(Printer::printJob.beginCompletion());
    else Printer::printJob.admitPrintMotion();
    assert(Printer::printJob.isBusy());
}
int direction, net[2];
uint64_t lastDir, lastRise;
bool armed() { return EXTRUDER_TIMSK & _BV(EXTRUDER_OCIE); }
#if MOTHERBOARD == DEVICE_TYPE_RF1000
constexpr unsigned admission = 3831, response = 4096;
#elif NUM_EXTRUDER == 1
constexpr unsigned admission = 3963, response = 4225;
#else
constexpr unsigned admission = 4390, response = 4673;
#endif

uint32_t interval() {
    const auto& tool = *Extruder::current;
    return PhysicalEClock::prepareInterval(tool.maxFeedrate, tool.stepsPerMM);
}

void service() {
    using namespace TestTimer;
    assert(armed() && interruptsEnabled);
    if (pendingSince == never) advance(nextFlag());
    const uint64_t wake = std::max(pendingSince,enableTime);
    assert(now >= wake && now-wake <= admission);
    if (phase & 8) { advance(wake+admission); ++late; }
    pendingSince = never;
    advance(now+10);
    InterruptProtectedBlock lock;
    Printer::extrusionOutput.serviceTimerCompare();
    assert(now-wake <= response && (EXTRUDER_TIMSK & 5)==5);
}
}

void Extruder::setDirection(bool forward) {
    using namespace Bridge;
    assert(!interruptsEnabled && current->id==currentOwner);
    directionOwner = currentOwner;
    direction = forward ? 1 : -1;
    lastDir = TestTimer::now;
}

void Extruder::timedStep(volatile int16_t& pending, int16_t value) {
    using namespace Bridge;
    assert(!interruptsEnabled && !Printer::printJob.machineFaulted());
    assert(direction && directionOwner==currentOwner && current->id==currentOwner);
    assert(!Printer::extrusionOutput.blocked());
    assert(TestTimer::now-lastDir >= 40*64);
    if (pulses) assert(TestTimer::now-lastRise >= uint64_t(interval())*64);
    lastRise = TestTimer::now;
    ++pulses;
    net[current->id] += direction;
    TestTimer::advance(lastRise+31);
    pending = value;
}

void Commands::checkForPeriodicalActions(State state) {
    using namespace Bridge;
    assert(++iterations < 32 && exclusionDepth && interruptsEnabled);
    assert(Printer::inactivity.waitActive() && Extruder::current->id==firstOwner);
    // An inner drain must neither own the output nor end the outer wait.
    assert(!waitForMotion(MotionWait::AllOutputs,PauseWait::Cancel));
    assert(Printer::inactivity.waitActive());
    ++nested;
    if (PrintLine::queued) { PrintLine::queued=false; return; }
    if (PrintLine::direct) { PrintLine::direct=false; return; }
    if (cmpDue) { cmpDue=false; return; }
    if (state==Paused) {
        assert(scenario==Resume && Printer::pause.blocked);
        Printer::pause.blocked=false;
        return;
    }
    if (scenario==PauseAfterDir || scenario==StopAfterDir || scenario==StopAfterDirThenFault) {
        assert(direction==1 && Printer::extrusionOutput.pendingSteps()==-1);
        service();
        assert(direction==-1 && Printer::extrusionOutput.pendingSteps()==-1);
        ++afterDir;
    }
    if (scenario==PauseDuring || scenario==PauseAfterDir) { Printer::pause.blocked=true; return; }
    if (stopping(scenario)) {
        // The microstep edit requires idle on entry. Model a change of
        // ownership during the pump for that case, not a Stop from Idle.
        InterruptProtectedBlock lock;
        if (Printer::printJob.isIdle()) {
            assert(microOperation);
            startJob();
        }
        assert(Printer::printJob.beginStop());
        Printer::finishPrintStop();
        assert(Printer::printJob.stopBraking() && !Printer::extrusionOutput.blocked());
        if (scenario==StopThenFault || scenario==StopAfterDirThenFault) injectTerminal();
        return;
    }
    if (scenario==ScanStarted) scanActive=true;
    service();
}

namespace Bridge {
void trial(unsigned action, unsigned old, Scenario mode, int sign) {
    using namespace TestTimer;
    ++attempts;
    init(phase,uint8_t(41*phase+old),phase&1);
    retainOld = phase&2;
    eventWinsClear = phase&4;
    device = Device{};
    microOperation=completedDrain=false;
    requiredHome=clipped=displayedErrors=0;
    moved[0]=moved[1]=0;
    toolOffsetMoves=driverWrites=0;
    heaterLeaseFailed = cmpDue = false;
    scanActive = homed = driveDisabled = false;
    Printer::locked = Printer::injectedFault = Printer::motionFault = false;
    Printer::pause.blocked = false;
    Printer::printJob = PrintJob{};
    settingsFaultLatched = loaded = false;
    motorWake.mask = 0xff;
    auto& output=Printer::extrusionOutput;
    output=ExtrusionOutput{};
    messages.clear();
    currentOwner = firstOwner = NUM_EXTRUDER==1 ? 0 : (phase>>4)&1;
    Extruder::current=&extruder[firstOwner];
    scenario=mode;
    iterations = pulses = 0;
    net[0] = net[1] = direction = 0;
    lastDir = lastRise = 0;
    seed(25,1,280,1000);
    const bool select = action==5, micro = action==7;
    // Both PrintJob braking paths, starting from print and idle completion.
    stopPresentation = sign<0;
    if (stopping(mode) && !micro) startJob();
    const bool usesAdvance = old<5;
    if (!usesAdvance) ++withoutLead;
    Extruder::current->advanceL=usesAdvance ? 20 : 0;
    Printer::applyAdvanceSettings();
    const unsigned priorMode=device.bytes[0x08c3];
    assert(priorMode>=4 && priorMode<=6);
    Drv8711::modes[E_AXIS]=Drv8711::modes[E_AXIS+1]=priorMode;
    const int increment=priorMode==6 ? -1 : 1;
    if (mode>=Offset) {
        assert(select && NUM_EXTRUDER==2);
        homed=true;
        clipped=uint8_t(mode-Offset);
        Printer::axisStepsPerMM_[0]=Printer::axisStepsPerMM_[1]=100;
        extruder[0].offsetMM.restoreAxis(0,0);
        extruder[0].offsetMM.restoreAxis(1,0);
#if NUM_EXTRUDER==2
        extruder[1].offsetMM.restoreAxis(0,34);
        extruder[1].offsetMM.restoreAxis(1,-0.25f);
#endif
    }
    const unsigned other = NUM_EXTRUDER==1 ? 0 : 1-firstOwner;
    const unsigned targetTool = select || action==6 ? other : firstOwner;
    const unsigned field = action==6 ? 3 : action;
    if (other!=firstOwner) {
        extruder[other].stepsPerMM=560;
        extruder[other].advanceL=usesAdvance ? 0 : 20;
    }
    const uint32_t previous=interval();
    assert(previous==36 && output.advanceEnabled()==usesAdvance);
    // Lead-only before and after the first pulse, signed nominal debt,
    // complete nominal pulses with lead, then signed debt without Advance.
    const int base=old<=1 ? 0 : old==3 || old==6 ? -2 : 2;
    output.addSteps(base);
    if (old<=1 || old==4) output.setLeadSteps(2);
    unsigned visits=0;
    const unsigned required=old==4 ? 2 : old==1 || old==3 || old==6 ? 1 : 0;
    while (!direction || pulses<required) { service(); assert(++visits<=8); }
    const unsigned before=pulses;
    const auto initial=snapshot();
    const unsigned writes=device.programs;
    if (mode==Queued) PrintLine::queued=PrintLine::direct=cmpDue=true;
    if (mode==Cancel || mode==Resume) Printer::pause.blocked=true;
    if (mode==Sleeping) motorWake.mask=0;
    if (mode==Terminal) device.terminalAtClean=true;
    bool accepted;
    if (select) {
        accepted=Extruder::selectExtruderById(other,mode==Resume);
    } else if (micro) {
        microOperation=true;
        uid.changeMicrostepSetting(UI_ACTION_MICROSTEPS_E,increment);
        microOperation=false;
        accepted=driverWrites==2;
    } else {
        editTool(actions[targetTool][field],field==1 && usesAdvance ? -1 : 1);
        accepted=resultObserved && observedResult;
    }
    assert(!busy && !exclusionDepth && interruptsEnabled && !Printer::inactivity.waitActive());
    assert(!PrintLine::queued && !PrintLine::direct && !cmpDue);
    if (mode==Queued) assert(iterations>=3);
    if (mode==Resume) assert(iterations);
    if (mode==Cancel || mode==PauseDuring || mode==PauseAfterDir || stopping(mode) || mode==ScanStarted) {
        assert(!accepted && initial==snapshot() && device.programs==writes);
        assert(Extruder::current->id==firstOwner && interval()==previous);
        if (mode==Cancel) assert(!iterations && pulses==before);
        if (mode==ScanStarted) assert(scanActive && output.pendingSteps()==0);
        if (stopping(mode)) {
            assert(Printer::printJob.commandsBlocked());
            assert(!Extruder::selectExtruderById(other) && Extruder::current->id==firstOwner);
            if (mode==StopThenFault || mode==StopAfterDirThenFault) {
                assert(Printer::printJob.thermalEmergency() && !armed() && pulses==before);
                assert(net[firstOwner]==1 && !output.pendingSteps() && output.blocked());
                ++preempted;
            } else {
                // Do not call finishPrintStop again until the reverse pulse.
                // It would re-arm a drain incorrectly lost on wait return.
                assert(Printer::printJob.stopBraking() && output.pendingSteps()==-1);
                while (output.pendingSteps()) { service(); assert(++visits<=16); }
                assert(net[firstOwner]==base && pulses==before+1 && armed());
                ++stopped;
            }
            Printer::finishPrintStop();
            TestTimer::advance(now+65536);
            assert(pendingSince!=never && !armed() && output.blocked());
            assert(!Printer::printJob.stopBraking() && Printer::printJob.commandsBlocked());
            assert(!Extruder::selectExtruderById(other) && Extruder::current->id==firstOwner);
        }
        if (mode==PauseDuring || mode==PauseAfterDir) {
            assert(Printer::pause.blocked && output.pendingSteps()==-1);
            while (armed()) { service(); assert(++visits<=16); }
            // Cancel prevents a new reversal. Once DIR was aligned the
            // existing debt may still settle before the explicit drain.
            assert(pulses==before+unsigned(mode==PauseAfterDir));
            // Resume with an explicit new drain. The previous call must
            // have released the static owner, even on cancellation.
            Printer::pause.blocked=false;
            scenario=Normal;
            UIDisplay::ScopedActionExclusion exclusion(uid);
            assert(Commands::waitForMotion(Commands::MotionWait::AllOutputs,Commands::PauseWait::Resume));
            assert(net[firstOwner]==base && !output.pendingSteps() && pulses==before+1);
        }
        return;
    }
    assert(net[firstOwner]==base && output.nominalBalanceLocked()==0 && !output.pendingSteps());
    if (mode==Terminal) {
        assert(!accepted && device.injectedProgram && initial==snapshot());
        assert(Printer::printJob.machineFaulted() && output.blocked() && !armed());
        return;
    }
    assertHealthy();
    assert(displayedErrors==unsigned(bool(clipped)));
    if (mode>=Offset) {
        assert(toolOffsetMoves==1 && requiredHome==clipped && Extruder::current->id==other);
        const int fromSecondary=firstOwner ? 1 : -1;
        assert(moved[0]==fromSecondary*(3400-!!(clipped&1)));
        assert(moved[1]==-fromSecondary*(25-!!(clipped&2)));
        assert(!armed() && !output.pendingSteps());
        if (clipped) {
            assert(!accepted && Printer::toolHomingRequired());
            assert(!Extruder::selectExtruderById(firstOwner) && toolOffsetMoves==1);
            assert(Extruder::current->id==other && !armed());
            return;
        }
    }
    assert(accepted);
    if (old==1) { assert(pulses==before+1); ++reversals; }
    currentOwner = select ? other : firstOwner;
    assert(Extruder::current->id==currentOwner);
    assert(output.advanceEnabled()==bool(Extruder::current->advanceL));
    if (select) {
        assert(snapshot()==initial && device.programs==writes);
        if (currentOwner!=firstOwner) assert(interval()==18 && !armed());
    } else if (micro) {
        assert(completedDrain && driveDisabled && Printer::locked);
        for (unsigned j=0;j<NUM_EXTRUDER;++j) {
            assert(Drv8711::modes[E_AXIS+j]==priorMode+increment);
            assert(stored(j,0)==live(j,0) && live(j,0)==initial[j][0]*(increment>0 ? 2 : 0.5f));
        }
    } else {
        float value=live(targetTool,field);
        assert(value!=initial[targetTool][field] && value==stored(targetTool,field));
        assertOnlyField(targetTool,field,value,initial);
        assertEffectiveJerk();
    }
    if (mode==Sleeping || micro) {
        assert(output.blocked() && !armed());
        motorWake.mask=0xff;
        output.allow(ExtrusionOutput::Inhibit::MotorsDisabled);
    }
    assert(!output.blocked() && output.canAcceptBaseSteps(sign>0));
    const auto time=now;
    const unsigned prior=pulses;
    output.addSteps(2*sign);
    while (armed()) {
        service();
        if (pulses>prior && (interval()!=previous || currentOwner!=firstOwner))
            assert(lastRise-time>=uint64_t(interval())*64);
        assert(++visits<24);
    }
    assert(pulses==prior+2 && !output.pendingSteps() && output.drain());
    assert(net[0]+net[1]==base+2*sign);
    if (firstOwner!=currentOwner) assert(net[firstOwner]==base && net[currentOwner]==2*sign);
}
}

int main() {
    using namespace Bridge;
    const unsigned actionsPerBoard = NUM_EXTRUDER==1 ? 7 : 8;
    for (phase=0;phase<64;++phase) for (int sign:{-1,1})
    for (unsigned action=0;action<8;++action) {
        // 0..4 select current tool fields, 5 switches tools, 6 edits the
        // inactive tool, 7 changes E microsteps only from an idle entry.
        if (action==6 && NUM_EXTRUDER==1) continue;
        for (unsigned old=0;old<7;++old) {
            trial(action,old,Normal,sign);
            trial(action,old,Cancel,sign);
            if (action!=7) trial(action,old,Queued,sign);
            if (action==5) {
                trial(action,old,Resume,sign);
                if (NUM_EXTRUDER==2)
                    for (Scenario s:{Sleeping,Offset,ClipX,ClipY,ClipBoth}) trial(action,old,s,sign);
            }
        }
        for (Scenario s:{PauseDuring,PauseAfterDir,Stop,StopAfterDir,StopThenFault,StopAfterDirThenFault})
            trial(action,1,s,sign);
        if (action==5 && NUM_EXTRUDER==2) trial(action,1,ScanStarted,sign);
        if (action==3) trial(action,1,Terminal,sign);
    }
    assert(nested && late && reversals);
    assert(attempts==64*2*(NUM_EXTRUDER==1?190:253));
    assert(stopped==preempted && stopped==2*64*2*actionsPerBoard);
    assert(afterDir==3*stopped/2 && withoutLead==64*2*(NUM_EXTRUDER==1?42:58));
    printf("E_BRIDGE %u attempts %u nested %u late %u reverse %u stop %u preempted %u after-dir %u no-advance PASS\n",
           attempts,nested,late,reversals,stopped,preempted,afterDir,withoutLead);
}
