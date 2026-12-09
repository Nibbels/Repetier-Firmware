"""Compose the tested writer fence with the session-owned numerical replay.

Private source extraction; no production API or M3909 policy selected.
The original owned collector replay remains a separate independent check.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def fragments(tests, fw):
    owned = runpy.run_path(str(tests / "task0043-prime-owned-collector.py"))
    writers = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    replace, section = writers["replace"], writers["section"]
    files = owned["fragments"](tests, fw)
    files["SenseOffsetControl.h"] = writers["candidate"]((fw / "SenseOffsetControl.h").read_text(encoding="utf-8"))
    files["actions.inc"] = section((fw / "UiActions.cpp").read_text(encoding="utf-8"), "namespace {\nconstexpr double modMenuSenseLimit", "\nvoid UIDisplay::zOffsetPlusAction()")
    files["persist.inc"] = section((fw / "EepromZoneRuntime.cpp").read_text(encoding="utf-8"), "void EEPROM::storeSenseOffsetSettings(", "\nbool EEPROM::storePressureLimits(")
    files["activate.inc"] = section((fw / "Printer.cpp").read_text(encoding="utf-8"), "void Printer::enableSenseOffsetnow(", "\nvoid Printer::enableCMPnow(")
    files["dispatch.inc"] = section((fw / "StepExecutor.cpp").read_text(encoding="utf-8"), "        case QueueTask::EnableSenseOffset:", "\n        default:")
    source = files["owned-collector.inc"]
    source = replace(source, '#include "task0043-prime-owned-delivery.inc"', '#include "task0043-prime-owned-delivery.inc"\n#include "task0043-prime-owned-writers.inc"')
    source = replace(source, '    if(recognition)SessionDelivery::begin();', '    if(recognition){assert(Printer::senseOffsetControl.beginPreset());SessionDelivery::begin();}')
    # The numerical collector no longer receives synthetic manual-edit
    # notifications. The real setting writer owns revocation.
    anchor = 'reference.invalidate(); // supplied manual-edit notification'
    assert source.count(anchor) == 2
    source = source.replace(anchor, '// No numerical notification: the setting writer revokes the preset.')
    source = replace(source, 'if(prepared)proposal=p;', 'if(writerEvent)assert(prepared&&reference.state()==State::Ready);\n        if(prepared){proposal=p;prepared=Printer::senseOffsetControl.preparePreset();}')
    source = replace(source, '''    if(recognition&&producerOK&&prepared&&latestOwned&&sessionValid()&&reference.state()==State::Ready&&settled&&!skipped&&
       Printer::printJob.isPrinting()&&!Printer::printJob.commandsBlocked()){
        Printer::senseOffsetControl.setThresholdDigits(proposal.digits);++commits;
    }''', '''    const bool admitted=recognition&&producerOK&&prepared&&latestOwned&&sessionValid()&&reference.state()==State::Ready&&settled&&!skipped&&
        Printer::printJob.isPrinting()&&!Printer::printJob.commandsBlocked();
    if(Printer::senseOffsetControl.finishPresetLocked(admitted,proposal.digits))++commits;''')
    source = replace(source, 'static void observeDuringPrime(){\n    assert(interruptsEnabled);', '''static void observeDuringPrime(){
    assert(interruptsEnabled);
    if(writerEvent&&((writerWhen==0&&services==20)||(writerWhen==1&&services==520))){
        if(recognition)assert(reference.state()==(writerWhen==0?State::Idle:State::Measuring));
        invokeWriter();
    }''')
    source = replace(source, 'static void lateRecognitionEvent(){\n    assert(interruptsEnabled);', '''static void lateRecognitionEvent(){
    assert(interruptsEnabled);
    if(writerEvent&&writerWhen==2){
        if(recognition)assert(prepared&&reference.state()==State::Ready);
        invokeWriter(); // no ADC service between this action and final lock
    }''')
    source = replace(source, '    gcodeModes.relative=true;senseOffsetControl.publishStoredLimits(1000,180);', '''    writes=writerCalls=0;writeOK=true;eeP=1000;eeS=180;
    senseOffsetControl.setAutoStart(true);
    gcodeModes.relative=true;senseOffsetControl.publishStoredLimits(1000,180);''')
    source = replace(source, 'const bool expected=enabled&&goodProfile&&goodProducer;', 'const bool expected=enabled&&goodProfile&&goodProducer&&(!writerEvent||!writerEvent->revoke);')
    source = replace(source, '''    assert(active.thresholdDigits==(expected?1500:1200)&&active.maxMicrometers==90);
    assert(saved.thresholdDigits==1000&&saved.maxMicrometers==180);''', '''    assert(active.thresholdDigits==(expected?1500:writerEvent?writerEvent->p:1200));
    assert(active.maxMicrometers==(writerEvent?writerEvent->s:90));
    assert(saved.thresholdDigits==(writerEvent?writerEvent->savedP:1000)&&saved.maxMicrometers==(writerEvent?writerEvent->savedS:180));
    assert(eeP==saved.thresholdDigits&&eeS==saved.maxMicrometers);
    assert(writes==(writerEvent?writerEvent->writes:0)&&writerCalls==unsigned(writerEvent!=nullptr));
    assert(senseOffsetControl.autoStart()==(writerEvent?writerEvent->automatic:true));
    assert(senseOffsetControl.beginPreset()); // previous frame must be retired on every exit
    {InterruptProtectedBlock lock;assert(!senseOffsetControl.finishPresetLocked(true,1700));}''')
    anchor = '    assert(cases==74&&accepted==6&&SessionDelivery::sequenceWrapSeen&&SessionDelivery::timeWrapSeen);'
    source = replace(source, anchor, anchor + '''
    cases=accepted=0;
    for(bool enabled:{true,false})for(writerWhen=0;writerWhen<3;++writerWhen)for(const auto& event:writerEvents){
        writerEvent=&event;run(Profile::Normal,Fault::None,0,enabled);
    }
    writerEvent=nullptr;
    assert(cases==78&&accepted==9);''')
    source = replace(source, 'Task0043 session-owned collector-to-exit: tools=%d cases=%u accepted=%u; old=%u equal-time=%u revoked=%u PASS', 'Task0043 actual writer/owned collector: tools=%d extra cases=%u accepted=%u; cumulative old=%u equal-time=%u revoked=%u PASS')
    files["owned-collector.inc"] = source
    return files


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    files = fragments(tests, fw)
    with TemporaryDirectory(prefix="rfx-task0043-owned-writers-") as temp:
        build = Path(temp)
        for name, content in files.items():
            (build / name).write_text(content, encoding="utf-8")
        for tools in (1, 2):
            exe = build / f"owned-writers-{tools}"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), "-I", str(tests), f"-DNUM_EXTRUDER={tools}", str(build / "collector.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
