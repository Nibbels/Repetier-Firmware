"""Line-wise admission for arbitrary finite prefixes of X44 queue motion."""
from itertools import product
from .density import AUTO, UNIT, SLOT, Booking, ceil, bounds

# Independent of the actual fixed I in 36..40. Same assumptions as revised_credit.
PERIOD = 42*64 + 4 + 216
FIRST = 216 + 3*PERIOD
MARGIN = FIRST + 2*SLOT


class Prefix:
    """Input tuples: primary count, signed base count, positive XY ECMP ceiling.

    Values in excess are in CPU clocks times UNIT. No work is credited for
    E-free travel. Neither direction nor time-to-drain is asserted by this test.
    """
    def __init__(self, lead=16383, rho=AUTO):
        if type(lead) is not int or type(rho) is not int or not (0 <= lead <= 16383 and 0 <= rho <= UNIT):
            raise ValueError('invalid lead or ECMP bound')
        self.lead, self.rho = lead, rho
        self.excess = [0, 0]
        self.peak = [0, 0]
        self.extra = [0, rho]
        self.room = [32765-lead, 16382]

    def advance(self, n, e, ratio=0):
        if (any(type(x) is not int for x in (n, e, ratio)) or
                not (n > 0 and abs(e) <= n and 0 <= ratio <= self.rho) or (e <= 0 and ratio)):
            raise ValueError('invalid primary count, signed booking count or ratio')
        if not e:
            return self.accepted()
        work = n*SLOT*UNIT
        # A negative score reduces accumulated excess, never below zero.
        for i, sign in enumerate((-1, 1)):
            amount = sign*e*UNIT + (e*ratio if sign == 1 else 0)
            self.excess[i] = max(0, self.excess[i]+PERIOD*amount-work)
            self.peak[i] = max(self.peak[i], self.excess[i])
        return self.accepted()

    def upper(self, i):
        return 1 + ceil(self.peak[i]+MARGIN*UNIT+PERIOD*(UNIT+self.extra[i]), PERIOD*UNIT)

    def accepted(self):
        return all(self.upper(i) <= self.room[i] for i in (0, 1))

    def limits(self):
        return -self.lead-self.upper(0), self.upper(1)


def reference(lines, lead, ratio):
    """Expand every booking, then compare both directions with density.bounds."""
    proof = Prefix(lead, ratio)
    items = []
    for n, e, r in lines:
        assert proof.advance(n,e,r)
        indices = [j*n//abs(e) for j in range(abs(e))]
        for a,b in zip(indices, indices[1:]+[n]):
            items.append(Booking(1 if e>0 else -1, SLOT*(b-a), 0, lead, r))
    if not items:
        return
    lo, hi = proof.limits()
    for a,b in bounds(items,FIRST+SLOT,PERIOD):
        assert lo <= a <= b <= hi

    # Independent exhaustive enumeration of all partial-line windows.
    for i, sign in enumerate((-1,1)):
        for end in range(len(items)):
            d = 0
            for j in range(end, -1, -1):
                row = items[j]
                q = sign*row.step*UNIT + (row.rho if row.step == sign else 0)
                d += PERIOD*q - (row.gap*UNIT if j < end else 0)
                assert d <= proof.peak[i]+SLOT*UNIT+PERIOD*(UNIT+proof.extra[i])


def regression():
    choices = [(1,0,0), (1,1,0), (1,-1,0), (4,1,AUTO), (7,3,AUTO//2),
               (8,-3,0), (13,3,AUTO), (3,3,UNIT)]
    for i, lines in enumerate(product(choices, repeat=4)):
        reference(lines, (0,37,16383)[i%3], UNIT if choices[-1] in lines else AUTO)
    print('partial line checks', len(choices)**4)
    for line in [(0,0,0), (1,2,0), (1,-1,AUTO), (1,1,AUTO+1), (2,1.0,0)]:
        try:
            Prefix().advance(*line)
        except ValueError:
            continue
        raise AssertionError(line)


def examples():
    # The worst dense part has one primary step for every positive deposition.
    # Deliberately split it, and split the repayment in a different way.
    p = Prefix(lead=37)
    for line in [(1,1,AUTO), (1,0,0), (69,69,AUTO), (825,165,AUTO)]:
        assert p.advance(*line)
    assert p.excess[1] > 0
    assert p.advance(5,1,AUTO) and p.excess == [0,0]
    assert p.upper(1) == 60
    assert p.advance(70,-70) and p.advance(830,-166)
    assert p.excess == [0,0] and p.limits() == (-94,60)
    print('70 dense then 166 sparse', p.limits())
    for ratio, count in [(0,22602), (AUTO,21142), (UNIT,9495)]:
        check = Prefix(rho=ratio)
        assert check.advance(count,count,ratio) and check.upper(1) == 16382
        assert not check.advance(1,1,ratio)
        assert not check.advance(10**9,0) and not check.advance(10**9,1,0)
        print('one dense stretch', ratio, count)
    p = Prefix()
    assert p.advance(22602,-22602) and not p.advance(1,-1)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions')
    regression()
    examples()
