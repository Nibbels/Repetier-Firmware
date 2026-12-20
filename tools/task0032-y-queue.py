"""Private Force Limiter sample, nominal RF2000 command-to-queue diagnostic.

Pass the private file, then the #2943 and #300 or #301 checkout roots.
Input is parsed locally as data. No wire protocol, dynamic compensation,
motor timing, physical E/Advance or hardware is simulated. The fixture
refills after each slot removal. Alternatively:
  --events PRIVATE_SAMPLE CHECKOUT_CANDIDATE
  --events-base PRIVATE_SAMPLE CHECKOUT_2943
Each mode executes each production StepExecutor queue event on the host. Motor
channels are assumed ready, end switches open, corrections zero and
Timer0 COMPA serviced to quiescence after each event. No AVR timing.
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
E_WAIT = '5ababedffd29f09d7b2cca97313f53318c39e98855d17859781db362fe54b778'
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


def build(root, tmp, pin, events=False):
    firmware = root/'Repetier'
    common = sha256()
    for p in sorted(firmware.iterdir()):
        if p.name!='Printer.cpp' and p.suffix in ('.h','.cpp','.hpp','.c','.S'):
            common.update((p.name+' '+sha256(p.read_bytes()).hexdigest()+'\n').encode())
    # Only the G1 candidate may also carry the reviewed E calibration
    # and physical suffix changes. This fixture drains E at each event.
    assert common.hexdigest() in ((SOURCES, E_WAIT) if pin == PRINTER[1] else (SOURCES,))
    assert sha256((firmware/'Printer.cpp').read_bytes()).hexdigest()==pin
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
    if events: s=executor_fixture(s,firmware)
    cpp.write_text(s)
    body=SETUP+(EVENTS if events else QUEUE)+PRODUCE+(EVENT_CHECKS if events else '')+SUMMARY
    (tmp/'tests/task0044-stream.inc').write_text(body)
    # Reuse the pinned source extraction. Compile only the dual-tool model.
    launcher=tmp/paths[0]
    source=launcher.read_text().split('        subprocess.run([*compile_replay,',1)[0]
    source+="""
        subprocess.run([*compile_replay,'-DNUM_EXTRUDER=2','-ffp-contract=off',
                        '-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all',
                        '-o',str(tests.parent/'queue')],check=True)
main()
"""
    if events: source=executor_launcher(source)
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


SETUP = r"""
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
"""

QUEUE = r"""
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
"""

PRODUCE = r"""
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
"""

SUMMARY = r"""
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

def executor_fixture(s,firmware):
    motion=(firmware/'Motion.h').read_text()
    printer=(firmware/'Printer.h').read_text()
    def clip(text, start, end):
        i=text.index(start)
        return text[i:text.index(end,i+1)]
    # Restore the complete production executor instead of fixture substitutes.
    s=once(s,clip(s,'bool hasQueuedOvertravel() { return false;', 'struct UIDisplay {'),
           '#define private public\n#include "StepExecutor.h"\n#undef private\n'
           'static inline bool hasQueuedOvertravel();\nbool queueMoving=false;\n')
    s=s.replace('StepExecutor::queueMoving','queueMoving')
    s=once(s,'struct Extruder {','struct Extruder {\n    static void assertEnable() { assert(false); }')
    s=once(s,clip(s,'    bool isAbortAtEndstops() const', '    int32_t delta[4]'),'')
    s=once(s,clip(s,'    uint8_t warmupDepth = 0;', '    void setAxisSteps(uint8_t'),
           clip(motion,'    inline uint8_t getWaitForXLinesFilled()', '    inline void block()'))
    s=once(s,clip(s,'    bool isMoveOfAxis(uint8_t axis) const', '    static PrintLine direct;'),
          clip(motion,'    inline bool isAbortAtEndstops()', '    inline bool isNominalMove()')
          +clip(motion,'    inline bool isXPositiveMove()', '    static const MoveQueue& queuedMoves()')
            .replace('Move() {','Move() const {')
            .replace('isPositiveMoveOfAxis(uint8_t axis) {','isPositiveMoveOfAxis(uint8_t axis) const {')
          +clip(motion,'    static bool mechanicalRetreatActive()', '    static bool hasStoppableDirectMove()'))
    s=once(s,'bool isXYMaxEndstopHitLocked(uint8_t axis) { return xyMaxHit[axis]; }',
          clip(printer,'    static INLINE bool isXYMaxEndstopHitLocked(', '    static INLINE bool areAllSteppersDisabled()')
          .replace('static INLINE','inline'))
    s=once(s,'bool fixtureZDirection',r"""
enum { X_DIR_PIN=8, Y_DIR_PIN, X_STEP_PIN, Y_STEP_PIN };
bool direction[2]{}, highStep[2]{};
int observed[2]{}, currentLine=0, inject=0, ySign=0;
unsigned rises[2]{}, dirWrites[2]{}, yTurns=0;
bool fixtureZDirection""")
    s=once(s,'bool READ(int pin) {',r"""
bool READ(int pin) {
    if (pin==X_DIR_PIN || pin==Y_DIR_PIN) {
        const bool flip = pin==Y_DIR_PIN && currentLine==-inject && inject<0;
        return direction[pin-X_DIR_PIN] ^ flip;
    }""")
    s=once(s,'void WRITE(int pin, bool high) {',r"""
void WRITE(int pin, bool high) {
    if(pin==X_DIR_PIN || pin==Y_DIR_PIN) {
        const int a=pin-X_DIR_PIN;
        assert(!highStep[0] && !highStep[1]);
        direction[a]=high;
        ++dirWrites[a];
        return;
    }
    if(pin==X_STEP_PIN || pin==Y_STEP_PIN) {
        const int a=pin-X_STEP_PIN;
        if(high) {
            assert(!highStep[a] && dirWrites[a]);
            const int sign=(direction[a] ^ (a==1?INVERT_Y_DIR:INVERT_X_DIR))?1:-1;
            if(a!=1 || inject!=currentLine) observed[a]+=sign;
            ++rises[a];
            if(a==1) {
                yTurns+=ySign && ySign!=sign;
                ySign=sign;
            }
        }
        highStep[a]=high;
        return;
    }""")
    s=once(s,'MotorWake motorWake;',r"""
namespace Calibration { ScanSession scanSession; }
namespace Printer {
void assertXStepper(){assert(false);}
void assertYStepper(){assert(false);}
void assertZStepper(){assert(false);}
""" + clip(printer,'    static INLINE void setXDirection(', '    static INLINE uint8_t isAxisHomed(')
          .replace('static INLINE','inline') + '}\n' +
          clip((firmware/'HAL.h').read_text(),'constexpr unsigned int stepperEnableDelayMs =','\n'))
    s=once(s,'move->warmupDepth','move->getWaitForXLinesFilled()')
    return s


def executor_launcher(source):
    source=once(source, '    with TemporaryDirectory(prefix=', '''    fragments=[item for item in fragments if not item.startswith((
        "static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(",
        "inline void StepExecutor::updateAdvanceSteps(",
        "template <int8_t limitDirection>",
        "void ZMotion::configureTravel(",
        "bool ZMotion::correctionLimited(",
        "int32_t ZMotion::stepCorrection("))]
    fragments.extend([z_motion[z_motion.index("void ZMotion::configureTravel("):],
                      executor[executor.index("static_assert(X_AXIS == 0"):]])
    with TemporaryDirectory(prefix=''')
    return source


EVENTS = r"""
zMotion.disableCompensationLocked();zMotion.clearScanAndCorrection();zMotion.setMotorReference(0);
extrusionCompensation.reset();
for(unsigned a=0;a<2;a++) xyMotion.setMotorSteps(a,0);
motorWake.afterAsserted(15,0);
motorWake.service(MotorWake::settleTicks);
inject=drop;
unsigned nslot=0,joins=0,stops=0,repY=0,repTurns=0,repSolid=0,repeated=0;
bool previousPair=false;
unsigned repeated20=0, repeatTurn20=0;
int secondExample=0, turnExample=0;
auto tick=[&](){
    HAL::forbidInterrupts();
    const long delay=StepExecutor::performQueueMove();
    HAL::allowInterrupts();
    assert(delay>0 && !Printer::printJob.machineFaulted());
    settleECompare(); // E COMPA exhausted after every invocation, no timing model.
    assert(!highStep[0] && !highStep[1] && !fixtureZStep);
};
auto retire=[&](){
    const unsigned depth=ring.count();
    auto& m=ring.slot(ring.readIndex());
    assert(m.isStepProfileReady() && m.queueTaskId()==QueueTask::None);
    if(m.isWarmUp()) {
        assert(!used && ++warm<=MoveQueue::warmupLines);
        tick();
    } else {
        const bool pair=m.flags & FLAG_REPEAT;
        packed+=pair;
        grid+=bool(m.joinFlags & FLAG_JOIN_GRID);
        if(!ring.active()) tick();
        do {
            assert(used<sent && ring.active()==&m);
            const auto t=fifo[used++%capacity];
            currentLine=t.line;
            const auto n=m.stepsRemaining;
            const bool second=m.flags & FLAG_REPEAT_DONE;
            const bool first=pair && !second;
            assert(n>0 && m.primaryAxis<4 && n==m.delta[m.primaryAxis]);
            const bool mid=(t.line>=151075 && t.line<=151595)||(t.line>=153624 && t.line<=154197)
                           ||(t.line>=156258 && t.line<=156898);
            int sign[4],dist[4];
            for(int a=0;a<4;a++) {
                dist[a]=std::abs(t.pos[a]-done[a]);
                sign[a]=(t.pos[a]>done[a])-(t.pos[a]<done[a]);
                assert(dist[a]==m.delta[a] && dist[a]<=n);
                assert(sign[a]==int(m.isPositiveMoveOfAxis(a))-int(m.isNegativeMoveOfAxis(a)));
            }
            const unsigned turnsBefore=yTurns,stepsBefore=rises[1];
            for(int k=1;k<=n;k++) {
                assert(ring.active()==&m && m.stepsRemaining==n-k+1);
                tick();
                ++nslot;
                const int nominal[]={xyMotion.nominalSteps(0),xyMotion.nominalSteps(1),zMotion.nominalSteps(),
                                     Extruder::current->deliveredSteps+extrusionOutput.nominalBalanceLocked()};
                for(int a=0;a<4;a++) {
                    // Independent integer prefix formula including centered XYZ ties and zero-phase E.
                    const int bias=a==3?n-1:(n-1)/2;
                    const int expect=done[a]+sign[a]*int((int64_t(k)*dist[a]+bias)/n);
                    const int motor=a<2?xyMotion.motorSteps(a):a==2?zMotion.motorSteps():nominal[3];
                    const int stub=a<2?observed[a]:motor;
                    if(nominal[a]!=expect || motor!=expect || stub!=expect) {
                        std::fprintf(stderr,"mismatch line %d event %d axis %d expected %d nominal %d motor %d pin %d\n",
                                     currentLine,k,a,expect,nominal[a],motor,stub);
                        std::exit(3);
                    }
                }
            }
            const unsigned turn=yTurns-turnsBefore, sy=rises[1]-stepsBefore;
            assert(sy==unsigned(dist[1]) && turn==unsigned(sign[1] && prevY && sign[1]!=prevY));
            if(sign[1]) prevY=sign[1];
            if(pair || previousPair) repTurns+=turn;
            if(pair && mid) ++repSolid;
            if(mid) assert(!previousPair || !turn);
            if(first && sy) ++repY;
            if(second) ++repeated;
            if(second && t.layer==20) ++repeated20;
            if((previousPair || pair) && t.layer==20) repeatTurn20+=turn;
            if(second && sy && !secondExample) secondExample=t.line;
            if(previousPair && turn && !turnExample) turnExample=t.line;
            previousPair=pair;
            changes[t.layer]+=turn;
            stepsY[t.layer]+=sy;
            if(mid){
                solid+=dist[0] || dist[1];
                solidSteps+=sy;
                solidTurns+=turn;
            }
            efirst+=m.primaryAxis==3 && (dist[0] || dist[1]);
            if(first) {
                assert(ring.active()==&m && ring.count()==depth && (m.flags&FLAG_REPEAT_DONE));
                assert(m.stepsRemaining==n);
            } else {
                assert(ring.active()!=&m && ring.count()==depth-1);
                joins+=bool(ring.active());stops+=!ring.active();
            }
            std::copy(t.pos,t.pos+4,done);
        } while(ring.count()==depth);
    }
    assert(ring.count()==depth-1);
};
"""


EVENT_CHECKS = r"""
std::fprintf(stderr,"events %u X %u Y %u turns %u DIR %u/%u repeat %u withY %u solidCopies %u adjacentTurns %u joins %u stops %u\n",
  nslot,rises[0],rises[1],yTurns,dirWrites[0],dirWrites[1],repeated,repY,repSolid,repTurns,joins,stops);
assert(repeated==packed && !xyMotion.hasQueuedOvertravel());
std::fprintf(stderr,"L20 paired %u adjacentTurns %u secondExample %d turnExample %d\n",repeated20,repeatTurn20,secondExample,turnExample);
assert(nslot==23383575 && rises[0]==10648989 && rises[1]==18450182 && yTurns==21361);
assert(dirWrites[0]==306740 && dirWrites[1]==307549);
assert(repY==250 && repSolid==0 && repTurns==82 && joins==306265 && stops==13720);
assert(repeated20==4 && repeatTurn20==2 && secondExample==1737 && turnExample==13582);
"""

def check_events(sample, root, pin):
    data=inputs(sample)
    with tempfile.TemporaryDirectory() as work:
        exe=build(root.resolve(),Path(work),pin,events=True)
        for limit in (40,8,5):
            subprocess.run([exe,'queue-grid'],input=f'{limit} 0\n'.encode()+data,check=True)
        for line in (1737,13582,151077,153626,156260,164001,171011):
            for injected in (line,-line):
                r=subprocess.run([exe,'queue-grid'],input=f'40 {injected}\n'.encode()+data,
                                 stderr=subprocess.PIPE)
                match=re.fullmatch(rb'mismatch line (\d+) event (\d+) axis 1 expected (\d+) nominal (\d+) motor (\d+) pin (\d+)\n',r.stderr)
                assert r.returncode==3 and match
                where,k,expect,nominal,motor,pin=map(int,match.groups())
                assert where==line and k>=1 and nominal==motor
                if injected>0: assert abs(expect-pin)==1 and nominal==expect
                else: assert pin==expect and abs(expect-motor)==2
                print('Y control',r.stderr.decode().strip(),flush=True)



if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4 or sys.byteorder!='little':
        raise SystemExit('Expected PRIVATE_SAMPLE BASE PR or --events PRIVATE_SAMPLE PR or --events-base PRIVATE_SAMPLE BASE on a little-endian host')
    if sys.argv[1] in ('--events','--events-base'):
        check_events(Path(sys.argv[2]),Path(sys.argv[3]),PRINTER[int(sys.argv[1]=='--events')])
    else:
        check(Path(sys.argv[1]),[Path(p) for p in sys.argv[2:]])
