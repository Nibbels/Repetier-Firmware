#!/usr/bin/env python3
"""Pinned historical CU-056 actual-source boundary witness and proposed-domain comparison.
Not a production patch, a heater/PID simulation or an AVR/physical qualification.
"""
import argparse
import hashlib
from pathlib import Path
import re
import resource
import subprocess
import tempfile

BASE = 'c216a57312844e43f58b002541efef50d2403181'
HERE = Path(__file__).resolve().parent
BLOBS = {
    'Configuration.h': 'ab16314827dc677ddc5234da7f98536866eda6b3',
    'RFx000Defaults.h': '6f1f86b448d0e61232e37b327ebb6813fc22cd0f',
    'Extruder.h': '99964105da71738345471e34d2c5e42058ad0b3b',
    'Extruder.cpp': '56ac44c3a82b6151a01d58862323b55068cd72cc',
    'TemperatureControl.cpp': 'fb2ffd838e0028219bebaccb5f8227fd8db9f5e7',
    'PreheatProfiles.h': '6023b32988622b493aa8676c5fdd85773d57a374',
    'PreheatProfiles.cpp': '5f9679815fba325cffa013f254a2a5f92c275fc9',
    'UiSettings.cpp': '1f3beaca65524783ee60d52b803663df8a956764',
    'BedTemperatureLimit.h': '797aceda560c9659272f80fc209b6a06fc9e275c',
    'GCodeThermal.cpp': '87b625f2872723dc9d4729b972ce012f1b128722',
}
# start inclusive, end exclusive, except ui.inc includes its closing anchor.
EXTRACTS = {
    'profiles.inc': ('Configuration.h','struct HotendProfile {','// ##########################################################################################','95fedfec05774177c14856446ca743e62bde9cf28771044a18c8a6de571769e4'),
    'limits.inc': ('Extruder.h','    uint16_t effectiveCutoffC() const','    // Foreground settings owner only.','a914975c0a2b6f1c3d756690fa82234aaf9e78942a1a0925643218f7c09651d0'),
    'preheat.inc': ('PreheatProfiles.cpp','bool PreheatProfiles::readStored(',None,'deb1240850339e083bc585b1710ed0c6b2c90cf1e396668ab40b3b001fecc064'),
    'setter.inc': ('Extruder.cpp','void Extruder::setTemperatureForExtruder(','void Extruder::setHeatedBedTemperature(','f819d1664a632c012acbc20e6e79f9c1aaa4977309ba559b7f30697975273731'),
    'target.inc': ('TemperatureControl.cpp','void TemperatureController::clearTargetTemperature()','// A fresh conversion is necessary','9f1abb636697350c1f57d6bb6025e4c7d125677681fe4b86a052fdf926c19b46'),
    'tune.inc': ('TemperatureControl.cpp','__attribute__((noinline)) void TemperatureController::autotunePIDPrepared(','    // No other heater may perturb','088d81b8ba990c325c19db5ed8e6535145a9f440d663bb0c33ea6d5ee7c6a5e0'),
    'absolute.inc': ('TemperatureControl.cpp','static bool checkAbsoluteCutoff(','void latchSystemFault(','c57aefbf9e4cec1eec5fa4d0917cdc9744e2f2d53dbe986ed7288e66751fc3e5'),
    'guard.inc': ('TemperatureControl.cpp','        if(!(act->targetTemperatureC>=0','        const bool heatingRequested','9a842e86603a3bb358bb270e232c944b4d91291562d4d658ee13d580590f589d'),
    'ui.inc': ('UiSettings.cpp','    case UI_ACTION_HEATED_BED_TEMP:','        break;\n    }','3243d48d37964e1863f2603c3261c08533a7a3dc12de342ee969d49026fd7513'),
    'BedTemperatureLimit.h': ('BedTemperatureLimit.h',None,None,'0c72feda68b3690efc89a4b73aa875502336fdb8d435160cb3340a8015257647'),
    'PreheatProfiles.h': ('PreheatProfiles.h',None,None,'45773a2b0bd426c99cf3a4f601442d17d1fec7fe5806d56af135b7db10b1871f'),
    'gcode.inc': ('GCodeThermal.cpp','static bool hotendToolAvailable(','void reportTemperature(','7e6cfaa3c602fdfe1d799502cbf34d63a85eb409f342d0e594d5bdd12cfa7bca'),
    'wait-gcode.inc': ('GCodeThermal.cpp','void waitForHotendWithParameters(','void waitForTemperatures(','a94878b26534efb692cd68b49c95ca7483dea2fa62c9e2bf7a62df42196f25e5'),
    'valid-sample.inc': ('TemperatureControl.cpp','static bool validTemperatureSample(','static void stopAllHeaters(','e423d2e446c3b8ed02458fedbe615af7ae70e7c3cf88a047666bda2f91f67213'),
}
CONFIG_RE = re.compile(rb'^#define (PREHEAT_[AB]_(?:BED|HOTEND)_C|UI_SET_(?:MIN_HEATED_BED_TEMP|MIN_EXTRUDER_TEMP|MAX_EXTRUDER_TEMP)|MAX_ROOM_TEMPERATURE|MIN_DEFECT_TEMPERATURE|MAX_DEFECT_TEMPERATURE)\b')
CONFIG_SHA256 = 'c522a92c75139402b376c04f7576f8f5256a4ff6da0f17463f1b807dadb9dd2f'


def inputs(extracts):
    cache = {}
    def raw(path):
        if path not in cache:
            data = subprocess.check_output(['git','show',f'{BASE}:Repetier/{path}'],cwd=HERE)
            assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==BLOBS[path],path
            cache[path]=data
        return cache[path]
    result={}
    for name,(path,start,end,expected) in EXTRACTS.items():
        if extracts:
            data=(extracts/name).read_bytes()
        else:
            source=raw(path)
            a=source.index(start.encode()) if start else 0
            b=source.index(end.encode(),a) if end else len(source)
            if name=='ui.inc': b+=len(end)
            data=source[a:b].rstrip()+b'\n'
        assert hashlib.sha256(data).hexdigest()==expected,name
        result[name]=data.decode()
    config=(extracts/'config.inc').read_bytes() if extracts else b'\n'.join(line for path in ('Configuration.h','RFx000Defaults.h') for line in raw(path).splitlines() if CONFIG_RE.match(line))+b'\n'
    assert hashlib.sha256(config).hexdigest()==CONFIG_SHA256,'config.inc'
    result['config.inc']=config.decode()
    return result


def proposal(base,omit=None):
    files=dict(base)
    def edit(name,old,new):
        assert files[name].count(old)==1,(name,old)
        files[name]=files[name].replace(old,new)
    if omit!='live':
        edit('limits.inc','if(pwmIndex!=NUM_EXTRUDER) return heaterCutoffC;','if(pwmIndex!=NUM_EXTRUDER) return HotendLimitProposal::targetMaximum(heaterCutoffC);')
    if omit!='setter':
        edit('setter.inc','    if (temperatureInCelsius > tc->heaterCutoffC)\n        temperatureInCelsius = tc->heaterCutoffC;','    const uint16_t maximum = tc->maximumTargetC();\n    if (temperatureInCelsius > maximum)\n        temperatureInCelsius = maximum;')
    if omit!='panel':
        edit('ui.inc','bed ? int(controller.maximumTargetC())\n                                : RMath::min(int(controller.maximumTargetC()), UI_SET_MAX_EXTRUDER_TEMP)','int(controller.maximumTargetC())')
    if omit!='stored':
        edit('PreheatProfiles.h','UI_SET_MAX_EXTRUDER_TEMP','sharedHotendMaximumC')
    if omit!='adjust':
        edit('preheat.inc','UI_SET_MAX_EXTRUDER_TEMP','sharedHotendMaximumC')
    if omit!='tune':
        edit('tune.inc','(bed && temp > maximumTargetC())','temp > maximumTargetC()')
    return files


def run(files,candidate,n,a,b,cxx,expect_pass=True):
    with tempfile.TemporaryDirectory(prefix='cu056-') as name:
        work=Path(name)
        for path,content in files.items(): (work/path).write_text(content)
        exe=work/'witness'
        subprocess.run([cxx,'-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(work),f'-DCANDIDATE={candidate}',f'-DNUM_EXTRUDER={n}',f'-DCUT0={a}',f'-DCUT1={b}',str(HERE/'witness.cpp'),'-o',str(exe)],check=True)
        p=subprocess.run([str(exe)],capture_output=True,text=True)
        if expect_pass:
            assert p.returncode==0,p.stderr
            print(p.stdout.strip(),flush=True)
        else:
            assert p.returncode!=0 and 'Assertion' in p.stderr,p
            print('Negative control caught:',p.stderr.strip(),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extracts',type=Path)
    parser.add_argument('--cxx',default='g++')
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    base=inputs(args.extracts)
    print(f'Verified {len(base)} pinned fragments/headers',flush=True)
    for candidate in (0,1):
        f=proposal(base) if candidate else base
        for n,a,b in ((1,275,275),(2,275,275),(2,245,275),(2,290,275)):
            run(f,candidate,n,a,b,args.cxx)
    for omit in ('live','setter','panel','stored','adjust','tune'):
        print('Omitted proposal change:',omit,flush=True)
        run(proposal(base,omit),1,2,245 if omit in ('stored','adjust') else 290,275,args.cxx,False)


if __name__=='__main__':main()
