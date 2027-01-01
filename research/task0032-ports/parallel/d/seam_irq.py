"""Necessary wall time for the second guarded lookahead decision at N55."""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

from parallel.d import solo6, x_pair, x_topology

REV='264901115f1be948b1ebb990144fc832ab2a9346'
PINS={
    'current_guard.md':'34abfeb8ca71c7951d0c90f7cca8ecc5ac3b5978b3798c5c4e70385b1ea4e044',
    'current_guard.py':'aac39ca84ef6942fa2076d42d98a5193186b3345c6c8aa3518cdfb6891d60814',
    'current_budget.py':'c4105c676163ade95a5645e73ecfd5b6f4f86499e2b07f761e955f50bf0f603e',
    'current_seam.md':'d2fd99f89655348624dd423c5d5e838a57dafc4cda3a9a14ca1f16bc9a1cc7b7',
    'planner_guard.py':'bee38209b80e0e24c3ab68e4db96ac95c3cd595da56e14ed831fcbe90962dc9d'}
GUARD='80ff2e475053fa50634773c64cee186cff44e19b6c882a00df8d60a67996dfa4'
GRID=4096


def prefix(path,pin):
    if sha256(path.read_bytes()).hexdigest()!=pin:
        raise ValueError('wrong X44 archive')
    with ZipFile(path) as z:
        code=x_topology.code(z)
    targets=[]
    for n in (17,21,22,23,25,26,32):
        op,low=unpack_from('<HH',code,n*4)
        assert op in (0x940c,0x940d)
        p=2*(low+((op&1)<<16))
        assert code[p:p+4]==bytes.fromhex('1f920f92')  # push r1, push r0
        targets.append(p)
    return targets


def blocking(bound,curve,entry=17):
    """Foreground only during an unbroken eligible B request."""
    if type(bound) is not int or bound<0 or type(entry) is not int or entry<1:
        raise ValueError('bad IRQ bound')
    if len(curve)<21 or any(a>b for a,b in zip(curve,curve[1:])):
        raise ValueError('bad curve')
    returns=bound//entry
    chunks,rest=divmod(returns+1,20)
    cost=chunks*(curve[20]+6)+(curve[rest]+6 if rest else 0)
    return dict(returns=returns,foreground=cost)


def required(work,curve,b=232,entry=17):
    """D >= work + two full COMPB prices; reject when either proof step fails."""
    if type(work) is not int or work<0 or type(b) is not int or b<1:
        raise ValueError('bad service price')
    first=blocking(2*b-1,curve,entry)
    second=blocking(b-1,curve,entry)
    if first['foreground']+2*b-1>=GRID or work<=2*GRID:
        raise ValueError('first completion open')
    if second['foreground']>=work+b-2*GRID:
        raise ValueError('second admission open')
    return dict(first=first,second=second,minWork=2*GRID+second['foreground']-b+1,
                wall=work+2*b)


def compare(work,guard,wall,first,selection):
    span=selection-first
    return dict(elapsed=span,allowance=span-work-guard,relative=span-wall)


def run(c,guard,report,fg,arduino,native):
    if not __debug__:
        raise ValueError('enable assertions')
    for path,pin in {**{c/name:pin for name,pin in PINS.items()},guard:GUARD}.items():
        if sha256(path.read_bytes()).hexdigest()!=pin:
            raise ValueError('wrong C input '+str(path))
    data=solo6.read(report,solo6.PINS[0])
    fgdata=solo6.read(fg,solo6.PINS[1])
    v,w=[prefix(p,pin) for p,pin in zip((arduino,native),x_pair.INPUTS['3006'][1],strict=True)]
    assert v==w and data['services']['pwmMin']==232
    assert guard.read_text().count("'accepted': 19")==2
    work,tail=8989,19
    proof=required(work+tail,fgdata['curves'][0],data['services']['pwmMin'],8+2+2+5)
    assert proof['wall']==9472 and proof['second']==dict(returns=13,foreground=1031)
    ok=compare(work,tail,proof['wall'],144101431,144114770)
    late=compare(work,tail,proof['wall'],144105533,144114913)
    assert 144111017-144101431==work+597
    assert 144120519-144114913==4611+376+264+80+275
    assert late['elapsed']==8714+666 and work-8714==275
    assert late['relative']==-92 and late['allowance']-666==-294
    return dict(sha=data['sha'],credit=REV,proof=proof,earlier=ok,later=late,
                conditional=True,releaseProof=False,runHistory=False)


if __name__=='__main__':
    if len(sys.argv)!=7:
        raise SystemExit('C_PARALLEL_C guard.txt 3006.json fg.json 3006.zip 1442.zip')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
