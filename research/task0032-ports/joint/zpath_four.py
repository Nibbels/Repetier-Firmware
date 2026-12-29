"""X44 #2995, split the fourth fresh Timer1 opening by its actual successor."""
from functools import cache, partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_fresh as fresh
from joint import zpath_retry

PAIRS = frozenset(((0xe7f6,0x22b16),(0xe802,0x22b16),(0x2d216,0x1f414)))
SLOW = (170,171,172,373,374,376,378,381,383)
FOUR = {0x30efa:308,0x31486:373,0x2d216:347,0xec12:235,0xe7ba:181}
BASE = 704


def tail(row,base):
    # Time origin is selection of the current TX. Before the third read,
    # even A+B+O and both previous reads cannot admit a second A.
    assert len(row)==9 and tuple(sorted(row))==row
    tx,a,b,o,r=84,231,848,85,82
    assert tx+base+row[2]+a+2*r < 1532
    first=tx+base+row[1]+a+33
    second=tx+base+row[2]+a+r+33
    third=tx+base+row[5]+a+b+o+2*r+33
    assert third-33-tx < 2470
    assert first<1280 and second<1920 and third<2560
    # Charge even two A and both B and O. A fifth read can be needed,
    # but it finishes before byte six. No rearm and no second B/O.
    fourth=tx+base+row[7]+2*a+b+o+3*r+33
    end=tx+base+row[8]+2*a+b+o+5*r
    assert fourth<3200 and end<3200<4096<2*2470
    return first,second,third,fourth,end


def linked(g,start,ins,irq,*args):
    if not __debug__:
        raise RuntimeError('Assertions required')
    from pwm_sample_state import edge_cycles
    masked=irq['admission_blocked_states'](g,ins)
    cost=partial(edge_cycles,ins,irq['cost'],irq['target'])
    gates={**fresh.solo_adc_idle.FRESH,0xe610:0xe61e,**fresh.axes.adc.MOVING,
           0xe716:0xe780,0xe7c4:0xe7c6,0x313d8:0x313da}
    # Leave all other branches free. A caller entering through a null
    # pointer reaches four openings before the second pointer test.
    op=partial(fresh.axes.op,ins)
    assert [op(p) for p in (0xebe0,0xebe4,0xebe8,0x313ce,0x313d2,0x313d6)]==[
        ('lds','r24, 0x168b'),('lds','r25, 0x168c'),('or','r24, r25'),
        ('lds','r28, 0x168b'),('lds','r29, 0x168c'),('sbiw','r28, 0x00')]
    assert all(ins[p][1]=='breq' and irq['target'](ins[p][2])==dest
               for p,dest in ((0xebea,0xec0e),(0x313d8,0x313dc)))
    for p,q in ((0xebe0,0xebe4),(0xebe4,0xebe8),(0xebe8,0xebea),
                (0x313ce,0x313d2),(0x313d2,0x313d6),(0x313d6,0x313d8)):
        assert {u[0] for v in g if v[0]==q for u in g.pred[v]}=={p}

    @cache
    def walk(u,left,active=False):
        assert g[u] and ins[u[0]][1]!='reti' and u[0]!=0x2ee72
        if u[0]==0x313d8:
            assert active
            active=False
        if active:
            assert u in masked and ins[u[0]][1] not in ('st','sts','std','xch','lac','las','lat')
        prices={}
        for v in g[u]:
            if gates.get(u[0],v[0])!=v[0]:
                continue
            n=left-int(v not in masked)
            tails=walk(v,n,active or (u[0]==0xebea and v[0]==0xebec)) if n else {v:0}
            for dst,t in tails.items():
                prices[dst]=max(prices.get(dst,0),t+cost(u,v))
        assert prices
        return prices
    rows=[walk(start,k) for k in range(1,5)]
    assert [len(row) for row in rows]==[1,1,1,5]
    assert [{u[0]:t+8 for u,t in row.items()} for row in rows]==[
        {0xe7a4:170},{0xe7a6:171},{0xe7a8:172},FOUR]
    u, = [u for u in rows[-1] if u[0]==0x31486]
    t=rows[-1][u]+8
    for p,w in zip((0x31486,0x31488,0x3148a,0x3148c,0x30c8a,0x30c8e),SLOW[3:],strict=True):
        assert u[0]==p and u not in masked and t==w
        v, = g[u]
        t+=cost(u,v)
        u=v
    assert max(t for p,t in FOUR.items() if p!=0x31486)==347
    result=tail(SLOW,BASE)
    assert result==(1223,1306,2525,2843,2976)
    print('ZPATH_FOUR',result,'releaseProof=False',flush=True)
    return result


class Proof(zpath_retry.Proof):
    def timelines(self,case,key,split):
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            i,base=when
            if key in PAIRS and i==0 and base<=BASE and times[0]-base in (166,170):
                assert a==231 and o==85 and case[1] in (74,84) and max(prices)<=848
                assert not case[3][key] & ~zpath_retry.timer.frontier.chain.COMMON
                assert times[3]-times[0]==203
                # 31486 is settled independently up to RX5. All remaining
                # paths reach their fourth opening by 347, including entry.
                # Preserve the other six columns and all selection times.
                times=times[:3]+(min(times[3],base+347),)+times[4:]
            yield prices,times,when,slots,a,o


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('zpath_four.py SOURCE 2995.zip')
    zpath_retry.solo_tx_phase.run(*(Path(s).resolve() for s in sys.argv[1:]),follow=linked)
