#!/usr/bin/env python3
"""Streaming equivalence control for the prepared signed-manifest lemma.

Off-device proof, not a shipping planner or service/rate/tolerance selection.
The state uses two signed-direction ending deficits and one capped trailing
slot time. No manifest, step history, or global accumulated clock is needed.
"""
from fractions import Fraction
from signed_manifest import U, maximum_excursion
from advance_arrival import NominalChainEnvelope


class OnlineDeficit:
    def __init__(self, ratio, rate):
        assert type(ratio) is int and 0 <= ratio <= U
        rate = Fraction(rate)
        assert rate >= 0
        self.ratio = ratio
        self.den = rate.denominator
        self.charge = rate.numerator * U
        self.scale = U * self.den
        self.state = (0, 0, 0)  # positive ending, negative ending, trailing time

    def capped_tail(self, ending, old, slots, period):
        if not self.charge:
            return 0
        cap = (max(ending) + self.charge - 1) // self.charge
        # Any additional elapsed time cannot reduce either ending value
        # further. Avoid accumulating or multiplying enormous durations.
        needed = max(0, cap - old)
        if slots >= (needed + period - 1) // period:
            return cap
        return old + slots * period

    def preview(self, segment):
        n, e, sign, period = segment
        assert all(type(v) is int for v in segment)
        assert 0 < n <= 0x7fffffff and 0 <= e <= n and sign in (-1, 1) and period > 0
        old = self.state[:2]
        if not e:
            return (*old, self.capped_tail(old, self.state[2], n, period)), (0, 0)
        end = []
        peak = []
        for direction, x in zip((1, -1), old):
            w = (U + self.ratio if sign == direction else -U) * self.den
            first = max(0, w + max(0, x - self.charge * (self.state[2] + period)))
            delta = w - self.charge * ((n // e) * period)
            last = max(0, w, first + (e - 1) * delta)
            peak.append(max(first, last))
            end.append(last)
        trailing_slots = n - ((e - 1) * n // e + 1)
        tail = self.capped_tail(end, 0, trailing_slots, period)
        return (*end, tail), tuple(peak)

    def admit(self, segment, limit):
        """Illustrative exact scaled-integer admission; reject is atomic."""
        assert len(limit) == 2 and all(type(v) is int and v >= 0 for v in limit)
        proposed, peak = self.preview(segment)
        if any(a > b for a, b in zip(peak, limit)):
            return False
        self.state = proposed
        return True


def controls():
    import random
    rng = random.Random(3201332)
    counts = dict(prefixEquivalence=0, monotonePreview=0, atomicReject=0, wide=0)
    for _ in range(4000):
        ratio = rng.choice((0, 1, 419430, U-1, U))
        rate = Fraction(rng.randrange(0, 21), rng.randrange(1, 91))
        stream = OnlineDeficit(ratio, rate)
        segments = []
        maxima = [0, 0]
        for _ in range(rng.randrange(1, 15)):
            n = rng.randrange(1, 31)
            e = rng.randrange(n+1)
            sign = rng.choice((-1, 1))
            period = rng.randrange(1, 100)
            seg = n, e, sign, period
            before = stream.state
            proposed, peak = stream.preview(seg)
            _, slower = stream.preview((n, e, sign, period + rng.randrange(1, 100)))
            assert all(a <= b for a,b in zip(slower, peak)) and stream.state == before
            counts['monotonePreview'] += 1
            if max(peak) > 0:
                reject = list(peak)
                reject[peak.index(max(peak))] -= 1
                assert not stream.admit(seg, reject) and stream.state == before
                counts['atomicReject'] += 1
            assert stream.admit(seg, peak) and stream.state == proposed
            maxima = [max(a,b) for a,b in zip(maxima,peak)]
            segments.append(seg)
            chain = NominalChainEnvelope(segments)
            for i, direction in enumerate((1,-1)):
                assert Fraction(maxima[i],stream.scale) == maximum_excursion(chain,segments,ratio,direction,rate)
                counts['prefixEquivalence'] += 1
    for rate in (Fraction(0), Fraction(1,8775), Fraction(1,2**32-1)):
        stream = OnlineDeficit(419430,rate)
        n = 0x7fffffff
        segments = [(n,n,1,3200),(n,0,1,16000000),(n,1,-1,16000000),(n,n,-1,3200)]
        maxima = [0,0]
        for seg in segments:
            state, peak = stream.preview(seg)
            assert stream.admit(seg,peak)
            maxima = [max(a,b) for a,b in zip(maxima,peak)]
        chain = NominalChainEnvelope(segments)
        for i, direction in enumerate((1,-1)):
            assert Fraction(maxima[i],stream.scale) == maximum_excursion(chain,segments,419430,direction,rate)
            counts['wide'] += 1
    return counts


if __name__ == '__main__':
    print(controls())
