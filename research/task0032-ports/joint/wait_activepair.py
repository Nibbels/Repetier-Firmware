"""X44 #2995, join the two direct masks for the reference V2 dispatch profile.

Accept only the linked reports (last line, including label and LF). These
checks do not infer the dispatch profile, clocks or a prior healthy history
from the presence of a packet on the wire.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activedirect as direct, wait_activelease as lease
from joint import wait_activereturn as old, wait_activegrid as grid

cut,term = lease.cut,lease.term
PINS = {
    'WAIT_ACTIVEDIRECT':'c6bb2f670be6d56d1ecd664d63add9e4d152c398c6f4e4899c78c782ac35eeab',
    'WAIT_ACTIVELEASE':'530a424dff5ea4cefc08a9e415327c2a1b2a290fdb30deeee899252567e419fc',
}


def checked(label,raw):
    if label not in PINS or type(raw) is not bytes:
        raise ValueError('Expected a named report')
    line = raw.splitlines(keepends=True)[-1] if raw else b''
    if not line.startswith((label+' ').encode()) or sha256(line).hexdigest()!=PINS[label]:
        raise ValueError('Different linked report: '+label)
    row = json.loads(line.split(b' ',1)[1])
    assert row['archive']==lease.fault.m.ARCHIVE and row['conditional'] and row['firstGapOnly']
    assert not row['runHistory'] and not row['releaseProof'] and not row['physicalAcceptance']
    return row


def join(profile,fees):
    if profile!=dict(machineCodes=[104,105,110,114,400],v2Packets=259,bedZero=True,
                     f1=677,longCallers=['0x711a'],settingsCLIReachable=False):
        raise ValueError('Outside the reference dispatch profile')
    if fees!=[669,675,676,752] or cut.REASONS!=('settings','transport','diagnostic','heatWait'):
        raise ValueError('Wrong heater or caller class')
    assert direct.CLI==cut.CLI==0x27812 and cut.SET==0x1168a and cut.END==0xe802
    assert cut.direct.fees()['bedZero'][0]==profile['f1']
    return fees[cut.REASONS.index('transport')]


def window(remaining,price):
    """Selected mask and its preceding IN. Do not discount IN for Timer3."""
    if type(remaining) is not int or remaining not in (483,487) or price!=675 or type(price) is not int:
        raise ValueError('Outside verified clock/duty cases')
    tx = 84
    first = tx+remaining+price
    t = first+1
    assert (cut.READ,cut.R,term.TICKS,term.O,term.B)==(33,82,149,85,(654,740,723,723))
    direct_slots = tuple(first+k for k in term.cut.OFFSETS+(17,))
    mask,bounds = term.compare(direct_slots,t,0)
    assert not mask and bounds[0]==first and bounds[1]==first+233<1532 and bounds[4]==0
    assert bounds[2]+33<2560 and bounds[3]+82<2560
    assert term.compare(direct_slots,t-1,0)[0]==term.COMMON
    # IN permits one actual RX before CLI. Keep 677 for that case:
    # no reliance on a transfer of the refined lease proof across RX.
    f = tx+remaining+1
    assert f<587 and f+33<1280
    before = (f,)+tuple(f+677+k for k in term.cut.OFFSETS)
    assert before[1]+82+149+1<1532 and before[-1]+149+740+5*82<3200
    bad,earlier = term.compare(before,1179,0)
    assert not bad and earlier[0]==f and earlier[4]==0 and earlier[3]+82<2560
    # Stronger common T/A hypothesis of wait_activeall and wait_activecut.
    high = cut.clock(tx)['floor']
    assert high==1465
    selections = cut.continuous(tx,remaining,price,cut.CLI)
    assert selections and selections[0]==first
    both = [term.compare(slots,high,0) for slots in (direct_slots,before)]
    assert both[0]==(0,selections+[0,0]) and both[1][0]==0 and both[1][1][3:]==[0,0]
    assert all(v[1][2]+82<1920 for v in both)
    prior_b = grid.bounds(cut.CLI,first)
    assert prior_b['lateThird']==1280 and prior_b['lateTimer']==t
    assert prior_b['end']<1904
    return dict(**old.clock(tx,t,minimum=old.K["future"]),remaining=remaining,firstRead=first+33,
                selections=bounds[:4],lastReturn=bounds[3]+82,beforeCLI=earlier[:4],
                at1465=selections,afterB=prior_b)


def check(dispatch,heater):
    if not __debug__:
        raise ValueError('Enable assertions')
    callers = checked('WAIT_ACTIVEDIRECT',dispatch)
    gates = checked('WAIT_ACTIVELEASE',heater)
    price = join(callers['profile'],gates['prices']['bedZero'])
    assert callers['timing']['shortReturn']==cut.before(84)['shortWithOneA']['0x27812']==1094
    assert not callers['diagnostic']['queuedFullCut']
    assert gates['clock']==lease.clock()
    assert old.TAILS['future']==(cut.TAILS['clock'],cut.TAILS['unsplit'])==(487,483)
    assert grid.previous().bit_count()==8516
    rows = {name:window(tail,price) for name,tail in zip(('allD','unsplit'),old.TAILS['future'])}
    assert [row['firstRead'] for row in rows.values()]==[1279,1275]
    assert [row['timer'] for row in rows.values()]==[1247,1243]
    assert [row["agePlusCounter"] for row in rows.values()]==[4751,4755]
    assert [row['lastReturn'] for row in rows.values()]==[2474,2470]
    return dict(archive=callers['archive'],reports=PINS,profile=callers['profile'],
                settings='excluded by dispatch',transportF1=price,requiresAny=callers['transport']['requiredAny'],
                rows=rows,commonPhases=term.COMMON.bit_count(),minimumSpacing=640,
                conditional=True,firstGapOnly=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('direct',type=Path)
    parser.add_argument('lease',type=Path)
    arg = parser.parse_args()
    print(json.dumps(check(arg.direct.read_bytes(),arg.lease.read_bytes()),sort_keys=True))
