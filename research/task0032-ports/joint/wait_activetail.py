"""X44. Last opening without A/B/O/RX before a repeated TX at 0xe802."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import permutations, product
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activegap as gap

PIN = 'ce6ee780d6209c3baa8f1b867723a41d312e971477565b824b3aec82d1bae846'
FRAME,WRITE,AFTER = gap.later.BYTE,gap.later.WRITE,gap.later.AFTER
TOP = 2129
OWN = (2,3,4,5,6,7,8)
# Latest selection relative to P, then duration of the service at S.
START = {'P':(0,84),'free':(WRITE+FRAME-1,0),'timer3':(WRITE+FRAME-1,111)}


def verify(raw):
    if sha256(raw).hexdigest()!=PIN:
        raise ValueError('Expected the pinned wait_activegap JSON with LF')
    linked = json.loads(raw)['linked']
    assert linked['before'][-1]==[TOP,7,8]
    assert tuple(linked['suffix'][:7])==OWN


def rx_limit(duration):
    """Previous byte ends strictly after a clear opening, target during TX."""
    if type(duration) is not int or duration<0:
        raise ValueError('Invalid duration')
    return (duration+84-1)//FRAME


def candidates():
    """Overapproximate all service words strictly between S and T."""
    assert TOP<gap.later.txready.GAP==2470 and TOP<4096-64
    assert rx_limit(TOP)==3 and len(OWN)==1+3+rx_limit(TOP)
    assert gap.GRID==(739,850,808,808) and gap.later.carry.O==87
    assert (FRAME,WRITE,AFTER)==(640,42,2321)
    for start,(offset,cost) in START.items():
        for a,b,o,r in product(range(2),range(2),range(2),range(4)):
            if o>b:
                continue  # O takes at least 67 clocks, B is due after 64.
            n = a+b+o+r
            prices = dict(A=233,B=gap.GRID[0] if o else max(gap.GRID),O=87,R=82)
            letters = 'A'*a+'B'*b+'O'*o+'R'*r
            span = cost+OWN[n]+sum(prices[c] for c in letters)
            if r>rx_limit(span):
                continue
            for seq in sorted(set(permutations(letters))):
                word = ''.join(seq)
                # If both appear, the second is already due after the
                # first returns. Only A could intervene between the two.
                if o and 'R' in word[min(word.index('O'),word.index('B')):
                                     max(word.index('O'),word.index('B'))]:
                    continue
                # B first with O still pending requires both flags after S.
                if start=='free' and o and word.startswith('B'):
                    continue
                yield start,word,span+offset


def last_a(rows):
    """Assume A after P but no B strictly after S."""
    # A before S: its earliest RETI is P+75+121. A after S: the
    # last RJMP is all that remains after RETI. A cannot occur at S.
    age = 0
    for start,word,elapsed in rows:
        if 'B' in word:
            continue
        if 'A' in word:
            assert word=='A'
            age = max(age,OWN[0])
        elif start!='P':
            assert not word
            age = max(age,elapsed-(75+121))
    return AFTER-age


def heat(earliest):
    """Keep the original foreground bounds, including the slow heater."""
    checks = {}
    for recent,tx in product((False,True),(84,74)):
        def remaining(timer):
            return [hex(v) for v in gap.d.BED if not gap.schedules(
                gap.active.slow.openings(v,recent),gap.SLOTS,tx,earliest,timer,1532)['covered']]
        floor = tx+gap.TAIL+gap.active.slow.openings(gap.GATE,recent)[0]+1
        assert remaining(1)==remaining(floor-1)==[hex(gap.GATE)]
        assert not remaining(floor)
        assert gap.schedules(gap.CAP[gap.GATE][:4],gap.SLOTS,tx,earliest,1,1532)['covered']
        checks[('recent' if recent else 'broad')+str(tx)] = floor
    return checks


def check(raw=None):
    if not __debug__:
        raise ValueError('Assertions required')
    if raw is not None:
        verify(raw)
    rows = list(candidates())
    def profile(exclude):
        subset = [(s,w,t) for s,w,t in rows if not set(exclude).intersection(w)]
        limit = max(t for s,w,t in subset)
        return dict(openings=1+max(len(w) for s,w,t in subset),maxElapsed=limit,
                    sinceP=rx_limit(limit),sinceS=max(w.count('R') for s,w,t in subset),
                    byStart={key:max(t for s,w,t in subset if s==key) for key in START})
    profiles = {key:profile(mask) for key,mask in (
        ('all',''),('noA','A'),('noB','B'),('neither','AB'))}
    assert [v['maxElapsed'] for v in profiles.values()]==[2045,1728,1028,794]
    assert [v['openings'] for v in profiles.values()]==[6,4,2,1]
    words = {key:sorted(w for s,w,t in rows if s==key and 'A' not in w) for key in START}
    assert len(words['P'])==len(words['timer3'])==10 and len(words['free'])==8
    earliest = last_a(rows)
    assert earliest==1723
    return dict(predecessor=PIN,checkedInput=raw is not None,profiles=profiles,
                wordsWithoutA=words,earlierANoLateB=dict(firstA=earliest,firstTimer=heat(earliest)),
                conditional=True,prepared=True,firstGapOnly=True,unconditionalPairReduction=0,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--gap',type=Path,help='Verify pinned wait_activegap JSON')
    arg = parser.parse_args()
    print(json.dumps(check(arg.gap.read_bytes() if arg.gap else None),sort_keys=True))
