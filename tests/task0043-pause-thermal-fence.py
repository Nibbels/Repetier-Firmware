"""Actual pause admission/temperature target publication and observation owner.

Heater hardware, IRQ interleavings, numerical readiness and final admission
are supplied. No controller implementation or writer notification is injected.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def fragments(fw):
    def read(name):
        return (fw / name).read_text(encoding='utf-8')
    pause = read('PrintPause.cpp')
    request = section(pause, 'bool PrintPause::acceptsPauseRequest()', '\nvoid PrintPause::queueRequest(')
    thermal = read('TemperatureControl.cpp')
    # Both the observation invalidation and pause-restore notification come
    # from the actual writer, including passive clear and rejected targets.
    targets = section(thermal, 'void TemperatureController::clearTargetTemperatureState()', '} // setTargetTemperature') + '}\n'
    return {
        'pause.inc': request + section(pause, 'void PrintPause::cancelLocked()', '\nvoid PrintPause::serviceMotion(')
            + section(pause, 'void PrintPause::hotendTargetChanged(', '\nbool PrintPause::hasRestoreFailure()'),
        'pause-dispatch.inc': section(read('StepExecutor.cpp'), '        case QueueTask::Pause: {', '        default: {'),
        'controller.inc': section(read('Extruder.h'), 'constexpr int TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL', 'class ToolOffsets {'),
        'bed-limit.inc': section(thermal, 'BedTemperatureLimit TemperatureController::bedLimit_', '// Unconditional shutdown'),
        'target.inc': targets,
    }


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / 'Repetier'
    with TemporaryDirectory(prefix='rfx0043-pause-thermal-') as tmp:
        build = Path(tmp)
        for name, content in fragments(fw).items():
            (build / name).write_text(content, encoding='utf-8')
        for tools in (1, 2):
            exe = build / f'owners-{tools}'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(build), '-I', str(fw), f'-DNUM_EXTRUDER={tools}', str(tests / 'task0043-pause-thermal-fence.cpp'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == '__main__':
    main()
