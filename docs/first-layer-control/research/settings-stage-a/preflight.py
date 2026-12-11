#!/usr/bin/env python3
"""Compile actual Stage A review-diff fragments in a private copy only.

Usage: preflight.py BASE_CHECKOUT RESEARCH_CHECKOUT
The two checkouts can differ. The exact manifest preimages and historical
fixture blobs are required. No AVR build or production qualification here.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
FIXTURES = {
    'task0043-m3909-selection.cpp': 'c4ad8a39e62c57185c4060c35fc9a0530c67722e',
    'task0043-cmp-selection.cpp': '9dbdbe3739ba92f40fb0ed2a6841f0069f6812d6',
}
PATCH_BLOB = '0df635095a58c042f036a1ff81036aaf2b79f914'


def blob(path):
    return subprocess.check_output(['git', 'hash-object', str(path)], text=True).strip()


def replace(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new, 1)


def section(s, first, last):
    i = s.index(first)
    return s[i:s.index(last, i)]


def extract(fw, out):
    def read(name):
        return (fw / name).read_text()
    printer, home = read('Printer.cpp'), read('Homing.cpp')
    fragments = {
        'command.inc': section(read('GCodeMotion.cpp'), 'void setSenseOffsetParameters(', '\nvoid setDigitFlowParameters('),
        'admission.inc': section(printer, 'void Printer::admitPrintMotion()', '\nbool Printer::needsCMPwait('),
        'home-wrapper.inc': home[home.index('void Printer::homeAxesAndEnableCompensation('):],
        'completion.inc': section(read('PrintJob.cpp'), 'void PrintJob::runCompletion(', '\nnamespace {'),
        'stop.inc': section(printer, 'void Printer::stopPrint()', '\nvoid Printer::finishPrintStop()'),
        'idle.inc': replace(read('IdleStatus.cpp'), '#include "HAL.h"\n', ''),
        'standby.inc': section(read('RF.cpp'), '    if (!Printer::pause.isPaused() && !Printer::startLine.active()) {', '\n\n    /**\n     * Check if the Printer should turn off'),
        'actions.inc': section(read('UiActions.cpp'), 'void UIDisplay::senseOffsetUpAction()', '\nvoid UIDisplay::zOffsetPlusAction()'),
        'persist.inc': section(read('EepromZoneRuntime.cpp'), 'void EEPROM::storeSenseOffsetSettings(', '\nbool EEPROM::storePressureLimits('),
        'disable.inc': replace(section(read('Printer.h'), '    static inline void disableCMPnow() {', '    static void disableCMPnow(bool wait);'), '    static inline void disableCMPnow() {', 'void Printer::disableCMPnow() {'),
        'enable.inc': section(printer, 'void Printer::enableCMPnow(', '\nvoid Printer::admitPrintMotion('),
        'home.inc': section(home, '        // Homing ausschalten und zCMP (...) auch.', '\n        //1. Schnelles Fahren'),
        'service.inc': section(read('PressureFeatures.cpp'), 'static void serviceSenseOffset(', '\nvoid handleStrainGaugeFeatures('),
        'decoder.inc': section(read('EepromZoneLive.cpp').split('bool LiveSettings::applyBlock(', 1)[1], '    case SenseOffset: {', '    case Pressure: {'),
    }
    fragments['load.inc'] = section(read('EepromZoneRuntime.cpp'), 'bool loadFull(bool reset,bool startup) {', '\nbool readBlockChecked(')
    fragments['format.inc'] = section(read('UiFormatting.cpp'), "            if (c2 == 'M') // %sM", "            if (c2 == '1') // %s1")
    for name, content in fragments.items():
        (out / name).write_text(content)


def selection_fixture(s):
    # Stage A has deliberately no automatic setter. Use an ordinary explicit
    # selection for the independent lifetime oracle. Keep B tests unchanged
    # in their original files, rather than weakening them in place.
    s = replace(s, '#include "SenseOffsetControl.h"', '#include "RMathBounds.h"\n#include "SenseOffsetControl.h"')
    s = replace(s, '#include "home.inc"', '#include "home-wrapper.inc"')
    s = replace(s, 'senseOffsetControl.resetSelection();{InterruptProtectedBlock lock;assert(!senseOffsetControl.finishPresetLocked(false,0));}', 'senseOffsetControl.resetSelection();')
    s = replace(s, 'static bool finish(){InterruptProtectedBlock lock;return senseOffsetControl.finishPresetLocked(true,1500);}\nstatic void autoPreset(){assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset()&&finish());}', 'static void manualPreset(){senseOffsetControl.setThresholdDigits(1500);}')
    s = s.replace('autoPreset();', 'manualPreset();')
    s = replace(s, 'p<11000', 'p<=11000')
    a = s.index('    // The recognition request')
    b = s.index('    for(unsigned gate=0;', a)
    s = s[:a] + s[b:]
    s = replace(s, 'live edit, persistent/failed default, explicit off, auto precedence, blocked admission', 'live edit, persistent/failed default, explicit off, blocked admission')
    return replace(s, 'int main(){domains();boundaries();settings();}', '''static void panelDomain(){
    unsigned n=0;
    for(int p=0;p<=11000;++p){
        const int step=p>=2000?250:p>=500?100:50;
        reset();command(p,90,true,true);ui.senseOffsetUpAction();
        eq(p==11000?0:(p+step>11000?11000:p+step),90);saved(1000,180);assert(!writes);
        reset();command(p,90,true,true);ui.senseOffsetDownAction();
        eq(p==0?11000:(p<step?0:p-step),90);saved(1000,180);assert(!writes);n+=2;
    }
    std::printf("Stage A actual panel range: %u exhaustive +/- cases PASS\\n",n);
}
int main(){domains();boundaries();settings();panelDomain();}''')


def cmp_fixture(s):
    # Omit only the B-specific preset-session actions/assertions in the
    # private copy. Actual phase, physical clearance and decoder oracles stay.
    for old, new in (
        ('static bool finish(){InterruptProtectedBlock lock;return senseOffsetControl.finishPresetLocked(true,1500);}\n', ''),
        ('assert(interruptsEnabled&&!beforeLock);{InterruptProtectedBlock lock;assert(!senseOffsetControl.finishPresetLocked(false,0));}', 'assert(interruptsEnabled&&!beforeLock);'),
        ('assert(!finish()&&!zMotion.compensationEnabled()&&!zMotion.correctionTarget());', 'assert(!zMotion.compensationEnabled()&&!zMotion.correctionTarget());'),
        ('reset();sample(9);assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());', 'reset();sample(9);'),
        ('assertPhysical(0);assert(!finish());eq(1000,180);', 'assertPhysical(0);eq(1000,180);'),
        ('assert(!finish());saved(p,s);', 'saved(p,s);'),
    ):
        s = replace(s, old, new)
    anchor = '        assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());\n'
    assert s.count(anchor) == 2
    return s.replace(anchor, '')


def main():
    base, research = (Path(arg).resolve() for arg in sys.argv[1:])
    manifest = json.loads((HERE / 'source-manifest.json').read_text())
    patch = HERE / 'proposal.diff'
    assert blob(patch) == PATCH_BLOB
    for f in manifest['files']:
        assert blob(base / f['path']) == f['baseBlob'], f['path']
    for name, expected in FIXTURES.items():
        assert blob(research / 'tests' / name) == expected, name
    with TemporaryDirectory(prefix='rfx0043-stage-a-') as tmp:
        root = Path(tmp)
        fw, out = root / 'Repetier', root / 'tests'
        shutil.copytree(base / 'Repetier', fw)
        out.mkdir()
        subprocess.run(['git', 'apply', '--check', str(patch)], cwd=root, check=True)
        subprocess.run(['git', 'apply', str(patch)], cwd=root, check=True)
        print('Stage A exact 13-source preimages and proposal.diff git apply PASS (private copy)', flush=True)
        extract(fw, out)
        for name, adapt in (('task0043-m3909-selection.cpp', selection_fixture), ('task0043-cmp-selection.cpp', cmp_fixture)):
            cpp = out / name
            cpp.write_text(adapt((research / 'tests' / name).read_text()))
            exe = cpp.with_suffix('')
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(out), '-I', str(fw), str(cpp), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)
        cpp = out / 'owner-edges.cpp'
        shutil.copyfile(HERE / 'owner-edges.cpp', cpp)
        exe = cpp.with_suffix('')
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(out), '-I', str(fw), str(cpp), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == '__main__':
    main()
