#!/usr/bin/env python3
"""Detached actual-source owner regressions; no AVR/linked timing claim."""
from pathlib import Path
import subprocess, tempfile, os, sys
root=Path(__file__).resolve().parents[1]
fw=root/'Repetier'; tests=root/'tests'
def replace_once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
def run():
    p=(fw/'Printer.cpp').read_text(); owner=p[p.index('void Printer::stopTerminalMotionLocked()'):p.index('void Printer::stopPrint()')]
    g=(fw/'StrainGauge.cpp').read_text();g=g[g.index('namespace {'):]
    t=(fw/'TwiTransfer.cpp').read_text();t=t[t.index('namespace {'):]
    with tempfile.TemporaryDirectory(prefix='cu062-') as tmp:
        d=Path(tmp);(d/'owner.inc').write_text(owner);(d/'gauge.inc').write_text(g);(d/'twi.inc').write_text(t)
        variants=[('owner','owner.inc',owner,[('no-revoke','    revokeHeaterOutputsLocked();\n    stopTerminalMotionLocked();\n    discardTerminalMotionLocked();','    stopTerminalMotionLocked();\n    discardTerminalMotionLocked();'),('wrong-reason','printJob.beginDiagnosticStorageEmergency()','printJob.beginTransportEmergency()'),('no-discard','    discardTerminalMotionLocked();\n    noInts.unprotect();\n    clearHeaterTargets();','    noInts.unprotect();\n    clearHeaterTargets();')]),('dms','gauge.inc',g,[('no-cancel','    transfer_.cancel(); // TwiTransfer checks the active owner; never cancel a foreign frame.','    // deliberately missing cancel'),('stale-availability','void StrainGauge::settleTerminalTransfer() {\n    availability_ = Availability::Fault;','void StrainGauge::settleTerminalTransfer() {'),('pending-not-cleared','    awaitingTransfer_ = false;\n    triggered_ = false;','    triggered_ = false;'),('not-off','    triggered_ = false;\n    phase_ = Phase::Off;','    triggered_ = false;')])]
        variants[0][3].extend([
            ('wrong-heat-wait-reason','printJob.beginHeatWaitEmergency()','printJob.beginTransportEmergency()'),
            ('heat-wait-steals-owner',
             '    if(reason==ForegroundFault::HeatWait &&\n       (printJob.machineFaulted() || printJob.commandsBlocked() || heatingInhibited()))return;',
             '    // deliberately omit existing-owner preservation'),
        ])
        for kind,name,source,mutants in variants:
            exe=d/kind
            def compile_and_run(expect):
                subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(d),'-I',str(fw),str(tests/f'cu062-{kind}-terminal.cpp'),'-o',str(exe)],check=True)
                r=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
                if expect: assert r.returncode==0,r.stderr;print(r.stdout.strip())
                else: assert r.returncode!=0 and 'Assertion' in r.stderr,(r.returncode,r.stdout,r.stderr);print('negative rejected:',label,r.stderr.strip().splitlines()[-1])
            compile_and_run(True)
            for label,a,b in mutants:
                (d/name).write_text(replace_once(source,a,b));compile_and_run(False)
            (d/name).write_text(source)
            if kind=='dms':
                label='foreign-owner-cancel';(d/'twi.inc').write_text(replace_once(t,'if (busy()) resetBus();','if (active_) active_->resetBus();'));compile_and_run(False);(d/'twi.inc').write_text(t)
def output():
    s=(fw/'TemperatureControl.cpp').read_text();report=s[s.index('static void serviceReport()'):s.index('    const auto progress=report.service',s.index('static void serviceReport()'))]
    report+='    if(report.service(ledger,sink)!=ReportProgress::Idle)++thermalVisits;\n}\n'
    u=(fw/'Ui.cpp').read_text();lcd=u[u.index('__attribute__((noinline)) void UIDisplay::renderEmergencyRow'):u.index('__attribute__((noinline)) void UIDisplay::renderNormalRow')]
    header=(fw/'ThermalEmergencyReport.h').read_text()
    p=(fw/'Printer.cpp').read_text();owner=p[p.index('void Printer::stopTerminalMotionLocked()'):p.index('void Printer::stopPrint()')]
    with tempfile.TemporaryDirectory(prefix='cu062-output-') as tmp:
        d=Path(tmp)
        for name,source in (('owner.inc',owner),('ThermalEmergencyReport.h',header),('report-prefix.inc',report),('lcd.inc',lcd)):
            (d/name).write_text(source)
        exe=d/'out'
        def build(cols):
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O1','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',f'-DUI_COLS={cols}','-I',str(d),'-I',str(fw),str(tests/'cu062-output-terminal.cpp'),'-o',str(exe)],check=True)
        cases=0
        for cols in (16,20):
            build(cols)
            for cause in range(5):
                for printing in (0,1):
                    for promotion in (0,1,5):
                        r=subprocess.run([str(exe),str(cause),str(printing),str(promotion)],capture_output=True,text=True,timeout=10,cwd=d)
                        assert r.returncode==0,(cols,cause,printing,promotion,r.stdout,r.stderr)
                        cases+=1
        print(f'Actual cut/report/cancellation: {cases} LCD16/20, Idle/Printing and promotion cases PASS; TX backpressure, host pair once before diagnosis, no thermal evidence invented')
        for name,path,source,a,b,selection in [
            ('wrong-serial-label','report-prefix.inc',report,'DIAGNOSTIC STORAGE FAULT','COMMUNICATION LOST','0'),
            ('wrong-lcd-label','lcd.inc',lcd,'STORAGE FAULT','MOTION FAULT','0'),
            ('wrong-motion-hint','lcd.inc',lcd,'PSTR("CHECK MOTION")','PSTR("CHECK SERIAL")','2'),
            ('wrong-heat-wait-label','report-prefix.inc',report,'HEAT WAIT FAILED','MOTION FAULT','4'),
            ('wrong-heat-wait-hint','lcd.inc',lcd,'CHECK HEATING','CHECK MOTION','4'),
            ('lost-backpressure','report-prefix.inc',report,'if(line.finish()&&sink.tryWriteSpan(line.data(),line.size()))++cursor;','if(line.finish()) { sink.tryWriteSpan(line.data(),line.size()); ++cursor; }','4'),
            ('missing-host-cancellation','report-prefix.inc',report,'if(cancellation.service(true,sink)!=ReportProgress::Idle)return;','if(false && cancellation.service(true,sink)!=ReportProgress::Idle)return;','4'),
            ('wrong-host-cancel-code','ThermalEmergencyReport.h',header,'// action:cancel','// action:resume','4'),
            ('lost-cancellation-backpressure','ThermalEmergencyReport.h',header,
             'if(!sink.tryWriteSpan(line.data(),line.size()))return ReportProgress::Blocked;\n        ++cursor_;',
             '++cursor_;\n        if(!sink.tryWriteSpan(line.data(),line.size()))return ReportProgress::Blocked;','4'),
        ]:
            (d/path).write_text(replace_once(source,a,b));build(16);r=subprocess.run([str(exe),selection],capture_output=True,text=True,timeout=10);assert r.returncode!=0 and 'Assertion' in r.stderr,(r.returncode,r.stdout,r.stderr);print('negative rejected:',name,r.stderr.strip().splitlines()[-1]);(d/path).write_text(source)
if __name__=='__main__':run();output()
