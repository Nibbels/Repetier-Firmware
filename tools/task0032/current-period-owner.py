#!/usr/bin/env python3
"""Separate queued and guarded-direct timing, preserving the compact ABI.

No new packing policy. Queue rate/period/group survive direct execution,
including a decelerating queue. Fresh queue activation never inherits an
old segment's period. The current armed rate is independent of peak rate.
"""
import argparse
from pathlib import Path


def once(s, old, new):
    assert s.count(old)==1,old
    return s.replace(old,new)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    root=p.parse_args().root
    h=root/'Repetier/StepExecutor.h'
    s=h.read_text()
    s=once(s,'    static uint8_t stepsPerInterrupt() { return stepsPerTimerCall; }',
           '    static uint8_t stepsPerInterrupt();')
    s=once(s,'    static volatile uint32_t stepIntervalTicks;',
           '''    // Timer1-owned nominal periods. Keep suspended queue state intact.
    static volatile uint32_t stepIntervalTicks;
    static uint32_t guardedIntervalTicks;
    static uint16_t queuedRate;''')
    h.write_text(s)
    e=root/'Repetier/StepExecutor.cpp'
    s=e.read_text()
    s=once(s,'volatile uint32_t StepExecutor::stepIntervalTicks = 10000;',
           '''volatile uint32_t StepExecutor::stepIntervalTicks = 10000;
uint32_t StepExecutor::guardedIntervalTicks = 10000;
uint16_t StepExecutor::queuedRate = 0;''')
    s=once(s,'uint8_t StepExecutor::stepsPerTimerCall = 1;',
           '''uint8_t StepExecutor::stepsPerTimerCall = 1;

uint8_t StepExecutor::stepsPerInterrupt() {
    return PrintLine::directMoveActive() || directionOwner == DirectionOwner::Direct
        ? 1 : stepsPerTimerCall;
}''')
    start=s.index('        // A Z-primary move is not a legacy burst:')
    end=s.index('\n        HAL::forbidInterrupts();',start)
    assert 'if (move->primaryAxis == Z_AXIS)' in s[start:end]
    s=s[:start]+'''        // A new segment owns its first period and starts with one slot.
        // Do not advance its ramp using the previous segment's speed.
        queuedRate = move->stepProfile.vStart;
        const uint32_t startPeriod = HAL::CPUDivU2(queuedRate ? queuedRate : 1);
        stepIntervalTicks = startPeriod < minimumStepIntervalTicks
            ? minimumStepIntervalTicks : startPeriod;
        stepsPerTimerCall = 1;
'''+s[end:]
    s=once(s,'updateAdvanceSteps(*move, move->stepProfile.vStart);','updateAdvanceSteps(*move, queuedRate);')
    s=once(s,'updateAdvanceSteps(*move, stepClocks[FOR_QUEUE].peak);',
           'updateAdvanceSteps(*move, queuedRate);')
    s=once(s,'        if (guardedStartup)\n            stepsPerTimerCall = 1;\n','')
    s=once(s,'''            // Do not inherit the previous move's packing or step clock.
            stepsPerTimerCall = 1;
            const speed_t start = direct.stepProfile.vStart ? direct.stepProfile.vStart : 1;
            stepIntervalTicks = HAL::CPUDivU2(start);
            if (stepIntervalTicks < minimumStepIntervalTicks)
                stepIntervalTicks = minimumStepIntervalTicks;''',
           '''            // Guarded direct moves have their own time clock; never
            // overwrite the suspended queued period or selected group.
            const speed_t start = direct.stepProfile.vStart ? direct.stepProfile.vStart : 1;
            const uint32_t period = HAL::CPUDivU2(start);
            guardedIntervalTicks = period < minimumStepIntervalTicks
                ? minimumStepIntervalTicks : period;''')
    begin=s.index('long StepExecutor::performDirectMove()')
    s=s[:begin]+once(s[begin:],'return (stepIntervalTicks >> 1);','return (guardedIntervalTicks >> 1);')
    s=once(s,'''    const speed_t v = nextStepSpeed(*move, stepClocks[forQueue], completed, stepIntervalTicks);
    updateAdvanceSteps(*move, v);

    stepIntervalTicks = HAL::CPUDivU2(v);

    // Dieses Limit bedeutet max. 31250 steps/s bei 16mhz.
    if (stepIntervalTicks < minimumStepIntervalTicks)
        stepIntervalTicks = minimumStepIntervalTicks;

    //RETURN manipulated value:
    unsigned long interval = stepIntervalTicks;''',
           '''    const uint32_t previousPeriod = forQueue ? stepIntervalTicks : guardedIntervalTicks;
    const speed_t v = nextStepSpeed(*move, stepClocks[forQueue], completed, previousPeriod);
    if (forQueue) queuedRate = v;
    updateAdvanceSteps(*move, v);

    const uint32_t rawPeriod = HAL::CPUDivU2(v);
    const uint32_t period = rawPeriod < minimumStepIntervalTicks
        ? minimumStepIntervalTicks : rawPeriod;
    if (forQueue) stepIntervalTicks = period;
    else guardedIntervalTicks = period;

    unsigned long interval = period;''')
    s=once(s,'    stepsPerTimerCall = 1;\n    const uint16_t packingInterval = packingInterval_;',
           '    if (forQueue) stepsPerTimerCall = 1;\n    const uint16_t packingInterval = packingInterval_;')
    s=once(s,'    if (!guarded && !zPrimary && interval < packingInterval) {',
           '    if (forQueue && !guarded && !zPrimary && interval < packingInterval) {')
    e.write_text(s)

    # Existing direct startup and guarded physical pulse replays remain
    # actual-source tests. Change diagnostic expectations only where the
    # queue must now retain its original group instead of being overwritten.
    t=root/'tests/task0034-direct-enable.py'
    s=t.read_text()
    s=once(s,'    static uint32_t stepIntervalTicks;',
           '    static uint32_t stepIntervalTicks, guardedIntervalTicks;')
    s=once(s,'uint32_t StepExecutor::stepIntervalTicks=10000;',
           'uint32_t StepExecutor::stepIntervalTicks=10000;\nuint32_t StepExecutor::guardedIntervalTicks=10000;')
    s=once(s,'assert(StepExecutor::stepsPerTimerCall==1 && !pulses && ticks==27);',
           '''assert(StepExecutor::stepsPerTimerCall==4 && !pulses && ticks==27);
        assert(StepExecutor::stepIntervalTicks==10000);
        assert(StepExecutor::guardedIntervalTicks==16000000UL/42);''')
    t.write_text(s)
    t=root/'tests/task0034-guarded-drive.cpp'
    s=t.read_text()
    s=once(s,'volatile uint32_t StepExecutor::stepIntervalTicks = 10000;',
           '''volatile uint32_t StepExecutor::stepIntervalTicks = 10000;
uint32_t StepExecutor::guardedIntervalTicks = 10000;
uint16_t StepExecutor::queuedRate = 0;''')
    # Move the actual public diagnostic definition into the extraction
    # below. Guarded execution must deliver <=1 pulse and leave queue state
    # intact even if cancelled before activation.
    s=s.replace('assert(StepExecutor::stepsPerInterrupt()==1);',
        'if (PrintLine::directMoveActive()) assert(StepExecutor::stepsPerInterrupt()==1);')
    s=s.replace('assert(StepExecutor::stepsPerInterrupt() == 1);',
        '''if (PrintLine::directMoveActive()) assert(StepExecutor::stepsPerInterrupt() == 1);
        assert(StepExecutor::stepsPerTimerCall==4);
        assert(StepExecutor::stepIntervalTicks==10000);''')
    t.write_text(s)
    t=root/'tests/task0034-guarded-drive.py'
    s=t.read_text()
    s=once(s,'        executor[executor.index("template <int8_t limitDirection>"):] + "\\n" +',
           '''        executor[executor.index("uint8_t StepExecutor::stepsPerInterrupt()"):executor.index("volatile int32_t StepExecutor::queuedPrimarySteps")] + "\\n" +
        executor[executor.index("template <int8_t limitDirection>"):] + "\\n" +''')
    t.write_text(s)
    t=root/'tests/task0027-packing.py'
    s=t.read_text()
    s=once(s,'bool zPrimary = false) {','bool zPrimary = false, bool forQueue = true) {')
    s=once(s,'    std::printf("Packing:', '''    // Direct slot may not change the suspended queue's grouping.
    for (uint32_t single=40;single<=5001;++single) {
        uint8_t group=7;
        assert(pack(single,3300,group,true,false,false)==single && group==7);
    }
    std::printf("Packing:''')
    t.write_text(s)
    # Retain the original ordering assertions, but match each real owner.
    t=root/'tests/task0024-step-errors.py'
    s=t.read_text()
    s=once(s,'    assert init < executor.index("return (stepIntervalTicks >> 1);", init)',
        '''    period = "stepIntervalTicks" if source == "FOR_QUEUE" else "guardedIntervalTicks"
    assert init < executor.index(f"return ({period} >> 1);", init)''')
    t.write_text(s)
    print('separate queue rate/period/group and guarded-direct period; no profile ABI change')


if __name__=='__main__':main()
