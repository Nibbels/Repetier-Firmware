"""X44 #2995. Joint cost of the old WAIT exit and the first new Timer1.

Use as observer of solo_auto_uart.prepare, then refine a verified
solo_tx_dms_zstage follow tuple. Same MOVING, CTC and exclusion premises
as solo_tx_cmp_wait, solo_tx_spacing and solo_tx_reentry_clock.
The smaller 618 envelope is conditional on the separate Z15 hypothesis.
"""
from functools import cache, partial
from unittest.mock import patch

import networkx as nx
import solo_tx_timer_compare as compare
from solo_tx_dms_zstage import chain, clock, dms


def profiles(original, row, active, returns, pending, gap, *, first_zero_gap=None):
    """Joint upper bounds apply only starting with the new entry."""
    assert first_zero_gap is None and not returns and gap == 13
    assert (active[0], pending[0]) == (172, 204)
    for seq in original(row, active, returns, pending, gap):
        for i, (f,t) in enumerate(zip(row, seq, strict=True)):
            if f == t:
                continue
            assert t-f in (172, 204)
            # If another foreground selection preceded the entry, a
            # competing ISR can stretch the time since the comparison.
            cut = 1
            if i == 0:
                if f < gap:
                    assert t-f == 204
                    cut = 5
                elif f <= 111:
                    cut = 3
            seq = seq[:i] + tuple(x-cut for x in seq[i:])
            break
        yield seq


class Audit:
    def __init__(self):
        self.ready = False

    def graph(self, g, start, ins, irq, slots):
        from pwm_sample_state import edge_cycles
        self.ready = False
        tail,_ = compare.audit(g, start, ins, irq, slots)
        assert tail == {'zero':113, 'positive':113, 'marked':108, 'late':106}
        cycles = partial(edge_cycles, ins, irq['cost'], irq['target'])
        view = nx.subgraph_view(g, filter_edge=lambda u,v:
                                dms.axes.adc.MOVING.get(u[0],v[0]) == v[0])
        h = nx.DiGraph(view.subgraph(nx.descendants(view,start) | {start}))
        mask = irq['admission_blocked_states'](g,ins)
        wait = dms.retire.node(h,0xec26)
        sample = dms.retire.node(h,0xe83c)
        last = dms.retire.node(h,0xe6a2)
        fixed = {0x30f26:0x30f4a, 0xe816:0xe822, 0xebf0:-1}
        idle = nx.subgraph_view(h, filter_node=lambda u:u in mask or u==wait,
                                filter_edge=lambda u,v:fixed.get(u[0],v[0])==v[0])
        assert nx.has_path(idle,wait,last)
        assert not nx.has_path(nx.restricted_view(idle,[sample],[]),wait,last)
        assert chain.spacing.tail(h,{wait},ins,irq) == 13

        def prefix(choices):
            @cache
            def walk(u):
                if u[0] == 0x31008:
                    return 0
                return max((cycles(u,v)+t for v in idle[u]
                            if choices.get(u[0],v[0])==v[0] and (t:=walk(v)) is not None),
                           default=None)
            return walk(wait)
        self.prefix = prefix

    def __call__(self, ins, irq, price, pos, homed):
        assert (self.prefix(pos), self.prefix(homed)) == (314,320)
        del self.prefix
        # wait.bounds covers the other exits at 409, 522 and 592.
        # With Z15 the disabled-compensation arms also cost <=603.
        # solo_auto_uart.z_prices checks the conditional branch below.
        for limit, extra in ((625,{}),(618,{0xec8a:0xec8c,0x2842e:0x28440})):
            a,b = pos | extra, homed | extra
            assert (price(a),price(b)) == (limit-1,limit)
            assert all(price(b | {p:-1}) <= limit-3 for p in (0x31044,0x28412))
            for gates in (a,b):
                # If the second test sees OCF1A, both values of the
                # first flag are included. A clear second test also
                # excludes the earlier flag under the sticky premise.
                assert price(gates | {0xe862:0xe866}) <= limit-5
                assert price(gates | {0x31090:-1}) <= limit-3
            # Above limit-3, 31090 returns the first TCNT1 + 1 in
            # 32 bits. WAIT requests 3000. At TCNT1 >= 2999 the lower
            # bound after min() is 3000. Otherwise no unsigned wrap
            # can occur before the final sample, and a reset by match
            # would set the sticky flag. Allow two clocks of LDS skew.
            assert 2998 + limit + 2 < 65536
            elapsed = limit-2 - 320 - 113 - 2
            top = min(3000, elapsed+128)
            # Both tests clear imply at least 13 clocks after RETI.
            # With no intervening foreground selection, a full new
            # entry reaches e796 before the next possible match. The
            # temporary new TOP is 61000 (reentry_clock.anchors).
            assert 111 + 204 - 13 < top < 61000
            # If old == limit, the positive age and short comparison
            # at 28412 exclude saturation (reentry_clock.timer). For
            # smaller old times keep the full saturation penalty.
            for new in (172,204):
                assert max(limit-3+new, limit-1+new-2, limit+new-5) == limit+new-3
                assert max(limit-1+new, limit+new-3) == limit+new-1
        self.ready = True

    def tails(self, row, active, returns, pending, gap):
        """Only for WAIT. Apply to the original old cap or the proven Z15 cap.

        A further hypothetical shift is a sensitivity test only.
        """
        assert self.ready
        seqs = profiles(chain.walks, row, active, dict(returns), pending, gap)
        return tuple(chain.maximal(seqs))

    def refine(self, case, *, z15=False):
        assert self.ready and clock.WAIT <= dms.NULL
        name,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
        charge = 618 if z15 else 625
        bounds = {0xec24:{1:charge+1}, 0xec26:{0:charge}}
        group = {k:b for k,b in pairs.items() if k[0] in bounds}
        # A compact checkpoint retains costs only for PCs still present.
        original = {0xec24:{1:626},0xec26:{0:625}}
        assert all(costs[pc] == original[pc] for pc,p in group)
        with patch.object(chain,'walks',partial(profiles,chain.walks)):
            out = chain.check(group,rows,fees,table | adjusted,short,{},bounds,gap,pending,
                              allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        return {k:v for k,b in pairs.items() if (v:=b & out.get(k,0) if k in group else b)}
