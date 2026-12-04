class NominalChainEnvelope:
    """Compressed lower E-publication chronology for a prepared chain.

    Each segment is (primarySlots, nominalESlots, sign, minimumSlotCycles).
    MinimumSlotCycles is a proved lower bound on admitted logical-slot
    compare periods including the first slot of each segment. Requires
    the existing queue-anchor contract: no repayment or early compare,
    every base store before its next anchor, unchanged Bresenham phase
    across the segment. E-free segments and the last->first join spacing
    are counted explicitly. For physical-edge-only evidence subtract a
    proved publication jitter instead; do not use this contract unchanged.

    Construct a conservative lower-time sequence of nominal first stores:
    every internal E gap is at least floor(primary/E)*period; each join
    includes all trailing slots of the old segment and the first slot
    of the new one. All pairwise actual first-store distances dominate
    the corresponding lower-time distances. The sequence is stored as
    runs of equal gaps; memory is O(segments), not O(steps).
    Its original use is a complete fixed prepared chain. The separately
    checked delayed-refill contract permits nonnegative publication delays
    for a complete, ordered, immutable ingress manifest, or a terminal prefix
    ending that epoch; see Task0032-refill-arrival.md. It does not cover
    unmanifested work, skipped/shortened then resumed segments, packed groups,
    direct moves, lead/work-class transfer, or a release proof.
    """
    def __init__(self, segments):
        self.ends=[0]
        self.times=[0]
        self.gaps=[]
        self.nominal=0
        self.sign_runs=0
        tail=0
        previous_sign=0
        def append(count,gap):
            if count:
                assert count>0 and gap>0
                self.ends.append(self.ends[-1]+count)
                self.times.append(self.times[-1]+count*gap)
                self.gaps.append(gap)
        for n,e,sign,period in segments:
            assert all(type(v) is int for v in (n,e,sign,period))
            assert 0<n<=0x7fffffff and 0<=e<=n and sign in (-1,1) and period>0
            if not e:
                if self.nominal:tail+=n*period
                continue
            if self.nominal:append(1,tail+period)
            self.nominal+=e
            self.sign_runs+=int(previous_sign!=sign)
            previous_sign=sign
            append(e-1,(n//e)*period)
            last=(e-1)*n//e+1
            tail=(n-last)*period
        assert self.ends[-1]==max(0,self.nominal-1)

    def prefix(self, n):
        """Sum of the first n gaps in the compressed chronology."""
        from bisect import bisect_right
        assert 0<=n<=self.ends[-1]
        if n==self.ends[-1]:return self.times[-1]
        i=bisect_right(self.ends,n)-1
        return self.times[i]+(n-self.ends[i])*self.gaps[i]

    def minimum_span(self,count):
        """Exact minimum span of count events in the LOWER chronology.

        With m=count-1 gaps, prefix(s+m)-prefix(s) is piecewise affine.
        Its integer minimum is attained at a run boundary, a run
        boundary shifted by -m, or one of the two allowed endpoints.
        No enumeration of primary or E steps is needed.
        """
        assert type(count) is int and 1<=count<=self.nominal
        m=count-1
        end=self.ends[-1]-m
        candidates={0,end}
        for b in self.ends:
            candidates.update((max(0,min(end,b)),max(0,min(end,b-m))))
        return min(self.prefix(s+m)-self.prefix(s) for s in candidates)

    def count_upper(self,window):
        """Integer half-open first-store window, including arbitrary phase."""
        assert type(window) is int and window>0
        if not self.nominal:return 0
        lo,hi=1,self.nominal
        while lo<hi:
            mid=(lo+hi+1)//2
            if self.minimum_span(mid)<window:lo=mid
            else:hi=mid-1
        return lo

    def base_upper(self,window,ratio_units):
        """Separate absolute and net base demand, including split stores.

        Nominal sign-run count comes from the entire prepared chain and
        may overcharge a small window. Lead, control, carry-in and extra
        owners are separate. No Q23 production cap selected here.
        """
        assert type(ratio_units) is int and 0<=ratio_units<=1<<23
        n=self.count_upper(window)
        u=1<<23
        extra=(n*ratio_units+u-1)//u
        splits=2 if ratio_units and self.nominal else 0
        absolute_extra=min(n,extra+max(0,min(n,self.sign_runs)-1)) if ratio_units else 0
        return dict(nominalFirstStoresUpper=n,
                    absoluteBaseAdditionsUpper=min(2*self.nominal,n+absolute_extra+splits),
                    absoluteNetBaseUpper=min(2*self.nominal,n+extra+splits),
                    signRunsUpper=min(n,self.sign_runs),
                    splitExtraStoresUpper=splits,releaseProof=False)

