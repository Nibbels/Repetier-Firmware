#!/usr/bin/env python3
"""A73 guarded foreground callsite diagnostic on an exact green CI image.

This is NOT a global stack proof. It retains infeasible data/phase paths,
uses the frame inventory's candidate switch tables and ABI assumptions,
and does not prove CRT startup, interrupt response or a SRAM safety margin.
The guards below are reviewed source contracts, not inferred from names.
Refuse unreviewed linked callers or changed source anchors.
"""
import argparse
from collections import defaultdict
from functools import lru_cache
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import zipfile

sys.dont_write_bytecode = True

def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

fg = load("foreground_depth", "foreground-stack-depth.py")
PROGRAM_WORKERS = {
    "GCodeInput::runOutputProgram(": ("GCodeInput::executeOutputProgram(",),
}

HOST_MACHINE = "GCodeCommands::(anonymous namespace)::dispatchMachine("
HOST_MOTION = "GCodeCommands::(anonymous namespace)::dispatchMotion("
HOST_DISPATCH = (HOST_MACHINE, HOST_MOTION)
HOMING_MASK = 1 << 9
HOME_ACTION = "Printer::homeAxesAndEnableCompensation("
# LTO can inline both the shared home action and the guarded G28 handler.
HOME_ACTION_CALLERS = ("Commands::executeGCode(", "GCodeCommands::homeAxes(",
                       HOST_MOTION, "UIDisplay::executeCommandAction(")
HOMING_CALLERS = {
    "Printer::homeAxis(": HOME_ACTION_CALLERS + ("dispatchScanWork(",
        "Calibration::homeAndLiftForScan(",
        "(anonymous namespace)::ZOffsetScan::abort(", "(anonymous namespace)::HeatBedScan::"),
    "Printer::checkHome(": ("Commands::executeGCode(", HOST_MACHINE,
        "GCodeCommands::testHomingRepeatability("),
}

def homing_owner(name):
    return re.fullmatch(r"Printer::(?:homeAxis\(bool, bool, bool\)|checkHome\(signed char\))(?: \[clone [^\]]+\])*", name) is not None

def check_home_action_caller(target, caller, split_homing):
    exact_action = re.fullmatch(r"Printer::homeAxesAndEnableCompensation\(bool, bool, bool\)(?: \[clone [^\]]+\])*", target)
    assert split_homing and exact_action and caller.startswith(HOME_ACTION_CALLERS), ("unreviewed home action caller", caller, target)

GUARDS = (
    ("UIDisplay::executeAction(", ("UIDisplay::slowAction(",)),
    ("dispatchScanWork(", ("Commands::checkForPeriodicalActions(", "handleScanWorkTasks(")),
    ("servicePrintFeatures(", ("loopFeatures(",)),
    ("PrintPause::dispatchPendingMotion(", ("loopFeatures(", "PrintPause::serviceMotion(")),
    (tuple(PROGRAM_WORKERS), tuple(a for v in PROGRAM_WORKERS.values() for a in v)),
)
# The added guards correspond to explicitly named, admitted workers.
# Phase exclusions remain an opt-in diagnostic hypothesis until the
# source lifetime/linked caller proofs are complete.
PHASE_GUARDS = (
    ("StartLine::runPrepared(", ("StartLine::run(", "Commands::executeGCode(", HOST_MACHINE)),
    ("TemperatureController::autotunePIDPrepared(", ("TemperatureController::autotunePID(", "UIDisplay::finishAction(")),
)
# Guard indices: panel, scan, features, pause, output script,
# startline, autotune. Retain the surviving relations exactly.
PHASE_BLOCKED = {
    1: (3, 4, 5, 6),
    3: (1,),
    4: (1,),
    5: (1,),
    6: (1, 3, 4, 5),
}
def phase_compatible(active, entering):
    return not any(active & (1 << other) for other in PHASE_BLOCKED.get(entering, ()))

PHASE_ANCHORS = {
    "RF.cpp": ("if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration() || GCodeInput::flashScriptActive())",
               "!GCodeInput::flashScriptActive() && !isAnyScanRunning()",
               "(Printer::printJob.isIdle() || Printer::printJob.isPrinting())",
               "!admitted())"),
    "PrintPause.h": ("bool blocksCalibration() const { return isPaused() || servicingMotion_; }",),
    "PrintPause.cpp": ("servicingMotion_ || !isPaused() || isAnyScanRunning()",),
    "HeatBedScan.cpp": ("!Printer::printJob.isIdle() || Printer::pause.blocksCalibration() || GCodeInput::flashScriptActive()",),
    "ZOffsetScan.cpp": ("!Printer::printJob.isIdle() || Printer::pause.blocksCalibration() || GCodeInput::flashScriptActive()",),
    "StartLine.cpp": ("(!Printer::printJob.isPrinting() && !Printer::printJob.isIdle())",
                      "Printer::admitPrintMotion();", "runPrepared(command);"),
    "Printer.cpp": ("void Printer::admitPrintMotion()", "printJob.admitPrintMotion();"),
    "TemperatureControl.cpp": ("!Printer::printJob.isIdle() || Printer::pause.blocksCalibration()",
                               "isAnyScanRunning() || GCodeInput::flashScriptActive()",
                               "autotunePIDPrepared(temp, maxCycles, storeValues, profile);"),
}
ANCHORS = {
    "Ui.cpp": ("if ((flags & UI_FLAG_SLOW_ACTION_RUNNING) == 0)", "flags |= UI_FLAG_SLOW_ACTION_RUNNING;",
               "flags &= ~UI_FLAG_SLOW_ACTION_RUNNING;"),
    "Ui.h": ("class ScopedActionExclusion", "owns_(!(display.flags & UI_FLAG_SLOW_ACTION_RUNNING))",
             "if (owns_) display_.flags |= UI_FLAG_SLOW_ACTION_RUNNING;",
             "if (owns_) display_.flags &= ~UI_FLAG_SLOW_ACTION_RUNNING;"),
    "PrintPause.cpp": ("if (servicingMotion_", "servicingMotion_ = true;",
                       "dispatchPendingMotion();", "servicingMotion_ = false;"),
    "GCodeInput.cpp": ("if (flashScriptRunning || !internalProgramAdmitted())",
                       "flashScriptRunning = true;", "runOutputProgram();", "flashScriptRunning = false;"),
    "UiFormatting.cpp": ("void UIDisplay::parse(const char* txt, bool allowMessageExpansion)",
                         "else if (allowMessageExpansion)",
                         "for (const char* text = statusMsg; col < UI_COLS && *text; ++text)"),
    "Homing.cpp": ("__attribute__((noinline)) int8_t Printer::checkHome(",
                   "UIDisplay::ScopedActionExclusion panelExclusion(uid);"),
    "GCodeMotion.cpp": ("void homeAxes(GCode* com)",
                        "void testHomingRepeatability(GCode* pCommand)"),
    "GCodeCommands.cpp": ("__attribute__((noinline)) void Commands::executeGCode(",
                          "GCodeCommands::dispatchMotion(com);", "case 28: homeAxes(com); break;",
                          "GCodeCommands::dispatchMachine(com);", "case 3028: return testHomingRepeatability(com);"),
    "ZMotion.h": ("return correctionTarget_ == 0 && appliedCorrection_ == 0;",),
    "RF.cpp": ("Calibration::scanSession.dispatching()", "Calibration::scanSession.beginDispatch();",
               "dispatchScanWork(tickDue);", "Calibration::scanSession.finishDispatch()",
               "if (!nEntered)", "nEntered++;", "servicePrintFeatures();", "nEntered--;",
               "if (isAnyScanRunning())"),
}

# CU-069 keeps the original foreground exclusion lifetime while adding a
# separately owned homing bit. Historical evidence retains its exact bool
# ownership anchors; current evidence must match the complete bit ownership
# form instead. This changes no stack or timing limit.
HOMING_SCOPE_ANCHORS = (
    "class ScopedActionExclusion",
    "owns_(exclude && !(display.flags & UI_FLAG_SLOW_ACTION_RUNNING)",
    "? UI_FLAG_SLOW_ACTION_RUNNING : 0)",
    "if (owns_) display_.flags |= owns_;",
    "void markHoming()",
    "if (!(display_.flags & UI_FLAG_HOMING))",
    "display_.flags |= UI_FLAG_HOMING;",
    "owns_ |= UI_FLAG_HOMING;",
    "if (owns_) display_.flags &= ~owns_;",
    "uint8_t owns_;",
)

# Narrow lifetime rules are enabled only for a separately reviewed source
# snapshot, and require the actual linked prepared-worker entry sites.
# This is intentionally not the broad PHASE_BLOCKED hypothesis.
REVIEWED_ENTRY_CALLERS = {
    "StartLine::runPrepared(": ("StartLine::run(", HOST_MACHINE),
    "TemperatureController::autotunePIDPrepared(": ("UIDisplay::finishAction(", "TemperatureController::autotunePID("),
}
REVIEWED_SOURCE_SHA256 = {
    "6f43d86c1074e1dacbc7d6ee4a7a7167ae0ca87a1dd410adfab7f84b18c51bc7",
    "0aafaa6b60c832c816f6bf3ede3c5d09729015167aa9a11f500522a74c9d2813",
    # #1200: exact 145 sketch inputs, all four boards.
    "af700c2fe7f7e82b1f76117e1c6125f5c30790a75d6d6f2d1a1c25ffce6f0c02",
    # #1212: only HAL.cpp changed; added non-foreground expiry checks.
    "ad96668dc2f1aba1d19a4f1cb99c128613eff92a802518f5e1d05a1daf7904b6",
}

def diagnostic(frame, phase=False, reviewed_owners=False, split_homing=False, completion_owner=False):
    autotune_panel_mask = 1 << 10
    priming_mask = 1 << 11
    # The completion paths enter from the outer dispatcher only. Do not
    # infer an extra lifetime pruning rule from the new PrintJob phase.
    # Preserve the old guard index layout for exact historical archives.
    if completion_owner and (phase or reviewed_owners):
        raise ValueError("completion owner not reviewed for optional lifetime exclusions")
    program_workers = {} if completion_owner else PROGRAM_WORKERS
    guards_spec = GUARDS[:4] + (((), ()),) if completion_owner else GUARDS
    guards_spec += PHASE_GUARDS if phase else ()
    names = {f["address"]: f["name"] for f in frame["frames"]}
    local = {f["address"]: f["localPeakBytes"] for f in frame["frames"]}
    edges = defaultdict(list)
    guard_callers = defaultdict(set)
    worker_callers = defaultdict(set)
    reviewed_callers = defaultdict(set)
    # A tail transfer shares the stack frame but may otherwise hide an
    # admission boundary. Refuse cross-function jumps into any guarded
    # worker or LCD recursion frame rather than silently dropping a guard.
    for jump in frame["tailTransfers"]:
        target = jump["physicalTarget"]
        assert not any(target.startswith(prefix) for prefix, _ in guards_spec), ("unreviewed tail guard entry", jump)
        if reviewed_owners:
            assert not target.startswith(tuple(REVIEWED_ENTRY_CALLERS)), ("unreviewed lifetime tail entry", jump)
        assert not target.startswith("UIDisplay::parse("), ("unreviewed tail LCD entry", jump)
        assert not homing_owner(target), ("unreviewed tail homing entry", jump)
        if target.startswith(HOME_ACTION):
            check_home_action_caller(target, jump["physicalCaller"], split_homing)
        if target.startswith(HOST_DISPATCH):
            assert jump["physicalCaller"].startswith("Commands::executeGCode("), ("unreviewed host dispatch tail", jump)
    for edge in frame["calls"]:
        a, b = edge["caller"], edge["callee"]
        for site in edge["sites"]:
            # Stack bytes belong to the root frame; admission is reviewed
            # against the actual instruction's containing linked symbol.
            caller = site["physicalCaller"]
            if names[b].startswith("UIDisplay::parse("):
                # The renderer may be inlined into parse by LTO. No other
                # entry or periodic-pump path belongs to the reviewed bound.
                assert caller.startswith(("UIDisplay::refreshNormalPage(",  # historical images
                                          "UIDisplay::renderNormalRow(",
                                          "UIDisplay::renderField(",
                                          "UIDisplay::parse(")), ("unreviewed LCD caller", caller)
            if names[b].startswith(HOST_DISPATCH):
                assert caller.startswith("Commands::executeGCode("), ("unreviewed host dispatch entry", caller)
            for dispatch in HOST_DISPATCH:
                if caller.startswith(dispatch):
                    assert names[a].startswith(("Commands::executeGCode(", dispatch)), ("unreviewed host dispatch owner", names[a], caller)
            if names[b].startswith("Calibration::homeAndLiftForScan("):
                assert caller.startswith(("dispatchScanWork(", "(anonymous namespace)::HeatBedScan::",
                                          "(anonymous namespace)::ZOffsetScan::")), ("unreviewed scan homing caller", caller)
            if names[b].startswith(HOME_ACTION):
                check_home_action_caller(names[b], caller, split_homing)
            if homing_owner(names[b]):
                key = next(k for k in HOMING_CALLERS if names[b].startswith(k))
                allowed = HOMING_CALLERS[key]
                if split_homing and key == "Printer::homeAxis(":
                    allowed += (HOME_ACTION,)
                assert caller.startswith(allowed), ("unreviewed homing caller", caller, names[b])
            if reviewed_owners:
                for prefix, allowed in REVIEWED_ENTRY_CALLERS.items():
                    if names[b].startswith(prefix):
                        assert caller.startswith(allowed), ("unreviewed lifetime caller", caller, names[b])
                        reviewed_callers[prefix].add(caller)
            for i, (prefix, allowed) in enumerate(guards_spec):
                if names[b].startswith(prefix):
                    assert caller.startswith(allowed), ("unreviewed guard caller", names[a], caller, names[b], site["pc"])
                    if i == 4:
                        worker = next(k for k in program_workers if names[b].startswith(k))
                        assert caller.startswith(program_workers[worker]), (worker, caller)
                        worker_callers[worker].add(caller)
                    guard_callers[i].add(caller)
            edges[a].append((b, site["pc"], site["callerBytes"]))
    assert all(guard_callers[i] for i, (prefix, _) in enumerate(guards_spec) if prefix), "missing reviewed linked guard"
    assert set(worker_callers) == set(program_workers), "missing internal worker"
    if reviewed_owners:
        assert set(reviewed_callers) == set(REVIEWED_ENTRY_CALLERS), "missing reviewed lifetime entry"
    active, path = set(), []
    pruned = defaultdict(int)

    def transition(state, b, site):
        a, guards, parse = state
        bn = names[b]
        next_guards, next_parse = guards, parse
        # Both homing entries retain the panel dispatch bit. External
        # homing refuses a running scan; scan-internal homing already
        # owns the scan dispatcher, so neither admits a new scan worker.
        if guards & priming_mask and bn.startswith(("dispatchScanWork(", "StartLine::runPrepared(", "TemperatureController::autotunePIDPrepared(")):
            pruned["admitted startline owns non-idle job"] += 1
            return None
        if reviewed_owners and bn.startswith("StartLine::runPrepared("):
            next_guards |= priming_mask
        if reviewed_owners and bn.startswith("TemperatureController::autotunePIDPrepared(") and guards & 1:
            next_guards |= autotune_panel_mask
        if guards & autotune_panel_mask and bn.startswith("dispatchScanWork("):
            pruned["panel-owned autotune entered with no scan"] += 1
            return None
        if homing_owner(bn):
            next_guards |= 1 | HOMING_MASK
        if guards & HOMING_MASK and bn.startswith("dispatchScanWork("):
            pruned["homing excludes scan dispatch"] += 1
            return None
        for i, (prefix, _) in enumerate(guards_spec):
            if bn.startswith(prefix):
                if guards & (1 << i):
                    pruned["internal program owner" if i == 4 else prefix] += 1
                    return None
                if phase and not phase_compatible(guards, i):
                    pruned["phase hypothesis: " + ("internal program owner" if i == 4 else prefix)] += 1
                    return None
                next_guards |= 1 << i
        # Flash page -> one Flash message. Status text is copied literally;
        # the message call disables another expansion, so at most two frames.
        if bn.startswith("UIDisplay::parse("):
            if parse >= 2:
                pruned["LCD parse depth"] += 1
                return None
            next_parse += 1
        return b, next_guards, next_parse

    @lru_cache(None)
    def visit(state):
        if state in active:
            raise ValueError(("unresolved recursion", [names[s[0]] for s in path[path.index(state):] + [state]]))
        active.add(state)
        path.append(state)
        a = state[0]
        best = local[a], [(a, local[a], None)]
        for b, site, depth in edges[a]:
            nxt = transition(state, b, site)
            if nxt is None:
                continue
            child, witness = visit(nxt)
            if depth + child > best[0]:
                best = depth + child, [(a, depth, site)] + witness
        path.pop()
        active.remove(state)
        return best

    peak, witness = visit((frame["main"], 0, 0))
    return {"diagnosticBytes": peak, "phaseHypothesesApplied": phase,
            "completionOwnerWithoutExtraPruning": completion_owner,
            "contextStates": visit.cache_info().currsize,
            "prunedContextEdges": dict(pruned),
            "guardCallers": {("internal program owner" if i == 4 else guards_spec[i][0]): sorted(v) for i, v in guard_callers.items()},
            "programWorkerCallers": {k: sorted(v) for k,v in worker_callers.items()},
            "reviewedLifetimeCallers": {k: sorted(v) for k,v in reviewed_callers.items()},
            "witness": [{"function": names[a], "bytes": depth, "site": site}
                        for a, depth, site in witness]}

def owner_fingerprint(z, prefix):
    source = prefix + "build/sketch/"
    fingerprint = hashlib.sha256()
    for path in sorted(z.namelist()):
        if path.startswith(source) and path.endswith((".cpp", ".c", ".ino", ".h", ".hpp", ".S")):
            fingerprint.update(path[len(source):].encode() + b"\0" + hashlib.sha256(z.read(path)).digest())
    return fingerprint.hexdigest()


def validate_owner_snapshot(z, prefix):
    if owner_fingerprint(z, prefix) not in REVIEWED_SOURCE_SHA256:
        raise ValueError("source ownership changed; review before applying lifetime exclusions")

def homing_admission_guards(z, sketch, motion, board):
    """Recognize the two reviewed source contracts, not arbitrary renamed guards."""
    rf = z.read(sketch + "RF.cpp").decode()
    menu = z.read(sketch + "UiActions.cpp").decode()
    legacy = "unsigned char isHomingAllowed(" in rf
    current = "bool isHomingAllowed(bool outputLog)" in rf
    assert legacy != current, (board, "homing admission API")
    if legacy:
        guards = ("if (!isHomingAllowed(com))", "if (!isHomingAllowed(pCommand))",
                  "if (!isHomingAllowed(NULL, 1))")
    else:
        header = z.read(sketch + "MotionSafety.h").decode()
        assert "bool isHomingAllowed(bool outputLog = true);" in header, (board, "homing logging default")
        # CU-044 removes only the unused command pointer. Refuse changes
        # to Settings-first denial, scan denial or either diagnostic path.
        definition = re.search(r"^bool isHomingAllowed\(bool outputLog\)\s*\{.*?^}", rf, re.M | re.S)
        assert definition, (board, "homing admission definition")
        normalized = "\n".join(line.strip() for line in definition.group().splitlines()
                               if line.strip() and not line.lstrip().startswith("//"))
        expected = """bool isHomingAllowed(bool outputLog) {
if (!EEPROM::settingsReady()) return false;
if (isAnyScanRunning()) {
if (outputLog) {
Com::printFLN(PSTR("G28: homing blocked during bed scan"));
}
showError(ui_text_home, ui_text_operation_denied);
return false;
}
return true;
}"""
        assert normalized == expected, (board, "homing admission semantics")
        guards = ("if (!isHomingAllowed())",) * 3
    g28 = motion.split("void homeAxes(GCode* com)", 1)[1].split("void selectAbsolutePositioning", 1)[0]
    repeat = motion.split("void testHomingRepeatability(GCode* pCommand)", 1)[1].split("void requestPrintPause(", 1)[0]
    assert guards[0] in g28 and guards[1] in repeat and guards[2] in menu, (board, "homing admission calls", guards)
    return guards


def review_homing_source(z, sketch, motion, board, guards):
    homing = z.read(sketch + "Homing.cpp").decode()
    panel_guard = "UIDisplay::ScopedActionExclusion panelExclusion(uid);"
    assert homing.count(panel_guard) == 2
    # CU-069 adds only the separately owned menu-context bit immediately
    # after each exclusion. Bind that exact source shape to the matching
    # header API; do not allow arbitrary work before the host jog handoff.
    ui_header = "Ui.h" if sketch + "Ui.h" in z.namelist() else "ui.h"
    marked_scope = "void markHoming()" in z.read(sketch + ui_header).decode()
    marker = "panelExclusion.markHoming();"
    panel_scope = re.escape(panel_guard)
    if marked_scope:
        panel_scope += r"\s*" + re.escape(marker)
        assert homing.count(marker) == len(re.findall(panel_scope, homing)) == 2, (board, "homing menu context")
    else:
        assert marker not in homing, (board, "unexpected homing menu context")
    core = re.search(r"^__attribute__\(\(noinline\)\) bool Printer::homeAxis\([^\n]*\n.*?^}", homing, re.M | re.S)
    if not core:
        assert re.search(r"^__attribute__\(\(noinline\)\) void Printer::homeAxis\(", homing, re.M), (board, "homing boundary")
        assert HOME_ACTION not in homing, (board, "unexpected split home action")
        return False

    # The guarded frame still owns the whole drain and reference. Both
    # console and panel call the same two-step action after their prechecks.
    body = re.sub(r"//[^\n]*", "", core.group())
    panel_source = sketch + "PanelMotion.cpp"
    has_jog = panel_source in z.namelist() and b"Printer::startPanelJog(" in z.read(panel_source)
    leave, settle = "uid.leaveMaintenanceForHost();", "servicePanelJog();"
    assert body.count(leave) == body.count(settle) == int(has_jog), (board, "homing jog ownership")
    before_drain = panel_scope + (r"\s*" + re.escape(leave) if has_jog else "")
    after_drain = re.escape(settle) + r"\s*" if has_jog else ""
    assert re.search(before_drain + r".*Commands::waitForMotion\(Commands::MotionWait::AllOutputs, Commands::PauseWait::Cancel\);\s*"
                     + after_drain +
                     r"if \(isAnyScanRunning\(\) && !Calibration::scanSession.dispatching\(\)\)\s*return false;\s*"
                     r"disableCMPnow\(\);.*home[XYZ]Axis\(\);", body, re.S), (board, "homing admission")
    assert "enableCMPnow(" not in body and HOME_ACTION not in body, (board, "reference must leave compensation off")
    assert re.search(r"void Printer::homeAxesAndEnableCompensation\(bool (\w+), bool (\w+), bool (\w+)\)\s*\{\s*"
                     r"if \(homeAxis\(\1, \2, \3\)\)\s*enableCMPnow\(\);\s*\}", homing), (board, "shared home action")
    g28 = motion.split("void homeAxes(GCode* com)", 1)[1].split("void selectAbsolutePositioning", 1)[0]
    menu = z.read(sketch + "UiActions.cpp").decode()
    menu_home = menu.split("case UI_ACTION_HOME_ALL:", 1)[1].split("case UI_ACTION_LIGHTS_ONOFF:", 1)[0]
    for action, guard in ((g28, guards[0]), (menu_home, guards[2])):
        assert action.count(HOME_ACTION) == 1 and action.index(guard) < action.index(HOME_ACTION), (board, "home action admission")
        assert "Printer::homeAxis(" not in action, (board, "operator homing bypassed the shared action")
    for filename in ("HeatBedScan.cpp", "ZOffsetScan.cpp", "ScanProbe.cpp"):
        assert HOME_ACTION not in z.read(sketch + filename).decode(), (board, filename, "scan must keep compensation off")
    return True


def review_lcd_message_recursion(source, board):
    # Historical archives used an untyped pointer and a cast; the typed
    # source has the same guarded call without the cast. Keep both exact
    # pairs, not a permissive search for an arbitrary parse call.
    matches = re.findall(
        r"else if \(allowMessageExpansion\) \{\s*const (void|char)\* message;\s*"
        r"switch \(c2\) \{[^{}]*\}\s*if \(message\) \{\s*"
        r"col = 0;[^\n]*\n\s*(parse\([^\n]*\);)\s*\}\s*\}", source)
    assert matches in (
        [("void", "parse(static_cast<const char*>(message), false);")],
        [("char", "parse(message, false);")],
    ), (board, "UiFormatting.cpp", "review guard", "message recursion", matches)


def review_completion_source(z, sketch, board, ui_names, symbols):
    """Recognize the replaced program, without granting new stack pruning."""
    job = z.read(sketch + "PrintJob.cpp").decode()
    header = z.read(sketch + "PrintJob.h").decode()
    if "void PrintJob::finishAndPresent()" not in job:
        assert "void finishAndPresent();" not in header, (board, "incomplete completion replacement")
        return False

    # These are source ownership checks, not an inferred stack bound.
    # The linked traversal must still resolve every retained call edge.
    retired = re.compile(r"\b(?:flashScriptRunning|flashScriptActive|executeOutputProgram|"
                         r"runOutputProgram|finishInternalStep|internalAxisMove|internalProgramAdmitted|"
                         r"queueInternalAxisMove|outputObject)\b")
    assert not retired.search(symbols), (board, "retired output symbol")
    callers = defaultdict(list)
    for path in z.namelist():
        if not path.startswith(sketch) or not path.endswith((".cpp", ".h", ".ino", ".c")):
            continue
        source = z.read(path).decode()
        match = retired.search(source)
        assert not match, (board, path, "retired output source", match.group() if match else "")
        # All actual entry definitions, declarations and uses. Count the
        # exact method name followed by its argument list, not comments.
        source = re.sub(r"//[^\n]*|/\*.*?\*/", "", source, flags=re.S)
        for name in ("finishAndPresent", "requestPresentation", "runCompletion",
                     "presentObject", "servicePendingOutput"):
            callers[name] += [path[len(sketch):]] * len(re.findall(r"\b" + name + r"\s*\(", source))
    expected = {
        "finishAndPresent": ["PrintJob.cpp", "PrintJob.h", "GCodeCommands.cpp"],
        "requestPresentation": ["PrintJob.cpp", "PrintJob.h", "UiActions.cpp"],
        "runCompletion": ["PrintJob.cpp"]*3 + ["PrintJob.h"],
        "presentObject": ["PrintJob.cpp"]*3 + ["PrintJob.h"],
        "servicePendingOutput": ["PrintJob.cpp", "PrintJob.h", "Commands.cpp", "Commands.cpp"],
    }
    assert {k: sorted(v) for k,v in callers.items()} == {k: sorted(v) for k,v in expected.items()}, (board, "completion entry inventory", dict(callers))

    def need(source, *anchors):
        for anchor in anchors:
            assert anchor in source, (board, "completion ownership source guard", anchor)
    commands = z.read(sketch + "Commands.cpp").decode()
    dispatch = z.read(sketch + "GCodeCommands.cpp").decode()
    actions = z.read(sketch + "UiActions.cpp").decode()
    input_source = z.read(sketch + "GCodeInput.cpp").decode()
    ui = z.read(sketch + ui_names["Ui.cpp"]).decode()
    loop = commands.split("void Commands::commandLoop() {", 1)[1].split("} // commandLoop", 1)[0]
    assert loop.count("Printer::printJob.servicePendingOutput(") == 2
    need(loop, "if (!blocked && Printer::printJob.outputRequested())",
         "!Printer::printJob.outputRequested() &&")
    need(dispatch, "case 3079: return Printer::printJob.finishAndPresent();")
    need(actions, "if (Printer::printJob.requestPresentation())")
    need(job, "if (!isIdle() || !completionAdmitted() || Printer::pause.blocksCalibration() ||",
         "phase_ = Phase::OutputRequested;",
         "if (beginPresentation()) {")
    unified = "bool machineFaulted() const" in header
    if unified:
        # CU062 retains the sole silent presentation. The healthy return
        # closes the cancellation episode. No call edge is pruned here.
        need(header, "bool machineFaulted() const { return terminal_ != Terminal::None; }")
        need(job, "if (!machineFaulted() && phase_ == Phase::Idle)\n"
                  "            ThermalEmergency::releaseStopReport();")
        assert job.count("ThermalEmergency::releaseStopReport();") == 2
    else:
        need(job, "else presentObject(false);")
    private = header.split("private:", 1)[1]
    pending = job.split("void PrintJob::servicePendingOutput(uint32_t now) {", 1)[1].split("\n}", 1)[0]
    finish = job.split("void PrintJob::finishAndPresent() {", 1)[1].split("\n}", 1)[0]
    if unified:
        need(pending, "if (requested) runCompletion(false);\n    else {\n        presentObject(false);")
    selection_boundary = False
    if "void PrintJob::runCompletion(bool selectionBoundary) {" in job:
        # CU070 removes the constant showerrors argument. The composed
        # Task0043 owner still resets selection only on admitted completion,
        # never idle-panel presentation. This grants no stack exclusion.
        need(pending, "if (requested) runCompletion(false);")
        need(finish, "runCompletion(true);")
        need(private, "void runCompletion(bool selectionBoundary);")
        need(job, "if (!machineFaulted())" if unified else "if (!emergencyLocked() && !Printer::blockAll)",
             "presentObject(true);")
        selection_boundary = True
    elif "void PrintJob::runCompletion(bool showerrors, bool selectionBoundary) {" in job:
        # Retained original Task0043 images predate CU070's constant removal.
        need(pending, "if (requested) runCompletion(true, false);")
        need(finish, "runCompletion(true, true);")
        need(private, "void runCompletion(bool showerrors, bool selectionBoundary);")
        need(job, "presentObject(showerrors);")
        selection_boundary = True
    elif "void PrintJob::runCompletion() {" in job:
        # Retained CU070 originals predate the selected-P composition.
        need(pending, "if (requested) runCompletion();")
        need(finish, "runCompletion();")
        need(private, "void runCompletion();")
        need(job, "if (!machineFaulted())" if unified else "if (!emergencyLocked() && !Printer::blockAll)",
             "presentObject(true);")
    else:
        # Retained originals predate both changes; reject unknown signatures.
        need(job, "void PrintJob::runCompletion(bool showerrors) {", "presentObject(showerrors);")
        need(pending, "if (requested) runCompletion(true);")
        need(finish, "runCompletion(true);")
        need(private, "void runCompletion(bool showerrors);")
    if selection_boundary:
        assert re.search(r"if \(beginPresentation\(\)\) \{\s*"
                         r"if \(selectionBoundary\) Printer::beginSenseOffsetSelection\(\);\s*"
                         r"retractForPresentation\(\);", job), (board, "completion selection admission")
        assert job.count("Printer::beginSenseOffsetSelection();") == 1, (board, "completion selection owner count")
    need(private, "void presentObject(bool showerrors);")
    need(header, "return commandsBlocked() || phase_ == Phase::PresentingStopped;",
         "return emergencyLocked() || phase_ >= Phase::FinishingIdle;")
    need(commands, "if (Printer::startLine.active() || Printer::printJob.completionActive())")
    assert input_source.count("Printer::printJob.hostCommandsBlocked()") == 2
    gate = "Printer::printJob.machineFaulted()" if unified else "Printer::blockAll"
    need(ui, f"if ({gate} || Printer::printJob.externalChangesBlocked()) return;")
    for filename in ("HeatBedScan.cpp", "ZOffsetScan.cpp", "RF.cpp"):
        need(z.read(sketch + filename).decode(),
             "if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration())")
    need(z.read(sketch + "TemperatureControl.cpp").decode(),
         "if (!Printer::printJob.isIdle() || Printer::pause.blocksCalibration() ||",
         "isAnyScanRunning()) {")
    panel_header = z.read(sketch + ui_names["Ui.h"]).decode()
    if "uint8_t owns_;" in panel_header:
        need(panel_header, *HOMING_SCOPE_ANCHORS)
    else:
        need(panel_header, "owns_(exclude && !(display.flags & UI_FLAG_SLOW_ACTION_RUNNING))")
    need(z.read(sketch + "Motion.cpp").decode(),
         "const bool output = owner == GuardedMoveOwner::Presentation;",
         "UIDisplay::ScopedActionExclusion panelExclusion(uid, !output);")
    return True


def inventory(z, board, phase=False, reviewed_owners=False):
    p = board + "/"
    sketch = p + "build/sketch/"
    # Read the original names in evidence bundles from before the rename.
    ui_names = {name: name if sketch + name in z.namelist() else name.lower()
                for name in ("Ui.h", "Ui.cpp")}
    assert json.loads(z.read(p + "verification.json"))["status"] == "verified"
    symbols = z.read(p + "symbols.txt").decode()
    completion_owner = review_completion_source(z, sketch, board, ui_names, symbols)
    if completion_owner and (phase or reviewed_owners):
        raise ValueError("completion owner not reviewed for optional lifetime exclusions")
    selected = list(ANCHORS.items()) + (list(PHASE_ANCHORS.items()) if phase else [])
    for filename, anchors in selected:
        if completion_owner and filename == "GCodeInput.cpp":
            # The entire retired program must be absent, checked above.
            continue
        source = z.read(sketch + ui_names.get(filename, filename)).decode()
        if filename == "Ui.h" and "uint8_t owns_;" in source:
            anchors = HOMING_SCOPE_ANCHORS
        elif completion_owner and filename == "Ui.h":
            anchors = tuple(a for a in anchors if a != "owns_(!(display.flags & UI_FLAG_SLOW_ACTION_RUNNING))")
        for anchor in anchors:
            assert anchor in source, (board, filename, "review guard", anchor)
        if filename == "UiFormatting.cpp":
            review_lcd_message_recursion(source, board)
    motion = z.read(sketch + "GCodeMotion.cpp").decode()
    guards = homing_admission_guards(z, sketch, motion, board)
    repeat = motion[motion.index("void testHomingRepeatability("):motion.index("void requestPrintPause(")]
    # The legacy diagnostic required CMP to be already clear. Automatic CMP
    # suspends it, waits for real correction clearance, then tests only the
    # requested axes. The panel exclusion lives inside the linked checkHome.
    if "Printer::disableCMPnow(true);" in repeat:
        gate = ("Printer::printJob.machineFaulted()" if "bool machineFaulted() const" in
                z.read(sketch + "PrintJob.h").decode() else "Printer::blockAll")
        assert re.search(
            re.escape(guards[1]) + r"\s*return;.*"
            + re.escape(gate) + r" \|\| !Printer::printJob.isIdle\(\) \|\| Printer::pause.blocksCalibration\(\) \|\|\s*"
            r"PrintLine::hasLines\(\) \|\| PrintLine::directMoveActive\(\)\) \{[^}]*return;\s*}.*"
            r"Printer::disableCMPnow\(true\);\s*if \(Printer::zMotion.correctionCleared\(\)\) \{\s*"
            + r"\s*".join(fr"if \(pCommand->has{axis}\(\)\) Printer::checkHome\({axis}_AXIS\);" for axis in "XYZ")
            + r"\s*} else \{[^}]*}\s*Printer::enableCMPnow\(\);", repeat, re.S
        ), (board, "M3028 guarded homing admission")
        assert repeat.count("Printer::checkHome(") == 3
    else:
        assert "Printer::zMotion.compensationEnabled() || !Printer::zMotion.correctionCleared()" in repeat
    # The remote panel entry was retired in a4294bda. Fail closed if it
    # reappears; the only reviewed executeAction caller is local slowAction.
    for filename in ("Ui.h", "Ui.cpp", "GCodeSystem.cpp", "GCodeCommands.cpp", "GCodeCommands.h"):
        source = z.read(sketch + ui_names.get(filename, filename)).decode()
        assert not re.search(r"\b(?:executeRemoteAction|accessPanel|cachedRow|requiresLocalSafetyConfirmation)\b|\bcase\s+3029\s*:", source), (board, filename, "retired panel entry")
    symbols = z.read(p + "symbols.txt").decode()
    for retired in ("runFlashScript", "executeFlashScript", "tMountFilamentSoft",
                    "tUnmountFilamentSoft", "tMountFilamentHard", "tUnmountFilamentHard", "tOutputObjectPrint",
                    "loadFilament", "unloadFilament", "prepareFilamentProgram",
                    "runSoftFilament", "runHardFilament", "executeSoftFilament", "executeHardFilament",
                    "checkAbortKeys", "ui_menu_extruder_mount", "ui_menu_extruder_unmount"):
        assert retired not in symbols, (board, "retired internal text symbol", retired)
    # Check all compiled firmware sources, not only the selected dispatch
    # file: the retired routines, menu IDs, text and state may not survive
    # as unused compatibility definitions either.
    retired_programs = re.compile(
        r"\bcase\s+391[34]\s*:|\b(?:prepareFilamentProgram|(?:load|unload)Filament(?:Prepared|WithParameters)?|"
        r"(?:execute|run)(?:Soft|Hard)Filament|(?:begin|finish)FilamentService|FilamentService|checkAbortKeys|"
        r"UI_(?:ACTION|TEXT)_(?:UN)?MOUNT_FILAMENT(?:_SOFT|_HARD)?|"
        r"UI_SET_EXTRUDER_(?:TEMP_MOUNT|MIN_TEMP_UNMOUNT|MAX_TEMP_UNMOUNT)|"
        r"UI_MENU_(?:LOAD|UNLOAD|EXTRUDER_MOUNT_COND)|ui_(?:sub)?menu_extruder_(?:un)?mount\w*)\b")
    for path in z.namelist():
        if path.startswith(p + "build/sketch/") and path.endswith((".cpp", ".h", ".ino", ".c")):
            match = retired_programs.search(z.read(path).decode())
            assert not match, (board, path, "retired automatic filament program", match.group() if match else "")
    source = z.read(p + "build/sketch/GCodeInput.cpp").decode()
    assert "runFlashScript(" not in source and "executeFlashScript(" not in source
    split_homing = review_homing_source(z, sketch, motion, board, guards)
    frame = fg.inventory(z, board, True, split_lcd_row_tail=True)
    assert not frame["errors"], frame["errors"]
    assert sum(homing_owner(f["name"]) for f in frame["frames"]) == 2, "missing or cloned homing ownership boundary"
    if reviewed_owners:
        validate_owner_snapshot(z, p)
    return diagnostic(frame, phase, reviewed_owners, split_homing, completion_owner)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("sha256")
    parser.add_argument("--phase-diagnostic", action="store_true", help="apply reviewed-but-not-yet-proven operation lifetime hypotheses")
    parser.add_argument("--reviewed-owners", action="store_true",
                        help="use the reviewed startline and panel-owned autotune lifetimes")
    args = parser.parse_args()
    with open(args.archive, "rb") as f:
        assert hashlib.sha256(f.read()).hexdigest() == args.sha256
    with zipfile.ZipFile(args.archive) as z:
        summary = json.loads(z.read("summary.json"))
        assert not summary["failures"]
        boards = {b: inventory(z, b, args.phase_diagnostic, args.reviewed_owners) for b in fg.BOARDS}
    print(json.dumps({"testedMerge": summary["sha"], "sha256": args.sha256,
                      "reviewedOwners": args.reviewed_owners, "releaseProof": False, "boards": boards,
                      "limitations": ["source guard assumptions require review, not proved by string anchors",
                                      "candidate tables and ABI/weak callback assumptions",
                                      "unresolved phase/admission correlations; opt-in phase hypothesis is not a release proof",
                                      "CRT and interrupt nesting/response excluded"]}, indent=2))

