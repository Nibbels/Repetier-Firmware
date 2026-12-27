"""RF2000-X44 host-only E admission test. Reuse current-direct-energy-replay --out."""
from pathlib import Path
import subprocess
import sys
import tempfile


TEST = r'''
#include <set>
static unsigned trials=0, retries=0, exact=0, suppressed=0;
#define CHECK(ok) do { if(!(ok)){fprintf(stderr,"%s owner=%u n=%d delta=%d phase=%d sign=%d advance=%d fault=%d\n",#ok,unsigned(owner),n,e,phase,sign,advance,fault);exit(7);} }while(0)
template<uint8_t owner>
void probe(int32_t n,int32_t e,int32_t phase,int sign,bool advance,bool fault){
    constexpr bool q=owner==FOR_QUEUE;
    reset(X_AXIS,100);armed=false;Printer::pause.running=true;Printer::pause.recorded=0;
    auto& out=Printer::extrusionOutput;
    out.advanceEnabled_=advance;
    out.leadSteps_=advance?21:0;
    PrintLine local{};
    PrintLine& m=q?local:PrintLine::direct;
    m.flags=0;m.dir=0;m.primaryAxis=X_AXIS;m.stepsRemaining=n;
    m.delta[X_AXIS]=n;m.delta[Y_AXIS]=m.delta[Z_AXIS]=0;m.delta[E_AXIS]=e;
    m.setMoveOfAxis(X_AXIS);m.setMoveOfAxis(E_AXIS);m.setPositiveDirectionForAxis(X_AXIS);
    if(sign>0)m.setPositiveDirectionForAxis(E_AXIS);
    positive[X_AXIS]=true;
    m.stepProfile={};m.stepProfile.vMax=5000;
    StepExecutor::directPrimarySteps=123;
    StepExecutor::queuedPrimarySteps=123;
    if(q){
        m.lookahead.accelerationPrim=228570;
        StepExecutor::directionOwner=StepExecutor::DirectionOwner::Queued;
        StepExecutor::queuedPrimarySteps=n;StepExecutor::stepErrors[owner].start(n);
        queueOccupied=true;Printer::digitCompensation.scale=0;
        InterruptProtectedBlock lock;HAL::allowInterrupts();assert(StepExecutor::startQueuedEnergy(m));
    }else{
        m.task=DIRECT_PREPARED;
        m.directProfile=PreparedDirectProfile::prepare(5000,0,228570,false);
        Printer::xyMotion.requestDirect(X_AXIS,n);
        StepExecutor::directionOwner=StepExecutor::DirectionOwner::None;
        InterruptProtectedBlock lock;assert(StepExecutor::performDirectMove()>0);
        assert(m.task==DIRECT_RUNNING);
    }
    // Probe a normalized phase directly, including sparse denominators without
    // running billions of unrelated X slots. The phase oracle uses wide modulo.
    auto& errors=StepExecutor::stepErrors[owner];
    errors.value[E_AXIS]=phase;
    const auto prior=errors;
    const auto& clock=StepExecutor::stepClocks[owner];
    const auto old=clock;
    const auto rate=StepExecutor::queuedRate;
    const auto period=StepExecutor::stepIntervalTicks;
    auto& comp=Printer::extrusionCompensation;
    auto slot=[&](){InterruptProtectedBlock lock;return StepExecutor::performMove<owner>(&m);};
    const bool due=phase<e;
    const bool suffix=!q&&!advance;
    // Leave room for only ONE pulse, then introduce one physical credit.
    int debt=advance?out.leadSteps_+(sign>0?16383:-32766):sign;
    out.debt=debt;
    if(due||suffix){
        for(int i=0;i<3;++i){
            CHECK(slot()==(suffix?1000:512));
            CHECK(m.stepsRemaining==n && pulses==0 && physical[X_AXIS]==100);
            CHECK(motor(X_AXIS)==100 && nominal(X_AXIS)==100 && ledger(X_AXIS).steps()==0);
            CHECK(out.debt==debt && !out.publications && !comp.base && !comp.extra && !Printer::pause.recorded);
            for(int a=0;a<4;++a)CHECK(errors.value[a]==prior.value[a]);
            CHECK(clock.steps==old.steps && clock.ticks==old.ticks && clock.peak==old.peak && clock.epochs==old.epochs);
            CHECK(StepExecutor::queuedRate==rate && StepExecutor::stepIntervalTicks==period);
            ++retries;
        }
        debt-=sign;out.debt=debt;
    }
    // Inject at the first HAL window after the reservation on the accepted slot.
    if(fault){HAL::leaseVisits=0;HAL::leaseInjectAt=2;}
    CHECK(slot()>0);
    CHECK(HAL::leaseFault==fault);
    CHECK(m.stepsRemaining==n-1 && pulses==1 && physical[X_AXIS]==101 && motor(X_AXIS)==101);
    CHECK(nominal(X_AXIS)==100+q && ledger(X_AXIS).steps()==!q);
    CHECK(errors.value[E_AXIS]==(int64_t(phase)+n-e)%n);
    for(int a=0;a<3;++a)CHECK(errors.value[a]==prior.value[a]);
    const bool emit=due&&!fault;
    const unsigned publications=emit?(q?2:1):0;
    CHECK(out.publications==publications && out.debt==debt+sign*int(publications));
    CHECK(comp.base==unsigned(q&&emit) && comp.extra==comp.base);
    CHECK(Printer::pause.recorded==(!q&&emit?sign:0));
    ++trials;exact+=phase==e;suppressed+=fault&&due;
}
int main(int argc,char**argv){
    mutation=argc==2?atoi(argv[1]):0;
    for(int n:{2,3,7,31,255,256,257,65535,65536,65537,INT32_MAX})
    for(int e:std::set<int>{1,n/2,n-1,n})
    for(int phase:std::set<int>{0,e-1,e,n-1})if(phase<n)
    for(int sign:{-1,1})for(bool advance:{false,true})for(bool fault:{false,true}){
        probe<FOR_QUEUE>(n,e,phase,sign,advance,fault);
        probe<FOR_DIRECT>(n,e,phase,sign,advance,fault);
    }
    printf("E admission PASS %u probes, %u rejected slots, %u exact-zero probes, %u suppressed due\n",trials,retries,exact,suppressed);
}
'''


def replace(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)


def run(src,tree,host):
    cpp=(host/'direct-energy-replay.cpp').read_text()
    cpp=cpp[:cpp.index('// Actual source above.')]
    cpp=replace(cpp,'static unsigned maxTail=0;','')
    actual=(host/'actual.inc').read_text()
    source=(tree/'StepExecutor.cpp').read_text()
    assert source[source.index('template <int8_t limitDirection>'):] in actual
    # Keep the output instrumentation, use the candidate's real capacity test.
    h=(tree/'ExtrusionOutput.h').read_text()
    methods=h[h.index('bool nominalDebtLocked('):h.index('bool blocked(')]
    methods+=h[h.index('INLINE bool canAcceptBaseSteps('):h.index('INLINE void addSteps(')]
    a=cpp.index('bool advanceEnabled()const{return false;}')
    b=cpp.index('void addSteps(int step)',a)
    cpp=cpp[:a]+'''bool advanceEnabled_=false;
        bool advanceEnabled()const{return advanceEnabled_;}
        int16_t debt=0,leadSteps_=0; unsigned publications=0;
        '''+methods.replace('pendingSteps_','debt')+cpp[b:]
    cpp=replace(cpp,'void recordDirectExtrusion(int8_t){assert(false);}',
                    'int recorded=0;void recordDirectExtrusion(int8_t dir){recorded+=dir;}')
    # Negative controls are confined to copies in a temporary directory.
    controls=[
        ('bool doESteps=nextE<0;', 'bool doESteps=mutation==1?nextE<=0:nextE<0; if(mutation==2)errors.value[E_AXIS]=nextE;'),
        ('nextE+=forQueue ?', 'nextE+=(forQueue!=(mutation==3)) ?'),
        ('canAcceptBaseSteps(move->isEPositiveMove())',
         'canAcceptBaseSteps(move->isEPositiveMove()!=(mutation==4),mutation==6?1:2)'),
        ('if (doESteps && !Printer::extrusionOutput.blocked()', 'if ((doESteps || mutation==5) && !Printer::extrusionOutput.blocked()'),
    ]
    cpp=replace(cpp,'#include "actual.inc"','static int mutation;\n#include "actual.inc"')
    # Execute the unmodified source first. A second binary selects one fault per run.
    with tempfile.TemporaryDirectory() as name:
        d=Path(name)
        (d/'check.cpp').write_text(cpp+TEST)
        for inject in (False,True):
            body=actual
            if inject:
                for old,new in controls:
                    body=replace(body,old,new)
            (d/'actual.inc').write_text(body)
            exe=d/'probe'
            subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                '-fno-sanitize-recover=all','-I',str(tree),'-I',str(src),'-I',str(host),
                '-DMOTHERBOARD=DEVICE_TYPE_RF2000','-DNUM_EXTRUDER=1',str(d/'check.cpp'),'-o',str(exe)],check=True)
            if not inject:
                subprocess.run([exe],check=True)
            else:
                for i in range(1,7):
                    r=subprocess.run([exe,str(i)],stderr=subprocess.PIPE,text=True)
                    assert r.returncode==7,(i,r.returncode,r.stderr)
                print('6/6 negative controls rejected')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply original/Repetier candidate/Repetier current-direct-energy-replay-out')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
