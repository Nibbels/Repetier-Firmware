"""X44 #2995, conditional queue admission with an active measured profile."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import zqueue_sense as sense

CLEARANCE = 13
MAX_REF = 3276849


def ordered(files,name,*terms):
    tail = files[name]
    for term in terms:
        assert term in tail,(name,term)
        tail = tail.split(term,1)[1]


def anchors(files):
    ordered(files,'BedMeshProfile.h','manualLimitMicrometers = 10000;',
            'formatVersion = 10;', 'maxSlots = 9;', 'return x >= 2 && y >= 2')
    ordered(files,'BedMeshProfileGrid.h','reference < INT16_MIN || reference >= INT16_MAX',
            'if (!validCoordinates(', 'const uint16_t depth = cells_[x][y];',
            'if (depth > relief) relief = depth;',
            'if (!hasTop || int32_t(referenceZSteps_) - relief < INT16_MIN)', 'reliefSteps_ = relief;')
    ordered(files,'BedMeshState.h','return referenceZSteps_;',
            'return short(int32_t(referenceZSteps_) - reliefSteps_);')
    ordered(files,'BedMeshInterpolation.h',
            'lowDepth + BedCompensation::scaledDelta(int32_t(highDepth-lowDepth), distance, width)',
            'current <= previous) return false;', 'if (position > start)', 'if (position <= end)',
            'uint32_t(position) - uint32_t(start), uint32_t(end) - uint32_t(start)',
            'return {low, low, 0, 0};', 'front = column.depth(-long(cells_',
            'back = column.depth(-long(cells_', 'return row.depth(front, back);')
    ordered(files,'PrintLayers.h','fadeMultiplier = 20;', 'fadeStartSteps_ +',
            '(meshMaxSteps - meshMinSteps) * fadeMultiplier')
    ordered(files,'BedCompensation.h','if (!width || !delta || !distance) return 0;',
            'distance <= UINT16_MAX', '(magnitude * distance) / width',
            '(uint64_t(magnitude) * distance) / width', 'delta < 0 ? -int32_t(scaled) : int32_t(scaled)',
            'zeroZClearanceSteps = 13;', 'if (z < 0)', 'geometry.meshTopSteps + zeroZClearanceSteps',
            'if (z >= geometry.fadeEndSteps)', 'return {geometry.meshTopSteps, extraExtrusion};',
            'if (z <= geometry.fadeStartSteps)', 'bedDepth + (z == 0 ? zeroZClearanceSteps : 0)',
            'localDelta = bedDepth - geometry.meshTopSteps;',
            'remainingFade = uint32_t(geometry.fadeEndSteps) - uint32_t(z);',
            'geometry.meshTopSteps + scaledDelta(localDelta, remainingFade, fadeSpan)')
    ordered(files,'BedMesh.cpp','layers.fadeEndSteps(int32_t(bedMeshHighestZSteps()), bedMeshLowestZSteps())',
            'layers.currentLayerSteps(),','0, // only relative shape fades',
            'return getZMeshShape(x,y);','result.zCorrectionSteps += offsetSteps;')
    ordered(files,'StepExecutor.cpp','void StepExecutor::stepSlowedZCompensation()',
            'if (Printer::zMotion.stepCorrection())', 'bool StepExecutor::needCmpWait()',
            'Printer::printJob.machineFaulted() || Printer::zMotion.scanInProgress()',
            '!motorWake.readyFor(4) && !Printer::isAxisHomed(Z_AXIS)',
            'return Printer::zMotion.correctionDelaysQueue();')


def offset(s,reference=0,manual=0):
    """Single quantization of reference (1/128 µm), manual and Sense (µm)."""
    if not all(type(v) is int for v in (s,reference,manual)) or not (
            0<=s<=300 and abs(reference)<=MAX_REF and abs(manual)<=10000):
        raise ValueError('Offset outside the checked range')
    fine = reference+128*(manual+s)
    product = sense.f32(sense.f32(fine)*sense.SCALE)
    value = sense.f32(product/128000)
    assert abs(product-fine*sense.SCALE)<=256
    result = int(abs(value)+0.5)
    assert result==(abs(fine)+50)//100
    return -result if value<0 else result


def interpolate(a,b,d,w):
    """One truncated interpolation, also used to fade towards zero."""
    if not all(type(v) is int for v in (a,b,d,w)) or not (
            -65535<=a<=0 and -65535<=b<=0 and 0<=d<=w<2**32):
        raise ValueError('Invalid depth or span')
    product = abs(b-a)*d
    assert product < (2**32 if d<=65535 else 2**48)
    change = product//w if w else 0
    result = a+change if b>=a else a-change
    assert min(a,b)<=result<=max(a,b)
    return result


def shape(local,z,start,relief):
    if not all(type(v) is int for v in (local,z,start,relief)) or not (
            -65535<=-relief<=local<=0 and 1<=start<=sense.SCALE and -2**31<=z<2**31):
        raise ValueError('Invalid shape or fade')
    end = start+20*relief
    if z<0:
        return CLEARANCE
    if z>=end:
        return 0
    if z<=start:
        return local+(CLEARANCE if not z else 0)
    return interpolate(0,local,end-z,end-start)


def interval(relief,low=0,high=180,reference=0,manual=0,positive=False):
    """Full band for all publications. Both inherited values must fit too."""
    if (not all(type(v) is int for v in (relief,low,high)) or type(positive) is not bool
            or low>high or not 0<=relief<=65535):
        raise ValueError('Invalid mesh envelope')
    ref_steps = offset(0,reference)
    if not -32768<=ref_steps-relief<=ref_steps<32767:
        raise ValueError('Mesh outside signed16')
    return offset(low,reference,manual)-relief,offset(high,reference,manual)+(0 if positive else CLEARANCE)


def allowance(spread):
    return dict(anyZ=sense.WAIT-spread-CLEARANCE,positiveZ=sense.WAIT-spread)


def check(root: Path):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    files = sense.sources(Path(root))
    sense.writes(files)
    sense.anchors(files)
    anchors(files)
    for name,old,new in (
            ('BedMeshProfileGrid.h','if (depth > relief)','if (depth < relief)'),
            ('BedMeshInterpolation.h','if (position <= end)','if (position >= end)'),
            ('BedCompensation.h','zeroZClearanceSteps = 13;', 'zeroZClearanceSteps = 14;'),
            ('BedCompensation.h','(uint64_t(magnitude) * distance)', '(magnitude * distance)'),
            ('BedMesh.cpp','0, // only relative shape fades', '1, // only relative shape fades')):
        assert files[name].count(old)==1
        try:
            anchors(files | {name:files[name].replace(old,new)})
        except AssertionError:
            continue
        raise AssertionError(('accepted source change',name,old))
    # Product error <= 256, division error <= half an ulp below 65536.
    # A half-step has even fine and an exact product and quotient.
    max_fine = MAX_REF+128*10300
    assert max_fine*5<2**25 and max_fine/100+1<65536
    assert 256/128000+1/512<1/100
    assert 65535**2<2**32 and 65535*(2**32-1)<2**48
    assert all(offset(s)==sense.target(s) for s in range(301))
    stock = offset(180)-offset(0)
    shifted = offset(180,manual=-2)-offset(0,manual=-2)
    assert (stock,shifted)==(230,231) and 128*180+100<100*(shifted+1)
    for low,high,manual,spread in ((0,0,0,0),(0,180,0,stock),(0,180,-2,shifted)):
        for positive in (False,True):
            relief = sense.WAIT-spread-(0 if positive else CLEARANCE)
            a,b = interval(relief,low,high,0,manual,positive)
            assert b-a==sense.WAIT
            for goal,applied in ((a,b),(b,a)):
                assert not sense.delays(goal,applied,True,False)
            for z in (-1,0,1,1280,1281,1279+20*relief,1280+20*relief):
                for local in (-relief,0):
                    assert -relief<=shape(local,z,1280,relief)<=(0 if z>0 else CLEARANCE)
    # A lower corner of a 2x2 measured grid. One successful step, travel still free.
    front = interpolate(0,-322,100,100)
    goal = shape(interpolate(front,0,0,0),640,1280,322)+offset(0)
    assert goal==-322 and sense.delays(goal,-1,True,False)
    assert not sense.delays(goal,-1,True,True)
    return dict(wait=sense.WAIT,fixed=allowance(0),stock=allowance(stock),
                shifted=allowance(shifted),waitPending=goal+1,conditional=True,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:
        raise SystemExit('wait_mesh.py SOURCE with assertions')
    print('WAIT_MESH',check(Path(sys.argv[1])))
