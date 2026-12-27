// Append to the #2995 e-clock-owner register adapter. The test only changes
// the predicate in a temporary header for the second host executable.
#include <string>
#include <cstdlib>

static void begin(ExtrusionOutput& output, unsigned phase, bool advance) {
    using namespace TestTimer;
    init(8192+phase, uint8_t(128+phase), phase&1);
    retainOld = phase&2;
    eventWinsClear = phase&4;
    dir = signedPulses = 0;
    pulses = 0;
    lastDirection = lastEdge = 0;
    physicalPeriod = 36;
    output.setStepInterval(physicalPeriod);
    output.setAdvanceEnabled(advance);
}

static void finish(ExtrusionOutput& output, int target) {
    output.drain();
    settle(output);
    assert(output.drain() && signedPulses==target && !output.pendingSteps());
    assert(!output.nominalBalanceLocked() && !armed());
    output.cancelDrain();
}

// When each change is separated by full service, compare against the
// closed form up to first exit from {-1,0,+1} and the shared state beyond.
static void walk(const std::string& seq, unsigned phase, bool advance,
                 bool early, bool report) {
    ExtrusionOutput output;
    begin(output,phase,advance);
    int target=0, last=0;
    int modelSteps=0, modelDir=0;
    unsigned flips=0;
    bool initial=true;
    std::string edges;
    for (char c : seq) {
        assert(c=='+' || c=='-');
        const int change=c=='+'?1:-1;
        const unsigned before=pulses;
        assert(output.canAcceptBaseSteps(change>0,1));
        output.addSteps(change);
        target+=change;
        int pending=target-modelSteps;
        bool held=advance && std::abs(pending)==1 && modelDir!=pending && (!early || modelDir);
        if (pending && !held) {
            modelDir=pending>0?1:-1;
            modelSteps=target;
        }
        settle(output,phase*61);
        assert(signedPulses==modelSteps && dir==modelDir);
        assert(pulses-before==unsigned(held?0:std::abs(pending)));
        assert(output.pendingSteps()==target-signedPulses);
        assert(std::abs(output.pendingSteps())<=int(advance));
        if (!advance) {
            assert(signedPulses==target && pulses==edges.size()+1);
        } else if (initial) {
            if (std::abs(target)==2) {
                assert(target==2*last && signedPulses==target && dir==last);
                assert(pulses==2+(early?2*flips:0));
                initial=false;
            } else {
                if (target) {
                    if (last==-target) ++flips;
                    last=target;
                }
                assert(signedPulses==(early?last:0) && dir==signedPulses);
                assert(pulses==(early?1+2*flips:0));
            }
        }
        edges.append(pulses-before,dir>0?'+':'-');
        assert(!armed());
    }
    const unsigned before=pulses;
    finish(output,target);
    assert(pulses==before+unsigned(std::abs(target-modelSteps)));
    if (advance && initial)
        assert(pulses==(early ? 1+2*flips+int(!target) : unsigned(std::abs(target))));
    if (report) {
        edges.append(pulses-before,dir>0?'+':'-');
        assert(edges.size()==pulses);
        std::printf("CASE %u %u %d %s\n",before,pulses,target,edges.empty()?".":edges.c_str());
    }
}

static void controls(bool early) {
    // A withdrawn lead and a single base step have different endings.
    for(unsigned phase=0;phase<64;++phase) {
        ExtrusionOutput output;
        begin(output,phase,true);
        output.setLeadSteps(1);
        settle(output);
        output.setLeadSteps(0);
        settle(output);
        assert(!armed() && signedPulses==int(early));
        assert(output.pendingSteps()==-int(early));
        TestTimer::advance(now+(1ull<<36));
        for(unsigned j=0;j<125;++j) output.onIdleTick();
        assert(!armed() && signedPulses==int(early));
        finish(output,0);
        assert(pulses==2*unsigned(early));
    }
    for (int s : {-1,1}) {
        // Request withdrawn after DIR setup, before the first rising edge.
        ExtrusionOutput output;
        begin(output,0,true);
        output.addSteps(s);
        if(early) while(!dir) service(output);
        assert(!pulses && dir==(early?s:0));
        output.addSteps(-s);
        settle(output);
        output.addSteps(-s);
        settle(output);
        assert(!pulses && !armed() && output.pendingSteps()==-s);
        assert(output.inhibit(ExtrusionOutput::Inhibit::Pressure)==-s);
        output.allow(ExtrusionOutput::Inhibit::Pressure);
        finish(output,0);
        assert(!pulses);
    }
}

int main(int argc,char** argv) {
    assert(argc==2);
    const bool early=std::atoi(argv[1])!=0;
    controls(early);
    for(unsigned i=0;i<65536;++i) {
        std::string seq;
        for(unsigned j=0;j<16;++j) seq+=(i>>j)&1?'+':'-';
        for(bool advance : {false,true}) walk(seq,i&63,advance,early,false);
    }
    char buf[50000];
    while (std::scanf("%49999s",buf)==1)
        walk(buf,5,true,early,true);
    return 0;
}
