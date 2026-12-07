"""Instrument the pinned conditional Advance replay, not the shipping owner.

Usage: python3 advance-balance-envelope.py Repetier scratch_directory
The sibling advance-pulse-quantization.py is the existing source extraction.
Observe q=pending-lead after every completed base/lead/pulse transaction;
assert the independent cumulative pin balance and each window endpoint.
Compare exact extrema with a second observer that samples only demand
transaction boundaries and window endpoints, never Timer0 compare visits.
No ADC, AVR execution times, material or force model.
"""
from pathlib import Path
import hashlib

source = Path(__file__).with_name('advance-pulse-quantization.py')
raw = source.read_bytes()
assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == 'd6e6b305c31da4ca31d668aec742ff70b1abeb5b'
s = raw.decode()

def replace(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)

replace('    auto check=[&] {\n', '''    // Window boundaries coincide with the original replay. Record every
    // committed transaction, including intermediate Timer0 compares.
    int32_t q0=0, qmin=0, qmax=0, coldMin=0, coldMax=0;
    uint32_t demandSnapshots=0, oracleSnapshots=0;
    auto sampleDemandBoundary=[&] {
        const int32_t q=int32_t(output.pendingSteps_)-output.leadSteps_;
        coldMin=std::min(coldMin,q);coldMax=std::max(coldMax,q);
        ++demandSnapshots;
    };
    int32_t leadMin=0,leadMax=0,pendingMin=0,pendingMax=0;
    uint64_t base0=0;
    auto check=[&] {
        const int32_t q=int32_t(output.pendingSteps_)-output.leadSteps_;
        assert(q==int64_t(admitted)-(int64_t(EFixture::forward)-EFixture::reverse));
        ++oracleSnapshots;
        qmin=std::min(qmin,q);qmax=std::max(qmax,q);
        leadMin=std::min(leadMin,int32_t(output.leadSteps_));
        leadMax=std::max(leadMax,int32_t(output.leadSteps_));
        pendingMin=std::min(pendingMin,int32_t(output.pendingSteps_));
        pendingMax=std::max(pendingMax,int32_t(output.pendingSteps_));
''')
replace('        ++counts.windows; counts.netBand+=net;', '''        const uint64_t base=admitted-base0;
        const int32_t q=int32_t(output.pendingSteps_)-output.leadSteps_;
        assert(int64_t(base)-n==q-q0);
        assert(q>=qmin&&q<=qmax&&q0>=qmin&&q0<=qmax);
        sampleDemandBoundary();
        assert(coldMin==qmin&&coldMax==qmax);
        assert(std::abs(int64_t(base)-n)<=qmax-qmin);
        const bool baseBand=dt<=50000 && base>0
            && base*250000000>=dt*280*90*feed
            && base*250000000<=dt*280*110*feed;
        printf("balance_window F=%u A=%.0f window=%u ticks=%llu base=%llu f=%u r=%u qStart=%d qEnd=%d qMin=%d qMax=%d leadSpan=%d pendingSpan=%d baseBand=%d netBand=%d\\n",
            unsigned(feed),advance,counts.windows,
            static_cast<unsigned long long>(dt),static_cast<unsigned long long>(base),f,r,
            q0,q,qmin,qmax,leadMax-leadMin,pendingMax-pendingMin,int(baseBand),int(net));
        q0=qmin=qmax=coldMin=coldMax=q;base0=admitted;
        leadMin=leadMax=output.leadSteps_;pendingMin=pendingMax=output.pendingSteps_;
        ++counts.windows; counts.netBand+=net;''')
# Lead updates are atomic in this model; sample the completed transaction,
# not the transient store of lead before its matching debt publication.
replace('        output.setLeadSteps(s.lead);check();',
        '        sampleDemandBoundary();output.setLeadSteps(s.lead);check();sampleDemandBoundary();')
replace('                output.addSteps(1);++admitted;check();',
        '                sampleDemandBoundary();output.addSteps(1);++admitted;check();sampleDemandBoundary();')
replace('    assert(admitted==2968);', '''    sampleDemandBoundary();
    assert(coldMin==qmin&&coldMax==qmax);
    printf("demand_envelope F=%u A=%.0f demandSnapshots=%u oracleSnapshots=%u PASS\\n",
           unsigned(feed),advance,demandSnapshots,oracleSnapshots);
    assert(admitted==2968);''')
exec(compile(s, str(source), 'exec'), {'__name__': '__main__', '__file__': str(source)})
