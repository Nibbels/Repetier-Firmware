"""X44 #2995, both direct masks when COMPB followed the preceding TX."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activealigned as aligned, wait_activefirst as first, wait_activewire as wire

cut,term,s = wire.cut,wire.term,wire.s
QUIET = 1904


def previous():
    """Only keep phases compatible with a B flag strictly after P."""
    prior = aligned.tail.TOP
    assert prior==2129 and first.classify(696,24,640)
    assert aligned.span()==(936,1300) and aligned.bounds(84,0)['needsB']
    possible = 0
    for o in range(1,16385):
        flag = 1<<(o-1)
        b = 1+(o+63)%4096
        if term.COMMON&flag and b-4096>-prior:
            possible |= flag
    assert possible.bit_count()==8516
    for n in (QUIET-1,QUIET):
        hit = possible&(term.phase.visible(2,n)|term.phase.visible(4,n))
        assert bool(hit)==(n==QUIET)
    assert first.gap.phases(prior)==dict(count=8516,earliest=QUIET)
    return possible


def bounds(pc,m):
    """Three reads and returns before the next grid event, with or without T first."""
    if pc not in (cut.SET,cut.CLI) or type(m) is not int or not 1150<=m<=(
            1297 if pc==cut.SET else 1380):
        raise ValueError('Unverified direct mask')
    assert (wire.EARLY,wire.STEP,wire.R,wire.READ)==(1179,640,82,33)
    extra = s.offsets(pc)
    k = s.gap.TICKS[s.gap.P] if pc==cut.SET else term.TICKS
    assert k==(227 if pc==cut.SET else 149)
    assert extra[:4]==((0,2,4,6) if pc==cut.SET else (0,1,2,7))
    # No second Timer1. Even the settings case ends before 2*1179
    # and writes TOP 3000 before it could need that repeat.
    last = m+extra[3]+k+3*wire.R
    assert last<min(QUIET,3*wire.STEP,2*wire.EARLY,2996)
    assert m+extra[2]+k+wire.R+wire.READ<3*wire.STEP
    return dict(first=m,lateTimer=max(wire.EARLY,m+1),lateThird=max(1280,m+34),
                earlyThird=max(1280,m+extra[1]+k+34),end=last)


def check():
    if not __debug__:
        raise ValueError('Active assertions required')
    mask = previous()
    rows = {}
    for key,prior in wire.envelopes().items():
        pc = cut.SET if key.startswith('settings/') else cut.CLI
        row = bounds(pc,prior['foreground'])
        assert row['lateThird']==prior['lateThird']
        assert row['lateTimer']<=prior['lateTimer'] and row['earlyThird']<=prior['earlyThird']
        rows[key] = row
    assert len(rows)==36 and max(v['end'] for v in rows.values())==1782
    return dict(previousMax=aligned.tail.TOP,possible=mask.bit_count(),firstGrid=QUIET,
                earlyTimer=wire.EARLY,rows=rows,conditional=True,firstGapOnly=True,
                unconditionalPairReduction=0,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True))
