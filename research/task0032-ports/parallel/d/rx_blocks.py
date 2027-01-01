"""Last one or two resident bytes for I >= 15, using the linked rx_early JSON."""
from hashlib import sha256
import json
from pathlib import Path
import sys

DIGEST='ab1123f9302224a24122d7f534ddd723d47d9a4450f547c94cea500555d6f8f5'
T, B, Q = 16384,4096,32


def groups(count,threshold=Q):
    # Explore every entering count and every ADC acceptance pattern.
    if count not in (2,3) or threshold<=0:
        raise ValueError('unsupported group count')
    states={(i,0) for i in range(threshold)}
    for index in range(4*count):
        after=set(states)
        for i,bad in states:
            if i+1==threshold:
                after.add((0,bad|(1<<(index//4))))
            else:
                after.add((i+1,bad))
        states=after
    masks=sorted({m for i,m in states})
    if any(m.bit_count()>1 for m in masks):
        raise ValueError('two groups can publish')
    return masks


def price(row,offset=129,selection=3834,ack=15063,peak=992):
    if (row['ticks'],row['v'],row['grid'],row['older'],row['overflow'])!=(15,5,4,0,1):
        raise ValueError('wrong RX reference')
    if not 64<=offset or offset+row['reti']>=T or ack+87>=T:
        raise ValueError('period overlap')
    if not 64+3*B<offset+row['h']<=64+4*B:
        raise ValueError('COMPB grid')
    # The current group is ordinary. Only a previous B, unable to
    # interrupt a new gate, may have incurred the full peak cost.
    paid=B-64+offset-selection
    if paid<0:
        raise ValueError('unselected previous B')
    rest=max(111,peak-paid)
    for c in row['cases']:
        demand=6+87+4*632+(0 if c['carry'] else rest)+c['a']*236
        if demand>c['common'] or c['bound']>=c['limit']:
            raise ValueError('cost exceeds reference')
    if 632+2>=16*64+1-48 or 2*306+1010+6+632>=3000:
        raise ValueError('gate or mechanical return')
    return dict(paid=paid,rest=rest,offset=offset,finish=row['reti'])


def derive(raw):
    if sha256(raw).hexdigest()!=DIGEST:
        raise ValueError('linked input mismatch')
    source=json.loads(raw)
    row=source['limits']['single15NoTov3']
    aligned=price(row)
    result=[]
    for waiting in (1,2):
        blocks=waiting+1
        masks=groups(blocks)
        assert masks==[0]+[1<<i for i in range(blocks)]
        result.append(dict(waiting=waiting,patterns=masks,
                           reti=blocks*T+aligned['finish']))
    assert [r['reti'] for r in result]==[47155,63539]
    return dict(sha=source['sha'],conditional=True,releaseProof=False,
                aligned=aligned,windows=result)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    print(json.dumps(derive(Path(sys.argv[1]).read_bytes()),sort_keys=True))
