#!/usr/bin/env python3
"""Independent CU062 joint explicit admission/settlement regression.
Actual outer scheduler, settings service, terminal binding and DMS/TWI;
motion and HeatWait faults retain distinct owners and an actual thermal ledger;
other media/hardware/IRQ boundaries simulated. No arbitrary ISR-race proof.
"""
from pathlib import Path
import argparse, hashlib, os, re, subprocess, tempfile

root=Path(__file__).resolve().parents[1]

def blob(b): return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def cut(s,a,b=None):
    assert s.count(a)==1,a
    i=s.index(a);return s[i:s.index(b,i) if b else len(s)]
def one(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
def function(s,a):
    assert s.count(a)==1,a
    i=s.index(a);return s[i:s.index('\n}\n',i)+3]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,default=root/'Repetier')
    a=ap.parse_args();fw=a.source.resolve()
    names=('Commands.cpp','EepromZoneAvr.cpp','Printer.cpp','Printer.h','PrintJob.h','ThermalEmergency.h','ThermalFaultCatalog.h','StrainGauge.cpp','StrainGauge.h','TwiTransfer.cpp','TwiTransfer.h','RMathBounds.h')
    s={}
    for n in names:
        raw=(fw/n).read_bytes();s[n]=raw.decode();print(n,blob(raw),flush=True)
    cmd=cut(s['Commands.cpp'],'static bool serviceTransportFailure() {','void MachineInactivity::WaitOwner::admit()')
    binding=cut(s['EepromZoneAvr.cpp'],'bool activeUnit() {')
    end=binding.index('\n}\n',binding.index('!history.logFailed())history.service(ledger);'))+3
    binding=binding[:end]
    settings=function(s['EepromZoneAvr.cpp'],'void AvrDevice::service() {')
    dms=function(cmd,'void Commands::serviceStrainGauge() {')
    # The actual selected common guard, not a model or test-local production substitute.
    pattern=r'if\s*\(\s*Printer::printJob\.emergencyLocked\(\)\s*\)\s*return\s*;'
    assert len(re.findall(pattern,dms))==1,'common terminal admission check required'
    without=re.sub(pattern,'/* deliberate missing central check */',dms,count=1)
    fragments={'commands.inc':cmd,'binding.inc':binding,'settings-service.inc':settings,'owner.inc':cut(s['Printer.cpp'],'void Printer::stopTerminalMotionLocked()','void Printer::stopPrint()'),'heating.inc':cut(s['Printer.h'],'    static bool heatingInhibited() {','\n#if NUM_EXTRUDER > 1'),'gauge.inc':cut(s['StrainGauge.cpp'],'namespace {'),'twi.inc':cut(s['TwiTransfer.cpp'],'namespace {')}
    with tempfile.TemporaryDirectory(prefix='cu062-caller-') as tmp:
        d=Path(tmp);exe=d/'test';(d/'caller.cpp').write_bytes((root/'tests/cu062-joint-caller.cpp').read_bytes())
        for n,v in fragments.items():(d/n).write_text(v)
        def build():
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O1','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(d),'-I',str(fw),str(d/'caller.cpp'),'-o',str(exe)],check=True)
        def run(label,selection='all',witness=None):
            q=subprocess.run([str(exe),selection],capture_output=True,text=True,timeout=10,cwd=d)
            if witness is None:
                assert q.returncode==0,(label,q.returncode,q.stdout,q.stderr)
                print(q.stdout,end='',flush=True)
            else:
                assert q.returncode!=0 and 'Assertion' in q.stderr and witness in q.stderr,(label,q.returncode,q.stdout,q.stderr)
                print('rejected runtime mutant:',label,witness,flush=True)
        build();run('actual')
        # Removing the common check must independently break both explicit admission sites.
        (d/'commands.inc').write_text(one(cmd,dms,without));build()
        run('missing shared terminal check at compensation','compensation','CU062 post-CMP admission')
        run('missing shared terminal check at conversionMode','mode','CU062 conversionMode admission')
        (d/'commands.inc').write_text(cmd)
        for label,n,old,new,witness in (
            ('missing settlement','commands.inc','Printer::strainGauge.settleTerminalTransfer();','(void)0;','g.phase_==P::Off'),
            ('missing late admission gate','binding.inc','if(Printer::printJob.emergencyLocked()&&!terminalSettled)return;','(void)terminalSettled;','mediaStarts==0'),
            ('foreign owner cancel','twi.inc','if (busy()) resetBus();','if (active_) active_->resetBus();','mediaTransfer.busy()'),
        ):
            (d/n).write_text(one(fragments[n],old,new));build();run(label,witness=witness);(d/n).write_text(fragments[n])
    print('CU062 actual-source explicit admissions and settlement PASS; five runtime negative controls')
if __name__=='__main__':main()
