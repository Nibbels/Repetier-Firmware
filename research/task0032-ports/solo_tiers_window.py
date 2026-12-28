"""X44 host checks of cadence's 40-record condition and bonus boundaries.
CHECKOUT_1b16d032 ZIP_2995. Controlled milliseconds, no physical motion.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
from solo_growth_window import PRELUDE
from solo_tiers_host import edit,solo

TEST=r'''
int main(){
    static_assert(ShortRun::maxSteps==64 && MoveQueue::capacity==40,"fixture");
    PrintLine line;
    unsigned histories=0,transitions=0,prices=0;
    for(unsigned n=2;n<=64;++n){
        supply=ShortRun{};
        PrintLine::queue.q=15;
        line.stepsRemaining=n;
        HAL::now=UINT32_MAX-12U;
        for(unsigned i=1;i<=41;++i){
            MotionPlanner::recordSupply(line);
            assert(supply.last==n && supply.count);
            assert(supply.stable==(i<40 ? i : 40));
            ++histories;
            HAL::now+=5;
            const auto prior=supply;
            for(unsigned next=2;next<=64;++next){
                auto m=line;
                m.stepsRemaining=next;
                supply=prior;
                MotionPlanner::recordSupply(m);
                const bool close=n+1>=next && next+1>=n;
                const unsigned expected=close ? (i>=39 ? 40 : i+1) : 1;
                assert(supply.last==next && supply.stable==expected);
                ++transitions;
                auto forPrice=prior;
                // Exercise both exact edges of the 5 ms decision and
                // the 128 rate threshold independent of the history.
                const unsigned rates[]={1U,127U,128U,5405U,200*next-1,200*next,200*next+1,31250U};
                const unsigned depths[]={0,13,14,31,32,38,39};
                for(unsigned r:rates) for(unsigned q:depths){
                    forPrice.rate=uint16_t(r);
                    const unsigned limit=r<8*next ? 8*next : r;
                    const bool cut=i>=40 && limit>=128 && 1000*next>=5*limit;
                    const unsigned bonus=limit/(cut?16:8);
                    const unsigned bound=q<14?limit-limit/8:q>=32?limit+bonus:limit;
                    assert(forPrice.ceiling(uint16_t(next),uint8_t(q))==bound);
                    ++prices;
                }
            }
            supply=prior;
        }
        // Verify reset at an expired window, motor change, ineligible
        // motion and the associated first active admission.
        const auto old=supply;
        HAL::now=old.windowStart+1001;
        MotionPlanner::recordSupply(line);
        assert(supply.stable==1);
        HAL::now=old.windowStart+10;
        supply=old;
        auto y=line;
        y.primaryAxis=1;
        MotionPlanner::recordSupply(y);
        assert(supply.stable==1);
        supply=old;
        auto excluded=line;
        excluded.joinFlags=0;
        MotionPlanner::recordSupply(excluded);
        assert(!supply.count);
        MotionPlanner::recordSupply(line);
        assert(supply.stable==1);
    }
    assert(histories==63*41 && transitions==63*histories && prices==56*transitions);
    std::printf("HISTORIES %u TRANSITIONS %u PRICES %u releaseProof=False\n",histories,transitions,prices);
}
'''


def run(root,archive):
    solo.verify(root,archive)
    code=edit((root/'Repetier/MotionPlanner.cpp').read_text(),'cadence')
    first=code.index('namespace {\nstruct ShortRun {')
    last=code.index('static float paceShortMove(',first)
    with tempfile.TemporaryDirectory() as work:
        source=Path(work)/'test.cpp'
        source.write_text(PRELUDE+code[first:last]+TEST)
        exe=source.with_suffix('')
        subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror',
                        '-fsanitize=undefined','-fno-sanitize-recover=all',source,'-o',exe],check=True)
        subprocess.run([exe],check=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
