"""Actual pause admission/temperature target publication, private context fence.

Reuse the tested one-byte preset fence, not a second selection owner. Heater
hardware, IRQ interleavings, numerical readiness and final admission supplied.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def fragments(tests, fw):
    shared = runpy.run_path(str(tests / 'task0043-preset-writers.py'))
    replace, section = shared['replace'], shared['section']
    def read(name):
        return (fw / name).read_text(encoding='utf-8')
    header = shared['candidate'](read('SenseOffsetControl.h'))
    header = replace(header, '    bool beginPreset() {',
        '    void revokeContextLocked() { assert(!interruptsEnabled); revokePresetLocked(); }\n\n    bool beginPreset() {')
    pause = read('PrintPause.cpp')
    request = section(pause, 'bool PrintPause::acceptsPauseRequest()', '\nvoid PrintPause::queueRequest(')
    request = replace(request, '    pauseSinceSenseSample_ = true;',
        '    Printer::senseOffsetControl.revokeContextLocked();\n    pauseSinceSenseSample_ = true;')
    thermal = read('TemperatureControl.cpp')
    targets = section(thermal, 'void TemperatureController::clearTargetTemperature()', '} // setTargetTemperature') + '}\n'
    for old, new in (
        ('    targetTemperatureC = 0;', '    noteTargetChange(targetTemperatureC, 0);\n    targetTemperatureC = 0;'),
        ('        targetTemperatureC = target;', '        noteTargetChange(targetTemperatureC, target);\n        targetTemperatureC = target;'),
    ):
        targets = replace(targets, old, new)
    targets = replace(targets, '    if (target < targetTemperatureC)\n        HAL::setHeaterDuty(pwmIndex, 0);\n    targetTemperatureC = target;',
        '    if (target < targetTemperatureC)\n        HAL::setHeaterDuty(pwmIndex, 0);\n    noteTargetChange(targetTemperatureC, target);\n    targetTemperatureC = target;')
    return {
        'SenseOffsetControl.h': header,
        'pause.inc': request + section(pause, 'void PrintPause::cancelLocked()', '\nvoid PrintPause::serviceMotion(')
            + section(pause, 'PrintPause::SenseOffsetSample PrintPause::beginSenseOffsetSample()', '\nvoid PrintPause::waitUntilSettled('),
        'pause-dispatch.inc': section(read('StepExecutor.cpp'), '        case QueueTask::Pause: {', '        case QueueTask::EnableSenseOffset:'),
        'controller.inc': section(read('Extruder.h'), 'constexpr int TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL', 'class ToolOffsets {'),
        'bed-limit.inc': section(thermal, 'BedTemperatureLimit TemperatureController::bedLimit_', '// Unconditional shutdown'),
        'target.inc': targets,
    }


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / 'Repetier'
    with TemporaryDirectory(prefix='rfx0043-pause-thermal-') as tmp:
        build = Path(tmp)
        for name, content in fragments(tests, fw).items():
            (build / name).write_text(content, encoding='utf-8')
        for tools in (1, 2):
            exe = build / f'owners-{tools}'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(build), '-I', str(fw), f'-DNUM_EXTRUDER={tools}', str(tests / 'task0043-pause-thermal-fence.cpp'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == '__main__':
    main()
