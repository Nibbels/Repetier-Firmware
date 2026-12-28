"""X44 #2995, Z calibration and queue wait. No printer connection or writes.

Run with 2995.zip and optionally a text file with ONE raw M205 response.
Requires c++ and the checked #2995 archive. The report is conditional on
successful settings load and unchanged calibration through the print.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import pack, unpack, unpack_from
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import solo_m400_timing as build


def f32(n):
    return unpack('<f',pack('<f',n))[0]


def report4(value):
    """Communication.cpp and DecimalDigits.h with AVR binary32 rounding."""
    rounding = 0.5
    for _ in range(4):
        rounding = f32(rounding*f32(0.1))
    number = f32(f32(value)+rounding)
    whole = int(number)
    rest = f32(number-whole)
    result = str(whole)+'.'
    for _ in range(4):
        rest = f32(rest*10)
        digit = int(rest)
        result += str(digit)
        rest = f32(rest-digit)
    return result


def classify(text):
    """Fail closed on missing, duplicate, malformed or ambiguous data."""
    fields = [line for line in text.splitlines()
              if re.search(r'(?:EPR:\d+\s+2088\b|Z \[steps/mm\])',line)]
    if len(fields)!=1:
        return None,False
    m = re.fullmatch(r'EPR:3 2088 ([1-9][0-9]{0,4})\.([0-9]{4}) Z \[steps/mm\]',fields[0])
    if not m:
        return None,False
    value = int(m[1])*10000+int(m[2])
    return m[1]+'.'+m[2], 600001 <= value <= 504123046


def linked(code, listing):
    # The six direct callers include two inlined boot-time owners.
    instructions = {}
    for line in listing.splitlines():
        m = re.match(r'^\s*([0-9a-f]+):\t[^\t]+\t(\w+)\t0x([0-9a-fA-F]+)\b',line)
        if m:
            instructions[int(m[1],16)] = m[2],int(m[3],16)
    def calls(dest):
        return {p for p,(op,n) in instructions.items() if op in ('jmp','call') and n==dest}
    assert calls(0x27190) == {0xb796,0x1a9f2,0x1adfe,0x1e0f8,0x360e6,0x362ee}
    assert calls(0x34fe0) == {0x12a72,0x13468}
    assert calls(0x1ad4c) == {0x12a8e,0x132d8}
    watched = {0x484,0x485,*range(0x491,0x495)}
    assert {(p,n) for p,(op,n) in instructions.items() if op=='sts' and n in watched} == {
        (0x272a4,0x485),(0x272a8,0x484),*((0x35098+4*i,0x491+i) for i in range(4))}
    # Decode field 0x0828 into axisStepsPerMM_[2]. Load r4..7, keep
    # these call-preserved registers through the travel multiplications.
    assert code[0x3508c:0x350a8].hex() == '68e278e0ce0107960e94dd2b60939104709392048093930490939404'
    assert code[0x27232:0x272ae].hex() == (
        '4090910450909204609093047090940420911208309113084091140850911508'
        'c301b2010f943cdd0f9415df4b015c0126e636e646ea5fe3c301b2010f943cdd'
        '0f941cdf6b01c301b2010f941cdf76956795769567958fb7f89480927e049092'
        '7f04a0928004b0928104d0928304c092820470938504609384048fbf')
    # __fp_splitA and __fixunssfsi. For normal positive x in [1,65536)
    # the hidden mantissa bit is restored, sign T is clear and r27=e-23.
    assert code[0x3bbb8:0x3bbc8].hex() == '880f97fb991f61f09f3f79f087950895'
    assert code[0x3be38:0x3be96].hex() == (
        '0f94dcdd88f09f5798f0b92f9927b751b0f0e1f0660f771f881f991f1af0ba95'
        'c9f714c0b13091f00f94f6ddb1e008950d94f6dd672f782f8827b85f39f0b93f'
        'ccf3869577956795b395d9f73ef490958095709561957f4f8f4f9f4f0895')
    for e in range(16):
        # 3be6c drops full bytes, 3be7a shifts the residual bits.
        shift = 0
        count = e-23
        while count < -7:
            shift += 8
            count += 8
        assert -7 <= count <= 0 and shift-count == 23-e
    # The two extra LSR/ROR pairs act on the complete quotient.
    assert all(((i>>2)>=15) == (i>=60) for i in range(65536))


def sources(files):
    def where(term):
        return {name:x.count(term) for name,x in files.items() if term in x}
    assert where('queueWaitSteps_') == {'ZMotion.cpp':2,'ZMotion.h':2}
    assert where('setZStepsPerMm(') == {'Printer.h':1,'EepromZoneLive.cpp':1}
    assert where('updateDerivedParameter(') == {
        'EepromZoneLive.cpp':1,'EepromZoneRuntime.cpp':1,'GCodeMotion.cpp':1,
        'Printer.cpp':2,'Printer.h':2,'RF.cpp':1,'UiSettings.cpp':1}
    assert where('F_ZAXIS_STEPS_PER_MM') == {
        'EepromZoneDefaults.h':1,'EepromZoneFieldDefinitions.h':1,'EepromZoneHostFields.h':1,
        'EepromZoneLive.cpp':1,'EepromZoneValidation.h':1}
    writes = re.findall(r'axisStepsPerMM_\[(\w+)\]\s*=(?!=)','\n'.join(files.values()))
    assert sorted(writes)==['4','E_AXIS','X_AXIS','Y_AXIS','Z_AXIS']
    def ordered(name,*terms):
        tail = files[name]
        for term in terms:
            assert term in tail,(name,term)
            tail = tail.split(term,1)[1]
    ordered('ZMotion.cpp','waitSteps = uint16_t(stepsPerMm) >> 2;',
            'InterruptProtectedBlock lock;', 'queueWaitSteps_ = waitSteps;')
    ordered('EepromZoneLive.cpp','if(!validBlock(id,data,n))return false;', 'case Geometry:',
            'Printer::setZStepsPerMm(d.f32(Field::F_ZAXIS_STEPS_PER_MM));',
            'void LiveSettings::finishMotion()', 'Printer::updateDerivedParameter();')
    ordered('EepromZoneRuntime.cpp','bool idle()', '!Printer::printJob.isBusy()',
            '!PrintLine::hasLines()', '!PrintLine::directMoveActive()', '!Printer::needsCMPwait()',
            'bool loadFull(', 'if(!startup && (!idle() || !heatersOff()))', 's.restore(',
            'live.applyBlock(', 's.load(', 'live.finishMotion()', 'id>=Geometry && id<=ECalibration',
            'Com::printFloat(d.f32(f),digits);', 'bool EEPROM::update(',
            'if(!idle() || !heatersOff())return false;', 'if(id==Geometry && !invalidateMeshes())',
            'if(!live.applyBlock(', 'if(motionBlock(id))live.finishMotion();',
            'group!=MicrostepGroup::XY && group!=MicrostepGroup::E')
    ordered('EepromZoneHostFields.h','F_ZAXIS_STEPS_PER_MM), Com::tEPRZStepsPerMM, 4, true)')
    ordered('Communication.cpp','Com::tEPR3, "EPR:3 "', 'Com::tEPRZStepsPerMM, "Z [steps/mm]"',
            'float rounding = 0.5;', 'rounding *= 0.1;', 'number += rounding;',
            'print(DecimalDigits::nextFractionDigit(remainder));')
    ordered('DecimalDigits.h','remainder *= 10.0;', 'static_cast<uint8_t>(remainder)', 'remainder -= digit;')
    ordered('GCodeCommands.cpp','case 205:', 'return reportEeprom();',
            'case 206: return setEepromValue(com);','case 502: return restoreConfigurationDefaults();')
    ordered('GCodeSystem.cpp','EEPROM::writeSettings();','EEPROM::update(com);',
            'EEPROM::restoreEEPROMSettingsFromConfiguration()')


# Exercise the real Geometry validator, field whitelist, host edit, cold
# load and factory reset, with only the EEPROM transport replaced by RAM.
REPLAY = r'''
#include <cassert>
#include <cstdio>
#include <array>
#include <cstdint>
#include <initializer_list>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "ScanSettings.h"
#include "CalibrationScan.h"
#include "CaseFan.h"
#include "Eeprom.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneStorage.h"
#include "EepromZoneHostAccess.h"
#include "EepromZoneValidation.h"
#include "EepromZoneSession.h"
using namespace EepromZones;

struct Memory {
    std::array<uint8_t,4096> bytes;
    Memory() { bytes.fill(0xff); }
    bool foreground() const { return true; }
    bool ready() const { return true; }
    uint32_t now() const { return 0; }
    void service() {}
    uint8_t readReady(uint16_t pos) { return bytes.at(pos); }
    void updateReady(uint16_t pos,uint8_t v) { bytes.at(pos)=v; }
};

int main() {
    const Field z = Field::F_ZAXIS_STEPS_PER_MM;
    assert(address(z)==2088 && hostAccess(2088,3)==HostAccess::Writable);
    assert(ZAXIS_STEPS_PER_MM==1280.0f && Z_ENDSTOP_DRIVE_OVER==1.3f);
    assert(ACCELERATION_MIN_Z==5 && ACCELERATION_MAX_Z==100);
    Memory dev;
    bool busy=false;
    Session<Memory> session(dev,busy,configuredProfile());
    FactoryDefaults defaults(ScanSettings::defaultLiftMm,ZOffsetScanPoint::defaultIndex);
    Inspection state;
    auto read=[&](){
        uint8_t data[MaxPayload];
        uint32_t alerts=AllAlerts;
        assert(session.read(Geometry,data,length(Geometry),alerts)==Result::Ok);
        assert(validBlock(Geometry,data,length(Geometry)));
        BlockDecoder d(Geometry,data,length(Geometry));
        float value=d.f32(z);
        assert(d.good());
        return value;
    };
    assert(session.restore(defaults,state)==Result::Ok && read()==1280);
    float live=read();
    auto idle=[](uint8_t id,uint32_t,const Patch*,uint8_t,float){return id==Geometry;};
    auto publish=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t,const Patch*,uint8_t){
        assert(id==Geometry && validBlock(id,data,n));
        BlockDecoder d(id,data,n);
        live=d.f32(z);
        return d.good();
    };
    const float minimum=12.4f, below=nextafterf(60.0f,0.0f);
    for(float x:{0.0f,2.0f,nextafterf(minimum,0.0f),65536.0f,65535.0f}) {
        assert(session.hostEdit(2088,3,0,x,idle,publish)==Result::Invalid);
        assert(read()==1280 && live==1280);
    }
    for(float x:{minimum,59.0f,below,60.0f,1280.0f}) {
        assert(session.hostEdit(2088,3,0,x,idle,publish)==Result::Ok);
        assert(live==x && read()==x && ((uint16_t(x)>>2)>=15)==(x>=60));
        assert(session.restore(defaults,state)==Result::Ok && read()==x);
    }
    assert(session.hostEdit(2088,3,0,59.0f,idle,publish)==Result::Ok);
    assert(session.restore(defaults,state,true)==Result::Ok && read()==1280);
}
'''


def replay(headers):
    with TemporaryDirectory(prefix='x44-zlimit-') as name:
        work = Path(name)
        for key,data in headers.items():
            assert Path(key).name == key
            (work/key).write_bytes(data)
        exe = work/'replay'
        subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror',
                        '-DMOTHERBOARD=DEVICE_TYPE_RF2000','-DNUM_EXTRUDER=1',
                        '-I',name,'-x','c++','-','-o',str(exe)],
                       input=REPLAY,text=True,check=True)
        subprocess.run([str(exe)],check=True)


def run(archive, report=None):
    if not __debug__:
        raise RuntimeError('Assertions required')
    assert sha256(Path(archive).read_bytes()).hexdigest() == build.ARCHIVE
    with ZipFile(archive) as z:
        prefix = 'RF2000-X44/build/sketch/'
        files = {p[len(prefix):]:z.read(p) for p in z.namelist()
                 if p.startswith(prefix) and p.endswith(('.cpp','.h'))}
        elf = z.read('RF2000-X44/build/Repetier.ino.elf')
        assert sha256(elf).hexdigest() == build.ELF
        assert unpack_from('<H',elf,247464+0x484-0x200)==(320,)
        assert unpack_from('<f',elf,247464+0x491-0x200)==(1280.0,)
        linked(elf[148:247464],z.read('RF2000-X44/disassembly.txt').decode())
    sources({k:v.decode() for k,v in files.items()})
    headers = {k:v for k,v in files.items() if k.endswith('.h')}
    assert len(headers)==148
    replay(headers)
    # The greatest binary32 less than 60 and 60 have the same M205
    # rendering. The first strictly larger four-place reading suffices.
    assert report4(60-2**-18) == report4(60) == '60.0000'
    maximum = 50412.3046875
    assert f32(maximum*f32(1.3)) < 65536 <= f32((maximum+2**-8)*f32(1.3))
    assert report4(maximum) == '50412.3046'
    reading,qualified = classify(Path(report).read_text() if report is not None else '')
    return dict(field=2088, defaultStepsPerMm=1280, defaultQueueWait=320, requiredStepsPerMm=60,
                acceptedCounterexample=59, m205=reading, m205SupportsZ15=qualified,
                allSettingsZ15=False, releaseProof=False)


if __name__ == '__main__':
    if len(sys.argv) not in (2,3):
        raise SystemExit(__doc__)
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
