"""X44: move the five-byte window across a 22-byte G1 under the short-return assumptions."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_series as series

A,B = series.A,series.B
FRAME,TX,RX,WRITE = series.FRAME,series.TX,series.RX,series.STORE
OPEN = 5
PREFIX = -2000


def paced(j,s,x):
    """The host waits for ACK16. Bound the first two or three characters after LF."""
    if j not in (1,2) or not -489<=s<=-486 or not 1<=x<=32:
        raise ValueError('Expected position one or two and a covered shift phase')
    row = series.envelope(x,start=s)
    assert row['excluded']
    d = s+x-(j+1)*FRAME
    assert d-FRAME<=-2374<PREFIX
    # By PREFIX at most three RX can be retained. A fourth selected
    # before the following bound would have started before PREFIX.
    by = PREFIX+3*RX+4*OPEN
    assert by-608<PREFIX and by<A
    # Three ordinary successful RX would also force the TX too late
    # to finish before the required A selection. They cost exactly 82.
    assert PREFIX+3*RX+TX>row['latestA']
    latest_o_tx = PREFIX+2*RX+3*OPEN
    assert latest_o_tx==-1821
    latest_o = max(d,latest_o_tx+WRITE)
    assert latest_o<A
    # Outstanding pre-prefix RX have all been read before A. With j=1,
    # only two new older bytes can fit through the third selection.
    # With j=2, N20[-2] ends before PREFIX and N21[0] after B.
    r = row['latestA']+231
    if j==1:
        assert r+2*RX+3*OPEN-2*FRAME<PREFIX
        latest_k_tx = r+2*RX+3*OPEN
        assert latest_k_tx<B and latest_k_tx+WRITE<d+FRAME
        assert s-FRAME<d+FRAME<=latest_o+FRAME<s
        return dict(d=d,o=latest_o,k=latest_o+FRAME)
    assert s+x-3*FRAME<PREFIX and s+x-FRAME>B+OPEN
    latest_k_tx = r+RX+2*OPEN
    assert latest_k_tx==-1397 and latest_k_tx+TX+OPEN<B
    latest_k_write = latest_k_tx+WRITE
    latest_k = max(latest_o+FRAME,latest_k_write)
    assert latest_k==-1139<s-FRAME
    # The next TX is selected before B or after B and at most one more RX.
    latest_third_tx = max(B+OPEN+651,latest_k)+OPEN+RX+OPEN
    assert latest_third_tx==row['latestTx']<s+x
    assert max(latest_third_tx+WRITE,latest_k+FRAME)==-490<s<d+3*FRAME
    return dict(d=d,o=latest_o,k=latest_k,thirdWrite=latest_third_tx+WRITE)


def check():
    if not __debug__:
        raise ValueError('Active assertions required')
    assert series.verify(651)['through']==32
    packets = series.credit.pkt.packets()
    assert len(packets)==259
    for n,p in enumerate(packets[:256],15):
        assert len(p)==22 and int.from_bytes(p[4:6],'little')==n
        assert p[:4]==bytes.fromhex('cd110000') and p[6:8]==bytes.fromhex('0100')
    counts = dict(adjacent=0,credit=0,second=0,third=0)
    for s in range(-489,-485):
        for x in range(1,33):
            assert series.envelope(x,start=s)['excluded']
            for j in range(22):
                # For j>=3 the three preceding bytes are in the same G1.
                # Otherwise include the adjacent and the paced release.
                counts['adjacent'] += 1
                if j==0:
                    assert s+x-FRAME<s<s+x
                    assert all(series.credit.bounds(x,r,start=s)['credit']
                               for r in series.credit.RETURNS)
                    counts['credit'] += 1
                if j in (1,2):
                    paced(j,s,x)
                    counts['second' if j==1 else 'third'] += 1
    assert counts==dict(adjacent=2816,credit=128,second=128,third=128)
    return dict(combinations=counts,positions=22,starts=[-489,-486],offsets=[1,32],
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(check(),sort_keys=True))
