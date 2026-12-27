"""Actual ShortRun and recordSupply code, controlled clock and occupancy, no motion model."""
from pathlib import Path
import subprocess
import sys
import tempfile
import solo_growth_build as build

PRELUDE=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
namespace RMath { template<class T> T max(T a,T b){return a>b?a:b;} }
namespace HAL { uint32_t now; uint32_t timeInMilliseconds(){return now;} }
constexpr uint8_t Y_AXIS=1,Z_AXIS=2,FLAG_JOIN_HOST=1;
struct MoveQueue {
    static constexpr uint8_t capacity=40;
    uint8_t q;
    uint8_t count()const{return q;}
};
struct PrintLine {
    static MoveQueue queue;
    uint8_t primaryAxis=0,joinFlags=FLAG_JOIN_HOST,dir=16;
    int32_t stepsRemaining=30;
    struct {uint16_t vMax=14939;} stepProfile;
};
MoveQueue PrintLine::queue;
struct MotionPlanner { static void recordSupply(const PrintLine&); };
'''

TESTS=r'''
int main(){
    static_assert(ShortRun::maxSteps==64 && ShortRun::reserveDepth==14,"fixture scope");
    static_assert(sizeof(supply.steps)==(GROWTH ? 1u:2u),"counter width");
    PrintLine m;
    unsigned transitions=0,stored=0,full=0,highest=0;
    for(unsigned intervals=1;intervals<=8;++intervals){
        for(unsigned old=2*(intervals-1);old<=64*(intervals-1) && old<=192;++old){
            for(unsigned n=2;n<=64;++n){
                ++transitions;
                supply=ShortRun{};
                supply.rate=16000;
                supply.count=intervals;
                supply.steps=old;
                HAL::now=16;
                PrintLine::queue.q=20;
                m.stepsRemaining=n;
                MotionPlanner::recordSupply(m);
                const unsigned sum=old+n;
                if(intervals<8 && sum<=192){
                    ++stored;
                    highest=highest>sum?highest:sum;
                    assert(supply.steps==sum && supply.rate==16000);
                    assert(supply.count==intervals+1 && supply.windowStart==0);
                }else{
                    // The initial queue depth was zero, so this is not a
                    // fully growing window. The wide sum must be consumed.
                    if(sum==256)++full;
                    const unsigned sample=sum*1000u/16;
                    assert(supply.rate==16000-(16000-sample)/4);
                    assert(supply.count==1 && !supply.steps && supply.windowStart==16);
                }
            }
        }
    }
    assert(highest==192 && full>0);
    printf("growth=%d transitions=%u stored=%u max=%u sum256=%u\n",GROWTH,transitions,stored,highest,full);
    // Relative publication times of N38..44 rounded to the nearest ms.
    // The incoming estimate is synthetic and fixed across all three traces.
    const unsigned delays[3][7]={{10,26,59,71,84,96,125},{10,25,53,65,80,92,117},{11,30,76,113,126,134,142}};
    const unsigned lengths[7]={30,31,30,31,30,31,30};
    unsigned hits=0,controls=0;
    for(const auto& elapsed:delays){
        for(int variant=0;variant<4;++variant){
            const unsigned start=variant==2 ? 6 : variant==3 ? 25 : 22;
            // End a synthetic preceding 8-interval 176-step window at N37.
            // 176/20 ms refreshes 8800 exactly and installs the tested start
            // depth through the same foreground code as a real publication.
            supply=ShortRun{};
            const uint32_t begin=UINT32_MAX-15;
            supply.windowStart=begin-20;
            supply.count=8;
            supply.steps=146;
            supply.rate=8800;
            HAL::now=begin;
            PrintLine::queue.q=start;
            m.stepsRemaining=30;
            MotionPlanner::recordSupply(m);
            assert(supply.windowStart==begin && supply.rate==8800 && !supply.steps && supply.count==1);
#if GROWTH
            assert(supply.initial==start);
#endif
            unsigned total=0;
            for(unsigned k=1;k<=7;++k){
                HAL::now=begin+elapsed[k-1];
                PrintLine::queue.q=start+k-unsigned(variant==1 && k>=4);
                m.stepsRemaining=lengths[k-1];
                total+=lengths[k-1];
                MotionPlanner::recordSupply(m);
                if(k<7){
                    assert(supply.count==1+k && supply.steps==total && supply.rate==8800);
#if GROWTH
                    assert(supply.initial==start);
#endif
                }
            }
            assert(total==213 && supply.count==1 && supply.steps==0 && supply.windowStart==HAL::now);
            const unsigned sample=213000u/elapsed[6];
            const unsigned ordinary=8800-(8800-sample)/4;
            const unsigned expected=variant==3 ? 8800 : GROWTH && variant==0 ? 7700 : ordinary;
            assert(supply.rate==expected);
            if(variant==0)printf("ms=%u sample=%u rate=%u\n",elapsed[6],sample,supply.rate);
            if(supply.rate==7700)++hits;else ++controls;
        }
    }
    assert(hits==(GROWTH ? 3u:0u) && controls==12-hits);
    printf("hits=%u controls=%u\n",hits,controls);
}
'''


def verify(root):
    source=root/'Repetier'
    raw=(source/'MotionPlanner.cpp').read_text()
    assert build.sha256(raw.encode()).hexdigest()=='f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf'
    assert 'static constexpr uint8_t capacity = 40;' in (source/'MoveQueue.h').read_text()
    for rule in ('reference','growth'):
        text=build.change(raw,rule)
        start=text.index('namespace {\nstruct ShortRun {')
        stop=text.index('static float paceShortMove(',start)
        with tempfile.TemporaryDirectory() as work:
            cpp=Path(work)/'growth.cpp'
            exe=cpp.with_suffix('')
            cpp.write_text(PRELUDE+text[start:stop]+TESTS)
            subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror',
                            '-fsanitize=undefined','-fno-sanitize-recover=all',
                            '-DGROWTH='+str(int(rule=='growth')),cpp,'-o',exe],check=True)
            subprocess.run([exe],check=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply clean #2995 root')
    verify(Path(sys.argv[1]).resolve())
