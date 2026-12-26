"""Which *fresh* TOV3 positions from timer3_window.py fit both boot traces?"""

from collections import Counter
from uart_sweep import PROBES

B = 4096
T0 = 4 * B
LAP = B * 4096


def losses():
    # Historical timing inputs only. Recount the exact injection trials
    # (including the peripheral-first tie), not arbitrary wire delays.
    for port, count, cases in (
        ("X19", 10560, [(102,1347), (358,1345), (614,1345)]),
        ("X44", 6080, [(145,1330), (401,1330)]),
    ):
        _, ready = PROBES[port]
        assert count % 4 == 0
        for offset, first in cases:
            f = count * B + 64 - ready - offset
            for old, saved in ((74,0), (126,69), (254,67)):
                extra = (0,24,27) if port == "X19" and old != 74 else (0,)
                for cost in extra:
                    age = first - saved + cost
                    for shift in {0, age-1304, age-1303, age-1280, age-1279}:
                        if shift >= 0 and age - shift >= 1304:
                            yield port, old, f, shift


def check():
    rows = list(losses())
    assert Counter(r[0] for r in rows) == {"X19":15, "X44":4}
    forbidden = {r[2] for r in rows}
    assert forbidden == {64, -192, -448}
    # OCR0B == 0 at the cut. In units of B the same target recurs
    # every four services. Even a whole missed Timer0 rotation changes
    # the date, but not the residue, provided counters stay in phase.
    matches = lambda q: {f for f in forbidden if (q-B-f) % T0 == 0}
    assert all(matches(B+f) == {f} for f in forbidden)
    assert matches(4160) == {64}
    # COMPB has the same 62/63 phase as the compensation and WDI tick.
    assert [h for h in range(1,126) if h*4096 % 125 in (0,62)] == [97,125]
    for start, expected in ((10330846,15296),(10331524,14528)):
        # p = 0, fixed application path. For the other 255 phases hold
        # start constant and shift the earlier equality, as in joint_start.
        assert start - start % 256 + LAP == (27107840 if start == 10330846 else 27108608)
        assert 10345920 - start + start%256 == expected
        qs = {10345920 + ((36236%64+p)//64)*64 - p - start + (start+p)%256 for p in range(256)}
        assert qs == (set(range(15040,15297,64)) if expected == 15296
                      else set(range(14400,14657,64)))
        for q in qs:
            assert not matches(q)
            # Apply the hypotheses established separately by timer3_pending:
            # timely OCR0B, ISR ends by F+5588, no ADC polls skipped.
            # Candidate must be a publication, overlap the flag and have
            # no earlier publication whose flag already followed the wrap.
            candidates = [d for d in range(-4,65)
                          if d%32 == 0 and q+(d-1)*B+5588 >= 0
                          and q+(d-33)*B <= 0]
            assert candidates == [0] and 2*(candidates[0]-1)%256 == 254
            assert q > 1792   # excludes the separate 126 case with skips
        print("FRESH", expected, sorted(qs), expected-B, len(rows), "excluded; releaseProof=False")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    check()
