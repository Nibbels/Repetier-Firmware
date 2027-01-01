"""X44 #3007/#1443. Check recorded N271..N273 queue occupancy only."""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys

ELF='5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297'
SHA='c60fbba346c97d4b63b2cdb2ffd5ed19abb1844aa1dd849246ee7f4c3b53d28c'
TAIL=bytes.fromhex('831000000f01900135ed 831000001001720017b4 8314000011016800000000001209')


def resident(d,lo,hi):
    # No post-lo departures or arrival schedule enter this bound.
    queue=[]
    for (t,a,b,pc),slot in zip(d['depths'],d['slots'],strict=True):
        if t>=lo:break
        assert t==slot[0] and len(queue)==a
        if b>a:
            assert pc==0x151be and 0<=slot[1]<40
            if queue:assert slot[1]==(queue[-1][1]+1)%40
            queue.append(slot)
        else:
            assert pc==0x31eae and queue.pop(0)[1]==slot[1]
        assert len(queue)==b
    assert len(queue)>=3 and queue[-1][-1]==264
    period=(32000000+62499)//62500
    assert period==512
    duration=0
    remove=1 # the head may already be about to retire
    for i,slot in enumerate(queue[1:-1],1):
        assert slot[-1]==queue[0][-1]+i
        p=bytes.fromhex(slot[3])
        assert len(p)==65 and p[:4]==bytes.fromhex('8d00009f') and p[64]==0
        dx,dy,dz,de=unpack_from('<IIII',p,4)
        limit,start,end,lead,left=unpack_from('<HHHHI',p,52)
        assert dx in (30,31) and dx==left and dy==dz==0 and de in (3,4)
        assert max(start,end)<=limit<=31250 and limit>0
        duration+=(dx-1)*period
        if duration<=hi-lo:remove+=1
    assert duration>hi-lo and len(queue)>remove
    return [duration,len(queue)-remove]


def check(d,ms):
    assert d['elf']==ELF and d['ms']==ms and d['mode']=='binary'
    assert len(d['reads'])==len(d['received'])==5734
    lo=d['packets'][-3][1]
    hi=d['packets'][-1][-1]+1919
    i=5700
    prev=d['reads'][i-1][1]
    for (n,start,end),size in zip(d['packets'][-3:],(10,10,14),strict=True):
        assert n==271+(i-5700)//10 and prev<start and end==start+640*size
        for t in range(start+640,end+1,640):
            byte=TAIL[i-5700]
            assert d['received'][i]==[t,byte]
            f,prev,b=d['reads'][i]
            assert (f,b)==(t,byte) and f<=prev<=hi
            i+=1
    assert i==5734
    # Charge all removals, even before the first byte end, credit no new lines.
    q=last=drops=initial=minimum=0
    for (t,a,b,pc),slot in zip(d['depths'],d['slots'],strict=True):
        assert last<t==slot[0] and q==a and 0<=b<=40 and abs(b-a)==1
        assert pc==(0x151be if b>a else 0x31eae)
        last=t; q=b
        if t<lo:
            initial=minimum=q
        elif t<=hi:
            drops+=b<a
            minimum=min(minimum,b)
    assert q==0 and last>hi and 0<initial-drops<=minimum
    adds=[row for row in d['storage'] if row[2]<row[3]]
    assert len(adds)==len(d['commands'])==266
    for n in (271,272,273):
        t,pc,_,_,_,*fields=adds[n-8]
        assert pc==0x2db18 and fields==[n,n,2]
        assert hi<t<d['commands'][n-8]
    duration,left=resident(d,lo,hi)
    assert 0<left<=initial-drops
    try:
        resident(d,lo,lo+duration)
    except AssertionError:
        pass
    else:
        raise AssertionError('equality does not imply strict occupancy from the inner lines')
    return [hi-lo,initial,drops,initial-drops,minimum,adds[-3][0]-hi,d['commands'][-3]-hi,duration,left]


def main(path):
    digest=sha256(); result={}
    for ms in (0,200,275,500):
        raw=(path/(str(ms)+'.json')).read_bytes()
        digest.update(sha256(raw).digest())
        result[ms]=check(json.loads(raw),ms)
    assert digest.hexdigest()==SHA
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:raise SystemExit('python3 -B reloc_tail_queue.py CLOCK')
    main(Path(sys.argv[1]))
