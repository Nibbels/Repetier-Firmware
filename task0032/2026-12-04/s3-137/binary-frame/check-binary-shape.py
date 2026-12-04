"""Compare the actual pre/post calculators and recovery decisions, incl. malformed headers."""
from pathlib import Path
import argparse
import subprocess
import tempfile
import json

parser = argparse.ArgumentParser()
parser.add_argument('previous', type=Path)
parser.add_argument('candidate', type=Path)
args = parser.parse_args()
previous, candidate = (path.resolve() / 'Repetier' for path in (args.previous, args.candidate))
source = (previous/'GCodeInput.cpp').read_text()
begin = source.index('uint8_t GCodeInput::computeBinarySize(')
end = source.index('} // computeBinarySize', begin) + 1
old_size = source[begin:end].replace('GCodeInput::computeBinarySize', 'oldSize')
envelope = (previous/'ResendEnvelope.h').read_text().replace('ResendEnvelope','OldEnvelope').replace('RF_RESEND_ENVELOPE_H','OLD_RESEND_ENVELOPE_H')
main = r'''
#include <stdint.h>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include "BinaryFrame.h"
#include "ResendEnvelope.h"
namespace RMath { using std::min; }
constexpr int maxBinaryTextSize = 80;
#include "old.inc"
unsigned long cases=0, decisions=0;
void check(unsigned flags, unsigned ext, unsigned text) {
    alignas(uint16_t) uint8_t bytes[100] = {};
    bytes[0]=flags; bytes[1]=flags>>8; bytes[2]=ext; bytes[3]=ext>>8;
    bytes[4]=text; bytes[5]=129; bytes[6]=233; bytes[7]=117;
    auto size=oldSize(reinterpret_cast<char*>(bytes));
    if(size!=BinaryFrame::size(bytes)) std::abort();
    // Earliest completion, exact and adjacent boundaries, receiver cap.
    int lengths[]={0,4,5,6,7,8,9,static_cast<int>(size)-1,size,static_cast<int>(size)+1,95,96,97};
    for(int len : lengths) {
        auto a=OldEnvelope::binary(bytes,len);
        auto b=ResendEnvelope::binary(bytes,len);
        if(a.line!=b.line || static_cast<int>(a.mode)!=static_cast<int>(b.mode) || a.verified!=b.verified) std::abort();
        ++decisions;
    }
    ++cases;
}
int main() {
    for(unsigned bits=0;bits<=65535;++bits) {
        for(unsigned ext:{0,1,0x400,0x7ff,0x800,0xffff}) check(bits,ext,bits>>8);
        for(unsigned flags:{0x1185,0x1083,0x9083,0x9fff,0xffff}) check(flags,bits,bits);
    }
    for(unsigned text=0;text<256;++text) {
        for(unsigned flags:{0x8083,0x9083,0x9fff,0xffff}) {
            for(unsigned ext:{0,1,0x7ff,0x800,0xffff}) check(flags,ext,text);
        }
    }
    std::printf("{\"wireSizeComparisons\":%lu,\"replayEnvelopeComparisons\":%lu}\n",cases,decisions);
}
'''
with tempfile.TemporaryDirectory() as name:
    root=Path(name)
    (root/'old.inc').write_text(envelope+'\n'+old_size)
    (root/'check.cc').write_text(main)
    subprocess.run(['c++','-std=c++11','-O2','-fno-strict-aliasing','-I',str(candidate),str(root/'check.cc'),'-o',str(root/'check')],check=True)
    result=subprocess.run([str(root/'check')],stdout=subprocess.PIPE,text=True,check=True)
    print(json.dumps(json.loads(result.stdout),indent=2))
