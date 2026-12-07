"""Task0043 test-only single post-add observer vs exact actual-E pulse oracle.

Usage: python3 advance-demand-observation.py Repetier scratch_directory
The sibling pinned advance-balance-envelope.py uses the original pinned
conditional StartLine geometry, E quantizer and actual E compare owner.
DemandObservation.h is next to this script for the local diagnostic, or in
research/task0043 in the repository. No actual Timer1, ADC or material plant.
"""
from pathlib import Path
import hashlib

here = Path(__file__).resolve().parent
source = here / 'advance-balance-envelope.py'
raw = source.read_bytes()
assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == 'a8bf7e070e5a3bd7a26fbb9c1d0249572d4b0095'
s = raw.decode()

def replace(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)

# Keep the previous exact-extrema experiment and add an independent observer
# at the sole completed pending addition. Generate an overlay header, not a
# modification of the supplied firmware files.
replace("exec(compile(s, str(source), 'exec'), {'__name__': '__main__', '__file__': str(source)})", '''
replace('#include "ExtrusionOutput.h"', '#include "demand-output.h"')
replace('struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };',
        'struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };\\n'
        '#include "DemandObservation.h"\\n'
        'using SenseOffsetResearch::DemandObservation;\\n'
        'using SenseOffsetResearch::DemandInterval;\\n'
        'DemandObservation demand;')
replace('    uint64_t ticks=0, cpu=0,admitted=0;',
        '    uint64_t ticks=0, cpu=0,admitted=0;\\n'
        '    assert(demand.begin(output.pendingSteps_,output.leadSteps_));')
replace('        q0=qmin=qmax=coldMin=coldMax=q;base0=admitted;',
        '        DemandInterval evidence{};\\n'
        '        assert(demand.finish(output.pendingSteps_,output.leadSteps_,12502,true,evidence));\\n'
        '        assert(evidence.baseSteps==base && evidence.signedPulses==n);\\n'
        '        assert(evidence.maximumQ==qmax && evidence.minimumQ<=qmin\\n'
        '            && int32_t(qmin)-evidence.minimumQ<=1);\\n'
        '        assert(demand.begin(output.pendingSteps_,output.leadSteps_));\\n'
        '        q0=qmin=qmax=coldMin=coldMax=q;base0=admitted;')
replace('    assert(admitted==2968);',
        '    DemandInterval residual{};\\n'
        '    assert(demand.finish(output.pendingSteps_,output.leadSteps_,12502,true,residual));\\n'
        '    assert(residual.baseSteps==admitted-base0);\\n'
        '    assert(residual.signedPulses==int64_t(EFixture::forward-winF)-int64_t(EFixture::reverse-winR));\\n'
        '    assert(residual.maximumQ==qmax && residual.minimumQ<=qmin\\n'
        '        && int32_t(qmin)-residual.minimumQ<=1);\\n'
        '    assert(admitted==2968);')
replace("(out/'reverse_probe.cpp').write_text(code)",
        "header=(fw/'ExtrusionOutput.h').read_text()\\n"
        "anchor='        pendingSteps_ = pending;\\\\n'\\n"
        "assert header.count(anchor)==1\\n"
        "header=header.replace(anchor,anchor+'        demand.noteAddition(steps, pendingSteps_, leadSteps_);\\\\n')\\n"
        "anchor='    void clearSteps() {\\\\n'\\n"
        "assert header.count(anchor)==1\\n"
        "header=header.replace(anchor,anchor+'        demand.invalidate();\\\\n')\\n"
        "(out/'demand-output.h').write_text(header)\\n"
        "(out/'DemandObservation.h').write_bytes(DEMAND_HEADER.read_bytes())\\n"
        "(out/'reverse_probe.cpp').write_text(code)")
exec(compile(s, str(source), 'exec'), {'__name__': '__main__', '__file__': str(source), 'DEMAND_HEADER': DEMAND_HEADER})''')
header = here / 'DemandObservation.h'
if not header.exists():
    header = here.parents[2] / 'research' / 'task0043' / 'DemandObservation.h'
assert header.is_file(), header
exec(compile(s, str(source), 'exec'), {'__name__': '__main__', '__file__': str(source), 'DEMAND_HEADER': header})
