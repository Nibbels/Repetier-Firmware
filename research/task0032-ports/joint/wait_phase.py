"""X44: replace a fixed previous OCR0A by a longer foreground prefix."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_origin as origin

series = origin.series
OPEN,TX,RX,WRITE,FRAME = origin.OPEN,origin.TX,origin.RX,origin.WRITE,origin.FRAME
PREFIX = -2100
# TCNT0=188 at selection+184, allow either adjacent endpoint.
EARLY,LATE = (188-213)*64-1-184,(189-213)*64-184


def next_tx(prefix,older):
    return prefix+older*(RX+OPEN)+OPEN


def compare_flag(old):
    """Last compare flag before the end of the allowable A interval."""
    if type(old) is not int or not 0<=old<=255:
        raise ValueError('Expected an eight-bit OCR0A')
    flag = (old+1-213)*64
    return flag if flag<=LATE else flag-16384


def phase_check():
    if not __debug__:
        raise ValueError('Active assertions required')
    assert (EARLY,LATE)==(-1785,-1720)
    # No pre-existing A flag or rearming in the prefix. All possible
    # selections return in the credit proof's range.
    flags = {v:compare_flag(v) for v in range(256)}
    live = {k:v for k,v in flags.items() if PREFIX<=v<=LATE}
    assert live==dict(zip(range(180,186),range(-2048,-1727,64)))
    assert all(t+231 in series.credit.RETURNS for t in range(EARLY,LATE+1))
    # If N20 or an interior position controls the arrival, at most
    # two older RX are waiting. They are done by -1926 at the latest.
    drained = next_tx(PREFIX,2)-OPEN
    assert drained==-1926
    assert max(max(v,drained)+OPEN for v in live.values() if v!=series.A)<EARLY
    # Earlier flags require a TX to defer A. The 185 flag instead
    # requires a TX to keep RX from winning. Cover all resulting T.
    lo,hi = EARLY-TX-OPEN,LATE-TX-1
    assert (lo,hi)==(-1864,-1795) and next_tx(PREFIX,2)<lo
    # UDR cannot have stayed free from PREFIX until T. Its last release
    # must therefore coincide with a shift that started at or after PREFIX.
    first = PREFIX+FRAME,hi+FRAME
    assert first==(-1460,-1155)
    latest_tx = max(series.B+OPEN+651,first[1])+OPEN+RX+OPEN
    second = first[0]+FRAME,max(first[1]+FRAME,latest_tx+WRITE)
    assert latest_tx==-532 and second==(-820,-490)
    # With a credit-paced second or third position, the first normal
    # response must be served even before EARLY. Reuse the weaker
    # latest O selection from the 2000-clock proof.
    queued = next_tx(PREFIX,3)
    assert queued-608<PREFIX and queued<EARLY and queued<=next_tx(origin.PREFIX,2)
    assert next_tx(PREFIX,3)-OPEN<EARLY
    assert series.verify(651)['through']==32
    for s in range(-489,-485):
        for x in range(1,33):
            third = s+x-2*FRAME
            assert third-608<PREFIX and third-FRAME<PREFIX
            assert third+OPEN<series.A and third+RX>LATE
            assert second[1]<s<second[0]+FRAME
            for j in (1,2):
                row = origin.paced(j,s,x)
                assert row['d']-FRAME<PREFIX
                assert max(row['d'],queued+WRITE)<=row['o']
            assert s+x-3*FRAME<PREFIX
            assert LATE+231+2*RX+3*OPEN-2*FRAME<PREFIX
    return dict(prefix=PREFIX,oldCompare=list(live),selection=[EARLY,LATE],
                first=list(first),second=list(second),latestResponse=queued,
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(phase_check(),sort_keys=True))
