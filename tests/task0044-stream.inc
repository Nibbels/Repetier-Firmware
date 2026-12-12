// Decoded G1 to modal target to queue. Retirement is synthetic.
// task0044-grid.cpp covers the executor and the individual brake cuts.
auto& ring=PrintLine::queue;
PrintLine::replayQueuePublication=true;
Printer::setStepsPerMm(X_AXIS,128);
Printer::setStepsPerMm(E_AXIS,256);
Printer::axisMMPerSteps_[X_AXIS]=1.f/128;
Printer::axisMMPerSteps_[E_AXIS]=1.f/256;
Printer::menuExtrusionFactor=1;
Printer::extrusionOutput.setAdvanceEnabled(true);
Extruder::current->advanceL=35;
for (unsigned path=0; path<3; ++path) {
    ring.clear();
    for (unsigned a=0;a<4;++a) {
        Printer::moveTarget.setMachineMM(a,0);
        if (a<3) Printer::cartesianPlanner.setAxisSteps(a,0);
    }
    Printer::extrusionPlanner.setLogicalPosition({0,0});
    Printer::extrusionPlanner.restoreStepRemainder(0);
    unsigned x=0,e=0,sent=0,done=0,peak=0,grid=0,packed=0;
    constexpr unsigned commands=1024;
    while (done<commands) {
        while (sent<commands && ring.count()<MoveQueue::capacity) {
            x+=16-(path==2 ? sent%2 : 0);
            if (path) e+=2;
            GCode command;
            command.X=float(x)/128;
            if (path) command.E=float(e)/256;
            command.F=6000;
            assert(Printer::queueGCodeCoordinates(&command));
            ++sent;
            if (sent-done>peak) peak=sent-done;
        }
        assert(ring.count());
        auto* m=ring.activateFront();
        if (!m->isWarmUp()) {
            assert(m->queueTaskId()==QueueTask::None && m->isStepProfileReady());
            const bool twice=m->flags & FLAG_REPEAT;
            if (twice) ++packed;
            if (m->joinFlags & FLAG_JOIN_GRID) ++grid;
            for (unsigned copy=0;copy<=unsigned(twice);++copy) {
                assert(m->delta[X_AXIS]==16-int(path==2 ? done%2 : 0));
                assert(m->delta[E_AXIS]==(path ? 2 : 0));
                assert(done<sent);
                ++done;
            }
        }
        ring.retireFront();
        HAL::allowInterrupts();
    }
    assert(sent==commands && !ring.count());
    assert(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==int32_t(x));
    assert(Printer::extrusionPlanner.stepRemainder()==0);
    std::printf("G1 stream %u: %u accepted, peak %u, %u packed, %u grid\n",
                path,sent,peak,packed,grid);
    if (path!=2) assert(peak==2*MoveQueue::capacity-1 && grid && packed);
    else assert(peak==MoveQueue::capacity && !packed && grid);
}
