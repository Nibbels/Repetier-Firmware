"""Generate real X/E pairs from decoded synthetic G1 fields under the host fixture.

Usage: python3 task0032-real-pair.py CHECKOUT Y_QUEUE_SCRIPT
Never reads a print file. The same RF2000 build checks two E periods under
different allowed calibrations. 65-byte rows follow the AVR PrintLine layout.
This is no AVR timing, serial framing or physical driver test.
"""
from pathlib import Path
from hashlib import sha256
import json
import runpy
import struct
import subprocess
import sys
import tempfile

SOURCE='5ababedffd29f09d7b2cca97313f53318c39e98855d17859781db362fe54b778'
HARNESS='9aff2d78927cf559df76a688539016c52cec66277cd9304a43cd8216677887fd'

def assemble(root, harness, work):
    assert sha256(harness.read_bytes()).hexdigest()==HARNESS
    m=runpy.run_path(str(harness))
    def fixture(s,fw):
        s=m['executor_fixture'](s,fw)
        s=m['once'](s,'#include "ExtrusionOutput.h"',
            '#define private public\n#include "ExtrusionOutput.h"\n#undef private')
        return m['once'](s,'constexpr float maxXYJerk = MAX_JERK, maxZJerk = MAX_ZJERK;',
                            'float maxXYJerk = MAX_JERK, maxZJerk = MAX_ZJERK;')
    build=m['build']
    assert m['E_WAIT']==SOURCE
    build.__globals__.update(executor_fixture=fixture,
        SETUP=m['SETUP'].split('extrusionOutput.setAdvanceEnabled(true);')[0],
        EVENTS=CASE,PRODUCE='',EVENT_CHECKS='',SUMMARY='')
    return build(root,work,m['PRINTER'][1],events=True)

def test(exe,first,jerk,join,ticks):
    if first==7:
        scale,accel,feed,limit=152.35,1500.3,1969,46 if ticks==36 else 41.5
        x1,x2=0.046,0.079
    else:
        scale,accel,feed,limit=150,1523.8,2000,47 if ticks==36 else 42
        x1,x2=0.039,0.072
    commands=[(0,2*k/scale,60) for k in range(1,11)]+[(x1,26/scale,feed),(x2,32/scale,0)]
    stream=f'{jerk} {scale} {accel} {limit} {ticks} {first} {join}\n'
    stream+=''.join(f'{x:.3f} {e:.5f} {f}\n' for x,e,f in commands)
    out=subprocess.check_output([exe,'queue-grid'],input=stream.encode())
    assert len(out)==2*65
    slots=[out[:65],out[65:]]
    for j,b in enumerate(slots):
        # Assert every non-float field using the explicit little-endian schema.
        x=(first,5)[j]
        assert struct.unpack_from('<4B4i',b)==((143,141)[j],0,0 if x>6 else 3,159,x,0,0,6)
        assert struct.unpack_from('<I4HiB',b,48)==(228570,5000,join if j else 0,0 if j else join,0,max(x,6),0)
    return dict(first=first,jerk=jerk,join=join,interval=ticks,eScale=scale,eAccel=accel,eMax=limit,
                fields=[f'G1'+(f' X{x:.3f}' if x else '')+f' E{e:.5f}'+(f' F{f}' if f else '') for x,e,f in commands],
                slots=[b.hex() for b in slots])

CASE=r"""
float escale,ea,efeed;
unsigned expectedPeriod,first,join;
assert(std::scanf("%f%f%f%f%u%u%u",&maxXYJerk,&escale,&ea,&efeed,&expectedPeriod,&first,&join)==7);
assert(maxXYJerk>=1 && maxXYJerk<=33.3f && efeed<=99.99999f && efeed>=EXT0_MAX_START_FEEDRATE);
assert(MotionNumericDomain::toolCalibration(escale,ea,0.25f,1.0f));
setStepsPerMm(E_AXIS,escale);
axisMMPerSteps_[E_AXIS]=1.f/escale;
maxPrintAccelerationStepsPerSquareSecond[E_AXIS]=maxTravelAccelerationStepsPerSquareSecond[E_AXIS]=uint32_t(escale*ea);
const uint32_t interval=PhysicalEClock::prepareInterval(efeed,escale);
assert(interval==expectedPeriod && ea>0 && ea<=10000);
maxFeedrate[E_AXIS]=std::min(efeed,250000.f/(interval*escale));
Extruder::current->advanceL=0;
Extruder::current->maxEJerk=EXT0_MAX_START_FEEDRATE;
assert(Extruder::motionJerk()>=1.41f*ea*std::sqrt(2.0f/(escale*ea)));
Printer::applyAdvanceSettings();
assert(!extrusionOutput.advanceEnabled());
extrusionOutput.setStepInterval(interval);
zMotion.disableCompensationLocked();zMotion.clearScanAndCorrection();zMotion.setMotorReference(0);
extrusionCompensation.reset();
extrusionCompensation.publishRatio(ExtrusionCompensation::prepareRatio(1.f/32));
for(unsigned a=0;a<2;a++) xyMotion.setMotorSteps(a,0);
motorWake.afterAsserted(15,0);
motorWake.service(MotorWake::settleTicks);
for(int k=0;k<12;++k) {
    GCode c;
    assert(std::scanf("%f%f%f",&c.X,&c.E,&c.F)==3);
    c.explicitE=true;
    assert(queueGCodeCoordinates(&c));
    assert(observedResult==QueueMoveResult::Published);
    assert(ring.count()==5+k);
}
auto tick=[&](){
    HAL::forbidInterrupts();
    const long delay=StepExecutor::performQueueMove();
    HAL::allowInterrupts();
    assert(delay>0 && !Printer::printJob.machineFaulted());
    settleECompare(); // quiescent between calls, no modeled elapsed time
};
for(int count=0;ring.count()>2;++count) {
    assert(count<100);
    auto& p=ring.slot(ring.readIndex());
    assert(p.isWarmUp()||p.isEOnlyMove());
    tick();
}
assert(ring.count()==2 && !ring.active() && ring.readIndex()==14 && ring.writeIndex()==16);
assert(!StepExecutor::queuedRate && StepExecutor::directionOwner==StepExecutor::DirectionOwner::Queued);
assert(Extruder::current->deliveredSteps==20 && extrusionCompensation.remainderUnits()==20*(1<<18));
assert(!extrusionOutput.pendingSteps() && !extrusionOutput.cooldownRemaining_ && extrusionOutput.direction_==1);
for(int j=0;j<2;++j) {
    auto& m=ring.slot(ring.readIndex()+j);
    const auto& p=m.stepProfile;
    assert((j?p.vStart:p.vEnd)==join && m.delta[0]==int(j?5:first));
    // PrintLine AVR layout: explicit members, never host ABI or padding.
    uint8_t bytes[65];
    uint8_t cursor=0;
    auto put=[&](uint32_t v,unsigned n) {
        while(n--) {
            assert(cursor<sizeof bytes);
            bytes[cursor++]=uint8_t(v);
            v>>=8;
        }
    };
    put(m.joinFlags,1); put(m.flags,1); put(m.primaryAxis,1); put(m.dir,1);
    for(int a=0;a<4;a++)put(m.delta[a],4);
    const auto& l=m.lookahead;
    for(float f:{m.fullSpeed,l.speedX,l.speedY,l.speedZ,l.speedE,l.invFullSpeed,l.distance})
        put(MotionNumericDomain::bits(f),4);
    put(l.accelerationPrim,4);
    put(p.vMax,2); put(p.vStart,2); put(p.vEnd,2); put(p.advanceL,2);
    put(m.stepsRemaining,4); put(m.task,1);
    assert(cursor==65);
    assert(std::fwrite(bytes,1,65,stdout)==65);
}
for(int count=0;ring.count();++count) {
    assert(count<100);
    tick();
}
assert(xyMotion.motorSteps(0)==int(first+5) && Extruder::current->deliveredSteps==33);
assert(!extrusionCompensation.remainderUnits() && !extrusionOutput.pendingSteps());
return 0;
"""

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3: raise SystemExit(__doc__)
    with tempfile.TemporaryDirectory() as work:
        exe=assemble(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(work))
        cases=[]
        for first in (6,7):
            for jerk,join in (((1.079,950),(1.088,958),(1.5,1335),(1.51,1344),(1.52,1353)) if first==7 else ((1.079,950),(1.088,958))):
                results=[test(exe,first,jerk,join,period) for period in (36,40)]
                assert results[0]['slots']==results[1]['slots']
                cases.extend(results)
        print(json.dumps(cases,indent=2))
