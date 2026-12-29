"""X44 #2995, allow an early E selection at the waiting heater grant."""
from functools import lru_cache
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_eprice as e, wait_settings as s, wait_window as w

chain = w.g.f.chain
A = w.g.timer.A
COST = dict(any=A,wait=e.PRICES['wait'],idle=e.PRICES['idle'])
Z = dict(any=618,z15=611,positive15=605,off=592,offHomed16=584)
GRID = 16384
R,READ,POP = 82,33,2


def suffix(g,start,ins,irq,*_,archive):
    due = s.due
    assert w.g.grant_clock.linked(ins,irq)==[392,501,516]
    assert due.cadence()[0]==6002 and w.g.price(w.g.Z,'quietDue')==618
    due.anchors(ins,irq)
    s.anchors(ins)
    table = due.slots.bounds(g,start,ins,irq,unrestricted=True)
    records = []
    def observe(ins,irq,price,pos,homed):
        assert due.uart.z_prices(ins,irq,price,pos,homed)
        clear = {0x31090:-1,0x31052:0x3105c,0x28410:0x28412}
        def pair(extra):
            return [price(d|clear|extra) for d in (pos,homed)]
        # Alternate exits keep the prior 409, 522 and 592 maxima.
        on = pair({0xec8a:0xec8c,0x2842e:0x28440})
        off = pair({0xec8a:0xecc4})
        off16 = pair({0xec8a:0xecc4,0x2842e:0x28440})
        assert on==[605,611] and off==[591,591] and off16==[584,584]
        assert max(409,522,592,*off,*on)==Z['z15'] and max(409,522,592,*off)==Z['off']
        assert on[0]==s.TAILS['positive15'] and off16[1]==s.TAILS['offHomed16']
        records.append(dict(enabled15=on,disabled=off,disabled16=off16))
    assert due.wait.bounds(g,start,ins,irq,table,archive,observe=observe)[s.Z]=={0:625}
    record, = records
    return record


@lru_cache(None)
def phase_count(floor):
    """Independently count B and O positions. Include equality as pending."""
    assert 65<=floor<=1532
    phases = chain.region(floor)
    direct = [o for o in range(1,GRID+1) if min(o,1+(o+63)%4096)>=floor]
    assert len(direct)==GRID-4*(floor-1)-64==phases.bit_count()
    assert phases&chain.COMMON==chain.COMMON
    assert all(phases & (1<<(o-1)) for o in direct)
    return len(direct)


def orders(m,service,first_a,shift):
    """Check all placements of at most one A before a gap at RX2 or RX3."""
    limits = []
    for before in (None,0,1):
        selections = []
        spent = 0
        for r in range(3):
            t = m+r*(R+POP)+spent
            if before==r:
                if first_a>t:
                    break
                spent = service+POP
                t += spent
            selections.append(t)
            assert t+READ<(r+2)*640+shift
            if t+R<(r+1)*640+shift:
                limits.append(selections)
                break
        else:
            raise AssertionError('No gap after three RX services')
    return limits


def line(tx,old,service,mode):
    """Bound the first selection, then exclude T/B/O through the last one."""
    assert tx in (61,74,78,84) and old in Z.values() and service in COST.values()
    m = tx+old+392
    assert m+POP+2*R<1280
    shift = 0
    if mode=='late':
        first_a = m+R+POP+1
    elif mode=='afterFirst':
        first_a = m+1
    elif mode=='early':
        first_a = 1
        shift = max(0,m+service+POP+READ+1-1280)
        assert shift<=tx
    else:
        raise ValueError('Unknown placement')
    paths = orders(m,service,first_a,shift)
    last = max(p[-1] for p in paths)
    read = max(p[0] for p in paths)+READ
    assert read<1280+shift and last+R<1920
    assert len(paths)==dict(late=1,afterFirst=2,early=3)[mode]
    assert last==m+84 if mode=='late' else last==m+170+service
    floor = last+1
    ceiling = s.due.bound(floor)['tx']
    total = s.due.age_limit(ceiling,floor)+ceiling
    assert floor<=1532 and ceiling+floor==2996 and total+floor==5998
    # Free TOV3 tests can be required directly. For the counter argument
    # the CLI allows no intervening service before the second test.
    assert 84+625+179<1025 and total+84+625+4<6002
    assert floor>84+625 and 2470>last
    return dict(firstA=first_a,third=1280+shift,firstRead=read,lastSelection=last,
                timer=floor,tcnt1=ceiling,agePlusCounter=total,phases=phase_count(floor),
                orders=paths)


def compare():
    assert A==231 and COST==dict(any=231,wait=156,idle=145)
    assert w.pulse()['secondReturn']==1260
    rows = {}
    for tx in (61,74,78,84):
        for kind,old in Z.items():
            for service,cost in COST.items():
                rows[f'{tx}-{kind}-{service}'] = line(tx,old,cost,'early')
            for mode in ('late','afterFirst'):
                rows[f'{tx}-{kind}-{mode}'] = line(tx,old,A,mode)
    full = rows['84-any-any']
    assert full['third']==1361 and rows['84-z15-any']['third']==1354
    assert rows['84-z15-wait']['firstRead']==1278 and rows['84-any-idle']['firstRead']==1274
    assert rows['84-any-wait']['third']==1286 and rows['78-any-wait']['third']==1280
    assert rows['84-any-late']['timer']==1179 and rows['84-any-afterFirst']['timer']==1496
    return rows


def check(root,archive):
    if not __debug__:
        raise ValueError('Use active assertions')
    root,archive = Path(root).resolve(),Path(archive).resolve()
    eproof = e.check(root,archive)
    assert eproof['prices']==e.PRICES
    records = []
    def inspect(*args):
        records.append(suffix(*args,archive=archive))
    s.due.solo_tx_phase.run(root,archive,follow=inspect)
    linked, = records
    return dict(linked=linked,e=eproof,rows=compare(),firstGapOnly=True,
                conditional=True,runHistory=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('wait_early.py SOURCE 2995.zip')
    print('WAIT_EARLY',json.dumps(check(*sys.argv[1:]),sort_keys=True))
