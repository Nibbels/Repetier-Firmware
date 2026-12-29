"""X44 #2995, ordered Z targets in the one-layer V2 reference job."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch
from zlib import crc32

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_mesh as mesh, wait_mesh_gate as gate, wait_mesh_local as local
from joint import zqueue_sense as sense
import solo_endpoint_binary as binary
import solo_mesh_fixture as fixture

XY = sense.f32(152.38)
Z = 256


def anchors(files):
    ordered = mesh.ordered
    ordered(files,'Configuration.h','#define RF_MICRO_STEPS_XY                   32')
    ordered(files,'RFx000Defaults.h','XYAXIS_STEPS_PER_MM float(4.761875 * (float)RF_MICRO_STEPS_XY)')
    ordered(files,'Printer.cpp','return roundStep(targetMM * axisStepsPerMM_[axis], result);',
            'bool Printer::needsCMPwait(void)', 'InterruptProtectedBlock noInts;',
            '(motorWake.readyFor(4) || zMotion.isHomed()) && zMotion.correctionCanMove();')
    ordered(files,'MotionNumericDomain.h','inline bool roundStep(', 'result = int32_t(lroundf(v));')
    ordered(files,'BedMeshInterpolation.h','return float(mm) * stepsPerMm;',
            'return int32_t(coordinateSteps(axis, index, stepsPerMm));')
    ordered(files,'GCodeCommands.cpp','case 400: return finishMotion();')
    ordered(files,'Commands.cpp','const bool queueAndZSettled = !PrintLine::hasLines() && !Printer::needsCMPwait();')
    ordered(files,'GCodeMotion.cpp','void finishMotion()',
            'while (Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume))',
            'if (!Printer::zMotion.compensationEnabled() || Printer::printJob.machineFaulted() ||',
            'recalculateZCompensation();','if (!Printer::needsCMPwait())','return;')
    ordered(files,'Homing.cpp','layers.resetTracking(int32_t(axisStepsPerMM_[Z_AXIS]));',
            'zOffset.clearSenseOffset(axisStepsPerMM_[Z_AXIS]);')
    ordered(files,'Motion.cpp','Printer::senseOffsetMinimum.publish(*p,',
            'Printer::cartesianPlanner.lastQueuedSteps(Z_AXIS), p->isZMove(), p->isXOrYMove(), p->isEPositiveMove()',
            'Printer::layers.recordPlannedMove(move, Printer::stepsPerMm(Z_AXIS));')
    ordered(files,'PrintLayers.h','if (move.movesZ)',
            'pendingLayerSteps_ = move.zSteps == currentLayerSteps_ ? 0 : move.zSteps;',
            'if (!move.positiveExtrusion)','int32_t layerSteps = pendingLayerSteps_;',
            'if (!layerSteps && !currentLayerSteps_ && move.movesXY && move.zSteps > 0)',
            'layerSteps = move.zSteps;', 'pendingLayerSteps_ = 0;', 'currentLayerSteps_ = layerSteps;',
            'if (!previousLayerSteps_)','fadeStartSteps_ = layerSteps;','void resetTracking(',
            'pendingLayerSteps_ = 0;', 'clearConfirmedLayers(calibratedOneMM);',
            'currentLayerSteps_ = 0;', 'fadeStartSteps_ = calibratedOneMM;')
    ordered(files,'StepExecutor.cpp','Printer::senseOffsetMinimum.activate(move, Printer::zMotion.nominalStepsLocked())')
    ordered(files,'SenseOffsetMinimum.h','if(!minimum_){minimum_=executedZ;return Change::First;}',
            'if(executedZ<minimum_){minimum_=executedZ;resetPending_=true;return Change::Lower;}')
    ordered(files,'PressureFeatures.cpp','clearSense = !controller.offsetEditingLocked() && (lower',
            '|| (!Printer::zMotion.compensationEnabled() && Printer::zOffset.senseMicrometers()));')
    ordered(files,'BedMesh.cpp','InterruptProtectedBlock lock;', 'x=Printer::xyMotion.nominalStepsLocked(X_AXIS);',
            'y=Printer::xyMotion.nominalStepsLocked(Y_AXIS);','z=Printer::zMotion.nominalStepsLocked();',
            'layers.fadeStartSteps(),','result.zCorrectionSteps += offsetSteps;',
            'InterruptProtectedBlock lock;', 'Printer::zMotion.requestCorrection(result.zCorrectionSteps);')
    ordered(files,'ZMotion.h','return motorSteps_ <= -int32_t(minOvertravel_);')
    ordered(files,'ZMotion.cpp','if (!positive)','return isHomed() ? atMinOvertravel() : minSwitchHit();',
            'return pending && !correctionLimited(pending > 0);','return !correctionLimited(pending > 0);',
            'if (correctionLimited(pending > 0))','startPulse(direction);','appliedCorrection_ += direction;')
    ordered(files,'HAL.cpp','if (!PrintLine::hasActiveQueuedMove())','StepExecutor::stepSlowedZCompensation();',
            'cmpWait = StepExecutor::needCmpWait();', 'if (!cmpWait)')


def scaled(mm):
    return sense.f32(sense.f32(mm)*XY)


def moves():
    """Use both real batch constructors, omitting only the device setup."""
    with patch.object(binary.solo_route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        host = binary.Stream(None,None,None)
    ascii_bytes = b''.join(host.batches[:2])
    assert ascii_bytes==(b'G28\nM104 S210\nM105\nG1 Z0.2 F300\nG1 X9.4 F5880\nM400\nM114\nN14 M110*22\n')
    assert int(sense.f32(sense.f32(0.2)*sense.SCALE)+0.5)==Z
    assert len(host.packets)==259 and len(ascii_bytes)==68
    xs = [int(scaled(9.4)+0.5)]
    for i,packet in enumerate(host.packets[:256],1):
        body = packet[:-2]
        assert packet[-2:]==bytes([sum(body)%255,sum(j*b for j,b in enumerate(reversed(body),1))%255])
        flags,extra,n,g,x,e,f = struct.unpack('<HHHHfff',body)
        assert (flags,extra,n,g,x,e,f)==(0x11cd,0,14+i,1,sense.f32(i/5),sense.f32(i/80),5880)
        xs.append(int(scaled(x)+0.5))
    assert len(ascii_bytes+b''.join(host.packets[:3]))==134
    assert len(b''.join(host.packets[3:6]))==66
    return tuple(xs)


def profile():
    """Decode the selected external profile, including X-major depth order."""
    image = fixture.external_mesh()
    head = image[0x4600:0x460e]
    data = image[0x4640:0x4640+286]
    assert image[0x7c00:0x7c04]==struct.pack('<HBB',10,1,0)
    assert struct.unpack('<HBBBBii',head)==(10,1,11,11,0,0,0)
    assert image[0x460e:0x4612]==struct.pack('<I',crc32(data+head))
    grid = struct.unpack('<143H',data)
    x,y = (tuple(int(scaled(mm)) for mm in axis) for axis in (grid[:11],grid[11:22]))
    return local.Profile(x,y,tuple(grid[22+j::11] for j in range(11)))


def travel(xs):
    yield xs[0]
    for a,b in zip(xs,xs[1:]):
        step = 1 if b>a else -1
        yield from range(a+step,b+step,step)


def heights(p,xs,y=0):
    """Include every possible ordered nominal position, including M400."""
    rows = tuple(tuple(-v for v in row) for row in p.depths)
    relief = p.relief
    for x in travel(xs):
        column = tuple(local.sample(p.x,row,x) for row in rows)
        value = local.sample(p.y,column,y)
        assert mesh.shape(value,Z,sense.SCALE,relief)==mesh.shape(value,Z,Z,relief)==value
        yield value


def directed(values):
    """Largest ordered fall and rise. Subsampling and pauses can only reduce them."""
    it = iter(values)
    low = high = next(it)
    fall = rise = 0
    for v in it:
        fall,rise = max(fall,high-v),max(rise,v-low)
        low,high = min(low,v),max(high,v)
    return fall,rise


def bound(p,xs):
    fall,rise = directed(heights(p,xs))
    # For the positive bound only, require exact initial settlement and
    # another confirmed settlement between each two offset increments.
    offsets = [mesh.offset(s,p.reference,p.manual) for s in range(301)]
    assert offsets==sorted(offsets)
    jump = max(v-offsets[max(i-25,0)] for i,v in enumerate(offsets))
    assert jump<=33
    return dict(fall=fall,rise=rise,movableDown=fall,settledUp=rise+jump)


def check(root):
    gate.check(root)
    files = sense.sources(root)
    anchors(files)
    xs,p = moves(),profile()
    assert xs[:4]==(1432,30,61,91) and xs[-1]==7802
    edges = sum(abs(a-b) for a,b in zip(xs,xs[1:]))
    assert edges==9174 and p.relief==24
    first = next(i+14 for i,x in enumerate(xs) if x>p.x[0])
    assert (first,xs[first-15],p.x[0],xs[first-14])==(89,2255,2285,2286)
    early = bound(p,xs[:4])
    all_moves = bound(p,xs)
    assert early==dict(fall=0,rise=0,movableDown=0,settledUp=32)
    assert all_moves==dict(fall=8,rise=6,movableDown=8,settledUp=38)
    assert all_moves['settledUp']<=sense.WAIT and all_moves['movableDown']<=sense.WAIT
    # A pulse reduces the residual before the queue decision in this same Timer1.
    assert not sense.delays(-321,-1,True,False) and sense.delays(-322,-1,True,False)
    return dict(n21=early,throughN270=all_moves,z=Z,edges=edges,firstOutside=first,
                firstKnotMinThroughN17=max(xs[:4]),afterPulseRequired=sense.WAIT+2,
                trajectorySHA256=sha256(struct.pack('<9175h',*heights(p,xs))).hexdigest(),
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:
        raise SystemExit('wait_job.py SOURCE with assertions')
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True))
