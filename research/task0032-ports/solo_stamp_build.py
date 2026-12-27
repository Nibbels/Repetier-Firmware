"""One timestamp per ordinary host move for the refill cap and the subsequent sample."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base

original=base.generate


def edit(folder):
    def change(file,before,after):
        path=folder/file
        text=path.read_text()
        assert text.count(before)==1,(file,before)
        path.write_text(text.replace(before,after))
    h,cpp,motion='MotionPlanner.h','MotionPlanner.cpp','Motion.cpp'
    change(h,'const MoveTarget* draft = nullptr);','const MoveTarget* draft = nullptr, uint32_t offered = 0);')
    change(h,'recordSupply(const PrintLine& move);','recordSupply(const PrintLine& move, uint32_t now);')
    change(cpp,'recordSupply(const PrintLine& move) {','recordSupply(const PrintLine& move, uint32_t now) {')
    change(cpp,'    const uint32_t now=HAL::timeInMilliseconds();\n','')
    change(cpp,'const float* requestedESteps, const MoveTarget* draft) {',
               'const float* requestedESteps, const MoveTarget* draft, uint32_t offered) {')
    change(cpp,'supply.continues(move.primaryAxis,primarySteps,HAL::timeInMilliseconds())',
               'supply.continues(move.primaryAxis,primarySteps,offered)')
    change(motion,'    const bool noMotion = p->isNoMove();','''    const bool noMotion = p->isNoMove();
    uint32_t offered=0;''')
    change(motion,'        if (!MotionPlanner::prepareCheckedMove(*p,','''        // Measure the interval between preparations. Read actual depth
        // again before publication, after lookahead and any retirements.
        if (ordinaryHost) offered=HAL::timeInMilliseconds();
        if (!MotionPlanner::prepareCheckedMove(*p,''')
    change(motion,'ordinaryHost ? &extrusion.requestedSteps : nullptr, &draft))',
                  'ordinaryHost ? &extrusion.requestedSteps : nullptr, &draft, offered))')
    change(motion,'MotionPlanner::recordSupply(*p);','MotionPlanner::recordSupply(*p,offered);')


def generate(src,tree,group,kind):
    assert group==1 and kind=='stamp'
    original(src,tree,group,'plain')
    edit(tree/'Repetier')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:]),1,'stamp')
