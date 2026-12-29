"""X44 #2995, bounded Z backlog across gated SenseOffset increases."""
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_mesh as mesh, zqueue_sense as sense

INITIAL = ('Publish',False,False)  # after an increase, before its first publication
EVENTS = ('publish','settle','convert','revoke','require','suspend','expect','increase')


def anchors(files):
    def where(term):
        return {k:v.count(term) for k,v in files.items() if term in v}
    key = 'SenseOffsetControl.h'
    assert where('recalculateZCompensation(')=={'BedMesh.cpp':1,'BedMesh.h':1,
            'Commands.cpp':2,'EepromZoneAvr.cpp':1,'GCodeMotion.cpp':1}
    assert where('targetPublishedLocked(')=={key:1,'BedMesh.cpp':1}
    for call in ('observeSettlementLocked(', 'admitConversionLocked(', 'prepareObservationLocked('):
        assert where(call)=={key:1,'PressureFeatures.cpp':1}
    assert where('expectOffsetLocked(')=={key:1,'BedMeshStorage.h':2,'EepromZoneLive.cpp':1,
            'Homing.cpp':1,'PressureFeatures.cpp':2,'Printer.cpp':1}
    assert where('clearScanAndCorrection(')=={'Homing.cpp':1,'Printer.h':1,'ZMotion.h':1}
    assert re.findall(r'\bzStage_\s*=\s*ZStage::(\w+);',files[key])==[
        'Apply','Editing','Publish','Publish','Apply','Fresh','Open','Publish']
    ordered = mesh.ordered
    ordered(files,key,'observation_ = Observation::Revoked;',
            'if (zStage_ == ZStage::Fresh) zStage_ = ZStage::Apply;',
            'const bool valid = observation_ == Observation::Prepared;',
            'zStage_ = ZStage::Editing;', 'expectedOffset_ = effectiveSteps;',
            'zStage_ = ZStage::Publish;', 'if (zStage_ != ZStage::Editing) zStage_ = ZStage::Publish;',
            'if (zStage_ == ZStage::Publish && usedOffset == expectedOffset_) zStage_ = ZStage::Apply;',
            'if (zStage_ == ZStage::Apply && applied)', 'zStage_ = ZStage::Fresh;',
            'if (zStage_ == ZStage::Fresh && int32_t(startedAt - settledAt_) > 0) zStage_ = ZStage::Open;',
            'offsetReadyLocked() const { return zStage_ == ZStage::Open; }',
            'uint8_t increment = 1;', 'if (excess > 2.0f)', 'excess = 2.0f;',
            'increment += int16_t(excess * 12);', 'if (fractionUsed >= 0.25)',
            'increment -= int16_t(fractionUsed * (increment - 1));')
    ordered(files,'Configuration.h','#define EMERGENCY_PAUSE_DIGITS_MAX           11000 ')
    ordered(files,'SenseOffsetSettings.h','minimumThresholdDigits = 500;',
            'value >= minimumThresholdDigits', 'value >= 1 && value <= 300')
    ordered(files,'SenseOffsetMinimum.h','takeResetLocked(){const bool pending=resetPending_;',
            'if(executedZ<minimum_){minimum_=executedZ;resetPending_=true;return Change::Lower;}')
    ordered(files,'BedMesh.cpp','offsetSteps = Printer::zOffset.effectiveSteps();',
            'InterruptProtectedBlock lock;', 'Printer::zMotion.requestCorrection(result.zCorrectionSteps);',
            'Printer::senseOffsetControl.targetPublishedLocked(offsetSteps);')
    ordered(files,'Commands.cpp','const auto before = beginSenseOffsetService(now);',
            'Printer::strainGauge.service(now, mode);','finishSenseOffsetService(before, now, events);')
    ordered(files,'ZMotion.h','correctionSettledLocked() const { return appliedCorrection_ == correctionTarget_; }')
    ordered(files,'PressureFeatures.cpp','Printer::senseOffsetMinimum.takeResetLocked();',
            'if (clearSense) controller.suspendOffsetEditLocked();','Printer::zOffset.clearSenseOffset(',
            'InterruptProtectedBlock lock;', 'controller.expectOffsetLocked(Printer::zOffset.effectiveSteps());',
            'InterruptProtectedBlock lock;','controller.observeSettlementLocked(now, Printer::zMotion.correctionSettledLocked());',
            'controller.collectingLocked() && controller.offsetReadyLocked() && senseContextLocked(',
            'if (valid) {','offset.senseMicrometers(), limits);','controller.prepareObservationLocked();',
            'offset.prepareSenseIncrement(decision.increment, limits.maxMicrometers,',
            'InterruptProtectedBlock lock;', 'const bool authorized = controller.takeObservationLocked();',
            'if (authorized && demand && decision.increment && fresh && ready',
            'offset.applySenseIncrement(increment);','if (offset.senseMicrometers() != previous)',
            'controller.expectOffsetLocked(offset.effectiveSteps());',
            'controller.confirmLocked() && controller.admitConversionLocked(submittedAt)')
    ordered(files,'Printer.h','loseSenseOffsetReferenceLocked();','zMotion.disableCompensationLocked();')
    ordered(files,'Printer.cpp','void Printer::enableCMPnow(void)', 'zMotion.enableCompensation();',
            'senseOffsetControl.expectOffsetLocked(zOffset.effectiveSteps());',
            'senseOffsetControl.requireOffsetPublicationLocked();')
    ordered(files,'BedMeshStorage.h','Printer::zOffset.setPersistentOffset(profile.header.offset, sense,',
            'Printer::senseOffsetControl.expectOffsetLocked(Printer::zOffset.effectiveSteps());',
            'Printer::senseOffsetControl.suspendOffsetEditLocked();','store.saveOffset(')


def advance(state,event):
    """The two flags certify membership in the CURRENT single-offset band."""
    stage,target,applied = state
    if event=='publish':
        return ('Apply' if stage=='Publish' else stage,True,applied)
    if event=='settle':
        return ('Fresh' if stage=='Apply' else stage,target,target)
    if event=='convert':
        stage = 'Open' if stage=='Fresh' else stage
    elif event=='revoke':
        stage = 'Apply' if stage=='Fresh' else stage
    elif event=='suspend':
        stage = 'Editing'
    elif event=='require':
        stage = 'Publish' if stage!='Editing' else stage
    elif event=='expect':
        stage = 'Publish'
    elif event=='increase':
        return INITIAL if stage=='Open' else state
    else:
        raise ValueError('Unknown gate event')
    return stage,target,applied


def closure():
    paths = {INITIAL:()}
    pending = [INITIAL]
    while pending:
        state = pending.pop()
        stage,target,applied = state
        if stage in ('Apply','Fresh','Open'):
            assert target
        if stage in ('Fresh','Open'):
            assert applied
        for event in EVENTS:
            reached = advance(state,event)
            if reached not in paths:
                paths[reached] = paths[state]+(event,)
                pending.append(reached)
    assert ('Open',True,True) in paths
    return paths


def jumps():
    # The clipped positive excess adds at most 24 to the initial 1.
    # Below cap attenuation cannot increase it. At or above cap any
    # uint8_t (including a wrapped subtraction) leaves the value intact.
    largest = 1+int(sense.f32(2*12))
    values = [mesh.offset(s) for s in range(301)]
    assert values==sorted(values)
    stock = 0
    for old in range(301):
        for cap in range(1,301):
            request = largest if old<cap else 255
            new = sense.increment(old,request,cap)
            assert old<=new<=old+largest and (new==old if old>=cap else new<=cap)
            stock = max(stock,values[new]-values[old])
    # The two signed rounding errors together cost at most one step.
    shifted = (128*largest+100)//100
    assert (largest,stock,shifted)==(25,32,33)
    assert mesh.offset(25,-50)-mesh.offset(0,-50)==shifted
    return largest,stock,shifted


def check(root: Path):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    mesh.check(root)
    files = sense.sources(Path(root))
    anchors(files)
    for name,old,new in (
            ('SenseOffsetControl.h','&& usedOffset == expectedOffset_', ''),
            ('SenseOffsetControl.h','ZStage::Apply && applied', 'ZStage::Apply'),
            ('SenseOffsetControl.h','excess * 12', 'excess * 13'),
            ('PressureFeatures.cpp','&& controller.offsetReadyLocked()', ''),
            ('ZMotion.h','appliedCorrection_ == correctionTarget_', 'true')):
        assert files[name].count(old)==1
        try:
            anchors(files | {name:files[name].replace(old,new)})
        except AssertionError:
            continue
        raise AssertionError(('accepted source change',name,old))
    largest,stock,shifted = jumps()
    for ref,spread in ((0,stock),(-50,shifted)):
        for positive in (False,True):
            relief = sense.WAIT-spread-(0 if positive else mesh.CLEARANCE)
            a,b = mesh.interval(relief,0,largest,ref,0,positive)
            assert b-a==sense.WAIT and not sense.delays(b,a,True,False)
            assert sense.delays(b,a-1,True,False)
    return dict(states=len(closure()),maxIncrementUm=largest,maxSenseUm=300,
                stock=mesh.allowance(stock),shifted=mesh.allowance(shifted),
                conditional=True,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:
        raise SystemExit('wait_mesh_gate.py SOURCE with assertions')
    print('WAIT_MESH_GATE',check(Path(sys.argv[1])))
