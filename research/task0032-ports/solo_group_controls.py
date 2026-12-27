"""Negative controls. Pass a completed two-step wet trace."""
from pathlib import Path
import json
import sys
from solo_group_check import audit


def check(d):
    result=audit(d,'wet',2)
    assert result['ledger']==[-2,2,21,224,234]
    cmd=d['commands']
    x=[p for p in d['pulses'] if p[0]>cmd[7] and p[1]==0 and p[3]]
    w=d['eLog']['writes']
    def store(addr,owner):
        return next(e for e in w if e[2]==addr and e[-1]==owner)
    changes=[
        (d['reads'][-1],2), (d['packets'][-1],0),
        (d['acknowledgements'][1],1), (d['checkpoints'][-2],4),
        (d['states'][-1],'loss'),(d,'adcLost'),
        (d['rows']['22'][-1],0),(d['rows']['23'][10],0),
        (d['rows']['17'][-1],1),(x[700],2),
        (store(0xa35,17),3),(store(0xa37,17),3),
        (store(0xa35,21),3),(store(0xa35,21),4),
        (d['extruder'][-2],1),(d['controls'][-1],1),
    ]
    for row,i in changes:
        orig=row[i]
        row[i]=orig^(16 if row is d['controls'][-1] else 1)
        if row is d['acknowledgements'][1]:
            row[i]=0
        if row is d['rows']['17'][-1]:
            row[i]=row[2]
        try:
            audit(d,'wet',2)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged trace',row if row is not d else 'adc',i))
        finally:
            row[i]=orig
    try:
        audit(d,'wet',1)
    except AssertionError:
        pass
    else:
        raise AssertionError('accepted wrong group')
    assert result==audit(d,'wet',2)
    print(len(changes)+1,'negative checks, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    check(json.loads(Path(sys.argv[1]).read_bytes()))
