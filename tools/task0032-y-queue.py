"""Private Force Limiter sample, nominal RF2000 command-to-queue diagnostic.

Pass the unmodified private file, then the #2943 and #300 checkout roots.
Input is parsed locally as data. No wire protocol, dynamic compensation,
motor timing, physical E/Advance or hardware is simulated. The fixture
retires whole slots synchronously, refilling after each removal.
"""
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

SAMPLE = 'c01ce83a51090674146ebf474d54bdb9867490f546144a82e45d7a74fdcebeb3'
SOURCES = '10d4bbb8667e6688deb83aea493b476fd1fd82a1b7e63e622c02e3cbcea1b50f'
FIXTURE = '4eb94208ca4a7cf604520d5f68f24eed8e0625632721fdb5fe9f02d46e272c9d'
PRINTER = ('fb0d485aeb8155b406af0b8b8a3940b0f0b5ca3780f8a8789806d4a8bb17ce0b',
           'e4de10884eea51671cff7a2f653cde4bc745a368d36a7bc18674fa564b720b88')
TRACE = {40: '269a4d91776546eb828fb57eb6ae1d94b89b9ace524a755c1bbb3395e31d6526',
         8: '91c59623a8624dda306b518f96f7ef4960601dfee097484da15107b702456f94',
         5: '3ba3702318d96c75b3e0abf8cda00f2031aa2e5e9908b3506a709e24f9b6f9d2'}

def inputs(path):
    raw=path.read_bytes()
    assert sha256(raw).hexdigest()==SAMPLE
    layer=0
    rows=[]
    for i,line in enumerate(raw.decode('ascii').splitlines(),1):
        m=re.fullmatch(r'; layer (\d+), Z = [0-9.]+',line)
        if m:
            layer+=1
            assert layer==int(m[1])
        cmd=line.split(';',1)[0].split()
        if not cmd or cmd[0] not in ('G1','G92'): continue
        p={v[0]:v[1:] for v in cmd[1:]}
        assert set(p)<=set('XYZEF') and len(p)==len(cmd)-1
        assert all(float(p[k])>0 for k in set(p)-{'E'})
        reset=cmd[0]=='G92'
        if reset: assert set(p)=={'E'} and float(p['E'])==0
        rows.append('%s %s %d %s %d %s %s\n'%(i,layer,reset,' '.join(p.get(k,'0') for k in 'XYZ'),'E' in p,p.get('E','0'),p.get('F','0')))
    assert layer==44 and len(rows)==320337+6742
    return ''.join(rows).encode()


def once(s, old, new):
    assert s.count(old)==1
    return s.replace(old,new)


def build(root, tmp, pin):
    firmware = root/'Repetier'
    common = sha256()
    for p in sorted(firmware.iterdir()):
        if p.name!='Printer.cpp' and p.suffix in ('.h','.cpp','.hpp','.c','.S'):
            common.update((p.name+' '+sha256(p.read_bytes()).hexdigest()+'\n').encode())
    assert common.hexdigest()==SOURCES and sha256((firmware/'Printer.cpp').read_bytes()).hexdigest()==pin
    paths = ['tests/pause-sense-offset.py','tests/pause-sense-offset.cpp','tests/pause-jog-handoff.inc',
             'tests/scan_settings_variant.py','research/task0039/FastRoot98.h']
    assert sha256(b''.join((root/p).read_bytes() for p in paths)).hexdigest()==FIXTURE
    for p in paths:
        (tmp/p).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(root/p,tmp/p)
    (tmp/'Repetier').symlink_to(firmware, target_is_directory=True)
    cpp=tmp/paths[1]
    # The lifecycle fixture assumes E=0 is absent. This file includes
    # 964 explicit zero targets, so supply presence separately.
    s=once(cpp.read_text(),'bool hasE() const { return E != 0; }',
           'bool explicitE = false; bool hasE() const { return explicitE || E != 0; }')
    s=once(s,'maxXYJerk = 8.0f, maxZJerk = 0.5f','maxXYJerk = MAX_JERK, maxZJerk = MAX_ZJERK')
    s=once(s,'struct PrintLine {','static QueueMoveResult observedResult;\nstruct PrintLine {')
    s=once(s,'return prepareQueueMoveActual(', 'return observedResult=prepareQueueMoveActual(')
    cpp.write_text(s)
    (tmp/'tests/task0044-stream.inc').write_text(CASE)
    # Reuse the pinned source extraction. Compile only the dual-tool model.
    launcher=tmp/paths[0]
    source=launcher.read_text().split('        subprocess.run([*compile_replay,',1)[0]
    source+="""
        subprocess.run([*compile_replay,'-DNUM_EXTRUDER=2','-ffp-contract=off',
                        '-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all',
                        '-o',str(tests.parent/'queue')],check=True)
main()
"""
    launcher.write_text(source)
    subprocess.run([sys.executable,'-B',str(launcher)],check=True)
    return tmp/'queue'


def check(sample, roots):
    data=inputs(sample)
    for pin, root in zip(PRINTER,roots,strict=True):
        with tempfile.TemporaryDirectory() as work:
            exe=build(root.resolve(),Path(work),pin)
            for limit,expected in TRACE.items():
                result=subprocess.run([exe,'queue-grid'],input=f'{limit} 0\n'.encode()+data,
                                      stdout=subprocess.PIPE,check=True)
                assert len(result.stdout)==320283*14*4
                digest=sha256(result.stdout).hexdigest()
                print('Trace',pin[:8],limit,digest,flush=True)
                assert digest==expected
            for line in (151077,153626,156260,164001,171011):
                r=subprocess.run([exe,'queue-grid'],input=f'40 {line}\n'.encode()+data,
                                 stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                m=re.fullmatch(rb'mismatch line (\d+) axis 1 expected (\d+) got (\d+)\n',r.stderr)
                assert r.returncode==3 and m and int(m[1])==line and abs(int(m[2])-int(m[3]))==1
                print('Y control',r.stderr.decode().strip(),flush=True)


CASE = r"""
using namespace Printer;
auto& ring=PrintLine::queue;
PrintLine::replayQueuePublication=true;
ring.clear();
gcodeModes.setRelativeXYZ(false);
gcodeModes.setRelativeEOverride(false);
const float scale[]={XYAXIS_STEPS_PER_MM,XYAXIS_STEPS_PER_MM,ZAXIS_STEPS_PER_MM,EXT0_STEPS_PER_MM};
const float maxF[]={MAX_FEEDRATE_X,MAX_FEEDRATE_Y,MAX_FEEDRATE_Z,EXT0_MAX_FEEDRATE};
const unsigned accel[]={MAX_ACCELERATION_UNITS_PER_SQ_SECOND_X,MAX_ACCELERATION_UNITS_PER_SQ_SECOND_Y,
                        MAX_ACCELERATION_UNITS_PER_SQ_SECOND_Z,EXT0_MAX_ACCELERATION};
assert(scale[0]==152.38f && scale[1]==scale[0] && scale[2]==1280 && scale[3]==280);
for (int a=0;a<4;a++) {
    setStepsPerMm(a,scale[a]);
    axisMMPerSteps_[a]=1.f/scale[a];
    maxFeedrate[a]=maxF[a];
    maxPrintAccelerationStepsPerSquareSecond[a]=maxTravelAccelerationStepsPerSquareSecond[a]=uint32_t(scale[a]*accel[a]);
    directCurrentSteps[a]=0;
    moveTarget.setMachineMM(a,0);
    if(a<3) {
        cartesianPlanner.setAxisSteps(a,0);
        moveTarget.setWorkOffsetMM(a,0);
    }
}
maxSoftEndstopSteps_[0]=std::lround(X_MAX_LENGTH_PRINT*scale[0]);
maxSoftEndstopSteps_[1]=std::lround(Y_MAX_LENGTH*scale[1]);
axisLengthMM[0]=X_MAX_LENGTH_PRINT;
setXAxisSteps(0,0);setYAxisSteps(0,0);setZAxisSteps(0,0);
setEPositionMM(0);
extrusionPlanner.restoreStepRemainder(0);
menuExtrusionFactor=1;
extrusionOutput.setAdvanceEnabled(true);
Extruder::current->advanceL=EXT0_ADVANCE_L;
Extruder::current->maxEJerk=EXT0_MAX_START_FEEDRATE;
assert(axesHomed && extrusionOutput.relaxDelayElapsed() && feedrateMultiply==100);
unsigned limit;
int drop;
assert(std::scanf("%u%d",&limit,&drop)==2 && limit<=MoveQueue::capacity && limit>MoveQueue::warmupLines);
struct Target {int line,layer, pos[4];};
Target fifo[2*MoveQueue::capacity]{};
const unsigned capacity=2*MoveQueue::capacity;
int done[4]{}, pos[4]{}, prevY=0;
unsigned sent=0,used=0,packed=0,grid=0,peak=0,warm=0,zero=0,resets=0,g1=0,ezero=0,efirst=0;
unsigned changes[45]{},stepsY[45]{},solid=0,solidSteps=0,solidTurns=0;
double rawE=0, drift=0;
auto retire=[&](){
    auto& m=*ring.activateFront();
    assert(m.isStepProfileReady() && m.queueTaskId()==QueueTask::None);
    if(m.isWarmUp()) {
        ++warm;
        assert(!used && warm<=MoveQueue::warmupLines);
    } else {
        const bool pair=m.flags & FLAG_REPEAT;
        packed+=pair;
        grid+=bool(m.joinFlags & FLAG_JOIN_GRID);
        const auto n=m.stepsRemaining;
        assert(n>0 && m.primaryAxis<4 && n==m.delta[m.primaryAxis]);
        for(unsigned copy=0;copy<=unsigned(pair);copy++){
            assert(used<sent);
            auto t=fifo[used++%capacity];
            StepExecutor::StepErrors err{};
            err.start(n);
            int sign[4]{};
            for(int a=0;a<4;a++) {
                assert(m.delta[a]>=0 && m.delta[a]<=n && bool(m.delta[a])==m.isMoveOfAxis(a));
                sign[a]=int(m.isPositiveMoveOfAxis(a))-int(m.isNegativeMoveOfAxis(a));
            }
            bool lost=false;
            for(int i=0;i<n;++i)
                for(int a=0;a<4;a++)
                    if(err.advanceQueued(a,m.delta[a],n)) {
                        if(a==1 && t.line==drop && !lost) lost=true;
                        else done[a]+=sign[a];
                    }
            for(int a=0;a<4;a++) if(done[a]!=t.pos[a]){
                std::fprintf(stderr,"mismatch line %d axis %d expected %d got %d\n",t.line,a,t.pos[a],done[a]);
                std::exit(3);
            }
            const bool mid=(t.line>=151075 && t.line<=151595)||(t.line>=153624 && t.line<=154197)
                           ||(t.line>=156258 && t.line<=156898);
            const int turn=sign[1] && prevY && sign[1]!=prevY;
            if(sign[1]) prevY=sign[1];
            changes[t.layer]+=turn;
            stepsY[t.layer]+=m.delta[1];
            if(mid){
                solid+=m.isXOrYMove();
                solidSteps+=m.delta[1];
                solidTurns+=turn;
            }
            efirst+=m.primaryAxis==3 && m.isXOrYMove();
            const auto& p=m.stepProfile;
            static_assert(sizeof(int)==4,"trace requires 32-bit int");
            const int out[]={t.line,done[0],done[1],done[2],done[3],m.primaryAxis,m.dir,m.flags,
                m.joinFlags,p.vStart,p.vMax,p.vEnd,p.advanceL,int(m.lookahead.accelerationPrim)};
            assert(std::fwrite(out,sizeof out,1,stdout)==1);
        }
    }
    ring.retireFront();
    HAL::allowInterrupts();
};
int line,layer,reset,hasE;
float x,y,z,e,f,modal=0,xyz[3]{},oldE=0;
while(std::scanf("%d%d%d%f%f%f%d%f%f",&line,&layer,&reset,&x,&y,&z,&hasE,&e,&f)==9) {
    GCode c;
    c.X=x;c.Y=y;c.Z=z;c.E=e;c.explicitE=hasE;c.F=f;
    if(reset) {
        assert(hasE && !e && c.hasNoXYZ());
        const float carry=extrusionPlanner.stepRemainder();
        setLogicalPosition(&c);
        assert(!moveTarget.machineMM(3) && extrusionPlanner.stepRemainder()==carry);
        oldE=0;
        ++resets;
        continue;
    }
    ++g1;
    if(ring.count()==limit) retire();
    assert(layer>=1 && layer<=44 && ring.count()<limit);
    if(x) xyz[0]=x;
    if(y) xyz[1]=y;
    if(z) xyz[2]=z;
    if(f) modal=f;
    if(hasE) {
        ezero+=!e;
        rawE+=double((e-oldE)*scale[3]);
        oldE=e;
    }
    observedResult=QueueMoveResult::Rejected;
    const bool published=queueGCodeCoordinates(&c);
    assert(observedResult==(published?QueueMoveResult::Published:QueueMoveResult::NoMotion));
    assert(std::fabs(feedrate*60-modal)<0.002f && moveTarget.machineMM(3)==oldE);
    Target t{line,layer,{}};
    for(int a=0;a<3;a++) {
        t.pos[a]=std::lround(xyz[a]*scale[a]);
        assert(cartesianPlanner.lastQueuedSteps(a)==t.pos[a] && moveTarget.machineMM(a)==xyz[a]);
    }
    // The independently accumulated base request must equal signed queue
    // steps plus the retained fractional carry, including across G92.
    const float rem=extrusionPlanner.stepRemainder();
    assert(rem>=-.5f && rem<.5f);
    t.pos[3]=std::lround(rawE-rem);
    drift=std::max(drift,std::fabs(rawE-rem-t.pos[3]));
    assert(drift<0.01);
    const bool motion=!std::equal(pos,pos+4,t.pos);
    if(motion!=published){std::fprintf(stderr,"failed at %d G1 %d\n",line,g1);std::exit(4);}
    if(published) {
        assert(sent-used<capacity);
        fifo[sent++%capacity]=t;
        std::copy(t.pos,t.pos+4,pos);
        peak=std::max(peak,sent-used);
    } else {
        if(line>=151075 && line<=156898) assert(line==153967);
        ++zero;
    }
}
while(ring.count()) retire();
assert(sent==used && sent+zero==g1 && resets==6742 && g1==320337 && warm==4);
assert(zero==54 && ezero==964 && efirst==30 && packed==298);
assert(solid==1642 && solidSteps==334462 && solidTurns==432);
assert(stepsY[20]==654497 && changes[20]==740);
std::fprintf(stderr,"limit %u sent %u paired %u zero %u grid %u peak %u Ezero %u EprimaryXY %u drift %.9g final %d %d %d %d\n",
    limit,sent,packed,zero,grid,peak,ezero,efirst,drift,done[0],done[1],done[2],done[3]);
std::fprintf(stderr,"solid published XY %u Y %u turns %u\n",solid,solidSteps,solidTurns);
for(int k=19;k<=23;k++) std::fprintf(stderr,"layer %d Y %u changes %u\n",k,stepsY[k],changes[k]);
return 0;
"""

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4 or sys.byteorder!='little':
        raise SystemExit('Expected private sample and two checkout roots on a little-endian host')
    check(Path(sys.argv[1]),[Path(p) for p in sys.argv[2:]])
