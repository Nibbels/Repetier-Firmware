#!/usr/bin/env python3
"""Compile actual candidate motion, ZMotion and executor in the existing GPIO fixture."""
import argparse
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True,help='Exact prior Repetier directory')
    p.add_argument('--candidate',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();fw=a.source.resolve();candidate=a.candidate.resolve();out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    motion_file = candidate / 'Motion.cpp'
    if not motion_file.is_file():
        # Historical Supplemental runs load pre-rename source snapshots.
        motion_file = candidate / 'motion.cpp'
    z = (fw / 'ZMotion.cpp').read_text()
    e = (candidate / 'StepExecutor.cpp').read_text()
    m = motion_file.read_text()
    # Supplemental replays also use snapshots before the CU070 warmup cleanup.
    stop_end = ('void PrintLine::publishWarmup(' if 'void PrintLine::publishWarmup(' in m
                else '/** \\brief Check if move is new.')
    e_guards=''
    if 'static inline bool pendingNominalExtrusionLocked()' in e:
        start=e.index('static inline bool pendingNominalExtrusionLocked()')
        e_guards=e[start:e.index('/**',start)]+'\n'
    (out/'actual.inc').write_text(z.removeprefix('#include "Repetier.h"\n')+'\n'+e_guards+e[e.index('template <int8_t limitDirection>'):]+'\n'+
        m[m.index('void PrintLine::stopDirectMove()'):m.index(stop_end)])
    base=(HERE/'current-stop-tail-replay.cpp').read_text()
    base = base.replace('#include "motion.h"', f'#include "{motion_file.with_suffix(".h").name}"')
    base=base[:base.index('unsigned runStop(')]
    base='#include "MotionNumericDomain.h"\n'+base
    # Typed FastIO is compile-time on AVR. Keep the existing host pin
    # behavior, including physical steps, direction and endstop assertions.
    # The guarded outputRegister/mask path is AVR-only, not a host stub.
    if 'Gpio::Pin<' in (fw/'ZMotion.h').read_text():
        anchor = '#include "XYMotion.h"'
        assert base.count(anchor) == 1
        base = base.replace(anchor, '''namespace Gpio {
template<int Number> struct Pin {
    static bool read() { return READ(Number); }
    static void write(bool value) { WRITE(Number, value); }
    static void high() { write(true); }
    static void low() { write(false); }
};
}
''' + anchor)
    # The current extracted production source uses the real typed bounds.
    # Historical snapshots may still use the old macros.
    if any(token in source for source in (z, e, m)
           for token in ("RMath::absolute(", "RMath::clamp(")):
        base='#include "RMathBounds.h"\n'+base
    if "uint32_t rise;" in (candidate/'PreparedDirectProfile.h').read_text():
        base='#define RFX_PANEL_JOG_PROFILE 1\n'+base
    if "ExactQueuedPeriod::" in e:
        base='#include "ExactQueuedPeriod.h"\n'+base
    if e_guards:
        # The XYZ-only fixture does not admit or deliver E; the actual
        # common-owner replay independently exercises its debt and GPIO.
        assert base.count('bool advanceEnabled()const{return false;}')==1
        base=base.replace('bool advanceEnabled()const{return false;}',
            'bool advanceEnabled()const{return false;}bool nominalDebtLocked()const{return false;}')
        # Model a real asynchronous lease expiry at an IRQ-open boundary.
        # The production E transaction must recheck after closing it.
        base=base.replace('namespace HAL {','''namespace HAL {
bool leaseFault=false;
unsigned leaseInjectAt=0, leaseVisits=0, leaseChecks=0;
bool heaterLeaseFault(){++leaseChecks;return leaseFault;}''',1)
        base=base.replace('void allowInterrupts(){interruptsEnabled=true;maybeStop();}',
            'void allowInterrupts(){interruptsEnabled=true;if(leaseInjectAt && ++leaseVisits==leaseInjectAt)leaseFault=true;maybeStop();}',1)
        base=base.replace('bool nominalDebtLocked()const{return false;}bool canAcceptBaseSteps(bool,uint8_t=2)const{assert(false);return false;}void addSteps(int){assert(false);}',
            '''int debt=0;unsigned publications=0;
            bool nominalDebtLocked()const{return debt!=0;}
            bool canAcceptBaseSteps(bool,uint8_t=2)const{return debt==0;}
            void addSteps(int step){assert(!interruptsEnabled && !HAL::leaseFault);debt+=step;++publications;}''',1)
        stub='struct {bool addBaseStep(bool){assert(false);return false;}void consumeExtraStep(bool){assert(false);}}extrusionCompensation;'
        assert base.count(stub)==1
        if 'extrusionCompensation.addDepositionStep()' in e:
            base='#define ECMP_DEPOSITION_ONLY 1\n'+base
            base=base.replace(stub,'''struct {unsigned base=0,extra=0;
            bool addDepositionStep(){++base;++extra;return true;}}extrusionCompensation;''')
        else:
            base=base.replace(stub,'''struct {unsigned base=0,extra=0;bool addBaseStep(bool){++base;return true;}
            void consumeExtraStep(bool){++extra;}}extrusionCompensation;''')
        base=base.replace('void reset(uint8_t a,int32_t origin){','''void reset(uint8_t a,int32_t origin){
 HAL::leaseFault=false;HAL::leaseInjectAt=HAL::leaseVisits=HAL::leaseChecks=0;
 Printer::extrusionOutput.debt=0;Printer::extrusionOutput.publications=0;
 Printer::extrusionCompensation.base=Printer::extrusionCompensation.extra=0;''',1)
        base='#define CURRENT_SHARED_E_OWNER 1\n'+base
    # Adapt the archived fixture to current storage. Preserve the old
    # fixture itself in Git, not a mutable group variable in firmware.
    for old in ('volatile uint16_t StepExecutor::packingInterval_=5000;\n',
                'uint8_t StepExecutor::stepsPerTimerCall=1;\n'):
        assert base.count(old)==1
        base=base.replace(old,'')
    # Use the actual storage definitions when the candidate separates
    # guarded direct cadence. No fabricated period/rate values.
    import re
    definitions=[]
    for symbol in ("guardedIntervalTicks","queuedRate","queuedExitEnergy"):
        matches=re.findall(r"^uint(?:16|32)_t StepExecutor::"+symbol+r"\s*=\s*[^;]+;",e,re.M)
        if symbol in (candidate/'StepExecutor.h').read_text():
            assert len(matches)==1,(symbol,matches)
            definitions.extend(matches)
        else:
            assert not matches
    for symbol, pattern in (
            ("queuedCadencePeriod", r"^uint16_t StepExecutor::queuedCadencePeriod[^;]*;"),
            ("queuedCadenceScale", r"^uint16_t StepExecutor::queuedCadenceScale[^;]*;")):
        matches=re.findall(pattern,e,re.M)
        if symbol in (candidate/'StepExecutor.h').read_text():
            assert len(matches)==1,(symbol,matches)
            definitions.extend(matches)
        else:
            assert not matches
    if definitions:
        anchor='volatile uint32_t StepExecutor::stepIntervalTicks=10000;'
        assert base.count(anchor)==1
        base=base.replace(anchor,anchor+'\n'+'\n'.join(definitions))
    # The current candidate also exercises the actual queued pulse
    # executor. The archived GPIO fixture remains unchanged on disk.
    if "startQueuedEnergy" in e:
        old='void retireFront(){assert(false);}'
        assert base.count(old)==1
        base=base.replace(old,'''PrintLine* next=nullptr;
        PrintLine* following(){return next;}
        PrintLine* activateFront(){assert(queueOccupied);return nullptr;}
        void retireFront(){assert(queueOccupied);queueOccupied=next!=nullptr;next=nullptr;}''')
        old='struct {uint16_t intervalScale(){return 0;}}digitCompensation;'
        assert base.count(old)==1
        base=base.replace(old,'struct {uint16_t scale=0;uint16_t intervalScale(){return scale;}}digitCompensation;')
    base=base.replace('namespace Printer {','namespace Printer {\nextern bool injectedFault; static bool expectMotionFault=false; static unsigned motionFaults=0;\nvoid latchMotionFault(){assert(expectMotionFault);++motionFaults;injectedFault=true;}',1)
    base=base.replace('bool emergencyLocked()const{return thermal;}','bool emergencyLocked()const{return thermal;}bool stopBraking()const{return false;}')
    base=base.replace('bool blocksCalibration()const{return false;}}pause;',
        'bool running=true;bool blocksCalibration()const{return false;}bool allowsQueueAdvance()const{return running;}}pause;')
    base=base.replace('bool scanRunning=false,queueOccupied=false,driverEnabled=true;',
        'bool scanRunning=false,queueOccupied=false,driverEnabled=true; bool candidateMotorReady=true;')
    base=base.replace('return !Printer::injectedFault&&!Printer::printJob.thermal;',
        'return candidateMotorReady&&!Printer::injectedFault&&!Printer::printJob.thermal;')
    base=base.replace('constexpr int32_t upper=1000;','constexpr int32_t upper=10000;')
    base=base.replace('z.configureTravel(100,10);','z.configureTravel(100,100);')
    base=base.replace('uint16_t ComputeV(uint32_t,uint32_t){return 0;}','''uint16_t ComputeV(uint32_t,uint32_t){return 0;}
uint16_t integerSqrt(int32_t x){assert(interruptsEnabled && x>0);maybeStop();return uint16_t(sqrt(double(x)));}''')
    base=base.replace('static int32_t xAt=0;','''static int32_t xAt=0;
static uint8_t primaryAxis=0;
static int32_t primaryAt=0;
static uint32_t energyAt=0;
static unsigned maxTail=0;''')
    base=base.replace('pulsesAt=pulses;xAt=physical[X_AXIS];','pulsesAt=pulses;xAt=physical[X_AXIS];primaryAt=physical[primaryAxis];energyAt=StepExecutor::stepClocks[FOR_DIRECT].ticks;')
    if 'Printer::senseOffsetControl.' in e:
        # The installed executor and direct reservation notify the real
        # observation owner. Bind its actual headers, with Control visible
        # before Motion.h and Minimum after PrintLine, as in production.
        # Do not erase notifications or replace them with no-op callbacks.
        maximum=re.findall(r'^#define EMERGENCY_PAUSE_DIGITS_MAX\s+(\d+)\b',
                           (candidate/'Configuration.h').read_text(),re.M)
        assert len(maximum)==1,maximum
        anchor='#define private public\n'
        assert base.count(anchor)==1
        base=base.replace(anchor,
            '#define EMERGENCY_PAUSE_DIGITS_MAX '+maximum[0]+'\n'
            '#include <new>\n#include "SenseOffsetControl.h"\n'
            'namespace Printer { extern SenseOffsetControl senseOffsetControl; }\n'+anchor)
        anchor='#undef private\n'
        assert base.count(anchor)==1
        base=base.replace(anchor,anchor+'#include "SenseOffsetMinimum.h"\n')
        anchor='XYMotion xyMotion;ZMotion zMotion(100);'
        assert base.count(anchor)==1
        base=base.replace(anchor,
            'SenseOffsetControl senseOffsetControl{180};FirstModelLayer senseOffsetMinimum;\n'+anchor)
        anchor='void reset(uint8_t a,int32_t origin){'
        assert base.count(anchor)==1
        base=base.replace(anchor,anchor+'\n'
            'new(&Printer::senseOffsetControl) SenseOffsetControl{180};\n'
            'new(&Printer::senseOffsetMinimum) FirstModelLayer{};')
    # The fixture includes the actual class header. Candidate include path
    # must precede prior firmware; no source copied over production.
    cpp=out/'direct-energy-replay.cpp';cpp.write_text(base+(HERE/'current-direct-energy-cases.inc').read_text())
    boards={"RF1000":["DEVICE_TYPE_RF1000"],"RF2000":["DEVICE_TYPE_RF2000"],
            "RF2000v2":["DEVICE_TYPE_RF2000v2"],
            "RF2000-X44":["DEVICE_TYPE_RF2000","NUM_EXTRUDER=1"]}
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'replay'
        for board,defs in boards.items():
            subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                '-fno-sanitize-recover=all','-I',str(candidate),'-I',str(fw),'-I',str(out),'-DMOTHERBOARD='+defs[0],
                *['-D'+flag for flag in defs[1:]],str(cpp),'-o',str(exe)],check=True)
            log=subprocess.check_output([str(exe)],text=True,timeout=90)
            print(board,log,end='',flush=True);(out/(board+'.log')).write_text(log)

if __name__=='__main__':main()
