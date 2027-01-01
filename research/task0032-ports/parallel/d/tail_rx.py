"""Last visible RX after a service gap, RF2000-X44. See tail_rx.md."""
import json
from pathlib import Path
import sys

from parallel.d import rx_early as previous, solo6, wrap18, x_required, x_services

# Conservative entry/return charges from the Timer0 proof. For the awake
# working path only, replace OVF, RX and autonomous A by paired graph costs.
GRID, LIMIT, LOWER, EARLY = 4096, 23, 111, 306
GATE, FINAL = 400, 404
RESERVE = (236, 87, 86)


def prices(pair):
    irq = pair['services']
    a = irq['compa']
    costs = solo6.gaps(pair)
    assert x_services.ENTRY == 8
    assert max(a['tails']) == wrap18.AFTER == 48
    awake = (max(a['maxima'].values()), irq['ovf'], irq['rx'][0])
    assert awake == (231, 85, 82) and irq['rx'][1] == 33
    assert (wrap18.SERVICE, previous.r.OVF, previous.r.RX) == RESERVE
    assert (wrap18.LOWER, previous.e.EARLY, wrap18.GATE, wrap18.FINAL,
            previous.w.LIMIT) == (LOWER, EARLY, GATE, FINAL, LIMIT)
    return costs, awake


def old_budget(fragment, rivals, passes, free, service, first, later):
    """Two rivals per fresh gate are unavailable to the old returning Timer1."""
    left = len(rivals) - 2*passes
    if left < 0:
        raise ValueError('missing rivals')
    # Until a further autonomously charged A, bound even a non-returning
    # fragment with TWO separate paid releases. No fresh entry or FG yet.
    for count in range(1, free):
        k = count + 3 + left
        if k > LIMIT:
            raise ValueError('old fragment')
        before = 6 + LOWER + sum(rivals[:left]) + count*service + fragment[k]
        if before < first + (count-1)*later:
            return 2 + count + left
    return 2 + free + left


def returns(raw, rivals):
    """Bound a contiguous run of mechanical returns before another selection."""
    if len(rivals) > 5:
        raise ValueError('too many rivals')
    for j in (2, 3):
        work = j*EARLY + raw[j+1+len(rivals)] + 6 + sum(rivals)
        if work < (j-1)*3000:
            return j
    raise ValueError('fourth mechanical return')


def _parts(proof, costs, ticks, horizon, older, heavy, ordinary, charges=RESERVE):
    """Candidate costs only. The caller must close the selection horizon."""
    if not 16 <= ticks <= 36 or not 1 <= horizon < 16384-64 or older not in (0, 1):
        raise ValueError('unsupported window')
    raw, switched, fg, fragment, prefix, suffix = proof
    service, ovf, rx = charges
    first, later = previous.spacings(ticks, costs, heavy)
    grid = (horizon+GRID-1)//GRID
    rivals = [heavy] + [ordinary]*(grid-1) + [ovf] + [rx]*older
    v = len(rivals)
    if v > 5 or rivals != sorted(rivals, reverse=True):
        raise ValueError('unsupported rivals')
    free = 1 + max(0, 1+(horizon-1-first)//later)
    base = 6 + LOWER + sum(rivals)
    common = base + free*service
    if free+v+3 > LIMIT:
        raise ValueError('open fragment')
    stays = common + fragment[free+v+3]
    active, rows = [], []
    # In a pre-existing hold A is disabled. A complete passage then
    # spends three rivals, none available between mechanical returns.
    for m in range(1+v//3):
        j = (m+1)*returns(raw, rivals[:v-3*m])
        kt, kf = 1+v, 3+v+m+j
        if max(kt, kf) > LIMIT:
            raise ValueError('open hold')
        parts = wrap18.split(suffix, prefix, kt, kt, m)
        end = base + parts + m*GATE + raw[kf] + j*EARLY + FINAL
        active.append(dict(m=m, j=j, end=end))
    for m in range(1+v//2):
        j = returns(raw, rivals[:v-2*m])
        kt, kf, ks = 4+free+m+v, free+6+v-m, free+3+v-m+j
        if max(kt, kf, ks) > LIMIT:
            raise ValueError('open Timer1 or foreground')
        old = old_budget(fragment, rivals, m, free, service, first, later)
        parts = wrap18.split(suffix, prefix, kt, old, m)
        core = common + m*GATE + parts
        rows.append(dict(m=m, j=j, kT=kt, kF=kf, kS=ks, old=old, parts=parts,
                         regular=core+fg[kf]+FINAL, switch=core+switched[ks]+j*EARLY))
    end = max(stays, *(u['end'] for u in active),
              *(max(u['regular'], u['switch']) for u in rows))
    return dict(ticks=ticks, horizon=horizon, older=older, services=charges, common=common,
                first=first, later=later, free=free, rivals=rivals, stays=stays,
                active=active, rows=rows, selection=end, reti=end+rx)


def window(proof, costs, ticks, horizon, older, heavy, ordinary, charges=RESERVE):
    """From the continuous higher-priority busy interval, without an ISR B carry."""
    row = _parts(proof, costs, ticks, horizon, older, heavy, ordinary, charges)
    if row['selection'] >= horizon:
        raise ValueError(('selection horizon open', row['selection'], horizon))
    del row['common']
    return row


def limits(report, pair):
    if (report['sha'] != pair['sha'] or not report['conditional'] or report['releaseProof']
            or not pair['conditional'] or pair['releaseProof']):
        raise ValueError('incompatible reports')
    proof = report['proof']
    costs, awake = prices(pair)
    assert all(len(c) == LIMIT+1 and sorted(c) == list(c) for c in proof)
    assert (report['ocr'], report['tail'], report['ticks']) == (3946, 112, 16)
    assert report['ack'] < 16384
    assert list(report['wide']) == [3946, 3817, 14779]
    once = report['heavy'], report['ordinary']
    broad = report['coarse'], report['base']
    assert once == (992,632) and broad == (1402,690)
    rows = dict(awake30=window(proof, costs, 30, 8192, 0, *once, awake),
                single16=window(proof, costs, 16, 14831, 0, *once))
    for ticks, group, price in ((24, 'once', once), (30, 'wide', broad), (36, 'wide', broad)):
        for n in (0, 1):
            rows[f'{group}{ticks}_{n}'] = window(proof, costs, ticks, 12288, n, *price)
    # Independent cut with a B carry. Keep the previous proof intact,
    # including its separate case for A already active at the cut.
    selected = max(report['wide'][:2]) - report['tail']
    fallback = {}
    for ticks in (30, 36):
        prior = previous.window(proof, costs, ticks, 12288, 0, *broad, selected=selected)
        fallback[str(ticks)] = [prior['selection'], prior['reti']]
    return rows, fallback


def run(report, paired):
    data = solo6.load(report)
    rows, fallback = limits(data, solo6.read(paired, x_required.PAIRS['3006']))
    return dict(sha=data['sha'], conditional=True, runHistory=False, releaseProof=False,
                limits=rows, carryFallback=fallback)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('solo6.json 3006.json')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])), sort_keys=True))
