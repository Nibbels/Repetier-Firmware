"""Re-use the independent prepared-slot oracle on the unscaled primary clock."""
import subprocess
import sys


def run(root, hist, here, once):
    tests=root/'tests'
    grid=tests/'task0044-grid.cpp'
    shell=grid.read_text().split('constexpr unsigned length=')[0]
    shell=once(shell, 'return 10;', 'return 8;')
    shell=once(shell, 'ePitch=1.f/160', 'ePitch=1.f/256')
    shell=once(shell, 'ePitch : 1.f/160', 'ePitch : 1.f/152.38f')
    shell=once(shell, '#include "motion.inc"', '''#include <vector>
#include <cstring>
#include "motion.inc"
constexpr double S=152.38;
static bool reduceNow;
static unsigned pitch(const PrintLine&) {return 512;}
static unsigned checkedPitch(const PrintLine&) {return 512;}
static int signedSteps(const PrintLine& m,unsigned j) {
    return (m.dir & (1<<j)) ? m.delta[j] : -m.delta[j];
}''')
    old=(hist/'xy_braking.inc').read_text()
    cases=old[old.index('struct Chord'):old.index('static unsigned checkedPitch')]
    cases+=old[old.index('static uint64_t credit'):old.index('static void compare')]
    # Tag ideal, pre-admitted diagonals only. Raw intent, real G1, Advance
    # and physical E are covered by the other fixture. This one checks cuts.
    cases=once(cases,'    const unsigned k=pitch(m);','''    const unsigned k=pitch(m);
    if (studyMode && n>=2 && n<=64) {
        if (m.delta[1-m.primaryAxis]==int(n)-1)
            m.stepProfile.mirror=mirrorCap(n,1.f/152.38f,8.f);
        if ((studyMode==5 || studyMode==7) && m.delta[0]==m.delta[1])
            m.stepProfile.mirror=31250;
    }''')
    cases=once(cases,'    eJerk=6;', '    eJerk=12;')
    cases=once(cases,'<=6*256','<=12*256')
    cases=once(cases,'        if (i==cut) {','''        if (reduceNow) {
            if (i==total/5) Printer::digitCompensation.scale=2048;
            if (i==total/2) Printer::digitCompensation.scale=20480;
            if (i==3*total/4) Printer::digitCompensation.scale=0;
        }
        if (i==cut) {''')
    # Unextended boundaries inherit the production pair transfer, including
    # the last armed step crossing a pair at the instant of a brake request.
    cases=once(cases,'                assert(!metric && normal);','''                const uint32_t root=uint32_t(std::sqrt(double(end)));
                const uint32_t den=old.stepProfile.vEnd;
                assert(den && root<=den);
                const uint32_t entry=uint32_t(next->stepProfile.vStart)*root/den;
                assert(Timer::queuedRate==entry && entry);''')
    cases=once(cases,'    assert(q.count()==p.path.size()+1);',
               '''    assert(q.count()==p.path.size()+1);
    assert(q.slot(q.writeIndex()==0 ? 39 : q.writeIndex()-1).isBlocked());''')
    grid.write_text(shell+cases+(here/'cuts.inc').read_text())
    subprocess.run([sys.executable,'-B',tests/'task0044-grid.py'],check=True,cwd=root)
