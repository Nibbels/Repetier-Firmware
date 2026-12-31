"""Reapply the complete checker after mutating a single field of a captured run."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_check as audit


def reject(d,row,index,value):
    saved=row[index]
    assert saved!=value
    row[index]=value
    try:
        audit.check(d)
    except (AssertionError,ValueError):
        return 1
    finally:
        row[index]=saved
    raise AssertionError('Accepted changed field',index,saved,value)


def check(name,d):
    assert d['focus']==name
    stats=audit.check(d)
    n=0
    if name=='fault':
        n+=reject(d,d,'tx',d['tx'].replace('Resend:91','Resend:92'))
        n+=reject(d,d['retry'],1,d['retry'][1]+1)
        n+=reject(d,d['retry'],2,d['retry'][2]-640)
        n+=reject(d,d['acks'][76],1,d['acks'][76][1]+1)
        # Replacing a byte in both raw observers must still fail wire reconstruction.
        j=next(i for i,row in enumerate(d['received']) if row[0]==d['packets'][76][2])
        for i in (j,j+5*19):
            d['reads'][i][2]^=1
            try:
                n+=reject(d,d['received'][i],1,d['received'][i][1]^1)
            finally:
                d['reads'][i][2]^=1
    elif name in ('pause','aligned'):
        n+=reject(d,d,'hold',d['hold']+1)
        n+=reject(d,d['checkpoints'][50],5,164)
        wait=next(r for r in d['txevents'] if r[0]==stats['waitHead'])
        n+=reject(d,wait,7,0)
        if name=='aligned':
            n+=reject(d,d['offers'][-1],3,255)
            cli=next(r for r in d['txevents'] if r[2]==0xe438 and r[0]>156092529)
            n+=reject(d,cli,6,184)
    return n


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the trace directory with assertions enabled')
    for profile in ('fault','pause','aligned'):
        result=check(profile,json.loads((Path(sys.argv[1])/profile).read_bytes()))
        print(profile,result)
