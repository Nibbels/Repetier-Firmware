"""One-byte cruise phase and settled positive lead. Local Solo experiment only."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_cruise_build as phase


def replace(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new)


def transform(tree):
    root=tree/'Repetier'
    h=root/'ExtrusionOutput.h'
    anchor='    int16_t pendingSteps() const { return pendingSteps_; }'
    h.write_text(replace(h.read_text(),anchor,anchor+'''
    // Timer1 reads this word only under the output transaction lock.
    int16_t leadStepsLocked() const { return leadSteps_; }'''))
    p=root/'StepExecutor.cpp'
    s=p.read_text()
    state='''// Timer1 alone owns this latch. Clear it also at every repeat and resume.
enum class QueuedPhase : uint8_t { Transition, Braking, Cruise };
static QueuedPhase queuedPhase;
'''
    a=s.index('inline void StepExecutor::updateAdvanceSteps(')
    b=s.index('void StepExecutor::stepSlowedZCompensation()',a)
    advance=s[a:b]
    s=replace(s,advance,'')
    s=replace(s,state,'')
    state=state.replace('Braking, Cruise','Braking, Cruise, Settled')
    anchor='    return pendingNominalExtrusionLocked();\n}\n'
    s=replace(s,anchor,anchor+'\n'+state)
    anchor='    if (!Printer::extrusionOutput.advanceEnabled() || Printer::extrusionOutput.blocked())'
    advance=replace(advance,anchor,'''    // A settled cruise holds a positive lead exactly equal to the Q16
    // floor for this immutable slot and attained rate. Other owners may
    // clear the lead but cannot publish a different positive value.
    const bool queued=&move!=&PrintLine::direct && speed;
    if (queuedPhase==QueuedPhase::Settled) {
        if (queued) {
            HAL::forbidInterrupts();
            const bool retained=Printer::extrusionOutput.leadStepsLocked()!=0;
            HAL::allowInterrupts();
            if (retained) return;
        }
        queuedPhase=QueuedPhase::Cruise;
    }
'''+anchor)
    advance=replace(advance,'''        !HAL::heaterLeaseFault())
        Printer::extrusionOutput.trackLead(lead);''','''        !HAL::heaterLeaseFault()) {
        Printer::extrusionOutput.trackLead(lead);
        // Never skip the fractional hold case. A later base step could
        // absorb it, even at exactly the same attained speed.
        if (queued && queuedPhase==QueuedPhase::Cruise && uint16_t(lead>>16) &&
            Printer::extrusionOutput.leadStepsLocked()==int16_t(lead>>16))
            queuedPhase=QueuedPhase::Settled;
    }''')
    anchor='// Every caller has a fixed XY axis and motion owner.'
    s=replace(s,anchor,advance+anchor)
    s=replace(s,'const bool reuse=queuedPhase==QueuedPhase::Cruise','const bool reuse=queuedPhase>=QueuedPhase::Cruise')
    p.write_text(s)


def generate(src,tree,group,kind):
    assert group==1 and kind=='settled'
    phase.generate(src,tree,1,'triple')
    transform(tree)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir')
    with patch.object(phase.base,'generate',generate):
        phase.base.build(*(Path(x).resolve() for x in sys.argv[1:]),1,'settled')
