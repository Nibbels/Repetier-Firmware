#include "Repetier.h"
#include "GCodeInput.h"

PrintJob Printer::printJob;

void PrintJob::service(uint32_t now) {
    if(emergencyLocked())return;
    switch (phase_) {
    case Phase::Braking:
        GCodeInput::readFromSerial();
        Printer::finishPrintStop();
        return;

    case Phase::Draining:
        // Drain incoming bytes while the command parser rejects new work.
        GCodeInput::readFromSerial();
        if (static_cast<int32_t>(now - phaseSince_) <= drainDelayMs)
            return;
        if (PrintLine::hasLines() || PrintLine::directMoveActive()) {
            phaseSince_ = now;
            return;
        }

        // Targets and heater grants were cleared at Stop admission.
        discardScans();
        Com::printFLN(PSTR("Stop complete"));
        phaseSince_ = now;
        phase_ = Phase::WaitingToOutput;
        return;

    case Phase::WaitingToOutput:
        // Only the outer command loop may release the stop inhibit and
        // start a new output script; older wait/plan frames must unwind.
        return;

    case Phase::Idle:
    case Phase::Printing:
        return;
    }
}

void PrintJob::servicePendingOutput(uint32_t now) {
    {
        InterruptProtectedBlock lock;
        if (Printer::blockAll || emergencyLocked() || phase_ != Phase::WaitingToOutput ||
            static_cast<int32_t>(now - phaseSince_) <= outputDelayMs)
            return;
        Printer::extrusionOutput.allow(ExtrusionOutput::Inhibit::PrintStop);
        phase_ = Phase::Idle;
    }
    outputObject(false);
}
