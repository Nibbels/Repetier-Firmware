"""Credit for N64 versus RX-RETI, relative to the *last* N63 end."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from parallel.d import credit_x, x_required

F=640
HOST={
    'joint/solo_host_frames.py':'3a85edca62daed77e56140a2a21e14e7e560b3aed91b554ea244165e6b9e048e',
    'joint/solo_host_avr.py':'558e8f50f3aac0f7860b0594f5c93423e8076251fae4f74b02707a759ba89d10',
    'solo_endpoint_binary.py':'b4a2bed1ddfc323b5d64c74e4ada5752be360cfa99425d48eac3574c73364b06',
}


def distance(bytes_between,extra=0):
    """First completed byte N64 minus last completed byte N63.

    extra is a proven additional delay strictly between complete ACKs.
    """
    if any(type(n) is not int or n<0 for n in (bytes_between,extra)):
        raise ValueError('bad interval between LF58 and LF59')
    cap=credit_x.deadline(67)+67*F
    return max(F,(bytes_between+7+2)*F+extra-cap)


def first(old,bytes_between,extra=0):
    if type(old) is not int or old not in (1,2):
        raise ValueError('one or two old ends must still follow s')
    return 1+(old-1)*F+distance(bytes_between,extra)


def third(old,bytes_between,extra=0):
    return first(old,bytes_between,extra)+(2-old)*F


def table(bound):
    rows={}
    for m in (66,79,80,81,82,84):
        t=third(1,m)
        assert t==third(2,m)
        rows[m]=dict(gap=distance(m),first=first(1,m),third=t,
                     extra=max(0,bound-F+credit_x.deadline(67)+67*F-(m+9)*F))
        assert third(1,m,rows[m]['extra'])>bound
    return rows


def run(credit,paired):
    if not __debug__:
        raise ValueError('enable assertions')
    for path,pin in {**HOST,credit:credit_x.C_SHA,paired:x_required.PAIRS['3006']}.items():
        if sha256(Path(path).read_bytes()).hexdigest()!=pin:
            raise ValueError('wrong input '+str(path))
    from joint import solo_host_frames
    limit,rows=solo_host_frames.make('buffer')
    size={i:len(data) for i,data in enumerate(rows,15)}
    assert limit==5 and size[58]==7 and [size[n] for n in range(59,65)]==[19]*6
    ack={i:len(b'ok %d\r\n'%i) for i in range(54,60)}
    assert set(ack.values())=={7}
    credits=[]
    for i in range(59,64):
        after=sum(size[n] for n in range(i,64))
        before=sum(ack[n] for n in range(i-limit+1,59))
        credits.append(1+after-before)
    assert credits==[68,56,44,32,20]
    cap=max(max(credits)*F,(sum(size[n] for n in range(59,64))-ack[58])*F
            -credit_x.earliest(0)-42)
    assert cap==54132==credit_x.deadline(67)+67*F
    pair=json.loads(paired.read_bytes())
    bounds={k:v['reti'][1] for k,v in pair['limits']['gap'].items()}
    assert bounds==dict(wide=4084,line=3876,noZStep=3846)
    result={k:table(v) for k,v in bounds.items()}
    for bound in bounds.values():
        assert third(1,80)<=bound<third(1,81)
        assert first(1,81)<=bound<first(1,82)
    return dict(sha=pair['sha'],credit=credit_x.C_REV,cap=cap,bounds=bounds,
                rows=result,conditional=True,releaseProof=False,runHistory=False)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('credit_bound.txt 3006.json')
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
