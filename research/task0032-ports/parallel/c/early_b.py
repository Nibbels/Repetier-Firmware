"""Last 16 V1 bytes after M105 at the controller, with or without TX before the CLI.

Pure integer certificate. Time zero is controller entry. Only one
completed, higher priority COMPB needed before the thirteenth old RX.
"""
from .windows import FRAME, profile
from .windows_tail import thermal

N = 16
FIRST = 170
FG = 6698
RX = 82
B = 232
PERIOD = 4096
TIMER = 598


def price(k, fg=FG, timer=TIMER, rx=RX, prior_b=True):
    """Minimum ticks to the CLI if k of the remaining ends are already serviced."""
    if not 0 <= k < N or min(fg,timer,rx) < 0:
        raise ValueError('Check prefix counts and costs')
    # At least one release strictly after controller entry, strictly before end k.
    # Require k's RX selection before CLI, normal priority, and intact COMPB grid.
    older = k > 0 and FIRST+(k-1)*FRAME > PERIOD
    return fg + timer + k*rx + B*(prior_b and older)


def bound(**kw):
    """First possible x>=1 with three or four further byte ends."""
    return {further:min((price(k,**kw) - (FIRST+k*FRAME),k)
                         for k in range(N-further+1)) for further in (3,4)}


def check():
    packets = profile()
    assert sum(map(len,(packets[n] for n in range(58,64))))*FRAME == 65280
    assert 65280-55510 == FIRST+(N-1)*FRAME == 9770
    assert min(thermal.predict(1,r,74)['at']-40-74
               for r in (-320,-16,-15,-14,14,15,16,320)) == TIMER
    assert bound() == {3:(104,13),4:(662,12)}
    assert price(13) == 8594 and price(12) == 8512
    assert bound(timer=494)[3] == (0,13) and bound(timer=493)[3] == (-1,13)
    # This reasoning by itself does not cover discarded RX or failed B service.
    assert bound(prior_b=False)[3] == (-128,13)
    assert bound(rx=66)[3] == (-104,13)
    assert bound(timer=596)[3] == (102,13)
    assert bound(timer=0)[4] == (64,12)
    return dict(three=bound()[3],four=bound()[4],withoutTimer=bound(timer=0)[4],
                runHistory=False,conditional=True,releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    print(check())
