"""Late N58 first bits from the *old* V1 pause history alone.

Call as parallel.c.planner_window. W = N55 retirement, E = N57 retirement
without refill. Uses only clocks on the old trajectory up to E.
"""
import json

from .windows import FRAME, GAP, geometry, profile

# joint/solo_focus.md, joint/solo_restart_idle.md, pause on #3000.
EMPTY = 146025721


def no_join(cut):
    """First integer start placing the new RX completion strictly after cut."""
    return cut+1-FRAME


def intervals():
    frames = profile()
    moves = geometry(frames)
    assert [moves.get(n) for n in range(55, 60)] == [
        ('Y', 62), ('Z', None), ('X', 80), None, ('X', 79)]
    assert (len(frames[58]), len(frames[59])) == (7, 19)
    duration = FRAME*(len(frames[58])+len(frames[59]))
    # No wait between the two frames, already credited at this time.
    stop = EMPTY-1-duration
    result = {}
    for case, gap in (('entryOnly', 383), ('withPeriod', GAP['X'])):
        # windows_link checks 383 from Timer1 entry to the X rise without
        # any E premise. Ignore the first rise, all Z and the last tail.
        assert GAP['X'] == 383+1072+27
        span = (moves[57][1]-1)*gap
        # W < rise1 and rise80 <= E, all times integers.
        latest = EMPTY-1-span
        start = no_join(latest)
        assert start <= stop and start+FRAME > latest
        result[case] = dict(span=span, latestW=latest, first=start,
                            last=stop, starts=stop-start+1)
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Use assertions')
    print(json.dumps(dict(ranges=intervals(), referenceEmpty=EMPTY,
                          conditional=True, releaseProof=False), sort_keys=True))
