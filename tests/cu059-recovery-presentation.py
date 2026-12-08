#!/usr/bin/env python3
"""CU-059 source-level event/presentation replay; not an AVR or storage proof.

The driver extracts current runtime, boot, panel and M502 code. The optional
proposal is applied ONLY to the generated translation unit, never to firmware.
Existing thermal-emergency-eeprom, boot-eye, ui-workflows, LCD confirmation
and real EEPROM storage tests remain independent, unchanged integration gates.
"""
import argparse
import os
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

def extracted():
    runtime = section("EepromZoneRuntime.cpp", "bool idle() {", "bool persist(const Patch*")
    runtime += section("EepromZoneRuntime.cpp", "bool invalidateMeshes()", "bool readBlockChecked(")
    runtime += section("EepromZoneRuntime.cpp", "bool EEPROM::settingsReady()", "void EEPROM::writeSettings()")
    runtime += section("EepromZoneRuntime.cpp", "void EEPROM::meshTransferFault()", "bool EEPROM::serviceMeshIO()")
    host = section("GCodeSystem.cpp", "void restoreConfigurationDefaults()", "} // namespace GCodeCommands")
    boot = section("RF.cpp", "static void setupForPrinting()", "bool isAnyScanRunning()")
    panel = "void UIDisplay::finishAction(int action) { switch(action) {\n"
    panel += section("UiSettings.cpp", "    case UI_ACTION_RESTORE_DEFAULTS:", "    case UI_ACTION_BED_CUTOFF:")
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
    runtime = change(runtime, "void EEPROM::restoreEEPROMSettingsFromConfiguration(){loadFull(true,false);}",
                     "bool EEPROM::restoreEEPROMSettingsFromConfiguration(){return loadFull(true,false);}")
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
    parser.add_argument("--negative-controls", action="store_true")
    args = parser.parse_args()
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
    with TemporaryDirectory(prefix="cu059-") as tmp:
        tmp = Path(tmp)
        for label, parts, is_candidate, should_fail in jobs:
            (tmp / "actual.inc").write_text("\n".join(parts))
            for board, tools, cols in (("RF1000",1,16),("RF2000",2,20),("RF2000v2",2,20),("X44",1,20)):
                exe = tmp / "replay"
                subprocess.run([os.environ.get("CXX","c++"), "-std=c++11","-O1","-Wall","-Wextra","-Werror",
                                "-fsanitize=undefined","-fno-sanitize-recover=all",
                                "-DPROPOSAL="+str(int(is_candidate)), "-DNUM_EXTRUDER="+str(tools),
                                "-DUI_COLS="+str(cols), "-I"+str(tmp), str(TEST), "-o", str(exe)],check=True)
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
