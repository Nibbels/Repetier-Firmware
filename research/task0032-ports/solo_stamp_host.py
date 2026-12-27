"""When no time passes inside preparation, the two measurements must agree."""
from pathlib import Path
import sys
from solo_stamp_build import edit
from solo_space_host import build,run,validate
from solo_transitions import check,REFERENCE,start_e,shifted
from solo_low_host import extrusion,XE
from solo_rise_host import command


def fixture(tmp):
    folder=tmp/'Repetier'
    for file in ('Motion.cpp','MotionPlanner.h','MotionPlanner.cpp'):
        p=folder/file
        if p.is_symlink():
            text=p.read_text()
            p.unlink()
            p.write_text(text)
        assert p.resolve().parent==folder
    edit(folder)


def main(root,archive):
    cases=[shifted(j) for j in range(4)]+[start_e()]
    for gap in (212544,212545):
        words=command(101394,count=3500,seed=123648).split()
        words[14+5*(953-2)]=str(gap)
        cases.append(' '.join(words)+'\n')
    cases.extend(extrusion(*k) for k in XE)
    with build(root,archive) as a,build(root,archive,fixture=fixture) as b:
        check(b,REFERENCE)
        n=0
        for data in cases:
            rows,total=run(b,data)
            validate(rows,data)
            assert run(a,data)==(rows,total)
            n+=len(rows)
    assert n==52000
    print(len(cases),n,'identical host admissions including slot waits, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
