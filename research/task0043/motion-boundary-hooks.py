"""Task0043 scratch-only event marks shared by full and rare-path replay."""


def mark_boundary_events(executor):
    # Research-only event marks at existing motion branches. The separate
    # completed-slot/edge oracle above remains unchanged.
    for old, new in (
        ("    if (move == nullptr) {\n",
         "    if (move == nullptr) {\n        task0043ModelBreak(1);\n"),
        ("    if (move->stepsRemaining<=0 || move->isNoMove()) {\n",
         "    if (move->stepsRemaining<=0 || move->isNoMove()) {\n        task0043ModelBreak(1);\n"),
        ("    if (clock.epochs==2 || directionOwner!=DirectionOwner::Queued) {\n",
         "    if (clock.epochs==2 || directionOwner!=DirectionOwner::Queued) {\n        task0043ModelBreak(1);\n"),
        ("void StepExecutor::initializeQueuedPath(PrintLine& move) {\n",
         "void StepExecutor::initializeQueuedPath(PrintLine& move) {\n    task0043ModelBreak(8);\n    if (move.primaryAxis>Y_AXIS || !move.isEMove() || !move.isEPositiveMove() || move.isZMove() || move.isAbortAtEndstops() || move.isWarmUp() || move.queueTaskId()!=QueueTask::None) task0043ModelBreak(2);\n"),
        ("            if (!entry && queuedBrakeRequested()) {\n",
         "            if (!entry && queuedBrakeRequested()) {\n                task0043ModelBreak(1);\n"),
        ("        // Reservation loss is not a legal ordinary transition.",
         "        task0043ModelBreak(4);\n        // Reservation loss is not a legal ordinary transition."),
        ("    queuedRate=0;\n    queuedExitEnergy=0;\n    updateAdvanceSteps(move,0);\n",
         "    task0043ModelBreak(1);\n    queuedRate=0;\n    queuedExitEnergy=0;\n    updateAdvanceSteps(move,0);\n"),
        ("long StepExecutor::performDirectMove() {\n",
         "long StepExecutor::performDirectMove() {\n    task0043ModelBreak(1);\n"),
        ("    if (move->stepsRemaining <= 0 || move->isNoMove()) {\n        HAL::allowInterrupts();\n        finishMove(*move,forQueue);",
         "    if (move->stepsRemaining <= 0 || move->isNoMove()) {\n        if (forQueue) task0043ModelBreak(1);\n        HAL::allowInterrupts();\n        finishMove(*move,forQueue);"),
        ("            errors.value[E_AXIS] < move->delta[E_AXIS]) {\n            return minimumStepIntervalTicks;",
         "            errors.value[E_AXIS] < move->delta[E_AXIS]) {\n            if (forQueue) task0043ModelBreak(4);\n            return minimumStepIntervalTicks;"),
        ("                doESteps = false;\n",
         "                if (forQueue) task0043ModelBreak(4);\n                doESteps = false;\n"),
        ("    const bool towardLimit = limitDirection > 0 ? move->isPositiveMoveOfAxis(axis) : move->isNegativeMoveOfAxis(axis);\n",
         "    if (forQueue) task0043ModelBreak(4);\n    const bool towardLimit = limitDirection > 0 ? move->isPositiveMoveOfAxis(axis) : move->isNegativeMoveOfAxis(axis);\n"),
        ("    if (forQueue && xy.queuedOvertravel(axis)) {\n",
         "    if (forQueue && xy.queuedOvertravel(axis)) {\n        task0043ModelBreak(4);\n"),
        ("        if (!completedRate && queuedBrakeRequested()) {\n",
         "        if (!completedRate && queuedBrakeRequested()) {\n            task0043ModelBreak(1);\n"),
    ):
        if executor.count(old) != 1:
            raise ValueError(f"review Task0043 motion-boundary source anchor: {old!r}")
        executor = executor.replace(old, new, 1)
    return executor


def mark_tagged_boundaries(executor):
    """Reuse the scoped actual join and initial E-suffix witnesses.

    The caller installs the existing general marks first. These extra
    hooks observe only immutable slot tags and the actual transferred rate,
    never the foreground-owned geometric height.
    """
    for first, last, old, new in (
        ("uint32_t StepExecutor::finishQueuedSegment(", "\ntemplate<uint8_t forQueue>",
         "            finishMove(move,true);",
         "            task0043TagJoin(move,*next,entry);\n            finishMove(move,true);"),
        ("        if (finished) {\n            queuedRate=completedRate;",
         "        updateAdvanceSteps(*move,completedRate);",
         "            if (pendingNominalExtrusion()) return 1000;",
         "            if (pendingNominalExtrusion()) { task0043TagGap(); return 1000; }"),
    ):
        begin = executor.index(first)
        end = executor.index(last, begin)
        body = executor[begin:end]
        if body.count(old) != 1:
            raise ValueError(f"review Task0043 tagged-boundary source anchor: {old!r}")
        executor = executor[:begin] + body.replace(old, new, 1) + executor[end:]
    return executor
