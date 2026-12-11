"""Task0043: vary ideal observation phase independently of primary slots.

Usage: python3 advance-asynchronous-windows.py Repetier scratch_directory
Reuse the pinned actual E-owner constant-cadence diagnostic. Record complete
owner effects, then replay each nonoverlapping aperture sequence against the
real DemandObservation header and an independent physical-pin trace. No
actual ADC service, Timer1 ramps, AVR latency or material model is simulated.
"""
from pathlib import Path
import hashlib
import subprocess
import sys

here = Path(__file__).resolve().parent
fw = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
source = here / "advance-pulse-quantization.py"
raw = source.read_bytes()
assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == 'd6e6b305c31da4ca31d668aec742ff70b1abeb5b'
header = here / 'DemandObservation.h'
if not header.exists():
    header = here.parents[2] / 'research' / 'task0043' / 'DemandObservation.h'
raw = header.read_bytes()
assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == '890dac0e4a8e1cdd5475d2dbbb8e1242d3dde4e0'
subprocess.run([sys.executable, str(source), str(fw), str(out / 'base')], check=True)
code = (out / 'base' / 'reverse_probe.cpp').read_text()


def replace(old, new):
    global code
    assert code.count(old) == 1, old
    code = code.replace(old, new)


replace('#include "ExtrusionPlanner.h"', '#include "ExtrusionPlanner.h"\n#include "DemandObservation.h"')
replace('struct Counts {', r'''
struct TracePoint {
    uint64_t ticks, base;
    uint32_t forward, reverse;
    int16_t pending, lead, addition;
    bool added;
};

// Snapshot ordering: after all committed effects with tick <= timestamp.
// Every intermediate effect in (start,end] still contributes to extrema.
static std::vector<TracePoint>::const_iterator afterTick(
        const std::vector<TracePoint>& trace,uint64_t t) {
    return std::upper_bound(trace.begin(),trace.end(),t,
        [](uint64_t time,const TracePoint& p){return time<p.ticks;});
}
struct Window {
    bool both;
    int16_t low,high;
};

// The uncertainty allowance is illustrative: two 100us brackets plus
// 4us quantization. It is not a measured TWI or foreground delay bound.
// Use the original F/10 mm/s +/-10% band and the whole duration interval.
static bool inBand(int64_t steps,uint64_t durationUs,unsigned feed,
                   uint32_t uncertaintyUs) {
    if(steps<=0 || durationUs<=uncertaintyUs || durationUs+uncertaintyUs>200000)
        return false;
    const uint64_t scaled=uint64_t(steps)*1000000000ULL;
    return scaled>=uint64_t(280)*90*feed*(durationUs+uncertaintyUs)
        && scaled<=uint64_t(280)*110*feed*(durationUs-uncertaintyUs);
}

static void phaseStudy(const std::vector<TracePoint>& trace,uint64_t end,
                       unsigned feed,float advance) {
    using SenseOffsetResearch::DemandObservation;
    using SenseOffsetResearch::DemandInterval;
    const unsigned limits[]={2,5,10,20,40};
    uint64_t checked=0;
    for(uint32_t period:{31250U,37500U,48750U}) {
        unsigned windows=0,net=0,base=0,both=0,strict=0;
        unsigned exactBoth=0,uncertaintyLost=0,phasesWithBatch=0,maxSpan=0;
        unsigned batches[5]={},phaseBatches[5]={};
        for(unsigned phase=0;phase<16;++phase) {
            // Skip the first 250ms solely for this illustrative comparison;
            // this is not physical melt or pressure conditioning evidence.
            uint64_t start=62500+uint64_t(phase)*period/16;
            std::vector<Window> history;
            bool seenBatch=false,seenLimit[5]={};
            for(;start+period<=end;start+=period) {
                auto first=afterTick(trace,start),last=afterTick(trace,start+period);
                assert(first!=trace.begin() && last!=trace.begin());
                const auto& a=*(first-1);const auto& z=*(last-1);
                DemandObservation observer;
                assert(observer.begin(a.pending,a.lead));
                int32_t lo=int32_t(a.pending)-a.lead,hi=lo;
                for(auto i=first;i!=last;++i) {
                    const int32_t q=int32_t(i->pending)-i->lead;
                    lo=std::min(lo,q);hi=std::max(hi,q);
                    if(i->added)observer.noteAddition(i->addition,i->pending,i->lead);
                }
                DemandInterval evidence{};
                // Independent true bound: entire conditional line contains
                // exactly 2968 positive base additions. No linked claim.
                assert(z.base>=a.base&&z.base-a.base<=2968);
                assert(observer.finish(z.pending,z.lead,2968,true,evidence));
                const int64_t n=int64_t(z.forward-a.forward)-int64_t(z.reverse-a.reverse);
                assert(evidence.baseSteps==z.base-a.base&&evidence.signedPulses==n);
                assert(evidence.maximumQ==hi&&evidence.minimumQ<=lo
                    && lo-evidence.minimumQ<=1);
                const bool nb=inBand(n,uint64_t(period)*4,feed,204);
                const bool bb=inBand(evidence.baseSteps,uint64_t(period)*4,feed,204);
                const bool xb=inBand(n,uint64_t(period)*4,feed,0)
                    &&inBand(evidence.baseSteps,uint64_t(period)*4,feed,0);
                assert(!(nb&&bb)||xb);
                ++checked;++windows;net+=nb;base+=bb;both+=nb&&bb;
                exactBoth+=xb;uncertaintyLost+=xb&&!(nb&&bb);
                strict+=nb&&bb&&a.reverse==z.reverse;
                maxSpan=std::max(maxSpan,unsigned(int32_t(evidence.maximumQ)-evidence.minimumQ));
                history.push_back({nb&&bb,evidence.minimumQ,evidence.maximumQ});
                if(history.size()<4)continue;
                bool valid=true;int32_t low=32767,high=-32768;
                for(size_t j=history.size()-4;j<history.size();++j) {
                    valid=valid&&history[j].both;
                    low=std::min(low,int32_t(history[j].low));
                    high=std::max(high,int32_t(history[j].high));
                }
                if(!valid)continue;
                seenBatch=true;
                // Bound the *whole four-conversion group*, not just its
                // individual apertures. Thresholds are sensitivity probes.
                for(unsigned j=0;j<5;++j)if(unsigned(high-low)<=limits[j]) {
                    ++batches[j];seenLimit[j]=true;
                }
            }
            phasesWithBatch+=seenBatch;
            for(unsigned j=0;j<5;++j)phaseBatches[j]+=seenLimit[j];
        }
        assert(exactBoth==both+uncertaintyLost);
        printf("async F=%u A=%.0f us=%u phases=16 windows=%u net=%u base=%u both=%u strict=%u uncertaintyLost=%u maxQSpan=%u phases4=%u phaseQ2=%u phaseQ5=%u phaseQ10=%u phaseQ20=%u phaseQ40=%u batchesQ2=%u batchesQ5=%u batchesQ10=%u batchesQ20=%u batchesQ40=%u PASS\n",
            feed,advance,period*4,windows,net,base,both,strict,uncertaintyLost,maxSpan,
            phasesWithBatch,phaseBatches[0],phaseBatches[1],phaseBatches[2],phaseBatches[3],phaseBatches[4],
            batches[0],batches[1],batches[2],batches[3],batches[4]);
    }
    assert(checked);
}
struct Counts {''')
replace('    uint64_t ticks=0, cpu=0,admitted=0;', '''    uint64_t ticks=0, cpu=0,admitted=0;
    std::vector<TracePoint> trace;
    auto record=[&](bool add,int16_t delta) {
        trace.push_back({ticks,admitted,EFixture::forward,EFixture::reverse,
                         output.pendingSteps_,output.leadSteps_,delta,add});
    };
    record(false,0);''')
replace('                output.serviceTimerCompare(); check();',
        '                output.serviceTimerCompare(); check(); record(false,0);')
replace('        output.setLeadSteps(s.lead);check();', '''        const int16_t deltaLead=int16_t(s.lead-output.leadSteps_);
        output.setLeadSteps(s.lead);check();record(deltaLead!=0,deltaLead);''')
replace('                output.addSteps(1);++admitted;check();',
        '                output.addSteps(1);++admitted;check();record(true,1);')
replace('    assert(admitted==2968);', '    assert(admitted==2968);\n    phaseStudy(trace,ticks,feed,advance);')
(out / 'asynchronous.cpp').write_text(code)
(out / 'DemandObservation.h').write_bytes(raw)
subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                '-fno-sanitize-recover=all','-I',str(fw),str(out/'asynchronous.cpp'),
                '-o',str(out/'asynchronous')],check=True)
subprocess.run([str(out/'asynchronous')],check=True)
