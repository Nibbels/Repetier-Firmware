#!/usr/bin/env python3
"""CU059 Variant B and read-only board detection, detached from production.

Build the review-only candidate from exact source anchors in a temporary tree.
Run the old recovery/presentation oracle against it, plus direct result and
board-probe contracts. The normal host runner discovers this script.
When B has actually been integrated, exercise the actual source unchanged.
"""
import argparse
import difflib
import os
from pathlib import Path
import re
import runpy
import subprocess
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
FW=ROOT/"Repetier"
TEST=Path(__file__).with_name("cu059-recovery-presentation.cpp")
LEGACY=Path(__file__).with_name("cu059-recovery-presentation.py")
FILES=("Eeprom.h","EepromZoneRuntime.cpp","GCodeSystem.cpp","RF.cpp",
       "Ui.h","Ui.cpp","UiActions.cpp","UiSettings.cpp","TemperatureControl.cpp",
       "ExternalEeprom.h","ExternalEeprom.cpp")

def replace(s,a,b,n=1):
    assert s.count(a)==n, (a,s.count(a),n)
    return s.replace(a,b)

def section(s,a,b):
    i=s.index(a)
    return s[i:s.index(b,i+len(a))]

def candidate_sources(src):
    f=dict(src)
    def ch(file,a,b,n=1):
        f[file]=replace(f[file],a,b,n)
    # Keep one semantic result per operation. No new persistent state.
    e="EepromZoneRuntime.cpp"
    ch("Eeprom.h","    static bool lastOperationSucceeded();\n","")
    ch("Eeprom.h","    static void reportRecovery();","    static void showRecovery(bool explicitCheck=false);")
    ch("Eeprom.h","    static void restoreEEPROMSettingsFromConfiguration();","    static bool restoreEEPROMSettingsFromConfiguration();")
    ch("Eeprom.h","    static void storePidCalibration(uint8_t heater);","    static bool storePidCalibration(uint8_t heater);")
    ch("Eeprom.h","    static void update(GCode* com);","    static bool update(GCode* com);")
    # Compose with CU-050 if its already authorized Factory wrapper is present.
    original=section(f[e],"void EEPROM::restoreEEPROMSettingsFromConfiguration()","void EEPROM::writeSettings()")
    if original=="void EEPROM::restoreEEPROMSettingsFromConfiguration(){loadFull(true,false);}\n":
        updated="bool EEPROM::restoreEEPROMSettingsFromConfiguration(){return loadFull(true,false);}\n"
    else:
        assert original.count("loadFull(true,false) && lastOk && idle() && !Printer::pause.blocksCalibration()")==1
        updated="""bool EEPROM::restoreEEPROMSettingsFromConfiguration() {
    // Successful application is distinct from ordinary recovery admission.
    const bool restored=loadFull(true,false);
    if (restored && idle() && !Printer::pause.blocksCalibration())
        Printer::pause.restoreDefaultParking();
    return restored;
}
"""
    ch(e,original,updated)
    ch(e,"bool lastOk=false;\n","")
    ch(e,"bool EEPROM::lastOperationSucceeded(){return lastOk;}\n","")
    ch(e,"    if(settingsFaultLatched){lastOk=false;return false;}","    if(settingsFaultLatched)return false;")
    ch(e,"    if(result==Result::Ok){lastOk=true;return true;}","    if(result==Result::Ok)return true;")
    ch(e,"    if(!loaded){lastOk=false;return false;}","    if(!loaded)return false;",2)
    ch(e,"if(Printer::printJob.emergencyLocked()){lastOk=false;return false;}","if(Printer::printJob.emergencyLocked())return false;",3)
    ch(e,"loaded=true;lastOk=true;","loaded=true;")
    ch(e,"lastOk=false;outputsAdmitted=false;return false;","outputsAdmitted=false;return false;",2)
    ch(e,"if(!saveMin && !saveMax){lastOk=true;return true;}","if(!saveMin && !saveMax)return true;")
    # The former public M206 result can now be checked directly by callers.
    old=section(f[e],"void EEPROM::update(GCode* com)","void EEPROM::storePidCalibration(")
    updated=replace(old,"void EEPROM::update(GCode* com)","bool EEPROM::update(GCode* com)")
    updated=replace(updated,"    lastOk=false;\n","")
    updated=replace(updated,"!(com->T==3?com->hasX():com->hasS()))return;","!(com->T==3?com->hasX():com->hasS()))return false;")
    updated=replace(updated,"""        if(com->T==2 && com->hasS() && !settingsFaultLatched && !Printer::blockAll
           && !Printer::printJob.emergencyLocked() && !TemperatureController::autotuneActive()
           && idle() && heatersOff())
            lastOk=BedMesh::setManualOffset(com->S);
        if(!lastOk)Com::printErrorFLN(PSTR("EEPROM Z-offset edit rejected"));
        return;""","""        const bool saved=com->T==2 && com->hasS() && !settingsFaultLatched && !Printer::blockAll
           && !Printer::printJob.emergencyLocked() && !TemperatureController::autotuneActive()
           && idle() && heatersOff() && BedMesh::setManualOffset(com->S);
        if(!saved)Com::printErrorFLN(PSTR("EEPROM Z-offset edit rejected"));
        return saved;""")
    updated=replace(updated,"if(result==Result::Ok){lastOk=!settingsFaultLatched;return;}","if(result==Result::Ok)return !settingsFaultLatched;")
    updated=replace(updated,'Com::printFLN(PSTR("EEPROM result: "),int(result));return;','Com::printFLN(PSTR("EEPROM result: "),int(result));return false;')
    updated=replace(updated,"    failSettings(result);\n}","    failSettings(result);\n    return false;\n}")
    ch(e,old,updated)
    ch(e,"        lastOk=false;\n","")
    ch(e,"    lastOk=false;\n","",4)
    ch(e,"""void EEPROM::storePidCalibration(uint8_t heater) {
    if(heater>=NUM_TEMPERATURE_LOOPS)return;
    if(!saveLive(blockBit(thermalBlock(heater))))tempController[heater]->invalidatePidCalibration();
}""","""bool EEPROM::storePidCalibration(uint8_t heater) {
    if(heater>=NUM_TEMPERATURE_LOOPS)return false;
    if(saveLive(blockBit(thermalBlock(heater))))return true;
    tempController[heater]->invalidatePidCalibration();
    return false;
}""")
    ch("TemperatureControl.cpp","""                        EEPROM::storePidCalibration(controllerId);
                        if(Printer::printJob.emergencyLocked())return;
                        if(!EEPROM::lastOperationSucceeded()) {""","""                        const bool saved=EEPROM::storePidCalibration(controllerId);
                        if(Printer::printJob.emergencyLocked())return;
                        if(!saved) {""")
    # Preserve the selected event/presentation behavior from the qualified
    # Variant A. Reporter stays inside its existing anonymous namespace.
    old=section(f[e],"void EEPROM::reportRecovery()","bool EEPROM::acknowledgeRecovery()")
    ch(e,old,"""void EEPROM::showRecovery(bool explicitCheck) {
    if (Printer::printJob.emergencyLocked()) return;
    if (settingsFaultLatched) {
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
""")
    ch(e,"bool loadFull(bool reset,bool startup) {","""void reportRecovery() {
    if (!loaded || Printer::blockAll || Printer::printJob.emergencyLocked()) return;
    if (pending & OrdinaryAlerts) {
        Com::printErrorFLN(PSTR("EEPROM recovery: verify defaults; acknowledge settings"));
        Com::printFLN(PSTR("EEPROM alert mask: "),pending);
    }
    if (pending & blockBit(BedSafety))
        Com::printFLN(PSTR("Bed cutoff unset; Configuration > Bed cutoff"));
    EEPROM::showRecovery();
}
bool loadFull(bool reset,bool startup) {""")
    ch(e,"    EEPROM::reportRecovery();","    reportRecovery();")
    ch(e,'    UI_STATUS("EEPROM fault"); // deferred render, never re-enter EEPROM here',
       '    uid.dismissRecoveryDialog();\n    UI_STATUS("EEPROM fault"); // deferred render, never re-enter EEPROM here')
    ch("Ui.h","    void exitmenu();","    void dismissRecoveryDialog();\n    void exitmenu();")
    ch("Ui.cpp","void UIDisplay::exitmenu() {","""void UIDisplay::dismissRecoveryDialog() {
    if (menuLevel && menu[menuLevel] == &ui_menu_message &&
        messageLine2 == EEPROM::recoveryDialogTag())
        exitmenu();
}
void UIDisplay::exitmenu() {""")
    ch("GCodeSystem.cpp","    EEPROM::restoreEEPROMSettingsFromConfiguration();\n    if(!EEPROM::lastOperationSucceeded() || EEPROM::recoveryPending())return;",
       "    if(!EEPROM::restoreEEPROMSettingsFromConfiguration() || EEPROM::recoveryPending())return;")
    ch("UiSettings.cpp","        EEPROM::restoreEEPROMSettingsFromConfiguration();\n        if(!EEPROM::lastOperationSucceeded())return;",
       "        if(!EEPROM::restoreEEPROMSettingsFromConfiguration())return;")
    ch("UiSettings.cpp","            EEPROM::reportRecovery();","            EEPROM::showRecovery();")
    ch("UiActions.cpp",'        if(EEPROM::recoveryPending())EEPROM::reportRecovery();\n        else UI_STATUS_UPD("EEPROM OK");',
       "        EEPROM::showRecovery(true);")
    ch("RF.cpp","    EEPROM::reportRecovery();","    EEPROM::showRecovery();")
    # Expose the SAME existing bounded ACK-poll owner as an explicit result.
    # No new TWI state or transfer, no special synchronous poll loop.
    x="ExternalEeprom.cpp"
    ch("ExternalEeprom.h","enum class Service : uint8_t { None, Mesh };",
       """enum class Service : uint8_t { None, Mesh };
// AddressNack means only completed address NACKs through the ready deadline.
// It is not proof of physical absence of a failed device.
enum class Result : uint8_t { Ok, AddressNack, TransportFault };
Result probe(uint8_t device);""")
    old=section(f[x],"bool writeWhenReady(","bool writeFrame(")
    updated=replace(old,"bool writeWhenReady(","Result writeWhenReady(")
    updated=replace(updated,"            return false;\n        if (waitBounded", "            return Result::TransportFault;\n        if (waitBounded")
    updated=replace(updated,"            return true;\n        if (!transfer.addressNacked())\n            return false;",
                    "            return Result::Ok;\n        if (!transfer.addressNacked())\n            return Result::TransportFault;")
    updated=replace(updated,"if (now - started >= writeReadyTimeoutMs)\n            return false;",
                    "if (now - started >= writeReadyTimeoutMs)\n            return Result::AddressNack;")
    updated=replace(updated,"if (!EEPROM::serviceMeshIO())\n                return false;",
                    "if (!EEPROM::serviceMeshIO())\n                return Result::TransportFault;")
    updated=replace(updated,"    return false;\n}","    return Result::AddressNack;\n}")
    ch(x,old,updated)
    ch(x,"return writeWhenReady(transfer, device, bytes, length, service)\n        && writeWhenReady(transfer, device, nullptr, 0, service);",
       "return writeWhenReady(transfer, device, bytes, length, service)==Result::Ok\n        && writeWhenReady(transfer, device, nullptr, 0, service)==Result::Ok;")
    ch(x,"if (!writeWhenReady(transfer, device, bytes, sizeof(bytes), service))",
       "if (writeWhenReady(transfer, device, bytes, sizeof(bytes), service)!=Result::Ok)")
    ch(x,"bool writeByte(int addressI2C","""Result probe(uint8_t device) {
    if(device>0x7f)return Result::TransportFault;
    TwiTransfer transfer;
    return writeWhenReady(transfer,device,nullptr,0,Service::None);
}

bool writeByte(int addressI2C""")
    rf="RF.cpp"
    old=section(f[rf],"bool hardwareTypeMatches()","} // hardwareTypeMatches")+"} // hardwareTypeMatches"
    ch(rf,old,"""bool hardwareTypeMatches() {
    const auto identity=ExternalEeprom::probe(I2C_ADDRESS_TYPE_EEPROM);
    if (MOTHERBOARD==DEVICE_TYPE_RF1000) {
        // Absence is credible only while the common mesh EEPROM answers.
        return identity==ExternalEeprom::Result::AddressNack
            && ExternalEeprom::probe(I2C_ADDRESS_EXTERNAL_EEPROM)==ExternalEeprom::Result::Ok;
    }
    return identity==ExternalEeprom::Result::Ok;
} // hardwareTypeMatches""")
    # Retire word convenience paths only after a full tracked-source check.
    # Existing shared tests of those historical APIs will need migration.
    old=section(f[x],"bool writeByte(int addressI2C","bool writePage(")
    ch(x,old,"")
    old=section(f[x],"bool readWord(int addressI2C","} // namespace ExternalEeprom")
    ch(x,old,"")
    old=section(f["ExternalEeprom.h"],"bool writeByte(int device","} // namespace ExternalEeprom")
    ch("ExternalEeprom.h",old,"")
    assert not re.search(r"\b(?:lastOk|lastOperationSucceeded)\b",f[e])
    return f

def direct_source(runtime,thermal):
    result=section(runtime,"uint8_t thermalBlock(","TemperatureController& controller(")
    result+=section(runtime,"bool saveLive(uint32_t mask)","void progress()")
    result+=section(runtime,"bool EEPROM::storePidCalibration(","void EEPROM::storeDriveLimit(")
    result+=section(runtime,"bool EEPROM::update(GCode* com)","    LiveSettings live;\n    auto admit=")
    result+="    assert(false); return false; // unrelated M206 owner tested separately\n}\n"
    result+="void finishPidSave(uint8_t controllerId) {\n"
    result+=section(thermal,"                        const bool saved=EEPROM::storePidCalibration(controllerId);",
                    "                    }\n                    reportRelayObservation")
    result+="    ++pidSuccess;\n}\n"
    return result

def run_cpp(tmp,source,fixture,defines,expected_fail=False,extra=()):
    exe=tmp/"contract"
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O1","-Wall","-Wextra","-Werror",
                    "-fsanitize=undefined","-fno-sanitize-recover=all",
                    *defines,"-I"+str(tmp),"-I"+str(FW),str(fixture),*map(str,extra),"-o",str(exe)],check=True)
    res=subprocess.run([str(exe)],cwd=tmp,capture_output=True,text=True,timeout=10)
    if expected_fail:
        assert res.returncode and "Assertion" in res.stderr,res
        return "negative control rejected"
    assert res.returncode==0,(res.stdout,res.stderr)
    return res.stdout.strip()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview",action="store_true")
    args=parser.parse_args()
    src={p:(FW/p).read_text() for p in FILES}
    already="lastOperationSucceeded" not in src["Eeprom.h"]
    selected=src if already else candidate_sources(src)
    if args.preview:
        assert not already
        for p in FILES:
            print("".join(difflib.unified_diff(src[p].splitlines(True),selected[p].splitlines(True),
                                             "a/Repetier/"+p,"b/Repetier/"+p)),end="")
        return
    # Whole tracked production inventory, never infer dead code from only
    # a subset of callers. Generated preview overrides affected sources.
    tracked=subprocess.check_output(["git","ls-files","-z","Repetier","tests","tools"],cwd=ROOT).decode().split("\0")
    regex=re.compile(r"\b(?:lastOk|lastOperationSucceeded|storePidCalibration|restoreEEPROMSettingsFromConfiguration|hardwareTypeMatches|I2C_ADDRESS_TYPE_EEPROM|ExternalEeprom::(?:readWord|writeWord|writeByte))\b")
    for path in tracked:
        if Path(path).suffix not in (".h",".cpp",".c",".ino",".py",".sh",".js",".cjs"):continue
        s=(ROOT/path).read_text(errors="replace")
        for i,line in enumerate(s.splitlines(),1):
            if regex.search(line):print(f"CU059 {path}:{i}: {line.strip()}")
        if path.startswith("Repetier/"):
            post=selected.get(Path(path).name,s) if str(Path(path).parent)=="Repetier" else s
            assert not re.search(r"\b(?:lastOk|lastOperationSucceeded|ExternalEeprom::(?:readWord|writeWord|writeByte))\b",post),path
    old=runpy.run_path(str(LEGACY))
    extract=old["extracted"]
    with TemporaryDirectory(prefix="cu059-b-") as directory:
        tmp=Path(directory)
        for p,s in selected.items():(tmp/p).write_text(s)
        for p in ("UiFormatting.cpp","PanelMessages.cpp"):(tmp/p).write_text((FW/p).read_text())
        # Reuse the complete independently qualified recovery oracle; only
        # the source path and direct-result-specific additions change.
        extract.__globals__["FW"]=tmp
        r,h,b,p=extract()
        p+=section(selected["Ui.cpp"],"void UIDisplay::dismissRecoveryDialog()","void UIDisplay::exitmenu()")
        direct=direct_source(selected["EepromZoneRuntime.cpp"],selected["TemperatureControl.cpp"])
        # CU050 composition preserves its already authorized park reset.
        park_owner="Printer::pause.blocksCalibration()" in r
        result_anchor="return restored;" if park_owner else "return loadFull(true,false);"
        false_result="return true;" if park_owner else "loadFull(true,false);return true;"
        cases=[("B",r,h,b,p,direct,False),
               ("PID-invalid-success",r,h,b,p,replace(direct,"if(heater>=NUM_TEMPERATURE_LOOPS)return false;","if(heater>=NUM_TEMPERATURE_LOOPS)return true;"),True),
               ("PID-failure-success",r,h,b,p,replace(direct,"tempController[heater]->invalidatePidCalibration();\n    return false;","tempController[heater]->invalidatePidCalibration();\n    return true;"),True),
               ("M206-false-success",r,h,b,p,replace(direct,"return saved;","return true;"),True),
               ("factory-result-lost",replace(r,result_anchor,false_result),h,b,p,direct,True),
               ("duplicate-boot-diagnostic",r,h,replace(b,"EEPROM::showRecovery();","reportRecovery();"),p,direct,True),
               ("lost-factory-redisplay",r,h,b,replace(p,"            EEPROM::showRecovery();","            /* deliberately omitted */"),direct,True),
               ("stale-recovery-dialog",replace(r,"    uid.dismissRecoveryDialog();","    /* deliberately omitted */"),h,b,p,direct,True),
               ("premature-confirmation",r,h,b,replace(p,"        if (confirmationRows_) break;","        /* deliberately omitted */"),direct,True),
               ("bed-only-false-ok",replace(r,"} else if (pending & blockBit(BedSafety)) {","} else if (!explicitCheck && (pending & blockBit(BedSafety))) {"),h,b,p,direct,True)]
        for label,rr,hh,bb,pp,dd,negative in cases:
            (tmp/"actual.inc").write_text("\n".join((rr,hh,bb,pp)))
            (tmp/"direct-result.inc").write_text(dd)
            for board,tools,cols in (("RF1000",1,16),("RF2000",2,20),("RF2000v2",2,20),("X44",1,20)):
                print(label,board,run_cpp(tmp,selected,TEST,["-DPROPOSAL=2",f"-DNUM_EXTRUDER={tools}",f"-DUI_COLS={cols}",f"-DCU050_FACTORY={int(park_owner)}"],negative),flush=True)
        board=section(selected["RF.cpp"],"bool hardwareTypeMatches()","} // hardwareTypeMatches")+"}\n"
        (tmp/"board.inc").write_text(board)
        twi=(FW/"TwiTransfer.cpp").read_text()
        (tmp/"twi.inc").write_text(twi[twi.index("namespace {"):])
        external=tmp/"external.cpp"
        external.write_text('#include "TwiTransfer.h"\n#include "ExternalEeprom.h"\n#include "Eeprom.h"\n'
                           'namespace HAL { uint32_t timeInMilliseconds(); }\n'
                           +selected["ExternalEeprom.cpp"][selected["ExternalEeprom.cpp"].index("namespace ExternalEeprom {"):])
        for name,model in (("RF1000",1),("RF2000",2),("RF2000v2",3),("X44",2)):
            print("read-only board",name,run_cpp(tmp,selected,Path(__file__).with_name("cu059-board-probe.cpp"),[f"-DMOTHERBOARD={model}"],extra=(external,)),flush=True)
if __name__=="__main__":
    main()
