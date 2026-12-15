#!/usr/bin/env python3
"""CU062 actual-source machine fault and host cancellation regressions.

Run each schedule in a fresh process (static stop/report cursors).
PATH uses callable foreground/IRQ paths from explicit warm states.
FORCED injects a caller or state, FORCED_TX freezes the UART consumer.
No source patching, reused binaries, linked timing or hardware inference.
"""
from pathlib import Path
import argparse
import hashlib
import os
import re
import subprocess
import tempfile

TESTS = Path(__file__).resolve().parent
FW = TESTS.parent / 'Repetier'
BASE = 'a94360eb8dba6958116c4516c1cb53ec85e8d73e'
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')


def body(name, begin, end=None):
    """Verbatim slice. A function ends at its own indentation, never a nested brace."""
    path = FW / name
    s = path.read_text()
    if s.count(begin) != 1:
        raise ValueError(f'{name}: expected one {begin!r}, found {s.count(begin)}')
    a = s.index(begin)
    line = s.count('\n', 0, a) + 1
    if end is None:
        indent = s[s.rfind('\n', 0, a) + 1:a]
        if indent.strip():
            raise ValueError(f'{name}: start at the function, not {begin!r}')
        b = s.index('\n' + indent + '}', a) + len(indent) + 2
    else:
        b = s.index(end, a) if end else len(s)
    return f'\n#line {line} "{name}"\n' + s[a:b] + '\n'


def generate(d):
    def put(key, *parts):
        (d / (key + '.inc')).write_text(''.join(parts))

    def printer(*names):
        return ''.join(body('Printer.h', x) for x in names)

    put('serial',
        body('UsbSerial.cpp', 'UsbSerial::Ring<UsbSerial::receiveBufferSize>', 'bool UsbSerial::tryWriteResendSpan'),
        body('UsbSerial.cpp', 'uint16_t UsbSerial::transmitRetired()'),
        body('UsbSerial.cpp', 'static inline void armTransmit(', 'void UsbSerial::flush()'),
        body('UsbSerial.cpp', 'inline void UsbSerial::receiveInterrupt()', 'ISR(USART0_RX_vect)'))
    put('hal-serial', body('HAL.h', 'static inline void serialWriteByte('))
    put('com', 'namespace Com {', body('Communication.h', 'static inline void println()'), '}',
        body('Communication.cpp', 'void Com::printErrorFLN(FSTRINGPARAM(text))',
             'void Com::printF(FSTRINGPARAM(text), int value)'))
    put('gates', printer('static bool movementUnlocked()', 'static void allowMovement()'),
        body('Printer.h', 'static void lockMovement() {', 'static INLINE uint8_t activeMenuModes()'),
        body('Printer.h', 'static bool isAnyTempsensorDefect()', '#if NUM_EXTRUDER > 1'),
        body('Printer.h', 'static bool zStepperEnabled()', '\n'),
        body('Printer.h', 'static INLINE uint8_t isAllSwitchedOff()', 'static INLINE uint8_t isUIErrorMessage()'),
        printer('static INLINE void stopDirectAxis(', 'static INLINE void resetDirectAxis('))
    put('shutdown', body('Printer.h', 'static INLINE void disableXStepper()', '    /** \\brief Enable stepper motor for x'),
        body('Printer.h', 'static INLINE bool areAllSteppersDisabled()', '    // Both causes are sticky'))
    put('queue', body('MoveQueue.h', 'class MoveQueue {', ''))
    put('direct-store', body('Motion.cpp', '    bool cancelled;', '    if (!cancelled) Printer::inactivity'))
    put('motion',
        body('MoveQueue.cpp','bool MoveQueue::storeRepeat()'),
        body('Motion.cpp','void PrintLine::publishWarmup()'),
        body('ZMotion.cpp', '#ifdef __AVR__\nComparePhaseClock', ''),
        body('StepExecutor.cpp', 'StepExecutor::StepClock StepExecutor::stepClocks', 'MotorWake motorWake;'),
        body('StepExecutor.cpp', 'static inline bool pendingNominalExtrusionLocked()', '/**'),
        body('StepExecutor.cpp', 'bool StepExecutor::queuedMotionMoving()', ''),
        body('Motion.cpp', 'PrintLine PrintLine::direct;', 'void PrintLine::setSegmentGeometry('),
        body('Motion.cpp', 'GuardedMoveResult PrintLine::runScanMove('),
        body('Motion.cpp', 'void PrintLine::stopDirectMove()'),
        'namespace Calibration {', body('ScanProbe.cpp', 'bool moveZ(int32_t nSteps,'), '}')
    put('timer-gates',
        body('HAL.cpp', 'if(Printer::printJob.emergencyLocked()) {', '    // Account before every possible OCR1A rewrite.'),
        body('HAL.cpp', 'if (Printer::printJob.machineFaulted() && !(Printer::printJob.retreatActive() && PrintLine::mechanicalRetreatActive())) {', '    uint32_t remaining = stepperWait;'))
    put('direct-dispatch',
        body('HAL.cpp', 'StepExecutor::suspendQueuedEnergy();\n            delay = StepExecutor::performDirectMove();', '\n        } else {'))
    put('power', body('HAL.cpp', 'inline uint8_t leaseMask('),
        body('HAL.cpp', 'uint8_t HAL::outputDuty(', 'void HAL::setBoardFan('),
        body('HAL.cpp', 'void HAL::discardMotionWaitLocked()'),
        body('HAL.cpp', 'namespace {\nconstexpr uint8_t advanceCompareGuard', '// Inline the direction path'))
    put('target', body('Extruder.cpp', 'bool Extruder::setTemperatureForExtruder(', 'void Extruder::disableAllExtruders()'), body('TemperatureControl.cpp', 'static void stopAllHeaters()'),
        body('TemperatureControl.cpp', 'BedTemperatureLimit TemperatureController::bedLimit_', '} // setTargetTemperature') + '}\n',
        body('TemperatureControl.cpp', 'void Printer::clearHeaterTargets()', 'namespace ThermalEmergency {'))
    put('stop-report', body('TemperatureControl.cpp', 'bool reportPrintStop()', 'static Evidence capture('))
    put('thermal', body('TemperatureControl.cpp', 'Ledger<NUM_TEMPERATURE_LOOPS> ledger;', '// Preserve the start'),
        body('TemperatureControl.cpp', 'const Ledger<NUM_TEMPERATURE_LOOPS>& faultLedger()', '\n'),
        body('TemperatureControl.cpp', 'static Evidence capture(', '// Called only after'),
        body('TemperatureControl.cpp', 'static bool confirm(uint8_t', '// Keep the original machine-wide'),
        body('TemperatureControl.cpp', 'bool liveTemperatureValid(uint8_t channel) {', 'bool Extruder::allHeatersCalibrated()'))
    # Metadata is never printed: the very first checked M205 block times out.
    labels = set(re.findall(r'Com::(\w+)', (FW/'EepromZoneHostFields.h').read_text()))
    labels.update({'tEPR0','tEPR1','tEPR2','tEPR3','tExtrDot'})
    put('labels', *(f'constexpr const char* {n}="{n}";\n' for n in sorted(labels)))
    put('report-settings',
        body('EepromZoneRuntime.cpp', 'const char zonePreheatABed[]', '\n}\nbool EEPROM::settingsReady()'),
        body('EepromZoneRuntime.cpp', 'void EEPROM::writeSettings()'),
        body('GCodeSystem.cpp', 'void reportEeprom()'))
    put('settings',
        body('EepromZoneRuntime.cpp', 'bool loaded=false;', 'Field at(Field field,'),
        body('EepromZoneRuntime.cpp', 'bool idle() {', 'bool persist(const Patch*'),
        body('EepromZoneRuntime.cpp', 'bool readBlockChecked('),
        body('EepromZoneRuntime.cpp', 'bool EEPROM::settingsReady()', 'const char* EEPROM::recoveryDialogTag()'),
        body('EepromZoneRuntime.cpp', 'bool EEPROM::acknowledgeRecovery()'),
        body('EepromZoneRuntime.cpp', 'void EEPROM::meshTransferFault()'),
        body('EepromZoneRuntime.cpp', 'bool EEPROM::serviceMeshIO('))
    put('eeprom-service', body('EepromZoneAvr.cpp', 'void AvrDevice::service()'))
    put('pause', body('PrintPause.cpp', 'void PrintPause::cancel()'),
        body('PrintPause.cpp', 'void PrintPause::cancelLocked()'),
        body('PrintPause.cpp', 'void PrintPause::hotendTargetChanged('),
        body('Printer.cpp', 'void Printer::beginSenseOffsetSelection()'))
    put('job', body('PrintJob.cpp', 'void PrintJob::service(', '// Shared foreground admission:'),
        body('Printer.cpp', 'void Printer::switchEverythingOff()'),
        body('Printer.cpp', 'void Printer::stopForSettingsFault()'),
        body('Printer.cpp', 'void Printer::stopTerminalMotionLocked()', '} // stopPrint') + '}\n',
        body('Extruder.cpp', 'void Extruder::disableAllExtruders()'))
    put('scheduler', body('GCodeInput.cpp', 'bool GCodeInput::transportFailed()'),
        'namespace GCodeInput {',
        body('GCodeInput.cpp', 'struct PendingAck {', 'using ReplayMode=ResendEnvelope::Mode;'),
        body('GCodeInput.cpp', 'PendingAck pendingAck;', 'enum class LineOrder'),
        body('GCodeInput.cpp', 'static __attribute__((noinline)) void serviceActiveTransportTx()'),
        '}', body('GCodeInput.cpp', 'void GCodeInput::serviceTransportTx()'),
        body('Commands.cpp', 'bool Commands::serviceTemperatureTick()'),
        body('Commands.cpp', 'static bool serviceTransportFailure()'),
        body('Commands.cpp', 'static void serviceThermalEmergency() {'),
        body('Commands.cpp', 'void Commands::checkForPeriodicalActions('),
        body('Commands.cpp', 'void Commands::emergencyStop()'),
        body('Commands.cpp', 'void Commands::setFanSpeed('),
        body('Printer.cpp', 'void Printer::offsetRelativeStepsCoordinates('),
        body('RF.cpp', 'void doEmergencyStop()'),
        body('PressureFeatures.cpp', 'void handleStrainGaugeFeatures('),
        body('RF.cpp', 'static __attribute__((noinline)) void servicePrintFeatures()', 'void queueTask('))
    # These are reachability assumptions, not calls to a modelled parser.
    assert 'void reportEeprom() {\n    EEPROM::writeSettings();' in (FW/'GCodeSystem.cpp').read_text()
    assert 'if(!readBlockChecked(id,data,alerts))' in (FW/'EepromZoneRuntime.cpp').read_text()


def digest():
    h = hashlib.sha256()
    for f in sorted(FW.rglob('*')):
        if f.is_file():
            h.update(f.relative_to(FW).as_posix().encode() + b'\0' + hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--board', choices=BOARDS)
    a = arg.parse_args()
    before = digest()
    print('CU062 reference', BASE, 'input digest', before, flush=True)
    with tempfile.TemporaryDirectory(prefix='cu062-machine-fault-') as name:
        d = Path(name)
        generate(d)
        for board in ([a.board] if a.board else BOARDS):
            opts = ['-DMOTHERBOARD=DEVICE_TYPE_' + board.split('-')[0]]
            if board.endswith('X44'):
                opts.extend(['-DNUM_EXTRUDER=1', '-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN'])
            exe = d / board
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++17', '-O1', '-g',
                            '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined',
                            '-fno-sanitize-recover=all', *opts, '-I', str(d), '-I', str(FW),
                            str(TESTS/'cu062-machine-fault.cpp'), '-o', str(exe)], check=True)
            run(exe)
    assert before == digest()
    print('Source digest unchanged.')


def run(exe):
    counts = {'PATH': 0, 'FORCED': 0, 'FORCED_TX': 0}
    for mode in ('healthy','mechanical','settings-after','settings-first','blocked-direct','settings-pre','idle',
                 'settings-publish','settings-tick','settings-active','diagnostic',
                 'idle-hot','idle-heat','limit','no-wake','post','braking','independent','late-hot',
                 'settings-late','hot-pre','settings-then-hot','retreat-motion','retreat-tick',
                 'retreat-gap','retreat-edge','retreat-rx','settings-slot','rx','inline','mech-inline','mech-rx','progress','near-full','stall'):
        if mode=='stall':
            cuts=range(len(b'RequestStop:\r\n// action:cancel\r\n')+1)
        elif mode in ('rx','inline','mech-inline','mech-rx','progress'):
            cuts=(0,1,2)
        elif mode=='near-full':
            cuts=(0,1)
        elif mode=='retreat-gap':
            cuts=(1,9,6399)
        elif mode=='retreat-edge':
            cuts=(1,9,6399,6400)
        elif mode.startswith('retreat-') or mode in ('settings-slot','settings-then-hot'):
            cuts=(0,1,9,6399,6400)
        else:
            cuts=(0,)
        for cut in cuts:
            case = subprocess.run([str(exe), mode, str(cut)], timeout=10, check=True,
                                  cwd=exe.parent, stdout=subprocess.PIPE, text=True)
            row = case.stdout.rstrip()
            assert row.split()[:2] == [mode, str(cut)]
            counts[row.split()[2]] += 1
            print(exe.name, row)
    assert counts == {'PATH': 41, 'FORCED': 29, 'FORCED_TX': 33}
    print(exe.name, sum(counts.values()), 'regressions passed', counts, flush=True)
    # Separate from the 103 migrated before cases. Suspensions and partial
    # enables are deliberately constructed, not claimed field triggers.
    for mode in ('pending','pending-hot','disposed-hot','settings-motion'):
        for cut in (range(6) if mode != 'settings-motion' else (0,)):
            case = subprocess.run([str(exe), mode, str(cut)], timeout=10, check=True,
                                  cwd=exe.parent, stdout=subprocess.PIPE, text=True)
            assert case.stdout.split()[:3] == [mode, str(cut), 'FORCED']
            print(exe.name, case.stdout.rstrip())
    print(exe.name, '19 additional forced regressions passed', flush=True)

    for cut,owner in enumerate(('transport','transport','thermal','motion','settings','thermal','transport','transport')):
        case = subprocess.run([str(exe), 'mesh-loss', str(cut)], timeout=10, check=True,
                              cwd=exe.parent, stdout=subprocess.PIPE, text=True)
        assert case.stdout.split()[:3]==['mesh-loss',str(cut),'FORCED']
        assert 'owner='+owner+' ' in case.stdout
        print(exe.name,case.stdout.rstrip())
    print(exe.name, '8 mesh transport boundaries passed', flush=True)


if __name__ == '__main__':
    main()
