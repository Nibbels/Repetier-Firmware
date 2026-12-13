// Task0043 host-only ordered owner-effect trace. No new firmware state.
// Each S boundary follows all effects in the preceding ideal Timer1
// interval. ADC service will be replayed independently at these boundaries.
#include "task0043-staged-exit.h"
static PrimeTraceExit task0043Exit{};
static std::FILE* task0043Trace = nullptr;
static bool task0043EntryCaptured = false;
static std::FILE* task0043RateTrace = nullptr;

void task0043TraceBoundary(unsigned stage) {
    if (!task0043Trace) return;
    assert(!task0043Exit.captured && (task0043EntryCaptured || !stage));
    const auto& output=Printer::extrusionOutput;
    assert(std::fprintf(task0043Trace,"S %llu %u %d %d %lu %lu %lu %lu %lu\n",
        static_cast<unsigned long long>(elapsedCpu),stage,
        int(output.pendingSteps()),int(output.leadSteps_),
        static_cast<unsigned long>(task0043BaseForward),static_cast<unsigned long>(task0043BaseReverse),
        static_cast<unsigned long>(extruder[1].forwardPulses),static_cast<unsigned long>(extruder[1].reversePulses),
        static_cast<unsigned long>(task0043OwnerRevocations))>0);
}

void task0043TraceAddition(int16_t delta,int16_t pending,int16_t lead) {
    if (task0043Trace) {
        assert(!task0043Exit.captured);
        assert(std::fprintf(task0043Trace,"A %d %d %d\n",int(delta),int(pending),int(lead))>0);
    }
}

void task0043TraceQ(int16_t pending,int16_t lead) {
    if (task0043Trace) {
        assert(!task0043Exit.captured);
        assert(std::fprintf(task0043Trace,"Q %d %d\n",int(pending),int(lead))>0);
    }
}

void task0043TraceOpen() {
    if (!task0043StageMode || task0043EntryDebt) return;
    const char* dir=std::getenv("TASK0043_STAGE_TRACE_DIR");
    if (!dir) return;
    char path[1024];
    const int n=std::snprintf(path,sizeof(path),"%s/stage-%u-%u-%u.txt",dir,
                              task0043StageMode,unsigned(primeSkip),pauseQueueMode);
    assert(n>0&&unsigned(n)<sizeof(path));
    assert(!task0043Trace);
    task0043Exit=PrimeTraceExit{};
    task0043EntryCaptured=false;
    task0043Trace=std::fopen(path,"w");
    assert(task0043Trace);
    if (task0043StageMode>=2 && !primeSkip && !pauseQueueMode) {
        const int rn=std::snprintf(path,sizeof(path),"%s/rate-%u.txt",dir,task0043StageMode);
        assert(rn>0&&unsigned(rn)<sizeof(path)&&!task0043RateTrace);
        task0043RateTrace=std::fopen(path,"w");
        assert(task0043RateTrace);
    }
    task0043TraceBoundary(0);
}

// The trace starts before StartLine::run(), not at recognition admission.
// This ordered marker follows the real Running publication, before the
// prime-owned flow/E setup. No ADC visit, file I/O under lock or new clock.
void task0043TraceEntry() {
    if (!task0043Trace) return;
    assert(!task0043EntryCaptured && !task0043Exit.captured && interruptsEnabled && Printer::startLine.active());
    task0043EntryCaptured=true;
    assert(std::fprintf(task0043Trace,"B %llu %lu\n",
        static_cast<unsigned long long>(elapsedCpu),
        static_cast<unsigned long>(task0043OwnerRevocations))>0);
}

// Capture the actual final owner state while the original StartLine
// frame still owns it. Do not write a file or sample the ADC under this lock.
void task0043CapturePrimeExit(bool settled,bool skipped) {
    if(!task0043Trace)return;
    assert(!interruptsEnabled && Printer::startLine.active() && task0043EntryCaptured && !task0043Exit.captured);
    task0043Exit.captured=true;
    task0043Exit.ticks=elapsedCpu;
    task0043Exit.owner=task0043OwnerRevocations;
    for(auto count:task0043PublishedStages)task0043Exit.published+=count;
    task0043Exit.settled=settled;
    task0043Exit.skipped=skipped;
    task0043Exit.printing=Printer::printJob.isPrinting();
    task0043Exit.blocked=Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked();
    task0043Exit.homed=Printer::areAxisHomed();
    task0043Exit.compensating=Printer::zMotion.compensationEnabled();
}

void task0043TraceClose() {
    if (!task0043Trace) return;
    // Do not publish a fictitious final ADC observation after prime ends.
    // Remaining open acquisition is deliberately not consumed.
    assert(task0043Exit.captured && interruptsEnabled);
    const auto& e=task0043Exit;
    assert(std::fprintf(task0043Trace,"X %llu %lu %u %u %u %u %u %u %u\n",
        static_cast<unsigned long long>(e.ticks),static_cast<unsigned long>(e.owner),
        e.published,unsigned(e.settled),unsigned(e.skipped),unsigned(e.printing),
        unsigned(e.blocked),unsigned(e.homed),unsigned(e.compensating))>0);
    assert(std::fclose(task0043Trace)==0);
    task0043Trace=nullptr;
    if (task0043RateTrace) {
        assert(std::fclose(task0043RateTrace)==0);
        task0043RateTrace=nullptr;
    }
}
