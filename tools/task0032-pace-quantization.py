"""Count period and rate changes for adjacent binary32 feed requests.

Pass the eaace79a and 59885aba checkouts. Compile the two pinned functions
with binary32 arithmetic. Model X lengths at 152.38 steps/mm, M220=100.
Use F=1..12000 mm/min and the adjacent positive binary32 values on both
sides of each integer. Count the truncated interval with its 512-cycle
floor, then the integer rate. No axis, supply, junction, timer or wire
constraints are simulated. The counts measure sensitivity on this grid.
"""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile


HASHES=(
    'a12ffa57325dd66c60916ec7986a286efdde93176cef6826ee1ed7b69152f024',
    'f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf',
)


def extract(root,digest,name):
    text=(root/'Repetier/MotionPlanner.cpp').read_text()
    assert sha256(text.encode()).hexdigest()==digest
    start=text.index('static float paceShortMove(')
    end=text.index('\n}',start)+2
    return text[start:end].replace('paceShortMove',name)


PROGRAM=r'''
#include <algorithm>
#include <cassert>
#include <cfloat>
#include <cmath>
#include <cstdint>
#include <cstdio>
static_assert(FLT_EVAL_METHOD==0 && FLT_RADIX==2 && FLT_MANT_DIG==24,"binary32");
constexpr unsigned LOW_TICKS_PER_MOVE=250000, MOVE_CACHE_LOW=10;
constexpr int hz=16000000;
@functions@

int main() {
    std::puts("q cases short oldDrops newDrops periodLonger periodShorter faster slower minDelta maxDelta");
    for (uint8_t q=0;q<=10;++q) {
        int cases=0,shorts=0,oldDrops=0,newDrops=0,longer=0,shorter=0;
        int faster=0,slower=0,lo=0,hi=0;
        for (int n=1;n<=125;++n) {
            const float distance=n*(1.0f/152.38f);
            int oldRate=0,newRate=0;
            float prior=INFINITY;
            for (int feed=1;feed<=12000;++feed) {
                const float f=feed;
                for (float v : {std::nextafter(f,0.f),f,std::nextafter(f,INFINITY)}) {
                    const float t=hz*distance/(v*100.f*0.00016666666f);
                    const float old=legacy(t,q),now=current(t,q);
                    assert(now>=t && t>0 && t<=prior);
                    if (q>=2) assert(now<=current(prior,q));
                    if (q>=10 || t>=LOW_TICKS_PER_MOVE) assert(old==t && now==t);
                    prior=t;
                    int d0=std::max(512,int(old/n)), d1=std::max(512,int(now/n));
                    assert(std::abs(d1-d0)<=1);
                    longer+=d1>d0;
                    shorter+=d1<d0;
                    int r0=hz/d0, r1=hz/d1;
                    oldDrops+=r0<oldRate;
                    newDrops+=r1<newRate;
                    oldRate=r0;
                    newRate=r1;
                    faster+=r1>r0;
                    slower+=r1<r0;
                    lo=std::min(lo,r1-r0);
                    hi=std::max(hi,r1-r0);
                    ++cases;
                    shorts+=t<LOW_TICKS_PER_MOVE;
                }
            }
        }
        assert(cases==4500000 && (q<2 || !newDrops));
        std::printf("%d %d %d %d %d %d %d %d %d %d %d\n",q,cases,shorts,oldDrops,
                    newDrops,longer,shorter,faster,slower,lo,hi);
    }
}
'''


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    functions=[extract(Path(root),digest,name) for root,digest,name in
               zip(sys.argv[1:],HASHES,('legacy','current'),strict=True)]
    with tempfile.TemporaryDirectory() as work:
        source=Path(work)/'probe.cpp'
        source.write_text(PROGRAM.replace('@functions@','\n'.join(functions)))
        binary=source.with_suffix('')
        subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror',
                        '-ffp-contract=off','-fno-fast-math','-fsanitize=undefined,float-cast-overflow',
                        '-fno-sanitize-recover=all',source,'-o',binary],check=True)
        subprocess.run([binary],check=True)
