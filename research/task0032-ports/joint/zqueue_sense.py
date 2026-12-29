"""X44 #2995, conditional no-wait interval for a verified flat profile.

Source-level check only. Slot zero, enabled compensation, zero reference
and manual offset, fixed 1280 steps/mm, bounded initial and live values.
The dispatch task and the actual history remain independent premises.
"""
from hashlib import sha256
from pathlib import Path
import re
import struct
import sys

# 200 sketch inputs from 1b16d032, matched against Arduino #2995.
DIGEST = 'a5916221f33a986f53ae189e9d7794dcb9a3c51c1d53d7b879575d1648ad86cd'
SCALE = 1280
WAIT = SCALE >> 2


def sources(root):
    files = {p.name:p.read_bytes() for p in sorted((root/'Repetier').iterdir())
             if p.suffix in ('.h','.cpp','.ino')}
    data = b''.join(name.encode()+b'\0'+sha256(body).digest() for name,body in files.items())
    if len(files)!=200 or sha256(data).hexdigest()!=DIGEST:
        raise ValueError('Different Repetier sources for Z queue admission')
    return {name:body.decode() for name,body in files.items()}


def writes(files):
    """Reviewed named writes, including initializers. No alias analysis."""
    pattern = (r'\b(?:appliedCorrection_|correctionTarget_|senseMicrometers_|effectiveSteps_|'
               r'queueWaitSteps_|compensationEnabled_)\s*(?:[+-]=|=(?!=))[^;]*;')
    found = {name:rows for name,body in files.items() if (rows:=re.findall(pattern,body))}
    assert found=={
        'ZMotion.cpp':['queueWaitSteps_ = waitSteps;', 'appliedCorrection_ += direction;',
                       'appliedCorrection_ -= direction;'],
        'ZMotion.h':['appliedCorrection_ = correctionTarget_ = 0;', 'compensationEnabled_ = true;',
                     'compensationEnabled_ = false;', 'correctionTarget_ = steps;',
                     'correctionTarget_ = 0;', 'appliedCorrection_ = 0;', 'compensationEnabled_ = false;'],
        'ZOffset.h':['senseMicrometers_ = increment.micrometers;', 'effectiveSteps_ = increment.steps;',
                     'senseMicrometers_ = sense;', 'effectiveSteps_ = steps;',
                     'senseMicrometers_ = 0;', 'effectiveSteps_ = 0;']}
    def where(term):
        return {name:body.count(term) for name,body in files.items() if term in body}
    assert where('requestCorrection(')=={'BedMesh.cpp':1,'ZMotion.h':2}
    assert where('enableCompensation(')=={'Printer.cpp':1,'ZMotion.h':1}
    assert where('disableCompensationLocked(')=={'Printer.h':1,'ZMotion.h':1}
    assert where('applySenseIncrement(')=={'PressureFeatures.cpp':1,'ZOffset.h':1}
    assert where('clearSenseOffset(')=={'Homing.cpp':1,'PressureFeatures.cpp':1,'ZOffset.h':1}
    assert where('setQueueTaskId(')=={'Motion.cpp':2,'Motion.h':1,'MoveQueue.h':2}


def anchors(files):
    def ordered(name,*terms):
        tail = files[name]
        for term in terms:
            assert term in tail,(name,term)
            tail = tail.split(term,1)[1]
    ordered('Constants.h','fixedZMicrosteps = 16;')
    ordered('RFx000Defaults.h','ZAXIS_STEPS_PER_MM float(80 * fixedZMicrosteps)')
    ordered('Configuration.h','SENSIBLE_PRESSURE_MAX_OFFSET        180')
    ordered('SenseOffsetSettings.h','validMaximumMicrometers','value >= 1 && value <= 300')
    ordered('BedMeshState.h','bool profileReady()', 'return slot_ && profileReady();')
    ordered('BedMeshStorage.h','if (!slot && status == ProfileResult::Empty)',
            'store.save({0, 0, 0, {0, 0}}','!publishProfile(profile, 0)','Printer::enableCMPnow();')
    ordered('BedMesh.cpp','!Printer::zMotion.compensationEnabled() || !bedCalibrationReady()',
            'Result result{0, 0.0f};','if (bedMeshAvailable())','BedCompensation::calculate',
            'offsetSteps = Printer::zOffset.effectiveSteps();','result.zCorrectionSteps += offsetSteps;',
            'InterruptProtectedBlock lock;','if (!Printer::zMotion.compensationEnabled()) return;',
            'Printer::zMotion.requestCorrection(result.zCorrectionSteps);')
    ordered('BedMeshProfile.h','finePerMicrometer = 128;', 'finePerMillimeter = 128000.0f;',
            'const float rounded = roundf(value);',
            'nearestInteger(float(fine) * stepsPerMm / finePerMillimeter, result)',
            'add(manualMicrometers, senseMicrometers, correction)','add(referenceFine, fine, result)')
    ordered('ZOffset.h','if (!increment || senseMicrometers_ >= limit)',
            'int32_t(senseMicrometers_) + increment','next < limit ? int16_t(next) : limit',
            'saved_.effectiveSteps(bounded, stepsPerMm, steps)','return publish(saved_, 0, stepsPerMm);')
    ordered('ZMotion.h','queueWaitSteps_(uint16_t(stepsPerMm) >> 2)',
            'disableCompensationLocked()', 'compensationEnabled_ = false;', 'requestCorrection(0);')
    ordered('ZMotion.cpp','waitSteps = uint16_t(stepsPerMm) >> 2;', 'InterruptProtectedBlock lock;',
            'queueWaitSteps_ = waitSteps;', 'const int32_t pending = target - appliedCorrection_;',
            'if (!pending)', 'if (compensationEnabled && (!target || RMath::absolute(pending) <= queueWaitSteps_))',
            'return false;', 'return !correctionLimited(pending > 0);',
            'const int8_t direction = pending > 0 ? 1 : -1;', 'appliedCorrection_ += direction;',
            'if (!pending || (pending > 0) == (direction > 0))','appliedCorrection_ -= direction;')
    ordered('HAL.cpp','if (!PrintLine::hasActiveQueuedMove())','stepSlowedZCompensation();',
            'cmpWait = StepExecutor::needCmpWait();','if (!cmpWait)')
    ordered('QueueTask.h','None = 0,')
    assert files['Motion.cpp'].count('p->setQueueTaskId(QueueTask::None);')==2
    ordered('StepExecutor.cpp','return Printer::zMotion.correctionDelaysQueue();',
            'switch (move->queueTaskId())','case QueueTask::None:')


def f32(n):
    return struct.unpack('<f',struct.pack('<f',n))[0]


def target(sense):
    """Zero reference and manual offset. All intermediate values are nonnegative."""
    if type(sense) is not int or not 0<=sense<=300:
        raise ValueError('Sense value outside the checked range')
    fine = sense*128
    product = f32(f32(fine)*f32(SCALE))
    assert product==fine*SCALE
    value = f32(product/f32(128000))
    # roundf, nearest with ties away from zero. Do not round x+0.5
    # to binary32 before taking the integer part.
    result = int(value+0.5)
    assert result==(64*sense+25)//50
    return result


def increment(current,change,limit):
    if not all(type(v) is int for v in (current,change,limit)) or not (
            0<=current<=300 and 0<=change<=255 and 1<=limit<=300):
        raise ValueError('Invalid Sense increment')
    if not change or current>=limit:
        return current
    return min(current+change,limit)


def delays(goal,applied,enabled,limited):
    pending = goal-applied
    if not pending or (enabled and (not goal or abs(pending)<=WAIT)):
        return False
    return not limited


def interval(limit):
    if type(limit) is not int or not 1<=limit<=250:
        raise ValueError('Require a bound of 1..250 micrometers')
    high = target(limit)
    # A lookup sees a complete publication. Allow even the intermediate
    # integers skipped by quantization and arbitrary stalling at a limit.
    for goal in range(high+1):
        for applied in range(high+1):
            pending = goal-applied
            assert not delays(goal,applied,True,False)
            assert not delays(goal,applied,True,True)
            step = (pending>0)-(pending<0)
            for direction in (-1,1):
                balance = -direction if pending*direction<0 else 0
                assert balance in (0,step)
            assert 0<=applied+step<=high
            assert abs(goal-applied-step)==max(0,abs(pending)-1)
    return dict(maxTarget=high,margin=WAIT-high,pairs=(high+1)**2)


def check(root: Path):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    files = sources(Path(root))
    writes(files)
    anchors(files)
    for fn,name,old,new in (
            (writes,'ZMotion.cpp','appliedCorrection_ -= direction;',
             'appliedCorrection_ += direction;'),
            (writes,'BedMesh.cpp','result.zCorrectionSteps += offsetSteps;',
             'Printer::zMotion.requestCorrection(0);'),
            (anchors,'ZMotion.cpp','<= queueWaitSteps_', '< queueWaitSteps_'),
            (anchors,'BedMeshState.h','return slot_ && profileReady();','return profileReady();'),
            (anchors,'ZOffset.h','next < limit ? int16_t(next) : limit','int16_t(next)')):
        assert files[name].count(old)==1
        try:
            fn(files | {name:files[name].replace(old,new)})
        except AssertionError:
            continue
        raise AssertionError(('accepted source change',name,old))
    values = [target(s) for s in range(301)]
    assert values==sorted(values) and (values[180],values[250],values[251])==(230,320,321)
    assert [s for s in range(1,301) if values[s]<=WAIT]==list(range(1,251))
    for cap in (180,250):
        for s in range(cap+1):
            for d in range(256):
                assert s<=increment(s,d,cap)<=cap
    assert delays(values[251],0,True,False)
    assert delays(0,1,False,False) and not delays(0,1,True,False)
    assert increment(300,1,180)==300
    return dict(wait=WAIT,stock=interval(180),boundary=interval(250),
                conditional=True,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:
        raise SystemExit('zqueue_sense.py SOURCE with assertions')
    print('ZQUEUE_SENSE',check(Path(sys.argv[1])))
