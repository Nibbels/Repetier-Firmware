"""Read the six existing local captures. One argument, their directory."""
from bisect import bisect_left
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from solo_endpoint_print_check import motor

CAPTURE='1ab1184311c9954271faf9eb6bf73b41cd0933a5c18422192bdd3c7374961c08'
ELF='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'


def window(d):
    # N15 M114 through N229 M400, using the selection time of both T1 calls.
    assert len(d['commands'])==225
    lo,hi=d['commands'][7],d['commands'][-3]
    rows=d['rows']
    assert all(a[-1]<=b[1] for calls in rows.values() for a,b in zip(calls,calls[1:]))
    # A previous ADC publication supplies a lower bound on the most
    # recent TOV3 observation. The first 32 B finish before the first wrap.
    pwm=rows['22']
    assert d['timer3']<pwm[0][0] and pwm[31][-1]<d['wrap']
    assert 0<=d['timer3']+(65536*256)-d['wrap']<256
    assert [n for n,_,_,_ in d['published']]==list(range(32,len(pwm)+1,32))
    for n,t,_,_ in d['published']:
        assert pwm[n-1][1]<t<pwm[n-1][-1]
    assert all(b[0]-a[0]==4096 for a,b in zip(pwm,pwm[1:]))
    for i,(due,sel,write,end) in enumerate(pwm):
        assert due<=sel<write<due+4032 and write<end<=sel+1567
        if i>=32:
            last=pwm[32*(i//32)-1][0]
            assert end-last<=32*4096+4032+1567<65536*256
    times,_,width=motor(d)
    assert width==31
    a_starts=[t for _,t,_ in rows['21']]
    def first_event(stamps,begin,end):
        i=bisect_left(stamps,begin)
        return i if i<len(stamps) and stamps[i]<end else None
    t1=[r for r in rows['17'] if lo<=r[1]<hi]
    pairs=[]
    for a,b in zip(t1,t1[1:]):
        n=first_event(a_starts,a[1],a[2])
        if n is not None:
            assert rows['21'][n][-1]<=a[2]
        pulse=first_event(times,a[1],a[2]) is not None
        assert not pulse or n is not None
        pairs.append((b[0]-a[0],b[1]-a[1],n is not None,pulse,a,b))
    short,=[p for p in pairs if p[0]<18*64 or p[1]<18*64]
    a,b=short[-2:]
    assert b[-1]<a_starts[0]
    nested=min(p[0] for p in pairs if p[2])
    pulse=min(p[0] for p in pairs if p[3])
    others=[k for k in ('22','23') for x in rows[k] if a[1]<=x[1]<b[1]]
    return min(p[0] for p in pairs),min(p[1] for p in pairs),nested,pulse,others,short


def main(folder):
    raw=(folder/'capture.json').read_bytes()
    assert sha256(raw).hexdigest()==CAPTURE
    meta=json.loads(raw)
    assert meta['kind']=='pilot' and meta['image']['ELF']==ELF and meta['releaseProof'] is False
    assert set(meta['profiles'])=={'steady','aligned','pause','ack','gap','fault'}
    for key,pins in sorted(meta['profiles'].items()):
        raw=(folder/key).read_bytes()
        assert sha256(raw).hexdigest()==pins[key]
        due,selected,nested,pulse,others,short=window(json.loads(raw))
        print(key,due,selected,nested,pulse,others,short)
        assert due==(1139 if key=='ack' else 1138)
        assert selected==dict(ack=1150,aligned=1175,pause=1175).get(key,1245)
        assert nested==(2783 if key=='gap' else 2805) and pulse==2812
        assert others==(['23'] if key in ('ack','pause','aligned') else ['22'])
        assert (short[1]<18*64)==(key=='ack')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
