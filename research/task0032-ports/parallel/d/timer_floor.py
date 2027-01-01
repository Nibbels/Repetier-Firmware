"""Shared Timer0 bounds for short autonomous E intervals on X44. See timer_floor.md."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from parallel.d import wrap_early as e, wrap18 as b


def direct(proof,gap,after):
    """Stop *before* a fourth unpaid A, removing the two intervening bodies."""
    raw,switched,fg,fragment,_,suffix = proof
    # Until a third free A in a returning old T1, there can be one
    # additionally charged A, but neither a fresh T1 nor foreground.
    if 2*after<=fragment[3]:
        raise ValueError('old Timer1 suffix not limited')
    # No completed new gate with only A. No early mechanical path can
    # precede the fourth A, since no A can start after the first hold.
    bare = 6+max(fragment[7],suffix[4]+raw[10]+b.FINAL)
    broad = 6+max(fragment[7],suffix[4]+fg[10]+b.FINAL)
    if 3*after<=bare or 2*after+gap<=broad:
        raise ValueError('fourth A not excluded')
    return dict(bare=bare,first=3*after,charged=broad,second=2*after+gap)


def windows(proof,ticks,heavy,ordinary):
    """P and L are genuine B price bounds including entry, P >= L."""
    raw,switched,fg,fragment,prefix,suffix = proof
    if not b.LOWER<=ordinary<=heavy<=1402 or ordinary>690:
        raise ValueError('unsupported COMPB cost')
    gap,after = b.spacing(ticks,heavy)
    check = direct(proof,gap,after)
    def window(h,cap,rivals,tail,shift):
        # The direct case is proved by the overhead comparison above.
        if rivals and 1+(h+e.w.A)//gap>cap:
            raise ValueError('A budget exceeded')
        base = b.LOWER+6+tail+(heavy+rivals*ordinary if rivals else 0)
        hold = e.hold.bounded_returns(raw,rivals)
        active = base+suffix[1+rivals]+raw[3+rivals+hold]+hold*e.EARLY+b.FINAL
        start = base+cap*b.SERVICE
        staying = start+fragment[1+cap+rivals+2]
        branches = []
        for m in range(1+rivals//2):
            kt = 1+cap+1+m+2+rivals
            kf = cap+6+rivals-m
            ko = 4 if not rivals else 1+cap+1+rivals
            j = e.hold.bounded_returns(raw,rivals-2*m)
            ks = cap+3+rivals-m+j
            assert max(kt,kf,ks)<=e.w.LIMIT
            parts = b.split(suffix,prefix,kt,ko,m)
            core = start+b.GATE*m+parts
            branches.append(dict(m=m,kT=kt,kF=kf,kOld=ko,kSwitch=ks,parts=parts,
                                 regular=core+fg[kf]+b.FINAL-shift,
                                 switched=core+switched[ks]+j*e.EARLY-shift))
        maximum = max(active-shift,staying-shift,
                      *(max(p['regular'],p['switched']) for p in branches))
        if maximum+shift>=h:
            raise ValueError('internal horizon not closed')
        return dict(h=h,a=cap,b=rivals,active=active-shift,staying=staying-shift,
                    branches=branches,bound=maximum)
    single = window(b.DIRECT,3,0,e.w.wrap.PREFIX,0)
    prior = window(min(b.DIRECT+e.w.GRID,7*gap-e.w.A-1),7,1,e.w.wrap.PREFIX,e.w.GRID)
    ack = window(min(e.w.WRAP,13*gap-e.w.A-1),13,4,64+e.w.ENTRY,0)
    return dict(ticks=ticks,prices=[heavy,ordinary],gap=gap,after=after,
                fourth=check,direct=single,prior=prior,ack=ack)


def compute(proof,one):
    assert sha256(json.dumps(proof).encode()).hexdigest()==e.CURVES
    assert (b.LOWER,b.SERVICE,b.GATE,b.FINAL,e.EARLY,e.w.A,e.w.LIMIT)==(
        111,236,400,404,306,262,23)
    assert one['bound']==992 and one['ordinary']==632 and one['bodies']==[853,982,1122]
    assert not one['releaseProof']
    result = dict(once=windows(proof,16,one['bound'],one['ordinary']),
                  warmIfPriced=windows(proof,15,850,467),
                  original=windows(proof,18,1132,one['ordinary']))
    for row,expected in zip(result.values(),([3946,3378,14962],[3946,3071,14160],
                                             [3946,3518,15102]),strict=True):
        assert [row[k]['bound'] for k in ('direct','prior','ack')]==expected
    return result


def run(source,arduino,native):
    from parallel.d import b_once
    proof,normal = e.linked(source,arduino,native)
    one = b_once.run(source,arduino,native)
    assert normal['sha']==one['sha']==e.w.current.CURRENT
    return dict(sha=normal['sha'],conditional=True,releaseProof=False,
                curvesSha256=e.CURVES,limits=compute(proof,one))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
