#!/usr/bin/env python3
"""CU-059 source-level event/presentation replay; not an AVR or storage proof.

The driver extracts current runtime, boot, panel and M502 code. The optional
proposal is applied ONLY to the generated translation unit, never to firmware.
Existing thermal-emergency-eeprom, boot-eye, ui-workflows, LCD confirmation
and real EEPROM storage tests remain independent, unchanged integration gates.
"""
import argparse
import os
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"
TEST = Path(__file__).with_suffix(".cpp")

def section(file, first, last):
    s = (FW / file).read_text()
    i = s.index(first)
    return s[i:s.index(last, i)]

def change(s, before, after):
    if s.count(before) != 1:
        raise AssertionError("proposal anchor changed: " + before)
    return s.replace(before, after, 1)

SYMBOLS = (
    "loadFull", "lastOk", "lastOperationSucceeded", "reportRecovery",
    "showRecovery", "recoveryPending", "recoveryDialogTag",
    "acknowledgeRecovery", "restoreEEPROMSettingsFromConfiguration",
    "storePidCalibration", "settingsFaultLatched", "settingsReady",
    "commissionBedCutoff", "UI_ACTION_EEPROM_RECOVERY",
    "UI_ACTION_RESTORE_DEFAULTS",
)
def inventory():
    # Complete tracked source and fixture inventory, with immutable checkout
    # identity. A literal/comment/fixture match is not automatically a caller.
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    print("CU059 inventory checkout", sha, flush=True)
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "Repetier", "tests", "tools"], cwd=ROOT
    ).decode().split("\0")
    regex = re.compile(r"\b(?:" + "|".join(SYMBOLS) + r")\b")
    suffixes = {".cpp", ".cc", ".c", ".h", ".hpp", ".ino", ".py", ".sh", ".cmake"}
    counts = {}
    for name in paths:
        path = ROOT / name
        if not name or path.suffix not in suffixes:
            continue
        hits = 0
        for line_no, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if regex.search(line):
                hits += 1
                print(f"{name}:{line_no}: {line.strip()}")
        if hits:
            counts[name] = hits
    print("CU059 inventory matching files", len(counts), "lines", sum(counts.values()), flush=True)

def extracted():
    runtime = section("EepromZoneRuntime.cpp", "bool idle() {", "bool persist(const Patch*")
    runtime += section("EepromZoneRuntime.cpp", "bool invalidateMeshes()", "bool readBlockChecked(")
    runtime += section("EepromZoneRuntime.cpp", "bool EEPROM::settingsReady()", "void EEPROM::writeSettings()")
    runtime += section("EepromZoneRuntime.cpp", "void EEPROM::meshTransferFault()", "bool EEPROM::serviceMeshIO()")
    host = section("GCodeSystem.cpp", "void restoreConfigurationDefaults()", "} // namespace GCodeCommands")
    boot = section("RF.cpp", "static void setupForPrinting()", "bool isAnyScanRunning()")
    # Extract the real pre-dispatch admission, including CU051 completion.
    # Keep the actual menu-return interval when replaying the healthy boot
    # transition. The fixture models the LCD initialization before EEPROM.
    panel = re.search(r"^    static constexpr millis_t menuAutoReturnDelayMs = .*;$",
                      (FW / "Ui.h").read_text(), re.M)[0].strip().replace("static ", "", 1) + "\n"
    panel += section("UiSettings.cpp", "void UIDisplay::finishAction(int action)", "    case UI_ACTION_RF_RESET_ACK:")
    panel += section("UiSettings.cpp", "    case UI_ACTION_RESTORE_DEFAULTS:", "    case UI_ACTION_BED_CUTOFF:")
    panel += "default: assert(false); } }\n"
    panel += "void UIDisplay::mainSwitchCase(int action) { switch(action) {\n"
    panel += section("UiActions.cpp", "    case UI_ACTION_OK:", "    case UI_ACTION_BACK:")
    panel += "default: assert(false); } }\n"
    panel += "void UIDisplay::executeCommandAction(int action) { switch(action) {\n"
    panel += section("UiActions.cpp", "    case UI_ACTION_EEPROM_RECOVERY:", "    case UI_ACTION_RF_HEAT_BED_UP:")
    panel += "default: assert(false); } }\n"
    panel += section("Ui.cpp", "void UIDisplay::executeMenuCommand(", "\n}\n") + "\n}\n"
    panel += section("Ui.cpp", "void UIDisplay::showMessage(", "void UIDisplay::scheduleMessageReturn(")
    panel += section("Ui.cpp", "void UIDisplay::pushMenu(", "UIMenuEntry** entries = (UIMenuEntry**)pgm_read_word(&(men->entries));")
    panel += "    assert(false); // unrelated normal-menu path not exercised\n}\n"
    panel += section("Ui.cpp", "void UIDisplay::exitmenu()", "} // unlock") + "}\n"
    panel += section("UiFormatting.cpp", "void UIDisplay::setStatusP(", "} // setStatusP") + "}\n"
    panel += section("Ui.cpp", "void UIDisplay::beginBootEye()", "void UIDisplay::createChar(")
    panel += section("PanelMessages.cpp", "void showInformation(", "void showMyPage(")
    return runtime, host, boot, panel

def proposal(parts):
    runtime, host, boot, panel = parts
    # Retain lastOk for the existing PID/other runtime consumers. Only the
    # factory caller reads the immediate bool. No session or schema change.
    start = runtime.index("void EEPROM::reportRecovery()")
    end = runtime.index("bool EEPROM::acknowledgeRecovery()", start)
    old = runtime[start:end]
    assert old.count("Com::print") == 3 and old.count("UI_STATUS_UPD") == 2
    new = """void EEPROM::showRecovery(bool explicitCheck) {
    if (Printer::printJob.emergencyLocked()) return;
    if (settingsFaultLatched) {
        // Refresh the already latched settings fault after the boot screen.
        UI_STATUS_UPD("EEPROM fault");
        return;
    }
    if (!loaded || Printer::blockAll) return;
    if (pending & OrdinaryAlerts) {
        UI_STATUS_UPD("EEPROM check/OK");
        showInformation(recoveryDialogTag(), PSTR("Verify defaults"), PSTR("OK to confirm"));
    } else if (pending & blockBit(BedSafety)) {
        UI_STATUS_UPD("Bed cutoff unset");
    } else if (explicitCheck) {
        UI_STATUS_UPD("EEPROM OK");
    }
}
static void reportRecovery() {
    if (!loaded || Printer::blockAll || Printer::printJob.emergencyLocked()) return;
    if (pending & OrdinaryAlerts) {
        Com::printErrorFLN(PSTR("EEPROM recovery: verify defaults; acknowledge settings"));
        Com::printFLN(PSTR("EEPROM alert mask: "),pending);
    }
    if (pending & blockBit(BedSafety))
        Com::printFLN(PSTR("Bed cutoff unset; Configuration > Bed cutoff"));
    EEPROM::showRecovery();
}
"""
    runtime = change(runtime, old, new)
    runtime = change(runtime, '    UI_STATUS("EEPROM fault"); // deferred render, never re-enter EEPROM here',
                     '    uid.dismissRecoveryDialog();\n    UI_STATUS("EEPROM fault"); // deferred render, never re-enter EEPROM here')
    panel += """void UIDisplay::dismissRecoveryDialog() {
    if (menuLevel && menu[menuLevel] == &ui_menu_message &&
        messageLine2 == EEPROM::recoveryDialogTag())
        exitmenu();
}
"""
    runtime = change(runtime, "bool loadFull(bool reset,bool startup) {",
                     "static void reportRecovery();\nbool loadFull(bool reset,bool startup) {")
    runtime = change(runtime, "    EEPROM::reportRecovery();", "    reportRecovery();")
    # Historical A remains a comparison only. Preserve the now-integrated
    # CU050 parking guard and its late terminal/paused-frame recheck.
    start = runtime.index("void EEPROM::restoreEEPROMSettingsFromConfiguration()")
    end = runtime.index("}", start) + 1
    original = runtime[start:end]
    if original == "void EEPROM::restoreEEPROMSettingsFromConfiguration(){loadFull(true,false);}":
        restored = "bool EEPROM::restoreEEPROMSettingsFromConfiguration(){return loadFull(true,false);}"
    else:
        assert original.count("loadFull(true,false) && lastOk && idle() && !Printer::pause.blocksCalibration()") == 1
        restored = """bool EEPROM::restoreEEPROMSettingsFromConfiguration() {
    const bool restored=loadFull(true,false);
    if (restored && lastOk && idle() && !Printer::pause.blocksCalibration())
        Printer::pause.restoreDefaultParking();
    return restored;
}"""
    runtime = change(runtime, original, restored)
    host = change(host, "    EEPROM::restoreEEPROMSettingsFromConfiguration();\n    if(!EEPROM::lastOperationSucceeded() || EEPROM::recoveryPending())return;",
                  "    if(!EEPROM::restoreEEPROMSettingsFromConfiguration() || EEPROM::recoveryPending())return;")
    boot = change(boot, "EEPROM::reportRecovery();", "EEPROM::showRecovery();")
    panel = change(panel, "        EEPROM::restoreEEPROMSettingsFromConfiguration();\n        if(!EEPROM::lastOperationSucceeded())return;",
                   "        if(!EEPROM::restoreEEPROMSettingsFromConfiguration())return;")
    panel = change(panel, "            EEPROM::reportRecovery();", "            EEPROM::showRecovery();")
    panel = change(panel, '        if(EEPROM::recoveryPending())EEPROM::reportRecovery();\n        else UI_STATUS_UPD("EEPROM OK");',
                   "        EEPROM::showRecovery(true);")
    return runtime, host, boot, panel

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("baseline", "proposal", "both"), default="both")
    parser.add_argument("--negative-controls", dest="negative_controls", action="store_true", default=True)
    parser.add_argument("--no-negative-controls", dest="negative_controls", action="store_false")
    parser.add_argument("--inventory-only", action="store_true")
    args = parser.parse_args()
    inventory()
    if args.inventory_only:
        return
    # On integrated B the historical defective baseline and A's
    # lastOk contract are intentionally absent. The B driver imports
    # extracted() and executes ALL event cases and negative controls
    # against actual firmware, rather than recreating the old defect.
    if "lastOperationSucceeded" not in (FW / "Eeprom.h").read_text():
        print("CU059 historical A superseded; actual B event oracle: cu059-direct-results.py", flush=True)
        return
    base = extracted()
    jobs = []
    if args.mode in ("baseline", "both"):
        jobs.append(("baseline", base, False, False))
    if args.mode in ("proposal", "both"):
        candidate = proposal(base)
        jobs.append(("proposal", candidate, True, False))
        if args.negative_controls:
            r, h, b, p = candidate
            jobs.append(("duplicate-boot-diagnostic", (r,h,change(b,"EEPROM::showRecovery();","reportRecovery();"),p),True,True))
            jobs.append(("lost-factory-redisplay", (r,h,b,change(p,"            EEPROM::showRecovery();","            /* deliberately omitted */")),True,True))
            jobs.append(("stale-recovery-dialog", (change(r,"    uid.dismissRecoveryDialog();","    /* deliberately omitted */"),h,b,p),True,True))
            jobs.append(("premature-confirmation", (r,h,b,change(p,"        if (confirmationRows_) break;","        /* deliberately omitted */")),True,True))
            jobs.append(("bed-only-false-ok", (change(r,"} else if (pending & blockBit(BedSafety)) {","} else if (!explicitCheck && (pending & blockBit(BedSafety))) {"),h,b,p),True,True))
    with TemporaryDirectory(prefix="cu059-") as tmp:
        tmp = Path(tmp)
        for label, parts, is_candidate, should_fail in jobs:
            (tmp / "actual.inc").write_text("\n".join(parts))
            for board, tools, cols in (("RF1000",1,16),("RF2000",2,20),("RF2000v2",2,20),("X44",1,20)):
                exe = tmp / "replay"
                subprocess.run([os.environ.get("CXX","c++"), "-std=c++11","-O1","-Wall","-Wextra","-Werror",
                                "-fsanitize=undefined","-fno-sanitize-recover=all",
                                "-DPROPOSAL="+str(int(is_candidate)), "-DNUM_EXTRUDER="+str(tools),
                                "-DUI_COLS="+str(cols), "-I"+str(tmp), "-I"+str(FW), str(TEST), "-o", str(exe)],check=True)
                result = subprocess.run([str(exe)],cwd=tmp,timeout=10,capture_output=True,text=True)
                if should_fail:
                    assert result.returncode != 0 and "Assertion" in result.stderr, (label,board,result)
                    print(label,board,"negative control rejected",flush=True)
                else:
                    if result.returncode:
                        raise AssertionError((label,board,result.returncode,result.stdout,result.stderr))
                    print(label,board,result.stdout.strip(),flush=True)
if __name__ == "__main__":
    main()
