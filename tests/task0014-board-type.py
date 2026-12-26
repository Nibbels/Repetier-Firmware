#!/usr/bin/env python3
"""Actual-source board detection: address-only, bounded result, startup hard-stop.

Historical type-word read/write traces intentionally retired by owner decision
08.12.2026 (CU-059). Model register events; never claim physical bus proof.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

FW=Path(__file__).resolve().parents[1]/"Repetier"
TEST=Path(__file__).with_name("cu059-board-probe.cpp")

def section(s,a,b):
    i=s.index(a)
    return s[i:s.index(b,i+len(a))]

def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

rf=(FW/"RF.cpp").read_text()
board=section(rf,"bool hardwareTypeMatches()","} // hardwareTypeMatches")+"}\n"
twi=(FW/"TwiTransfer.cpp").read_text()
external=(FW/"ExternalEeprom.cpp").read_text()
startup=section((FW/"Printer.cpp").read_text(),"void Printer::setup()","    // Endstop inputs and pull-ups.")+"}\n"
# Test-only escape from the real hard-stop loop; no alteration to admission.
startup=replace(startup,"while (1) {\n        }","throw StartupHalted{};")
with TemporaryDirectory(prefix="cu059-board-") as directory:
    tmp=Path(directory)
    (tmp/"twi.inc").write_text(twi[twi.index("namespace {"):])
    ext=tmp/"external.cpp"
    ext.write_text('#include "TwiTransfer.h"\n#include "ExternalEeprom.h"\n#include "Eeprom.h"\n'
                   'namespace HAL { uint32_t timeInMilliseconds(); }\n'
                   +external[external.index("namespace ExternalEeprom {"):])
    cases=[(name,model,board,False) for name,model in
           (("RF1000",1),("RF2000",2),("RF2000v2",3),("X44",2))]
    cases.extend([
        ("no-common-chip-witness",1,replace(board,"&& ExternalEeprom::probe(I2C_ADDRESS_EXTERNAL_EEPROM)==ExternalEeprom::Result::Ok",""),True),
        ("fault-means-absence",1,replace(board,"identity==ExternalEeprom::Result::AddressNack","identity!=ExternalEeprom::Result::Ok"),True),
        ("ignore-family",2,replace(board,"return identity==ExternalEeprom::Result::Ok;","return true;"),True),
        ("data-byte-in-board-probe",2,replace(board,"    const auto identity=","    uint8_t byte=0;\n    ExternalEeprom::readBlock(I2C_ADDRESS_TYPE_EEPROM,0,&byte,1);\n    const auto identity="),True)])
    pin="Gpio::Pin<X_ENABLE_PIN>::"
    off=pin+"write(!X_ENABLE_ON);"
    drive=pin+"setOutput();"
    mutations={
        "asserted-at-startup":replace(startup,off,pin+"write(X_ENABLE_ON);"),
        "drive-before-latch":replace(startup,off+"\n    "+drive,drive+"\n    "+off),
    }
    cases.extend((name,2,board,True) for name in mutations)
    for name,model,body,negative in cases:
        (tmp/"startup.inc").write_text(mutations.get(name,startup))
        (tmp/"board.inc").write_text(body)
        exe=tmp/"probe"
        subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O1","-Wall","-Wextra","-Werror",
                        "-fsanitize=undefined","-fno-sanitize-recover=all",f"-DMOTHERBOARD={model}",
                        "-I"+str(tmp),"-I"+str(FW),str(TEST),str(ext),"-o",str(exe)],check=True)
        res=subprocess.run([str(exe)],cwd=tmp,capture_output=True,text=True,timeout=10)
        if negative:
            assert res.returncode and "Assertion" in res.stderr,res
            print(name,"negative control rejected",flush=True)
        else:
            assert res.returncode==0,(res.stdout,res.stderr)
            print(name,res.stdout.strip(),flush=True)
