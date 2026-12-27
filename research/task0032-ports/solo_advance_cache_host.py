"""Exercise the queued settled-lead shortcut with the actual E header and timer adapter."""
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from solo_lead_host import PINS,replace

ADAPTER=r'''
#include <cstdlib>
namespace Printer { ExtrusionOutput extrusionOutput; }
static int mutation;
static unsigned trials=0,hits=0,held=0,products=0;
static bool locked=false;
static void check(bool value) {
    if (!value) {
        std::printf("REJECT %d\n",mutation);
        std::exit(7);
    }
}
enum class Event { None, Pressure, Lease, Terminal };
namespace HAL {
static Event before=Event::None;
void forbidInterrupts() {
    check(!locked);
    if(before==Event::Pressure)
        Printer::extrusionOutput.inhibit(ExtrusionOutput::Inhibit::Pressure);
    if(before==Event::Terminal)Printer::injectedFault=true;
    if(before==Event::Lease)heaterLeaseFailed=true;
    before=Event::None;
    locked=true;
}
void allowInterrupts() { check(locked);locked=false; }
bool heaterLeaseFault() { return heaterLeaseFailed; }
}
struct PrintLine {
    static PrintLine direct;
    struct {uint16_t advanceL;} stepProfile;
};
PrintLine PrintLine::direct{};
struct StepExecutor { static void updateAdvanceSteps(const PrintLine& m,uint16_t v); };
'''

TEST=r'''
static auto& output=Printer::extrusionOutput;
static PrintLine m{};
static void seed(int lead,int pending,unsigned phase=0) {
    check(!locked);
    TestTimer::init(8192+phase,0);
    physicalPeriod=36;
    lastEdge=lastDirection=pulses=signedPulses=dir=0;
    Printer::injectedFault=heaterLeaseFailed=false;
    output=ExtrusionOutput{};
    output.setStepInterval(physicalPeriod);
    output.setAdvanceEnabled(true);
    TestTimer::mask|=2;
    output.setLeadSteps(lead);
    output.addSteps(pending-lead);
    TestTimer::init(8192+phase,0);
    queuedPhase=QueuedPhase::Cruise;
}
static void apply(const PrintLine& line,uint16_t v,Event event=Event::None) {
    const auto phase=queuedPhase;
    const int old=output.leadStepsLocked();
    const int pending=output.pendingSteps();
    const uint64_t q=uint64_t(v)*line.stepProfile.advanceL;
    const int lo=q/65536,hi=(q+65535)/65536;
    const bool valid=output.advanceEnabled() && !output.blocked() && !Printer::injectedFault &&
        !heaterLeaseFailed && event==Event::None;
    const int goal=valid?(pending>0?lo:std::max(lo,std::min(old,hi))):old;
    const auto count=products;
    const auto stamp=now;
    const auto mask=TestTimer::mask;
    const auto written=TestTimer::writes;
    const auto target=TestTimer::target;
    HAL::before=event;
    StepExecutor::updateAdvanceSteps(line,v);
    ++trials;
    check(!locked && HAL::before==Event::None);
    const bool cleared=event==Event::Pressure;
    check(output.leadStepsLocked()==(cleared?0:goal));
    check(output.pendingSteps()==(cleared?0:pending+goal-old));
    if(valid && old==goal) {
        check(stamp==now && mask==TestTimer::mask && written==TestTimer::writes &&
              target==TestTimer::target);
    }
    const bool hit=phase==QueuedPhase::Settled && &line!=&PrintLine::direct && v!=0 && old!=0;
    if(valid) {
        check(products-count==unsigned(!hit));
        hits+=hit;
        held+=goal!=lo;
        const bool stable=&line!=&PrintLine::direct && v!=0 && phase>=QueuedPhase::Cruise &&
                          lo>0 && goal==lo;
        check((queuedPhase==QueuedPhase::Settled)==stable);
    }
}
int main(int argc,char** argv) {
    check(argc==2);mutation=std::atoi(argv[1]);
    // Positive floor 21 at gain 96. A held 22 cannot be cached.
    m.stepProfile.advanceL=96;
    seed(22,0);apply(m,14939);
    check(output.leadStepsLocked()==22);
    output.addSteps(1);apply(m,14939);apply(m,14939);
    check(output.leadStepsLocked()==21);
    output.clearSteps();apply(m,14939);apply(m,14939);
    check(output.leadStepsLocked()==21);
    PrintLine::direct.stepProfile.advanceL=163;
    apply(PrintLine::direct,1493);
    queuedPhase=QueuedPhase::Transition;
    m.stepProfile.advanceL=163;apply(m,1493);
    queuedPhase=QueuedPhase::Cruise;apply(m,1493);apply(m,1493);apply(m,0);
    for(auto event:{Event::Pressure,Event::Terminal,Event::Lease}) {
        for(bool fast:{false,true}) {
            seed(2,0);
            if(fast){apply(m,1523);apply(m,1523);}
            apply(m,1523,event);
            output.allow(ExtrusionOutput::Inhibit::Pressure);
            Printer::injectedFault=heaterLeaseFailed=false;
            apply(m,1523);
        }
    }
    for(unsigned phase=0;phase<64;++phase) for(int base:{1,2}) for(bool run:{false,true}) {
        seed(4,0,phase);m.stepProfile.advanceL=163;
        apply(m,1523);
        output.addSteps(base);
        if(run)settle(output);
        apply(m,1493);
        apply(m,1493);
        output.addSteps(1);
        apply(m,1493);
        settle(output);
        output.onIdleTick();apply(m,1493);
        output.drain();apply(m,1493);
    }
    // A gain change starts another slot. A scale change re-arms the
    // old slot. In both cases the armed phase is recomputed by Timer1.
    for(unsigned gain:{0u,1u,96u,163u,4096u,16384u,32768u}) {
        for(unsigned speed=1;speed<=31250;++speed) {
            m.stepProfile.advanceL=gain;
            const int floor=speed*gain/65536;
            for(int offset:{-1,0,1}) for(int pending:{-1,0,1}) {
                seed(std::max(0,floor+offset),pending);
                apply(m,speed);apply(m,speed);
                output.addSteps(1);apply(m,speed);
                queuedPhase=QueuedPhase::Transition;
                apply(m,speed/2);
            }
        }
    }
    check(hits>100000 && held>100000);
    std::printf("checks=%u hits=%u held=%u PASS\n",trials,hits,held);
}
'''


def run(root,tree):
    for name,pin in PINS.items():
        assert sha256((root/name).read_bytes()).hexdigest()==pin
        if name.startswith('Repetier/'):
            assert (tree/name).read_bytes()==(root/name).read_bytes()
    adapter=runpy.run_path(str(root/'tests/e-clock-owner.py'))['cpp']
    prefix,marker,_=adapter.partition('// Exhaust the relative old OCR')
    assert marker and 'void ExtrusionOutput::serviceTimerCompare()' in prefix
    source=(tree/'Repetier/StepExecutor.cpp').read_text()
    state=source[source.index('enum class QueuedPhase'):source.index('static QueuedPhase queuedPhase;')+len('static QueuedPhase queuedPhase;')]
    advance=source[source.index('inline void StepExecutor::updateAdvanceSteps'):source.index('// Every caller has a fixed XY axis')]
    assert 'queuedPhase=QueuedPhase::Transition;' in source
    assert 'const bool reuse=queuedPhase>=QueuedPhase::Cruise' in source
    assert 'queuedPhase=(targetRate && clock.peak==targetRate && end==targetEnergy)' in source
    advance=replace(advance,'    const uint32_t lead =','    ++products;\n    const uint32_t lead =')
    with tempfile.TemporaryDirectory() as work:
        d=Path(work)
        for mutants in (False,True):
            body=advance
            if mutants:
                for old,new in [('if (retained) return;', 'if (retained || mutation==1) return;'),
                                ('leadStepsLocked()==int16_t(lead>>16))','leadStepsLocked()==int16_t(lead>>16) || mutation==2)'),
                                ('&move!=&PrintLine::direct && speed;', '(&move!=&PrintLine::direct || mutation==3) && (speed || mutation==4);'),
                                ('!HAL::heaterLeaseFault()) {','(!HAL::heaterLeaseFault() || mutation==5)) {')]:
                    body=replace(body,old,new)
                body=replace(body,'if (queued && queuedPhase==QueuedPhase::Cruise &&','if ((queued && queuedPhase==QueuedPhase::Cruise &&')
                body=replace(body,'==int16_t(lead>>16) || mutation==2)', '==int16_t(lead>>16)) || mutation==2)')
            src=d/'check.cpp'
            exe=d/'check'
            src.write_text(prefix+ADAPTER+state+'\n'+body+TEST)
            subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                            '-fno-sanitize-recover=all','-I',str(tree/'Repetier'),'-I',str(root/'tests'),src,'-o',exe],check=True)
            result=subprocess.run([exe,'0'],text=True,capture_output=True,timeout=60)
            assert result.returncode==0,result
            print('mutant controls compiled',mutants,result.stdout.strip())
            if mutants:
                for n in range(1,6):
                    result=subprocess.run([exe,str(n)],text=True,capture_output=True,timeout=5)
                    assert result.returncode==7 and result.stdout==f'REJECT {n}\n',result
                print('5 mutations rejected, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and candidate source tree')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
