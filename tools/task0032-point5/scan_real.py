"""Local supplement using the linked source's CPUDivU2 body and a separate oracle.
Pass the host fixture root containing the extended task0034-guarded-drive.cpp.
"""
from pathlib import Path
import tempfile
import shutil
import sys
import subprocess

source = Path(sys.argv[1])
with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    shutil.copytree(source/'Repetier',root/'Repetier')
    (root/'tests').mkdir()
    fixture = 'task0034-guarded-drive'
    shutil.copyfile(source/'tests'/(fixture+'.py'),root/'tests'/(fixture+'.py'))
    test = (source/'tests'/(fixture+'.cpp')).read_text()
    actual = (root/'Repetier/HAL.cpp').read_text()
    actual = actual[actual.index('int32_t HAL::CPUDivU2('):actual.index('} // CPUDivU2')+1]
    actual = actual.replace('int32_t HAL::CPUDivU2(', 'int32_t actualPeriod(')
    insertion = '    if(v<512) return 16000000UL/v;'
    assert test.count(insertion)==1 and test.count('expectedScanPeriod = HAL::CPUDivU2(expectedScanRate);')==1
    test = test.replace('uint32_t CPUDivU2(uint16_t v) {',
        '#define F_CPU 16000000UL\n'+actual+'\n#undef F_CPU\nuint32_t CPUDivU2(uint16_t v) {')
    test = test.replace(insertion, '    return actualPeriod(v);\n}\nuint32_t independentPeriod(uint16_t v) {\n'+insertion)
    test = test.replace('expectedScanPeriod = HAL::CPUDivU2(expectedScanRate);','expectedScanPeriod = HAL::independentPeriod(expectedScanRate);')
    (root/'tests'/(fixture+'.cpp')).write_text(test)
    subprocess.run([sys.executable,'-B',root/'tests'/(fixture+'.py')],check=True)
