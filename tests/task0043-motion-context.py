#!/usr/bin/env python3
"""Task0043 research-only window yield on the real M3912 motion replay.

Reuse the canonical start-line-motion runner and its assertions. The private
overlay adds a lead-write oracle and observes every ideal Timer1 interval.
No production source, actual motion algorithm or shared replay is changed.
"""
from pathlib import Path
import os
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory


# The capture's explicit file contract is shared with the ledger reader.
# Keep the original tagged path and require every new sidecar; no glob
# that could silently accept a missing or unexpected capture.
TAGGED_PATHS = (("short", "tagged-short-joins.txt"),
                ("sparse1", "tagged-sparse1.txt"),
                ("sparse12", "tagged-sparse12.txt"))


def tagged_trace_names():
    return ({path for _, path in TAGGED_PATHS} |
            {f"tagged-demand-{name}.txt" for name, _ in TAGGED_PATHS})


def verify_tagged_sidecar(path, sidecar):
    from itertools import zip_longest
    # The first six numerical fields MUST describe precisely the same
    # executor intervals, including endpoints, geometry and revocation.
    count = 0
    with path.open() as trace, sidecar.open() as ledger:
        for t, d in zip_longest(trace, ledger):
            assert t is not None and d is not None, (path, sidecar, count)
            a, b = t.split(), d.split()
            assert len(a) == 7 and len(b) == 14, (path, sidecar, count)
            assert a[0] == "T" and b[0] == "D" and a[1:] == b[1:7], (path, sidecar, count)
            count += 1
    assert count, path


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review Task0043 motion-context source anchor: {old!r}")
    return source.replace(old, new, 1)


def staged_producer(source, tests):
    source = replace_once(source, "StartLine Printer::startLine;\n", "StartLine Printer::startLine;\n\n" + (tests / "task0043-staged-producer.inc").read_text(encoding="utf-8"))
    source = replace_once(source, "    if (PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,false,axes & (PrimeX | PrimeY))\n        != QueueMoveResult::Rejected)\n        Printer::inactivity.recordActivity(HAL::timeInMilliseconds());", "    const auto result=PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,false,axes & (PrimeX | PrimeY));\n    if (task0043StageMode) {\n        assert(result==QueueMoveResult::Published);\n        uint8_t tail=PrintLine::queue.writeIndex();\n        MoveQueue::previousIndex(tail);\n        task0043SlotStage[tail]=task0043ProducingStage;\n        if (task0043StageMode==4) assert(!PrintLine::queue.slot(tail).stepProfile.advanceL);\n        ++task0043PublishedStages[unsigned(task0043ProducingStage)];\n        int32_t expected=0;\n        if (axes&PrimeX) {\n            assert(MotionNumericDomain::roundStep(x*Printer::stepsPerMm(X_AXIS),expected));\n            assert(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==expected);\n        }\n        if (axes&PrimeY) {\n            assert(MotionNumericDomain::roundStep(y*Printer::stepsPerMm(Y_AXIS),expected));\n            assert(Printer::cartesianPlanner.lastQueuedSteps(Y_AXIS)==expected);\n        }\n    }\n    if (result!=QueueMoveResult::Rejected)\n        Printer::inactivity.recordActivity(HAL::timeInMilliseconds());")
    source = replace_once(source, "        for (float progress = 0.0025f; progress <= 1.0f; progress += 0.0025f) {", "        // Fixture assumes only the first line was requested; actual\n        // physical continuity is checked independently in the replay.\n        const auto schedule=SenseOffsetResearch::PrimeSchedule::plan(length,settings.speed,1726,\n                                                                      task0043StageMode && line==1);\n        if (task0043StageMode && line==1)\n            task0043PrepareGeometry(schedule,startX,startY,x,y);\n        uint16_t stageSegment=0;\n        for (float progress = 0.0025f; progress <= 1.0f; progress += 0.0025f) {")
    source = replace_once(source, "            queuePrimeCoordinates(PrimeX | PrimeY | PrimeE,", "            task0043ProducingStage=schedule.stage(stageSegment);\n            queuePrimeCoordinates(PrimeX | PrimeY | PrimeE,")
    source = replace_once(source, "                                  0.0f, startE + (e - startE) * progress, settings.speed);\n        }", "                                  0.0f, startE + (e - startE) * progress,\n                                  task0043StageMode>=2?schedule.feed(stageSegment,settings.speed):settings.speed);\n            ++stageSegment;\n        }\n        task0043ProducingStage=Task0043Stage::Ordinary;")
    # Mode 4 is the proposed simpler entry contract. No mode or gain
    # settings are changed; drain the previous physical output before prime.
    source = replace_once(source,
        "    if (!Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume))",
        "    if (!Commands::waitForMotion(task0043StageMode==4?Commands::MotionWait::AllOutputs:Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume))")
    source = replace_once(source, "    Printer::admitPrintMotion();\n    runPrepared(command);",
                          "    if (task0043EntryDebt) task0043EntryDrained();\n"
                          "    Printer::admitPrintMotion();\n    runPrepared(command);")
    # Capture actual admitted Running entry before prime-owned setup; the
    # host fixture does not schedule an interrupt between unlock and this hook.
    source = replace_once(source, "    const auto settings = readSettings(command);",
                          "    task0043TraceEntry();\n    const auto settings = readSettings(command);")
    source = replace_once(source, "        phase_ = Phase::Idle;",
                          "        task0043CapturePrimeExit(settled, skipRequested());\n"
                          "        phase_ = Phase::Idle;")
    return source


def zero_gain_planner(source):
    # Compare zero prepared gain while retaining the configured physical
    # E writer. Keep the existing gain domain checks; suppress the result
    # before publication, not by modifying an already released queue slot.
    source = replace_once(source, '#include "MotionPlanner.h"\n',
                          '#include "MotionPlanner.h"\nextern unsigned task0043StageMode;\n')
    return replace_once(source, "        stepProfile.advanceL = uint16_t(gain);",
                        "        stepProfile.advanceL = uint16_t(gain);\n"
                        "        if (task0043StageMode==4 && queued && Printer::startLine.active())\n"
                        "            stepProfile.advanceL=0;")


def staged_case(source):
    # A0 is a separate control, selected before the actual tool handoff.
    # Keep all A100 scenarios and their assertions; A0 also checks the
    # ordinary first G1 at A0 without inserting a new drain or reset.
    source = replace_once(source, "    extruder[1].advanceL = 100.0f;", "    extruder[1].advanceL = task0043StageMode==3?0.0f:100.0f;")
    source = replace_once(source, "    assert(Extruder::current == extruder+1 && Printer::extrusionOutput.advanceEnabled());", "    assert(Extruder::current == extruder+1 && Printer::extrusionOutput.advanceEnabled()==(task0043StageMode!=3));")
    source = replace_once(source, "    assert(peakLead > 0);", "    if (task0043StageMode==4) { if (!pauseMode) assert(peakLead==0); }\n    else assert(task0043StageMode==3?peakLead==0:peakLead>0);")
    source = replace_once(source, "           segment.isEPositiveMove() && segment.stepProfile.advanceL > 0);", "           segment.isEPositiveMove() && (task0043StageMode==3?segment.stepProfile.advanceL==0:segment.stepProfile.advanceL>0));")
    source = replace_once(source, "    assert(Extruder::stepPulses == Extruder::trailingEdges && peakLead > 0);", "    assert(Extruder::stepPulses == Extruder::trailingEdges && (task0043StageMode==3?peakLead==0:peakLead>0));")
    source = replace_once(source, "primeMoves>=41", "primeMoves>=(task0043StageMode?442U:41U)")
    source = replace_once(source, "primeMoves>=81", "primeMoves>=(task0043StageMode?482U:81U)")
    source = replace_once(source, "prime.I = 1;", "prime.I = task0043StageMode?2:1;")
    source = replace_once(source, "    } else assert(primeMoves == (skip ? 81U : 402U));", "    } else assert(primeMoves == (task0043StageMode?(skip?482U:803U):(skip?81U:402U)));")
    source = replace_once(source, "    const unsigned segments=skip?primeMoves-1:400;", "    const unsigned segments=skip?primeMoves-(task0043StageMode?402U:1U):400;")
    source = replace_once(source, "    const int32_t primeX = std::lround(2400.0 + 16960.0*segments/400.0);", "    const int32_t primeX = std::lround(task0043StageMode?19360.0-16960.0*segments/400.0:2400.0+16960.0*segments/400.0);")
    source = replace_once(source, "    const int32_t primeY = std::lround(3840.0 + 800.0*segments/400.0) + (skip?0:400);", "    const int32_t primeY = std::lround(task0043StageMode?5040.0-800.0*segments/400.0:3840.0+800.0*segments/400.0) + (skip?0:400);")
    source = replace_once(source, "    const int32_t primeExpectedE = std::lround(2968.0*segments/400.0+0.375);", "    const int32_t primeExpectedE = std::lround((task0043StageMode?2968.0:0.0)+2968.0*segments/400.0+0.375);")
    source = replace_once(source, "    const int beforePrimeE = extruder[1].deliveredSteps;",
                          "    const int beforePrimeE = task0043SeedEntryDebt();")
    return source


def staged_runner(source):
    source = replace_once(source, "    if (!std::strcmp(argv[1],\"prime-motion-complete\")", "    if (!std::strcmp(argv[1],\"prime-motion-two-ordinary\") || !std::strcmp(argv[1],\"prime-motion-staged\")\n        || !std::strcmp(argv[1],\"prime-motion-staged-play\") || !std::strcmp(argv[1],\"prime-motion-staged-pause\")\n        || !std::strcmp(argv[1],\"prime-motion-staged-a0\")\n        || !std::strcmp(argv[1],\"prime-motion-zero-gain\")\n        || !std::strcmp(argv[1],\"prime-motion-zero-gain-play\") || !std::strcmp(argv[1],\"prime-motion-zero-gain-pause\")) {\n        const bool zeroGain=!std::strcmp(argv[1],\"prime-motion-zero-gain\") || !std::strcmp(argv[1],\"prime-motion-zero-gain-play\") || !std::strcmp(argv[1],\"prime-motion-zero-gain-pause\");\n        task0043StageMode=zeroGain?4:!std::strcmp(argv[1],\"prime-motion-two-ordinary\")?1:!std::strcmp(argv[1],\"prime-motion-staged-a0\")?3:2;\n        const bool paused=!std::strcmp(argv[1],\"prime-motion-staged-pause\") || !std::strcmp(argv[1],\"prime-motion-zero-gain-pause\");\n        primeMotionCase(paused || !std::strcmp(argv[1],\"prime-motion-staged-play\") || !std::strcmp(argv[1],\"prime-motion-zero-gain-play\"),paused?1:0);\n        return 0;\n    }\n    if (!std::strcmp(argv[1],\"prime-motion-complete\")")
    source = replace_once(source, "                         \"prime-motion-pause-full\", \"prime-motion-pause-low\"):", "                         \"prime-motion-pause-full\", \"prime-motion-pause-low\",\n                         \"prime-motion-two-ordinary\", \"prime-motion-staged\",\n                         \"prime-motion-staged-play\", \"prime-motion-staged-pause\",\n                         \"prime-motion-staged-a0\", \"prime-motion-zero-gain\",\n                         \"prime-motion-zero-gain-play\", \"prime-motion-zero-gain-pause\"):")
    source = replace_once(source, "            subprocess.run([str(executable), scenario], check=True, timeout=30)\n",
                          "            subprocess.run([str(executable), scenario], check=True, timeout=30)\n"
                          "            if scenario == \"prime-motion-zero-gain\":\n"
                          "                for debt in (\"1\", \"2\", \"3\"):\n"
                          "                    subprocess.run([str(executable), scenario], check=True, timeout=30,\n"
                          "                                   env=dict(os.environ, TASK0043_ENTRY_DEBT=debt))\n")
    # The shared runner copies only *.inc fixtures into its inner overlay.
    # This task's exit header is also required there; leave the shared
    # runner itself untouched.
    anchor = '        (overlay / "pause-sense-offset.cpp").write_text(cpp, encoding="utf-8")'
    source = replace_once(source, anchor,
        '        cpp = replace(cpp, \'#include "pause-sense-offset-firmware.inc"\', '
        '\'void task0043TagPublished(PrintLine&,int32_t,bool,bool);\\nvoid task0043TagPacked();\\nvoid task0043TagEffect(PrintLine*,bool);\\nvoid task0043TagJoin(const PrintLine&,const PrintLine&,uint16_t);\\nvoid task0043TagGap();\\nvoid task0043TagDemand(bool,bool);\\nvoid task0043TagBreak(uint8_t);\\n#include "pause-sense-offset-firmware.inc"\')\n' + anchor)
    source = replace_once(source, anchor,
                          '        (overlay / "task0043-staged-exit.h").symlink_to(tests / "task0043-staged-exit.h")\n'
                          + anchor)
    return source


def tagged_trace_controls(exe, build, pattern):
    """Directed parser/continuity controls, not another executor."""
    import hashlib
    for dt in (16000, 8000):
        def depositing(t):
            return any(a*16000 <= t < b*16000 for a,b in ((250,1450),(1480,2800),(2840,3300)))
        def endpoint(t):
            return depositing(t) and t%(25*16000)!=0 and depositing(t-dt)
        rows = []
        for t in range(0,4200*16000,dt):
            end = t+dt
            hidden = end in (917*16000,2173*16000)
            join = depositing(t) and depositing(end) and end%(25*16000)==0
            transition = depositing(t)!=depositing(end)
            mask = (8 if join else 0)|(2 if transition else 0)|(1 if hidden else 0)
            rows.append(["T",10**12+t,dt,int(endpoint(t)),
                         int(depositing(t) and depositing(end) and not hidden),mask,int(endpoint(end))])
        path = build / f"tagged-control-{dt}.txt"
        def write(rs):
            path.write_text("".join(" ".join(map(str,row))+"\n" for row in rs), encoding="utf-8")
        write(rows)
        outputs = []
        for phase in range(125):
            output = subprocess.check_output([str(exe),"--tagged-trace",str(path),str(phase)],text=True,timeout=30)
            m = pattern.fullmatch(output)
            assert m, output
            values = tuple(map(int,m.groups()))
            assert values[0]==phase and values[4]==values[7] and not values[8]
            outputs.append(output)
        assert any(int(pattern.fullmatch(output).group(8)) for output in outputs)
        assert any(int(pattern.fullmatch(output).group(7)) for output in outputs)
        print(f"Task0043 tagged trace controls: dt={dt} phases=125 sha256="
              f"{hashlib.sha256(''.join(outputs).encode()).hexdigest()} PASS (supplied trace)",flush=True)
        if dt!=16000:
            continue
        for kind,phase,message in (("hidden",0,"!admitted||truth"),("travel",1,"!admitted||truth"),
                                   ("gap",0,"start==previousEnd&&eligible==previousEligible"),
                                   ("endpoint",0,"start==previousEnd&&eligible==previousEligible")):
            changed = [row.copy() for row in rows]
            for i,row in enumerate(changed):
                if kind=="hidden":row[5]&=~1
                if kind=="travel":row[5]&=~2
                if i==400 and kind=="gap":row[1]+=1
                if i==400 and kind=="endpoint":row[3]^=1
            write(changed)
            result = subprocess.run([str(exe),"--tagged-trace",str(path),str(phase)],cwd=build,
                                    capture_output=True,text=True,timeout=30)
            assert result.returncode!=0 and message in result.stderr,(kind,result.stderr)
    print("Task0043 tagged trace controls: four malformed/missing-event traces rejected PASS",flush=True)


def replay_stage_adc(root, temp, traces):
    # Reuse the actual event-return driver and the independent ADC model.
    # The captured motion trace is the only motion input.
    tests = root / "tests"
    firmware = root / "Repetier"
    adc = runpy.run_path(str(tests / "task0043-adc-events.py"))
    gauge = (firmware / "StrainGauge.cpp").read_text(encoding="utf-8")
    header, source = (
        (firmware / "StrainGauge.h").read_text(encoding="utf-8"),
        gauge[gauge.index("namespace {"):],
    )
    build = temp / "adc"
    build.mkdir()
    (build / "StrainGauge.h").write_text(header, encoding="utf-8")
    driver = adc["instrument"](source)
    anchor = "uint8_t StrainGauge::service(uint32_t now, TriggerMode trigger) {"
    driver = replace_once(driver, anchor, anchor + "\n    ++oracleVisits;")
    (build / "strain-gauge-firmware.inc").write_text(driver, encoding="utf-8")
    # Exactly the same ownership observer used in the session-owned collector.
    # Only the fixture gauge argument and initial sequence differ here.
    owned = runpy.run_path(str(tests / "task0043-prime-owned-collector.py"))
    session = owned["session_core"](tests, replace_once, "uint32_t(0)")
    session = replace_once(session, "bool observe(uint32_t now,uint8_t events){",
                           "bool observe(const StrainGauge& gauge,uint32_t now,uint8_t events){")
    session = replace_once(session, "Printer::strainGauge.latest(now,sample)", "gauge.latest(now,sample)")
    (build / "session-core.inc").write_text(session, encoding="utf-8")
    # Use the installed selected-settings/observation owner. The numerical
    # reference remains a research comparator with a supplied trace exit.
    (build / "SenseOffsetControl.h").write_text(
        (firmware / "SenseOffsetControl.h").read_text(encoding="utf-8"),
        encoding="utf-8")
    device = (tests / "strain-gauge-device.h").read_text(encoding="utf-8")
    device = replace_once(device, "struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };\n", "")
    (build / "staged-gauge-device.inc").write_text(device, encoding="utf-8")
    # Same actual axis/flag definitions used by the earlier tag tests.
    motion = (firmware / "Motion.h").read_text(encoding="utf-8")
    a = motion.index("constexpr int FLAG_WARMUP")
    (build / "layer-aperture-flags.inc").write_text(
        motion[a:motion.index("enum DirectMovePhase", a)], encoding="utf-8")
    a = motion.index("    inline bool isXPositiveMove()")
    (build / "layer-aperture-axis.inc").write_text(
        motion[a:motion.index("    static const MoveQueue& queuedMoves()", a)], encoding="utf-8")
    # Reuse the exact existing time-weighted comparator, not another
    # numerical implementation. It runs only in the new tagged-window mode.
    fresh = (tests / "task0043-fresh-window.cpp").read_text(encoding="utf-8")
    first = fresh.index("constexpr int cap=30, P=1500, allowance=500;")
    last = fresh.index("void controls() {", first)
    (build / "tagged-window-block.inc").write_text(fresh[first:last].rstrip() + "\n", encoding="utf-8")
    exe = build / "staged-adc"
    subprocess.run([
        os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
        "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
        "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
        str(tests / "task0043-staged-adc.cpp"), "-o", str(exe),
    ], check=True)
    subprocess.run([str(exe), "--self-test"], check=True, timeout=30)
    subprocess.run([str(exe), "--first-group-control"], check=True, timeout=30)
    for control in ("--entry-old", "--entry-owned", "--entry-context"):
        subprocess.run([str(exe), control], check=True, timeout=30)
    phase = runpy.run_path(str(root / "research/task0043/phase-oracle.py"))
    phase["verify"](exe, build)
    import re
    # Same real driver/device and one-byte fence, supplied short-segment
    # motion events. Keep this distinct from captured actual-motion traces.
    pattern = re.compile(r"Task0043 tagged aperture: phase=(\d+) published=(\d+) combined=(\d+) faults=(\d+) truth=(\d+) endpoints=(\d+) endpointFalse=(\d+) selective=(\d+) allJoins=(\d+) joins=(\d+) hidden=(\d+) unacked=(\d+) PASS\n")
    totals = [0]*11
    for offset in range(125):
        output = subprocess.check_output([str(exe), "--tagged-aperture", str(offset)], text=True, timeout=30)
        match = pattern.fullmatch(output)
        assert match, output
        values = tuple(map(int, match.groups()))
        assert values[0] == offset and values[4] == values[7] and not values[8]
        assert values[5]-values[6] == values[4], output
        totals = [x+y for x,y in zip(totals,values[1:])]
    assert totals[0] == totals[1] and totals[2] and totals[3] and totals[6]
    assert totals[9] == 250 and totals[10] > 0
    print("Task0043 tagged aperture: phases=125 " + " ".join(
        f"{name}={value}" for name,value in zip(
            ("published","combined","faults","truth","endpoints","endpointFalse","selective","allJoins","joins","hidden","unacked"),totals)) +
        " PASS (motion events supplied)", flush=True)
    # Consume the exact captured timed path with the same ADC event/fence
    # consumer. Independent interval truth comes from physical slot effects,
    # not from the sticky marks. Conservative rejection is permitted here;
    # all original supplied-motion phase expectations above remain exact.
    actual_pattern = re.compile(pattern.pattern.replace("Task0043 tagged aperture:", "Task0043 actual tagged aperture:"))
    tagged_trace_controls(exe, build, actual_pattern)
    actual_totals = [0]*11
    for offset in range(125):
        output = subprocess.check_output([str(exe), "--tagged-trace",
                                         str(traces / "tagged-short-joins.txt"), str(offset)], text=True, timeout=30)
        match = actual_pattern.fullmatch(output)
        assert match, output
        values = tuple(map(int, match.groups()))
        assert values[0] == offset and values[4] >= values[7] >= values[8]
        assert values[5]-values[6] == values[4], output
        actual_totals = [x+y for x,y in zip(actual_totals,values[1:])]
    assert actual_totals[3] > 0 and actual_totals[6] > actual_totals[7]
    print("Task0043 actual tagged aperture: phases=125 " + " ".join(
        f"{name}={value}" for name,value in zip(
            ("published","combined","faults","truth","endpoints","endpointFalse","selective","allJoins","joins","hidden","unacked"),actual_totals)) +
        " PASS (captured ideal motion, simulated ADC)", flush=True)
    collector_pattern = re.compile(r"Task0043 staged collector: delayMs=(\d+) ready=(\d+) sealed=(\d+) accepted=(\d+),(\d+),(\d+) earlyOverload=(\d+) reason=([a-z-]+) PASS\n")

    preset_pattern = re.compile(r"Task0043 staged preset: ready=(\d+) exit=(\d+) ownerMatch=(\d+) fresh=(\d+) applied=(\d+) P=(\d+) PASS\n")

    def collected(trace, delay_ms, profile="--collect", edit=None):
        args = [str(exe), str(traces / trace), str(delay_ms), profile]
        if edit is not None:
            args.append(edit)
        output = subprocess.check_output(args, text=True, timeout=30)
        rows = output.splitlines(keepends=True)
        assert len(rows) == 3, output
        match = collector_pattern.fullmatch(rows[1])
        assert match, output
        values = tuple(map(int, match.groups()[:-1]))
        assert values[0] == delay_ms and values[1] <= values[2] <= 1
        assert all(0 <= n <= 4 for n in values[3:6])
        if values[1]:
            assert values[3:6] == (4,4,4) and match.group(8) == "none"
        preset = preset_pattern.fullmatch(rows[2])
        assert preset, output
        ready, complete, same_owner, fresh, applied, threshold = map(int, preset.groups())
        assert ready == values[1] and all(x in (0,1) for x in (complete,same_owner,fresh,applied))
        # The independent fixture intent names the uninterrupted two-line
        # cases; actual completion itself comes only from the X record.
        assert complete == int(trace.endswith("-0-0.txt")), output
        revoked = edit is not None and edit != "prepared-read"
        assert applied == int(bool(ready and complete and same_owner and fresh and not revoked)), output
        assert threshold == (1500 if applied else 1600 if edit == "prepared-manual" else 1200), output
        return rows[0], rows[1], values, match.group(8), applied
    expected = {"stage-1-0-0.txt", "stage-2-0-0.txt", "stage-2-1-0.txt", "stage-2-1-1.txt", "stage-3-0-0.txt",
                "stage-4-0-0.txt", "stage-4-1-0.txt", "stage-4-1-1.txt"}
    expected_rates = {"rate-2.txt", "rate-3.txt", "rate-4.txt"}
    actual = {p.name for p in traces.iterdir()}
    expected_model = {"model-0.txt", "model-1.txt",
                      "model-irregular-0.txt", "model-irregular-1.txt"}
    expected_context = {name.replace("model-", "context-", 1) for name in expected_model}
    expected_all = expected | expected_rates | expected_model | expected_context | tagged_trace_names()
    if actual != expected_all:
        raise ValueError(f"trace mismatch: {actual} vs {expected_all}")
    for path in sorted(traces.glob("stage-*.txt")):
        print(f"Task0043 ADC on actual ideal trace {path.name}", flush=True)
        subprocess.run([str(exe), str(path)], check=True, timeout=30)
    # Reuse the full staged trace; no additional motion executor or capture.
    # Delay only the initial ADC activation, not individual conversions.
    for advance, trace in [(100, "stage-2-0-0.txt"), (0, "stage-3-0-0.txt"),
                           ("100-zero-gain", "stage-4-0-0.txt")]:
        print(f"Task0043 staged phase sweep Advance={advance}", flush=True)
        first = [0]*3
        any4 = [0]*3
        all_first = all_any = faults = 0
        ready = sealed = applied_presets = 0
        reasons = {}
        offsets = set()
        for delay_ms in range(125):
            output, collector_row, result, reason, applied = collected(trace, delay_ms)
            applied_presets += applied
            ready += result[1]
            sealed += result[2]
            reasons[reason] = reasons.get(reason, 0) + 1
            match = phase["pattern"].fullmatch(output)
            assert match, output
            values = tuple(map(int, match.groups()))
            assert values[0] == delay_ms
            a, b = values[1:4], values[4:7]
            assert all(x <= min(4,y) for x,y in zip(a,b))
            offsets.add(values[7:10])
            faults += bool(values[10])
            if not values[10]:
                first = [x+(y==4) for x,y in zip(first,a)]
                any4 = [x+(y>=4) for x,y in zip(any4,b)]
                all_first += all(y==4 for y in a)
                all_any += all(y>=4 for y in b)
            print(output, collector_row, sep="", end="", flush=True)
        assert all_first <= all_any
        print(f"Task0043 A/B Advance={advance} phases=125 distinctOffsets={len(offsets)} "
              f"first={first} any={any4} allFirst={all_first} allAny={all_any} faults={faults} PASS",flush=True)
        print(f"Task0043 collector Advance={advance} phases=125 ready={ready} sealed={sealed} reasons={reasons} PASS",flush=True)
        assert applied_presets <= ready
        print(f"Task0043 staged preset Advance={advance} phases=125 ready={ready} applied={applied_presets} PASS",flush=True)

    # Actual interrupted and wrong-rate traces, plus explicit synthetic
    # force and lifecycle negative controls on the identical complete trace.
    for trace in ["stage-1-0-0.txt", "stage-2-1-0.txt", "stage-2-1-1.txt",
                  "stage-4-1-0.txt", "stage-4-1-1.txt"]:
        _, row, result, _, applied = collected(trace, 0)
        assert result[1:3] == (0,0) and not applied, (trace,row)
        print(f"Task0043 collector negative {trace}: {row}",end="",flush=True)
    for profile, reason in [("--collect-anchor-miss", "anchor"),
                            ("--collect-overload", "overload"),
                            ("--collect-revoked", "context")]:
        _, row, result, why, applied = collected("stage-4-0-0.txt", 0, profile)
        assert not result[1] and not applied and why == reason, (profile,row)
        if profile == "--collect-anchor-miss":
            assert result[2:6] == (0,4,4,4), row
        elif profile == "--collect-overload":
            assert result[2:7] == (0,0,0,0,1), row
        else:
            assert result[2:6] == (1,4,4,4), row
        print(f"Task0043 collector negative {profile}: {row}",end="",flush=True)

    # Directed writer events on already eligible actual-motion traces.
    # No new motion or ADC schedule; retain the old 375-phase comparison.
    edits = ("entry-aba", "measuring-aba", "sealed-aba", "prepared-aba",
             "prepared-manual", "prepared-read")
    cases = allowed = 0
    for trace in ("stage-3-0-0.txt", "stage-4-0-0.txt"):
        for delay_ms in (0, 62, 124):
            baseline = collected(trace, delay_ms)
            assert baseline[2][1:6] == (1,1,4,4,4) and baseline[4]
            for edit in edits:
                result = collected(trace, delay_ms, edit=edit)
                assert result[:4] == baseline[:4], (trace,delay_ms,edit,result)
                assert result[4] == int(edit == "prepared-read")
                cases += 1
                allowed += result[4]
    assert cases == 36 and allowed == 6
    print(f"Task0043 staged writer fence: {cases} actual-trace cases, {allowed} admitted, "
          f"{cases-allowed} revoked; unchanged numerical result PASS", flush=True)

    # Separate compact diagnostics on the same captured chronology. Keep
    # the existing ADC trace schema and every old replay unchanged.
    import hashlib
    rate = runpy.run_path(str(root / "research/task0043/rate-snapshot-oracle.py"))
    rate["self_test"]()
    for path in sorted(traces.glob("rate-*.txt")):
        print(f"Task0043 rate trace {path.name} sha256={hashlib.sha256(path.read_bytes()).hexdigest()}",
              flush=True)
        rate["report"](rate["read"](path))
    boundary = runpy.run_path(str(root / "research/task0043/context-boundary-oracle.py"))
    boundary["self_test"]()
    for path in sorted(traces.glob("model-*.txt")):
        print(f"Task0043 mixed model trace {path.name} sha256={hashlib.sha256(path.read_bytes()).hexdigest()}",
              flush=True)
        rows = rate["read"](path)
        rate["report_model"](rows)
        sidecar = path.with_name(path.name.replace("model-", "context-", 1))
        print(f"Task0043 context trace {sidecar.name} sha256={hashlib.sha256(sidecar.read_bytes()).hexdigest()}", flush=True)
        boundary["report"](rows, sidecar)
    # Same independent interval comparator, now with actual first-layer
    # effect labels and the two scoped join/suffix marks. This is a timed
    # motion comparison, not yet ADC admission or an actual force model.
    from types import SimpleNamespace
    path = traces / "tagged-short-joins.txt"
    rows, masks = [], []
    for line in path.read_text().splitlines():
        marker, *fields = line.split()
        assert marker == "T" and len(fields) == 6
        start, duration, eligible, actual, mask, end_eligible = map(int, fields)
        assert duration > 0 and eligible in (0,1) and actual in (0,1) and end_eligible in (0,1)
        if rows:
            assert rows[-1].end == start
            # This path does not change motion owner or physical context
            # at a foreground boundary without a timer visit.
            assert previous_end == eligible
        previous_end = end_eligible
        rows.append(SimpleNamespace(start=start,end=start+duration,duration=duration,
                                    stage=actual,rate=1 if eligible else None))
        masks.append(mask)
    for ms in (125,200):
        total, actual, overshoot, counts = boundary["compare"](rows,masks,ms*16000)
        assert total > 0 and actual > 0
        assert counts[1][1] == 0 and counts[1][0] > 0
        if ms == 125:
            assert counts[1][0] > counts[2][0]
        print(f"Task0043 tagged short joins: targetMs={ms} windows={total} actual={actual} "
              f"maxOvershootTicks={overshoot} " + " ".join(
              f"{name}Accepted={a} {name}False={f} {name}Missed={m}"
              for name,(a,f,m) in zip(("endpoint","selective","allJoins"),counts)) + " PASS")
    replay_tagged_windows(exe, path)
    replay_tagged_demand(exe, traces)



def replay_tagged_windows(exe, path):
    """Same captured ideal motion; supplied constant high/equality and late veto."""
    import re
    pattern = re.compile(r"Task0043 tagged window: phase=(\d+) profile=(\d+) publications=(\d+) decisions=(\d+) requests=(\d+) commits=(\d+) denied=(\d+) held=(\d+) PASS\n")
    totals = [[0]*6 for _ in range(3)]
    for phase in range(125):
        rows = []
        for profile in (1, 2, 3):
            output = subprocess.check_output([str(exe), "--tagged-window", str(path),
                                             str(phase), str(profile)], text=True, timeout=30)
            match = pattern.fullmatch(output)
            assert match, output
            values = tuple(map(int, match.groups()))
            assert values[:2] == (phase, profile)
            rows.append(values[2:])
            totals[profile-1] = [a+b for a,b in zip(totals[profile-1],values[2:])]
        hi, eq, late = rows
        assert hi[0] == eq[0] == late[0] and hi[0] > 0
        assert hi[2] == hi[3] <= 1 and hi[4] == 0
        assert eq[1] >= hi[1] and eq[2:] == (0,0,0,0)
        assert late[4] == hi[2] and late[3] <= hi[3]
    assert totals[0][3] > 0 and totals[2][4] == totals[0][3]
    for name, row in zip(("high", "equality", "late-veto"), totals):
        print(f"Task0043 captured tagged weighted window: profile={name} phases=125 " +
              " ".join(f"{key}={value}" for key,value in zip(
                  ("publications","decisions","requests","commits","denied","held"),row)) +
              " PASS (supplied force/settle, captured ideal motion)", flush=True)


def replay_tagged_demand(exe, traces):
    """Same ADC consumer, now independently captured E ledger sidecar."""
    import re
    subprocess.run([str(exe), "--tagged-demand-control"], check=True, timeout=30)
    keys = ("published", "admitted", "empty", "blocks", "positive", "every",
            "nonpositiveNet", "positiveWithoutNet", "reverse", "maxDebtDelta")
    pattern = re.compile(r"Task0043 tagged demand: phase=(\d+) " +
                         " ".join(key + r"=(\d+)" for key in keys) + r" PASS\n")
    reports, bounds = {}, {}
    bound_pattern = re.compile(r"Task0043 tagged net bound: phase=(\d+) exact=(\d+) bit=(\d+) byte=(\d+) PASS\n")
    for name, original in TAGGED_PATHS:
        path = traces / f"tagged-demand-{name}.txt"
        verify_tagged_sidecar(traces / original, path)
        totals, bound_totals = [0]*len(keys), [0]*3
        for phase in range(125):
            output = subprocess.check_output([str(exe), "--tagged-demand", str(path),
                                              str(phase)], text=True, timeout=30)
            lines = output.splitlines(keepends=True)
            assert len(lines) == 2, output
            match = pattern.fullmatch(lines[0])
            bound = bound_pattern.fullmatch(lines[1])
            assert match and bound, output
            values = tuple(map(int, match.groups()))
            b = tuple(map(int, bound.groups()))
            assert values[0] == phase == b[0]
            row = values[1:]
            assert 0 <= row[5] <= row[4] <= row[3]
            assert 0 <= b[2] <= b[3] <= b[1] == row[4]-row[7]
            totals = [a+b for a,b in zip(totals[:-1],row[:-1])] + [max(totals[-1],row[-1])]
            bound_totals = [x+y for x,y in zip(bound_totals,b[1:])]
        reports[name] = dict(zip(keys,totals))
        bounds[name] = bound_totals
        print(f"Task0043 captured tagged demand: path={name} phases=125 " +
              " ".join(f"{key}={value}" for key,value in reports[name].items()) +
              " PASS (captured ideal motion, simulated ADC)", flush=True)
    normal, sparse, moderate = (reports[k] for k in ("short", "sparse1", "sparse12"))
    # The normal path must retain the already qualified complete-block
    # yield. Sparse paths are independent negative/coverage controls.
    assert normal["blocks"] == normal["positive"] == 250
    assert 0 <= sparse["positive"] < sparse["blocks"]
    assert 0 <= moderate["every"] < moderate["positive"] <= moderate["blocks"]
    # Preserve the old reports, add the small-witness yield on the SAME
    # actual captured force blocks. No new motion or ADC schedule.
    subprocess.run([str(exe), "--tagged-demand-bound-control"], check=True, timeout=30)
    for name, _ in TAGGED_PATHS:
        exact, bit, byte = bounds[name]
        print(f"Task0043 captured net bound: path={name} phases=125 exact={exact} bit={bit} byte={byte} PASS",
              flush=True)



def replay_captured_z(root, temp, traces):
    """Reuse actual Z/ADC overlay and the SAME already-generated D sidecars."""
    import hashlib
    tests = root / "tests"
    z = runpy.run_path(str(tests / "task0043-z-settle.py"))
    build = temp / "captured-z"
    build.mkdir()
    fw, ts = z["prepare_overlay"](tests, root / "Repetier", build)
    # The actual no-wait CMP owner closes Z/ECMP under one lock. Keep its
    # operations intact and add only the private sticky-block notification.
    printer = fw / "Printer.h"
    printer_source = replace_once(printer.read_text(),
        "        zMotion.disableCompensationLocked();\n        extrusionCompensation.publishRatio(0);",
        "        zMotion.disableCompensationLocked();\n        extrusionCompensation.publishRatio(0);\n"
        "        task0043CapturedCmpDisabled();")
    printer.unlink()
    printer.write_text(printer_source)
    driver = ts / "strain-gauge-firmware.inc"
    # prepare_overlay already observes successful transfer confirmation.
    # Preserve that independent counter while attaching the captured-Z owner.
    driver.write_text(replace_once(driver.read_text(),
        "        ++oracleConfirmations;\n        phase_ = Phase::CheckConversion;",
        "        ++oracleConfirmations;\n        task0043CaptureTriggerConfirmed();\n        phase_ = Phase::CheckConversion;"))
    device = ts / "z-adc-device.inc"
    device.write_text("static void task0043CaptureTriggerConfirmed();\n" + device.read_text())
    bound = (tests / "task0043-demand-bound.inc").read_text()
    (ts / "captured-demand-bound.inc").write_text(bound[:bound.index("static void demandBoundControls()")])
    source = ts / "z-motion.cpp"
    source.write_text(replace_once(source.read_text(), '#include "z-motion-firmware.inc"',
        'static void task0043CapturedCmpDisabled();\n#include "z-motion-firmware.inc"'))
    source.write_text(replace_once(source.read_text(), "int main() {",
        '#include "task0043-z-captured.inc"\n\nint main(int argc,char** argv) {\n'
        '    if(argc>1)return task0043CapturedMain(argc,argv);'))

    def captured(exe):
        import re
        keys = ("published", "admitted", "decisions", "exact", "bit", "byte",
                "writes", "rounded", "veto", "settleSkips", "targets", "capped")
        expected = {
            # Grid joins change the ADC phases relative to the 80 short
            # G1s. Each phase now has two exact decisions and no cap.
            "short": (2780, 1421, 250, 250, 204, 250, 250, 125, 0, 250, 250, 0),
            "sparse1": (8281, 7672, 1750, 0, 0, 0, 0, 0, 0, 0, 0, 0),
            "sparse12": (8281, 7422, 1750, 1750, 1747, 1750, 250, 125, 0, 250, 250, 1500),
        }
        baseline = None

        def run(path, phase, scenario):
            output = subprocess.check_output([str(exe), "--captured-z", str(path),
                                              str(phase), str(scenario)], text=True, timeout=30)
            assert output.startswith("Task0043 captured Z: ") and output.endswith(" PASS\n"), output
            values = {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", output)}
            assert values["phase"] == phase and values["scenario"] == scenario
            return output, values

        for name, original in TAGGED_PATHS:
            path = traces / f"tagged-demand-{name}.txt"
            verify_tagged_sidecar(traces / original, path)
            totals = [0] * len(keys)
            outputs = []
            for phase in range(125):
                output, values = run(path, phase, 0)
                if name == "short":
                    assert values["decisions"] == values["exact"] == values["writes"] == 2
                outputs.append(output)
                totals = [total + values[key] for total, key in zip(totals, keys)]
                if name == "sparse12" and phase == 0:
                    baseline = values
            assert tuple(totals) == expected[name], (name, totals)
            counts = " ".join(f"{key}={value}" for key, value in zip(keys, totals))
            print(f"Task0043 captured Z aggregate: path={name} phases=125 {counts} "
                  f"sha256={hashlib.sha256(''.join(outputs).encode()).hexdigest()} PASS", flush=True)
        assert baseline is not None and baseline["writes"] == 2
        path = traces / "tagged-demand-sparse12.txt"
        for scenario in (1, 2, 3, 4):
            output, values = run(path, 0, scenario)
            assert values["rows"] == baseline["rows"] and values["published"] == baseline["published"]
            if scenario == 1:
                assert values["writes"] == 2 and values["firstMs"] == baseline["firstMs"]
                assert values["secondMs"] > baseline["secondMs"] and values["settleSkips"] > baseline["settleSkips"]
            elif scenario == 2:
                assert values["writes"] == 1 and values["firstMs"] == baseline["firstMs"]
                assert values["settleSkips"] > 10 and not values["secondMs"]
            else:
                assert values["writes"] == 2 and values["veto"] == 1
                assert values["firstMs"] > baseline["firstMs"] and values["secondMs"] > baseline["secondMs"]
            print(output, end="", flush=True)

    # Reuse the unchanged shared source-extraction/compile recipe. Only its
    # scratch copy selects one common-code board and invokes the new cases;
    # task0043-z-settle still runs its original three-board suite separately.
    runner = (ts / "z-motion.py").read_text()
    runner = replace_once(runner, 'for model in ("RF1000", "RF2000", "RF2000v2"):',
                          'for model in ("RF1000",):')
    runner = replace_once(runner, '"-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",',
                          '"-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",\n'
                          '                "-fsanitize=undefined", "-fno-sanitize-recover=all",')
    runner = replace_once(runner,
        '            subprocess.run([str(executable)], check=True)\n'
        '            print(model + " Z motion replay passed", flush=True)',
        '            task0043_captured(executable)')
    namespace = {"__file__": str(ts / "z-motion.py"), "__name__": "task0043_captured_z",
                 "task0043_captured": captured}
    exec(compile(runner, str(ts / "z-motion.py"), "exec"), namespace)
    namespace["main"]()

    # Missing only the CMP-owner notification must reach the stale-write
    # assertion even though the actual dispatch and all endpoint checks pass.
    case = ts / "task0043-z-captured.inc"
    candidate = case.read_text()
    case.unlink()
    case.write_text(replace_once(candidate,
        "        *task0043CapturedCmpWindow=true; // CMP-owner notification",
        "        // mutation: CMP owner omitted its sticky notification"))

    def missing_notification(exe):
        path = traces / "tagged-demand-sparse12.txt"
        result = subprocess.run([str(exe), "--captured-z", str(path), "0", "3"],
                                capture_output=True, text=True, timeout=30)
        assert result.returncode == -6, (result.returncode, result.stderr)
        assert "prepared increment survived actual CMP-owner invalidation" in result.stderr, result.stderr
        print("Task0043 captured CMP: actual disable/enable/republish; restored endpoint without a pulse; "
              "one precise notification-removal control rejected PASS", flush=True)

    namespace["task0043_captured"] = missing_notification
    namespace["main"]()

def main():
    tests = Path(__file__).resolve().parent
    root = tests.parent
    case = staged_case((tests / "start-line-motion-case.inc").read_text(encoding="utf-8"))
    case = replace_once(case,
        "void primeTimerTick() {\n    assert(++timer1Calls < 500000);",
        '#include "task0043-motion-context.inc"\n#include "task0043-model-rate.inc"\n#include "task0043-first-layer-motion.inc"\n\n'
        'void primeTimerTick() {\n    assert(++timer1Calls < 500000);')
    case = replace_once(case,
        "    serviceEUntil(nextTimer1);\n    HAL::forbidInterrupts();",
        "    captureTagTick();\n"
        "    const auto modelBefore = task0043CaptureModel();\n"
        "    const auto contextBefore = capturePrimeContext();\n"
        "    beginDemandWindow(contextBefore);\n"
        "    serviceEUntil(nextTimer1);\n    HAL::forbidInterrupts();")
    # Exact reference samples at every actual E compare (including
    # service-only compares). The candidate observes none of these.
    case = replace_once(case, "        assert(fireAdvanceCompare());\n",
        "        assert(fireAdvanceCompare());\n"
        "        task0043ObserveQ(Printer::extrusionOutput.pendingSteps(),Printer::extrusionOutput.leadSteps_);\n")
    case = replace_once(case,
        "    nextTimer1 = uint32_t(delay);\n    peakLead",
        "    observePrimeInterval(contextBefore);\n"
        "    task0043ObserveModel(modelBefore);\n"
        "    observeTagTick();\n"
        "    nextTimer1 = uint32_t(delay);\n    peakLead")
    case = replace_once(case,
        "    Printer::startLine.run(prime);\n    assert(!Printer::startLine.active()",
        "    contextCounterexamples();\n"
        "    if (!task0043EntryDebt) startPrimeObservation();\n"
        "    Printer::startLine.run(prime);\n"
        "    assert(!task0043EntryDebt || entryVerified);\n"
        "    reportPrimeContext(skip, pauseMode);\n"
        "    assert(!Printer::startLine.active()")
    case = replace_once(case, "        modelEndBeforeDrain,debtBeforeDrain,modelDelivered,peakLead,gain,timer1Calls,timer0Calls);\n}", "        modelEndBeforeDrain,debtBeforeDrain,modelDelivered,peakLead,gain,timer1Calls,timer0Calls);\n    task0043RunMixedModel();\n    task0043RunFirstLayerMotion();\n}")
    header = (root / "Repetier" / "ExtrusionOutput.h").read_text(encoding="utf-8")
    header = replace_once(header, "#include <stdint.h>",
                          "#include <stdint.h>\nextern uint32_t task0043LeadChanges;"
                          "\nextern int64_t task0043AddedSteps, task0043DiscardedSteps;"
                          '\n#include "../research/task0043/DemandObservation.h"'
                          "\nextern SenseOffsetResearch::DemandObservation task0043Demand;"
                          "\nextern uint32_t task0043BaseForward, task0043BaseReverse, task0043OwnerRevocations;"
                          "\nvoid task0043ObserveQ(int16_t pending,int16_t lead);"
                          "\nvoid task0043TraceAddition(int16_t delta,int16_t pending,int16_t lead);")
    header = replace_once(header, "void task0043TraceAddition(int16_t delta,int16_t pending,int16_t lead);",
                          "void task0043TraceAddition(int16_t delta,int16_t pending,int16_t lead);\n"
                          "void task0043ModelExecuted(bool deposition,uint8_t axis);\n"
                          "void task0043ModelBreak(uint8_t reason);")
    header = replace_once(header, "    INLINE void addSteps(int16_t steps) {\n",
                          "    INLINE void addSteps(int16_t steps) {\n"
                          "        task0043AddedSteps += steps;\n")
    header = replace_once(header, "        pendingSteps_ = pending;\n",
                          "        pendingSteps_ = pending;\n"
                          "        task0043Demand.noteAddition(steps,pendingSteps_,leadSteps_);\n"
                          "        task0043TraceAddition(steps,pendingSteps_,leadSteps_);\n"
                          "        task0043ObserveQ(pendingSteps_,leadSteps_);\n")
    header = replace_once(header, "    void resetClock() {\n",
                          "    void resetClock() {\n"
                          "        ++task0043OwnerRevocations; task0043Demand.invalidate(); task0043ModelBreak(4);\n")
    header = replace_once(header, "    void setAdvanceEnabled(bool enabled) { advanceEnabled_ = enabled; }",
                          "    void setAdvanceEnabled(bool enabled) {\n"
                          "        if (advanceEnabled_ != enabled) { ++task0043OwnerRevocations; task0043Demand.invalidate(); task0043ModelBreak(4); }\n"
                          "        advanceEnabled_ = enabled;\n    }")
    header = replace_once(header, "    bool drain() {\n",
                          "    bool drain() {\n"
                          "        ++task0043OwnerRevocations; task0043Demand.invalidate(); task0043ModelBreak(4);\n")
    header = replace_once(header, "        pendingSteps_ = 0;\n",
                          "        task0043DiscardedSteps += pendingSteps_;\n"
                          "        pendingSteps_ = 0;\n")
    header = replace_once(header, "        leadSteps_ = 0;\n",
                          "        if (leadSteps_) ++task0043LeadChanges;\n"
                          "        leadSteps_ = 0;\n")
    header = replace_once(header, "            leadSteps_ = steps;\n",
                          "            ++task0043LeadChanges;\n"
                          "            leadSteps_ = steps;\n")
    # Independent base/ECMP admission oracle: exactly the two actual
    # StepExecutor calls, not a reconstruction from total added or lead.
    executor = (root / "Repetier" / "StepExecutor.cpp").read_text(encoding="utf-8")
    anchor = "Printer::extrusionOutput.addSteps(dir);"
    if executor.count(anchor) != 2:
        raise ValueError("review Task0043 actual base/ECMP admission anchors")
    executor = executor.replace(anchor, anchor +
        " task0043BaseForward += dir > 0; task0043BaseReverse += dir < 0;")
    executor = replace_once(executor, "\n                Printer::extrusionOutput.addSteps(dir); task0043BaseForward += dir > 0; task0043BaseReverse += dir < 0;",
        "\n                Printer::extrusionOutput.addSteps(dir); task0043BaseForward += dir > 0; task0043BaseReverse += dir < 0;\n"
        "                task0043TagDemand(forQueue==FOR_QUEUE,forward);")
    executor = replace_once(executor, "        ++completed;\n",
        "        ++completed;\n"
        "        task0043TagEffect(move,forQueue==FOR_QUEUE);\n"
        "        task0043ModelExecuted(forQueue==FOR_QUEUE && move->primaryAxis<=Y_AXIS "
        "&& move->isEMove() && move->isEPositiveMove() && !move->isZMove() "
        "&& !move->isWarmUp() && !move->isAbortAtEndstops() "
        "&& move->queueTaskId()==QueueTask::None, move->primaryAxis);\n")
    boundary_hooks = runpy.run_path(str(root / "research/task0043/motion-boundary-hooks.py"))
    executor = boundary_hooks["mark_tagged_boundaries"](boundary_hooks["mark_boundary_events"](executor))
    executor = replace_once(executor, "        move.flags |= FLAG_REPEAT_DONE;",
        "        task0043TagJoin(move,move,queuedRate);\n        move.flags |= FLAG_REPEAT_DONE;")
    producer = staged_producer((root / "Repetier" / "StartLine.cpp").read_text(encoding="utf-8"), tests)
    planner = zero_gain_planner((root / "Repetier" / "MotionPlanner.cpp").read_text(encoding="utf-8"))
    motion = (root / "Repetier" / "Motion.cpp").read_text(encoding="utf-8")
    anchor = "    if ((!ordinaryHost || !queue.storeRepeat()) && !queue.publish(true))\n        return QueueMoveResult::Rejected;"
    motion = replace_once(motion, anchor, "    if (ordinaryHost && queue.storeRepeat()) task0043TagPacked();\n    else if (!queue.publish(true)) return QueueMoveResult::Rejected;")
    # After real warmup insertion, before the existing layer record and
    # immutable publication; no hook in the shared synthetic trackPlannedLayer.
    anchor = "    if (warmup) PrintLine::publishWarmup();"
    motion = replace_once(motion, anchor, anchor +
        "\n    task0043TagPublished(*p,Printer::cartesianPlanner.lastQueuedSteps(Z_AXIS),ordinaryHost,Printer::startLine.active());")
    with TemporaryDirectory(prefix="rfx-task0043-motion-context-") as directory:
        temp = Path(directory)
        fw = temp / "Repetier"
        fw.mkdir()
        for source in (root / "Repetier").iterdir():
            if source.name not in ("ExtrusionOutput.h", "StepExecutor.cpp", "StartLine.cpp", "MotionPlanner.cpp", "Motion.cpp"):
                (fw / source.name).symlink_to(source, target_is_directory=source.is_dir())
        (fw / "ExtrusionOutput.h").write_text(header, encoding="utf-8")
        (fw / "StepExecutor.cpp").write_text(executor, encoding="utf-8")
        (fw / "StartLine.cpp").write_text(producer, encoding="utf-8")
        (fw / "MotionPlanner.cpp").write_text(planner, encoding="utf-8")
        (fw / "Motion.cpp").write_text(motion, encoding="utf-8")
        (temp / "research").symlink_to(root / "research", target_is_directory=True)
        overlay = temp / "tests"
        overlay.mkdir()
        for source in tests.iterdir():
            if source.name not in ("start-line-motion.py", "start-line-motion-case.inc"):
                (overlay / source.name).symlink_to(source, target_is_directory=source.is_dir())
        (overlay / "start-line-motion-case.inc").write_text(case, encoding="utf-8")
        # Must be a real copy: the reused runner resolves __file__ to find
        # its firmware and test tree, and makes its own temporary overlay.
        runner = overlay / "start-line-motion.py"
        runner.write_text(staged_runner((tests / runner.name).read_text(encoding="utf-8")), encoding="utf-8")
        traces = temp / "stage-traces"
        traces.mkdir()
        env = dict(os.environ, TASK0043_STAGE_TRACE_DIR=str(traces))
        subprocess.run([sys.executable, str(runner)], check=True, env=env)
        replay_stage_adc(root, temp, traces)
        replay_captured_z(root, temp, traces)


if __name__ == "__main__":
    main()

