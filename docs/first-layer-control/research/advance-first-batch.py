"""Task0043: conditional first required batch vs incidental later batches.

Usage: python3 advance-first-batch.py Repetier scratch_directory
Reuse the pinned asynchronous trace generator and actual PressureMeasurement
batch owner. The constant pressure fixture isolates admission yield; there
is no sensor or material settling model. No proposed firmware threshold.
"""
from pathlib import Path
import hashlib
import subprocess
import sys

here = Path(__file__).resolve().parent
fw = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
source = here / 'advance-asynchronous-windows.py'
raw = source.read_bytes()
assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == '346aeb57040609ec482977b9cf51ab5f33ce02a5'
measurement = (fw / 'PressureMeasurement.h').read_bytes()
assert hashlib.sha1(b'blob '+str(len(measurement)).encode()+b'\0'+measurement).hexdigest() == '67a8861de9a453f301c7e0775565a054df01ca5f'
subprocess.run([sys.executable, str(source), str(fw), str(out / 'base')], check=True)
code = (out / 'base' / 'asynchronous.cpp').read_text()


def replace(old, new):
    global code
    assert code.count(old) == 1, old
    code = code.replace(old, new)


replace('#include "DemandObservation.h"', '#include "DemandObservation.h"\n#include "PressureMeasurement.h"')
replace('        unsigned batches[5]={},phaseBatches[5]={};', '''        unsigned batches[5]={},phaseBatches[5]={};
        unsigned firstBoth=0, laterOnly=0, firstFailed=0, firstLimits[5]={};
        const unsigned deadlines[]={1000,1500,2000,3000};
        unsigned beforeDeadline[4]={},limitBy3s[5]={};
        unsigned eventual=0,latestSuccessMs=0;''')
replace('            bool seenBatch=false,seenLimit[5]={};', '''            bool seenBatch=false,seenLimit[5]={};
            // Mirror the current reference's first post-settle batch:
            // actual averaging owner, synthetic constant pressure, and
            // fail closed on its first otherwise-needed unqualified window.
            constexpr uint32_t origin=UINT32_MAX-100U;
            const uint32_t firstTickMs=uint32_t(start/250);
            const size_t firstIndex=firstTickMs<251?1:0;
            uint32_t earliest=UINT32_MAX,earliestLimit[5];
            for(auto& time:earliestLimit)time=UINT32_MAX;
            PressureMeasurement measurement;
            measurement.begin({4,0,30},origin,250);
            bool rejected=false;
            unsigned measured=0;
            int32_t firstLow=32767,firstHigh=-32768;''')
replace('                history.push_back({nb&&bb,evidence.minimumQ,evidence.maximumQ});', '''                history.push_back({nb&&bb,evidence.minimumQ,evidence.maximumQ});
                const uint32_t startMs=origin+uint32_t(start/250);
                const uint32_t readMs=origin+uint32_t((start+period)/250);
                if(!rejected&&measurement.acceptsSample(startMs)) {
                    if(!(nb&&bb))rejected=true;
                    else {
                        assert(measurement.record(startMs,readMs,600,uint16_t(history.size())));
                        ++measured;
                        firstLow=std::min(firstLow,int32_t(evidence.minimumQ));
                        firstHigh=std::max(firstHigh,int32_t(evidence.maximumQ));
                    }
                }''')
# Record completion of the earliest wholly post-settle consecutive batch.
# Retain the previous incidental any-group statistics unchanged.
replace('                seenBatch=true;', '''                seenBatch=true;
                if(history.size()-4>=firstIndex) {
                    const uint32_t completedMs=uint32_t((start+period)/250);
                    earliest=std::min(earliest,completedMs);
                    for(unsigned j=0;j<5;++j)if(unsigned(high-low)<=limits[j])
                        earliestLimit[j]=std::min(earliestLimit[j],completedMs);
                }''')
replace('            phasesWithBatch+=seenBatch;', '''            // Independent oracle: the current minimum spacing=1ms makes
            // the first eligible start >=251ms; subsequent starts are
            // separated by far more than that. No selective skipping.
            assert(history.size()>=firstIndex+4);
            unsigned expected=0;
            while(expected<4&&history[firstIndex+expected].both)++expected;
            assert(measured==expected&&rejected==(expected!=4));
            const bool stable=measurement.result()==PressureMeasurement::Result::Stable;
            assert(stable==(expected==4));
            if(stable) {
                assert(measurement.average()==600&&measurement.minimum()==600&&measurement.maximum()==600);
                assert(measurement.window().lastSequence==firstIndex+4);
                ++firstBoth;
                for(unsigned j=0;j<5;++j)firstLimits[j]+=unsigned(firstHigh-firstLow)<=limits[j];
            } else ++firstFailed;
            laterOnly+=seenBatch&&!stable;
            if(stable)assert(earliest==measurement.window().lastReadAtMs-origin);
            if(earliest!=UINT32_MAX){++eventual;latestSuccessMs=std::max(latestSuccessMs,unsigned(earliest));}
            for(unsigned j=0;j<4;++j)beforeDeadline[j]+=earliest<=deadlines[j];
            for(unsigned j=0;j<5;++j)limitBy3s[j]+=earliestLimit[j]<=3000;
            phasesWithBatch+=seenBatch;''')
replace('        assert(exactBoth==both+uncertaintyLost);', '''        assert(exactBoth==both+uncertaintyLost);
        assert(firstBoth+firstFailed==16&&firstBoth+laterOnly==phasesWithBatch);
        printf("first F=%u A=%.0f us=%u first=%u laterOnly=%u none=%u firstQ2=%u firstQ5=%u firstQ10=%u firstQ20=%u firstQ40=%u PASS\\n",
            feed,advance,period*4,firstBoth,laterOnly,16-phasesWithBatch,
            firstLimits[0],firstLimits[1],firstLimits[2],firstLimits[3],firstLimits[4]);
        assert(beforeDeadline[0]<=beforeDeadline[1]&&beforeDeadline[1]<=beforeDeadline[2]
            &&beforeDeadline[2]<=beforeDeadline[3]&&beforeDeadline[3]<=eventual&&eventual<=phasesWithBatch);
        assert(firstBoth<=beforeDeadline[3]);
        printf("deadline F=%u A=%.0f us=%u by1s=%u by1p5s=%u by2s=%u by3s=%u eventual=%u latestMs=%u by3sQ2=%u by3sQ5=%u by3sQ10=%u by3sQ20=%u by3sQ40=%u PASS\\n",
            feed,advance,period*4,beforeDeadline[0],beforeDeadline[1],beforeDeadline[2],beforeDeadline[3],eventual,
            latestSuccessMs,limitBy3s[0],limitBy3s[1],limitBy3s[2],limitBy3s[3],limitBy3s[4]);''')
(out / 'first-batch.cpp').write_text(code)
(out / 'DemandObservation.h').write_bytes((out / 'base' / 'DemandObservation.h').read_bytes())
subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                '-fno-sanitize-recover=all','-I',str(fw),str(out/'first-batch.cpp'),
                '-o',str(out/'first-batch')],check=True)
subprocess.run([str(out/'first-batch')],check=True)
