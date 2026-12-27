"""Small independent window oracle and rejection checks for the local snapshots."""
from joint_eservice import check, envelope, price
from pathlib import Path
import json
import sys
from itertools import product
from tempfile import TemporaryDirectory

if not __debug__ or len(sys.argv) != 2:
    raise SystemExit("Supply the directory with the calibrated x19.log and enable assertions")

timing=dict(response={'pricedEeprom':{'withRetainedEnable':4234}},arm=1378,drain=323)
for t, m, cap in ((2103,1,17),(2103,2,17),(1072,1,34)):
    b = price(timing,t,m,cap)
    lines = [(1402,4,1072)]+[(n,e,t) for n,e in product((30,31),(3,4))]
    worst = 0
    for chain in product(lines,repeat=3):
        slots = []
        anchor = 0
        for n,e,gap in chain:
            for i in range(n):
                if ((i+1)*e+n-1)//n > (i*e+n-1)//n:
                    slots.append((anchor if not i else anchor-gap,anchor))
                if i+1 < n:
                    anchor += gap
        for i,(_,latest) in enumerate(slots):
            for j in range(i,len(slots)):
                worst = max(worst, 10*b['block']*m*(j-i+1)-9*max(0,slots[j][0]-latest))
    assert worst == b['burst']
    assert envelope([(30,4,b['threshold']-1)], b['block'],m) is None
    assert envelope([(30,4,b['threshold'])], b['block'],m) is not None
    print('TRIPLES',len(lines)**3, t, m, worst)
bound=price(timing,2103,1,17)
with TemporaryDirectory() as tmp:
    path=Path(tmp)/'x19.log'
    original=(Path(sys.argv[1]) / 'x19.log').read_text()
    path.write_text(original)
    check('x19',path,bound)
    for tag, field, value in (('JUNCTION',('segments',15,3),2102),
                              ('JUNCTION',('segments',0,3),1071),
                              ('JUNCTION',('segments',15,4),153),
                              ('ACKPHASE',('e','physicalMinusBase',0),-5),
                              ('ACKPHASE',('e','physicalMinusBase',1),18),
                              ('ACKPHASE',('e','multiple'),bound['denseEpochExclusive'])):
        line, = [l for l in original.splitlines() if l.startswith(tag+' ')]
        parts = json.loads(line[len(tag)+1:])
        x = parts
        for key in field[:-1]:
            x = x[key]
        x[field[-1]] = value
        path.write_text(original.replace(line,tag+' '+json.dumps(parts)))
        try:
            check('x19',path,bound)
        except AssertionError:
            print('REJECTED',tag,field,value)
        else:
            raise AssertionError('mutant accepted')
