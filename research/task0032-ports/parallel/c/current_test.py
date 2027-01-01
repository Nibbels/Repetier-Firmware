"""Negative controls on the audited late and early N58 histories."""
import json
from pathlib import Path
import sys

from . import current_check as audit


def controls(root,placed):
    failures=[]
    late=json.loads((root/str(audit.cap.LATE)).read_text())
    early=json.loads((root/str(audit.cap.EARLY)).read_text())
    a,b=(audit.check(d,placed) for d in (late,early))
    assert a['plan']['decision']=='first' and b['plan']['decision']=='pair'

    def reject(d,key,obj,index,bad):
        old=obj[index]
        assert old!=bad
        obj[index]=bad
        try:
            audit.check(d,placed)
        except AssertionError:
            failures.append(key)
        else:
            raise AssertionError('Undetected change '+key)
        finally:
            obj[index]=old

    w=a['n57']['t']
    m,=[s for s in late['samples'] if s['event']=='motion' and s['t']==w]
    reject(late,'lost FIFO entry',m,'fifo',[])
    reject(late,'corrupt unread byte',m,'rx','00'+m['rx'][2:])
    reject(late,'stale TX byte',m,'tx',m['tx'][:-2]+'00')
    reject(late,'loss flag',m,'loss',1)
    reject(late,'old E sign',m,'e','0100'+m['e'][4:])
    reject(late,'early ACK',late['acks'][44],1,late['acks'][44][1]-1)
    reject(late,'extra N64 credit',late['packets'][49],1,late['packets'][49][1]-640)
    reject(late,'startup busy changed',late,'tx',late['tx'].replace('busy: processing','busy: Processing',1))
    before,match,after=late['tx'].rpartition('busy: processing')
    assert match and len(before)>late['states'][4]['tx']
    reject(late,'M105 busy changed',late,'tx',before+'busy: Processing'+after)
    u,=[row for row in late['reads'] if row[0]==w-15]
    reject(late,'wrong character',u,2,u[2]^1)
    reject(late,'UDR at RETI',u,1,w+716)
    irq,=[row for row in late['rows']['25'] if row[0]==w+625]
    reject(late,'delayed vacancy',irq,2,irq[2]+1)
    reject(late,'partial cut',late,'done',False)
    g=[row for row in early['guards'] if row[1]==59]
    reject(early,'second comparison',g[3],4,2)
    reject(early,'lost acceptance',g[4],5,0)
    x,=[row for row in early['pulses'] if row[0]==b['plan']['nextX'] and row[1]==0]
    reject(early,'missing next step',x,3,False)
    assert len(failures)==16
    assert a==audit.check(late,placed) and b==audit.check(early,placed)
    return failures


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply avr-objdump, #3006, #1442 and the Native directory')
    print(controls(Path(sys.argv[-1]),audit.verify_map(*map(Path,sys.argv[1:]))))
