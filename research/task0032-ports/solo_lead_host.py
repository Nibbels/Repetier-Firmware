"""Check the exact trackLead change with the #2995 physical-E timer adapter.

Usage: python3 -B solo_lead_host.py ORIGINAL CANDIDATE_SOURCE
Both directories contain Repetier/. No AVR timing inference.
"""
from hashlib import sha256
from pathlib import Path
import os
import runpy
import subprocess
import sys
import tempfile


PINS={
    'tests/e-clock-owner.py':'02648145c32951c2e37131db22fd3e6b824f245d7a13f8e5e3769308636c9466',
    'tests/e-clock-timer.h':'cd59958db3a949687a3b8378d29a54f8cac8b7fec759ec457d495cbc88750089',
    'Repetier/HAL.cpp':'854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5',
    'Repetier/PhysicalEClock.h':'f447f1b6dc4189d4bbe3efcf36b2c488cd79ae1694802bf4f8d7eab59b9e64f1',
}
HEADERS=('ee2a36b444032f5aa1cc4af5dbad35a6d1ab37272508bcabc2e96cb26cda2cae',
         'ef264589332aeb05d31175b63500c23bbec5d77235913cb40da1613781fa8252')

TEST=r"""
#include <cstdlib>
static unsigned trials=0, equal=0, retained=0, changed=0, enabled=0;

static void check(bool valid,const char* why) {
    if(!valid){std::printf("REJECT %s\n",why);std::exit(7);}
}

static int lead(const ExtrusionOutput& e) {
    return int(e.pendingSteps())-int(e.nominalBalanceLocked());
}

// On fractional release use the upper integer only when delivery cannot
// absorb a reverse step. The nearest admissible lead then follows by clamping.
static void apply(ExtrusionOutput& e,uint32_t q) {
    using namespace TestTimer;
    int a=lead(e), p=e.pendingSteps();
    int lo=int(q/65536u), hi=int((uint64_t(q)+65535u)/65536u);
    int target=p>0 ? lo : std::max(lo,std::min(a,hi));
    int delta=target-a, pending=p+delta;
    assert(a>=0 && a<=16383 && lo<=16383 && pending>=-32767 && pending<=32767);
    assert(e.advanceEnabled() && !e.blocked() && !dir && !heaterLeaseFailed && !Printer::injectedFault);
    const bool previously=armed();
    // In the independent grid the direction is unknown, the timer is
    // calibrated, and neither draining nor inhibited. A singleton waits.
    const bool wake=delta && !previously && std::abs(pending)>=2;
    const auto at=now;
    const auto old=TestTimer::target;
    const auto flags=pendingSince;
    const auto priorWrites=writes;
    const auto oldEnable=enableTime;
#if TRACE
    stores=0;
#endif
    e.trackLead(q);
#if TRACE
    // Decimal positions encode lead store, debt store, arm request.
    check(stores==(delta?123:0),"stores");
#endif
    check(lead(e)==target && e.pendingSteps()==pending && e.nominalBalanceLocked()==p-a,"balance");
    check(armed()==(previously||wake) && (mask&5)==5,"arm");
    if(wake){
        bool retarget=uint8_t(old-counter(at+3))>1;
        check(enableTime==now && writes==priorWrites+unsigned(retarget),"compare");
        check(TestTimer::target==(retarget?uint8_t(counter(at+3)+37):old),"target");
    }else{
        check(at==now && priorWrites==writes && oldEnable==enableTime &&
              flags==pendingSince && old==TestTimer::target,"unchanged");
    }
    ++trials;
    equal+=a==lo;retained+=target!=lo;changed+=delta!=0;enabled+=wake;
}

static void row(int before,int n,int fraction,int pending,bool wasArmed) {
    using namespace TestTimer;
    // Signed admission interval is for pending minus lead, not pending alone.
    if(pending-before < -32767 || pending-before > 16384)return;
    const uint32_t q=uint32_t(n)*65536u+fraction;
    ExtrusionOutput e;
    init(8192,0);
    e.setStepInterval(36);
    e.setAdvanceEnabled(true);
    // Seed balances while already armed. Reset only the adapter registers
    // for the case under test. Some unarmed seeds are synthetic.
    mask|=2;
    e.setLeadSteps(int16_t(before));
    e.addSteps(int16_t(pending-before));
    uint64_t stamp=8192+(trials&63);
    init(stamp,uint8_t(counter(stamp+3)+(trials%257)),trials&2);
    retainOld=trials&4;
    eventWinsClear=trials&8;
    if(wasArmed)mask|=2;
    assert(lead(e)==before && e.pendingSteps()==pending);
    apply(e,q);
}

static void witness(uint16_t rate,unsigned phase,bool deliverFirst,int count) {
    using namespace TestTimer;
    init(8192+phase,uint8_t(128+phase),phase&1);
    retainOld=phase&2;eventWinsClear=phase&4;
    physicalPeriod=36;lastDirection=lastEdge=pulses=0;signedPulses=dir=0;
    ExtrusionOutput e;
    e.setStepInterval(36);e.setAdvanceEnabled(true);
    e.setLeadSteps(4);
    settle(e);
    assert(lead(e)==4 && e.pendingSteps()==0 && signedPulses==4 && !armed());
    uint32_t q=uint32_t(rate)*163;
    assert(q/65536==3 && q%65536);
    e.trackLead(q);
    check(lead(e)==4 && !e.pendingSteps() && !armed(),"hold");
    assert(e.canAcceptBaseSteps(true));
    for(int i=0;i<count;++i)e.addSteps(1);
    if(deliverFirst)settle(e);
    e.trackLead(q);
    check(lead(e)==(deliverFirst?4:3) && e.pendingSteps()==(deliverFirst?0:count-1),"absorb");
    settle(e);
    e.drain();
    settle(e);
    check(e.drain() && signedPulses==count && !lead(e) && !armed(),"settle");
    // A pressure reset clears both terms even though q did not change.
    e.cancelDrain();e.trackLead(q);e.inhibit(ExtrusionOutput::Inhibit::Pressure);
    check(!lead(e) && !e.pendingSteps() && !armed(),"inhibit");
    e.allow(ExtrusionOutput::Inhibit::Pressure);e.trackLead(q);
    check(lead(e)==3 && e.pendingSteps()==3 && armed(),"restore");
    settle(e);e.drain();settle(e);
    check(e.drain() && signedPulses==count && !lead(e) && !armed(),"finish");
}

int main(int argc,char** argv){
    assert(argc==2);
    mutation=std::atoi(argv[1]);
    // Put the distinguishing cases before the broad grid.
    row(3,3,1,0,false);
    row(4,3,0,0,false);
    row(4,3,1,0,false);
    row(4,3,1,1,false);
    row(0,3,0,0,false);
    for(int a=0;a<=16383;++a)
        for(int n:{0,std::max(a-1,0),a,std::min(a+1,16383),16383})
            for(int f:{0,1,32767,32768,65535})
                for(int p:{a-32767,-2,-1,0,1,2,a+16384})
                    for(bool armed:{false,true}) row(a,n,f,p,armed);
    for(int f=0;f<=65535;++f)
        for(int n:{3,4,5})
            for(int p:{-1,0,1})
                for(bool armed:{false,true})row(4,n,f,p,armed);
    for(int rate:{1493,1523})
        for(unsigned phase=0;phase<64;++phase)
            for(bool serve:{false,true})
                for(int count:{1,2})witness(rate,phase,serve,count);
    std::printf("grid=%u equal=%u retained=%u changed=%u armed=%u histories=512 PASS\n",
                trials,equal,retained,changed,enabled);
}
"""


def replace(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)


def instrument(h,trial):
    # Source-level write counters, in a separate build only. The original
    # volatile fields, arm method and hardware adapter remain in use.
    for expr,tag in [('leadSteps_ = steps;',1),('pendingSteps_ = pending;',2),('\n        armTimer(pending);',3)]:
        h=replace(h,expr,expr+f' stores=10*stores+{tag};')
    if trial:
        h=replace(h,'if (steps==current) return;',
                 'if (steps==current || (mutation==1 && steps+1==current)) return;')
        h=replace(h,'if (uint16_t(q) && steps<current && pendingSteps_<=0) ++steps;',
                 'if ((mutation==2 || uint16_t(q)) && steps<current && pendingSteps_<=(mutation==3?-1:0)) ++steps;')
        h=replace(h,'if (difference) {','if (difference || mutation==4) {')
        h=replace(h,'if (steps==current ||','if ((mutation!=4 && steps==current) ||')
        h=replace(h,'armTimer(pending); stores=','if (mutation!=5) { armTimer(pending); } stores=')
        h=replace(h,'pendingSteps_ = pending; stores=','if (mutation!=6) { pendingSteps_ = pending; } stores=')
        h=replace(h,'steps<current && pendingSteps_', 'steps<current && (mutation==7 || pendingSteps_')
        h=replace(h,'(mutation==3?-1:0)) ++steps;', '(mutation==3?-1:0))) ++steps;')
    return h


def main(root,candidate):
    for name,pin in PINS.items():
        data=(root/name).read_bytes()
        assert sha256(data).hexdigest()==pin
        if name.startswith('Repetier/'):
            assert (candidate/name).read_bytes()==data
    adapter=runpy.run_path(str(root/'tests/e-clock-owner.py'))['cpp']
    prefix,marker,_=adapter.partition('// Exhaust the relative old OCR')
    assert marker and 'void ExtrusionOutput::serviceTimerCompare()' in prefix
    reference=None
    with tempfile.TemporaryDirectory() as work:
        d=Path(work)
        src=d/'check.cpp'
        exe=d/'check'
        for trial,tree in enumerate((root,candidate)):
            raw=(tree/'Repetier/ExtrusionOutput.h').read_bytes()
            assert sha256(raw).hexdigest()==HEADERS[trial]
            for trace in (0,1):
                header=instrument(raw.decode(),trial) if trace else raw.decode()
                (d/'ExtrusionOutput.h').write_text(header)
                src.write_text('static int mutation;\n'+('static unsigned stores;\n' if trace else '')+prefix+TEST)
                subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                                '-fsanitize=undefined','-fno-sanitize-recover=all',f'-DTRACE={trace}',
                                '-I',str(tree/'Repetier'),'-I',str(root/'tests'),src,'-o',exe],check=True)
                out=subprocess.run([exe,'0'],text=True,capture_output=True,timeout=60)
                assert out.returncode==0,out
                result=out.stdout
                assert result.endswith('histories=512 PASS\n')
                if reference is None:
                    reference=result
                assert result==reference
                print('trial',trial,'trace',trace,result.strip(),flush=True)
                if trial and trace:
                    for m,reason in enumerate(('stores','stores','stores','stores','arm','balance','stores'),1):
                        r=subprocess.run([exe,str(m)],text=True,capture_output=True,timeout=5)
                        assert r.returncode==7 and r.stdout==f'REJECT {reason}\n',(m,r)
                    print('7 mutations rejected, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    main(*(Path(x).resolve() for x in sys.argv[1:]))
