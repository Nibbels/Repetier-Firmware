"""X44 #2995. Attribute the actual status bytes to each five-credit window."""
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_endpoint_pause_check as check
from joint import wait_observe as watch, wait_notices as notices

flow = notices.flow
BINARY = '4f4e951bea6f3525d1553f90bd6199ade4704f29d905b510c04e1bf8d19d7911'
PINS = {
    0: ('5f4dd754cd21fa868c82b450ec66e3b16e01e89384b90acdaba5bbfef103c7d2',
          'c8eca52b6190f5aeb77a3bb269086237a0c01ba836cb6410fd9f9cf15f8c1636'),
    200: ('be6522dc7da35d092ad62b5c2aba06ef061356af3c146f3184ebb2778cb689b3',
          '39f01d29760b4efb705c346a38b2bd497e583c2302f957e32ca1a8be363aec41'),
    275: ('65add6fe911466b64634099d9385c07fe2ad864ab11fecad79fa955ab025edd3',
          'da7622bd749fdd1286fa2f3469b119450e198d0dc1737b1dfec8f65ef7cb811d'),
    500: ('c8b59a22accff4e214001854fafb30106e6547ec226b8c252f78b763cf4980c1',
          'cf87be3268a1f5093516a34b0f013f999650ad29edcb34253ecc8aae18dd3348'),
}
HEAD,UDR = watch.HEAD,watch.UDR
BATCH,SINGLE,WRITE = 0x2a02e,0x2a0a2,0x29f40


def ring(raw,events):
    """Match every published byte to a UDR write and reconstruct shift completion."""
    made,sent,clock = [],[],0
    prev = -1
    for row in events:
        t,pc,a,v,h,b,*_ = row
        if a not in (HEAD,UDR):
            continue
        assert t>prev
        prev = t
        if a==HEAD and pc not in (BATCH,SINGLE):
            assert not made and not sent and v==0
            continue
        assert h==len(made)%64 and b==len(sent)%64
        if a==HEAD:
            size = (v-h)&63
            assert 0<=v<64 and 0<size<=63-len(made)+len(sent)
            assert pc==BATCH or size==1
            made.extend([(row,len(made)-len(sent)+size)]*size)
        else:
            assert pc==WRITE and len(sent)<len(made)
            assert raw[len(sent)]==v
            assert clock<=t+640
            clock = max(t,clock)+640
            sent.append((t,clock))
    assert len(made)==len(sent)==len(raw)>0
    return made,sent


def replies(d,obs,*,history=False):
    raw = d['tx'].encode('latin1')
    made,sent = ring(raw,obs)
    acks = dict(d['acknowledgements'])
    assert list(acks)==list(range(15,274))
    pub,depth,extra = {},{},{}
    end = None
    for n,lf in acks.items():
        data = flow.ACK[n]
        assert raw.count(data)==1
        start = raw.index(data)
        if end is not None:
            assert end<=start
            if end<start:
                extra[n] = raw[end:start].decode('latin1')
                assert all(x[0][1]==SINGLE for x in made[end:start])
        end = start+len(data)
        row,depth[n] = made[start]
        assert row[1]==BATCH and (row[3]-row[4])&63==len(data)
        assert all(made[j]==made[start] for j in range(start,end))
        pub[n] = row[0]
        assert pub[n]<sent[start][0]<=sent[end-1][0]<lf==sent[end-1][1]
    if history:
        return pub,depth,extra,made,sent
    return pub,depth,extra


def status(d,obs):
    pub,depth,extra,made,sent = replies(d,obs,history=True)
    raw = d['tx'].encode('latin1')
    start = raw.index(flow.ACK[15])
    stop = raw.index(flow.ACK[269])+len(flow.ACK[269])
    assert raw[start:stop].count(notices.room.NOTICE)==1
    j = raw.index(notices.room.NOTICE,start,stop)
    busy = [made[j][0][0],made[j+17][0][0],*sent[j+17]]
    assert pub[78]<busy[0]<busy[1]<busy[2]<busy[3]<pub[79]
    assert len(raw[:start].split(b'wait\r\n'))==2 and raw[:start].count(notices.room.NOTICE)==3
    assert raw[:start].endswith(b'ok\r\n')
    assert all(depth[n]==len(flow.ACK[n]) for n in range(15,270))
    pkts = {n:end for n,_,end in d['packets']}
    acks = dict(d['acknowledgements'])
    assert d['received'][67][1]==10
    last = d['received'][67][0]
    bounds = notices.wire_bounds(last,pkts,acks)
    assert all(pkts[n]<pub[n]<acks[n] for n in acks)
    add = {n:len(extra.get(n,'')) for n in range(16,270)}
    peaks = {n:sum(add[k] for k in range(max(16,n-4),n+1)) for n in add}
    assert max(peaks.values())<=18 and depth[15]<=11
    return dict(first=depth[15],maxDepth=max(r[1] for r in made[start:stop]),busy=busy,
                peak=max(peaks.values()),extra=extra,wire=bounds,
                prefix=notices.ms_upper(acks[15]-last+12*640),
                maximumLag=max(acks[n]-pub[n] for n in range(15,270)),
                publications=[pub[n] for n in (15,16,17)],lf=[acks[n] for n in (15,16,17)])


def load(path,pin):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest()!=pin:
        raise ValueError('Different trace '+str(path))
    return json.loads(raw)


def run(root):
    if not __debug__:
        raise ValueError('Assertions required')
    root = Path(root)
    ref = load(root/'binary.json',BINARY)
    with redirect_stdout(sys.stderr):
        check.print_check.check(ref,'binary')
    rows = []
    for ms in watch.DELAYS:
        d = load(root/f'pause-{ms}.json',PINS[ms][0])
        obs = load(root/f'pause-{ms}.obs',PINS[ms][1])
        with redirect_stdout(sys.stderr):
            verified = check.inspect(d,ms,ref)
        row = status(d,obs)
        assert row['extra']=={79:'busy: processing\r\n',273:'X:51.20 Y:0.00 Z:0.20 E:3.20\r\n'}
        assert (row['first'],row['maxDepth'],row['peak'],row['prefix'])==(7,8,18,367)
        assert row['wire']['noWait'] and row['wire']['oneBusy']
        assert row['publications']==[120509407,120558494,120602563]
        assert row['lf']==[120513940,120563027,120607096]
        assert row['busy']==[128154245,128162325,128166129,128167363]
        assert verified['pauseMs']==ms and len(d['tx'])==2413
        rows.append(dict(ms=ms,**row))
    return dict(binary=BINARY,runs=rows,simulated=True,board='RF2000-X44',build=2995,
                physicalAcceptance=False,unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
