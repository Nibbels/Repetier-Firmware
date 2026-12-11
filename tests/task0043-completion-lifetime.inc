// Actual CU-051 inline job-owner transitions. This helper checks the
// owner contract; the caller checks the separate numerical reference.
static void task0043CompletionTransition(PrintJob& job,unsigned scenario) {
    assert(scenario<7&&job.isPrinting()&&!job.commandsBlocked());
    assert(job.beginCompletion());
    // FinishingPrint still owns the admitted print tail. Ordinary
    // completion admission alone is not the end of the pressure context.
    assert(job.isPrinting()&&job.finishing()&&job.completionActive());
    assert(!job.commandsBlocked()&&!job.externalChangesBlocked());
    switch(scenario) {
    case 0: // retain admitted tail
        break;
    case 1: // unsuccessful completion releases to the original print
        job.leaveCompletion();
        assert(job.isPrinting()&&!job.completionActive());
        break;
    case 2: // physical presentation is no longer printing
    case 3: // a subsequent job can restore exactly the same predicates
    case 6: // Stop supersedes the presentation owner
        assert(job.beginPresentation()&&job.presenting()&&job.completionActive());
        assert(!job.isPrinting()&&!job.commandsBlocked()&&job.externalChangesBlocked());
        if(scenario==3) {
            job.leaveCompletion();assert(job.isIdle());
            job.admitPrintMotion();assert(job.isPrinting()&&!job.completionActive());
        } else if(scenario==6) {
            assert(job.beginStop()&&job.stopBraking());
            job.leaveCompletion();assert(job.stopBraking());
            assert(job.finishStop(17)&&job.commandsBlocked());
        }
        break;
    case 4: // Stop while the tail still belongs to the print
        assert(job.beginStop()&&job.stopBraking());
        job.leaveCompletion();assert(job.stopBraking());
        assert(job.finishStop(17)&&job.commandsBlocked());
        break;
    case 5: // terminal latch survives the superseded frame's unwind
        assert(job.beginMotionEmergency());job.leaveCompletion();
        assert(job.motionEmergencyPending()&&job.commandsBlocked());
        break;
    default:assert(false);
    }
    assert(job.isPrinting()==(scenario<2||scenario==3));
    assert(job.commandsBlocked()==(scenario>=4));
}
