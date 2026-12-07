void configureStepperShutdown(GCode* com) {
    if (scanOwnsCoordinates()) return;
    if (!com->hasOnlyMFields(GCodeFields::SField)) {
        showInvalidSyntax(com->M);
        return;
    }
    if (Printer::blockAll || Printer::printJob.commandsBlocked() || Printer::pause.blocksCalibration()) return;
    if (com->hasS()) {
        if (!Printer::inactivity.setStepperTimeoutSeconds(com->S))
            showInvalidSyntax(com->M);
    } else {
        if (Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume)
            && !scanOwnsCoordinates() && !Printer::blockAll && !Printer::printJob.commandsBlocked()
            && !Printer::pause.blocksCalibration())
            Printer::disableAllSteppersNow();
    }
}
