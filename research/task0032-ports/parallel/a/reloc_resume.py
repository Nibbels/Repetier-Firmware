"""X44 #3006/#1442. Read-only N238..254 landmarks and N238..273 RX groups.
python3 -B reloc_resume.py PILOT_SHORT PILOT_V2 NATIVE_SHORT NATIVE_V2 3006.zip 1442.zip (or 3007.zip 1443.zip)
"""
from bisect import bisect_right
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import re
from struct import unpack_from
import sys
from zipfile import ZipFile

PILOT='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
NATIVE='5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297'
PINS={0:'841f065e670b05e34c3c74e3eb2919684817ecdeafd011a91b49e7fbf5213cac',
      200:'de80837e0d490d2745d4b4bfa7b57ed57502852ea3a8cb0f36069ec3f67a3c7b',
      275:'a07944075a5811feac6dafc5d6cfd8857b1024ba613da58060597ec04ebde52c',
      500:'bb65c6b5c4727fc899cdaafe7932315237e46b7b381a442e6898c0a755c9cb90'}
ARCH=('5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb',
      'ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73')


FINAL=('78a96fe7ba4edc5f2908aedf3a4604f1ad2c786110e41f0b335129613b82c16c',
       '256ec42e4d358db4c5e7ee6a87befb66596ba690b268efa5d7d87ff9ac78aabb')


def vector(path,pin):
    assert sha256(path.read_bytes()).hexdigest()==pin
    with ZipFile(path) as z:
        text=z.read('RF2000-X44/disassembly.txt').decode()
    data=bytes.fromhex(''.join(body.split('\t',1)[0].strip() for pc,body in
        re.findall(r'^\s*([0-9a-f]+):[ \t]+([^\n]*)$',text,re.M) if 0x2b144<=int(pc,16)<0x2b376))
    assert len(data)==562 and sha256(data).hexdigest()=='66446758252a40351c3830dc116638a1da2ee101e8bcdde7e01a44a7b882c310'
    # Stop branch: TIMSK0 &= ~2, then jump to the common epilogue.
    assert data[-12:]==bytes.fromhex('80916e008d7f80936e007acf')


def wire(d,T):
    # Join contiguous packets. Preserve the previous RX return even across
    # a packet boundary. Measure all read ages from the first end in a chain.
    packets=d['packets']
    assert len(packets)==259 and len(d['reads'])==len(d['received'])==len(d['rows']['25'])==5734
    i=68+223*22
    previous=d['rows']['25'][i-1][-1]
    groups=[]; gaps=[]; peak=[0,0]; doubles=0
    for j in range(223,259):
        n,a,b=packets[j]
        size=22 if n<=270 else 10 if n<=272 else 14
        ack,sent=d['acknowledgements'][j-5]
        start=max(packets[j-1][2],sent+640)
        assert n==j+15 and ack==n-5 and b==a+640*size
        assert a==start+(16000*d['ms'] if n==238 else 0)
        gap=a-packets[j-1][2]
        if gap:
            assert gap>1919 and previous<a
            groups.append(n); gaps.append(gap)
        for t in range(a+640,b+1,640):
            f,s,r=d['rows']['25'][i]
            end,read,byte=d['reads'][i]
            assert d['received'][i]==[t,byte] and t==end==f<=s and previous<=s and read==s+33 and r==s+82
            if t>previous:
                begin=t; rank=0
            else:
                rank+=1; doubles+=1
            assert rank<=1 and read-begin<=(1279,1919)[rank]
            peak[rank]=max(peak[rank],read-begin)
            previous=r; i+=1
        if n==254:
            near=peak.copy(),doubles
    first=238 if not d['ms'] else 243
    assert groups==[238,*range(first+1,274)] and i==5734
    return dict(firstEnd=first,groups=len(groups),minGap=min(gaps),N254=near,N273=(peak,doubles))


def check(d):
    ms=d['ms']; C=d['commands'][7]; T=d['packets'][223][1]+640
    assert C==120510361 and T-C==23134785+ms*16000
    assert d['before']==143644506 and not d['states'][-1]['loss'] and not d['states'][-1]['terminal']
    result=wire(d,T)
    packet=lambda n:d['packets'][n-15][1]+640
    x=[t for t,axis,_,high,*_ in d['pulses'] if t>C and axis==0 and high]
    edges=[(t,s) for t,s,high,_ in d['extruder'] if high]
    net=lambda t:sum(s for a,s in edges if a<t)
    def timer(t):
        f,s,r=d['rows']['17'][bisect_right(d['rows']['17'],[t+1])-1]
        assert f<=s<t<r
        return f-T,s-T,r-T
    at=lambda k:timer(x[k-1])
    end=d['packets'][254-15][2]
    result.update(T=T-C,xRange=[bisect_right(x,T)+1,bisect_right(x,end)],eNet=[net(T),net(end)])
    # Match ring entries by FIFO. Repeated lines share one slot.
    pending=[]; warm=[]; exits={}; nb=nx=0
    for (t,a,b,pc),slot in zip(d['depths'],d['slots'],strict=True):
        assert slot[0]==t and slot[-1]==bisect_right(d['commands'],t)+7 and len(pending)==a
        if a<b:
            assert pc==0x151be
            pending.append(slot)
        else:
            pub=pending.pop(0)
            assert pc==0x31eae and pub[1]==slot[1] and pub[0]<t
            raw=bytes.fromhex(slot[3]); n=pub[-1]
            if raw[1]&1:
                if n==238:warm.append((pub[0]-T,t-T,timer(t)[0]))
            else:
                count=2 if raw[1]&96==96 else 1
                nx+=count*int.from_bytes(raw[4:8],'little')
                nb+=count*int.from_bytes(raw[16:20],'little')
                assert nx==bisect_right(x,t)
                exits[n]=(pub[0]-T,t-T,b,nx,nb,unpack_from('<IHHHH',raw,48))
        assert len(pending)==b
    assert not pending and (nx,nb)==(9174,896)
    _,old,left,x0,e0,prior=exits[237]
    pub,_,_,x1,e1,profile=exits[238]
    assert (x0,e0,x1,e1)==(8168,780,8199,784)
    assert x[8167]-T<old<x[8168]-T and len(warm)==(4 if ms==500 else 0)
    result.update(join=[left,prior[3],profile[2],x[8168]-x[8167]],eBeforeX8169=net(x[8168]))
    # As in solo_e_check.replay_owner, classify the regular COMPA paths.
    # Check every corresponding direction/step write, not just pulse counts.
    lo=x[8167] if ms==500 else T
    hi=max(end,x[8170] if ms>=275 else 0)
    services=[]; writes=[]; due=None
    for f,s,r in d['rows']['21']:
        if not lo<s<hi:continue
        assert f<=s<r<hi
        # At I=36 and DIR delay 40 the complete wait is consumed by
        # the previous compare. Require the exact next hardware flag.
        if due is not None:assert f==due
        width=r-s
        if width==231:
            direction,=[sign for t,sign in edges if s<t<r and t==s+115]
            level=4+64*(direction>0)
            writes.extend([(s+115,level+16,0x2b2be),(s+146,level,0x2b2cc)])
            kind='+' if direction>0 else '-'
        elif width in (180,183):
            writes.append((s+122,68,0x2b34c) if width==180 else (s+123,4,0x2b368))
            kind='F' if width==180 else 'R'
        else:
            assert width in (145,168) and due==f and services[-1][0] in '+-'
            kind='0' if width==145 else 'H'
        due=None if kind in '0H' else ((r-47)//64+(38 if kind in '+-' else 42))*64
        services.append((kind,r-T))
    assert writes==[(t,v&0x54,pc) for t,v,pc in d['controls'] if lo<t<hi]
    within=''.join(k for k,r in services if 0<r<end-T)
    result['eServices']={k:within.count(k) for k in '+-FR0H'}
    if ms in (0,200):
        assert end<x[8167] and left==(32 if not ms else 15)
        assert (prior[3],profile[2])==(3703,3704) and net(x[8168])==794
        assert within=='+0'*(57 if not ms else 35)
        return result

    after=[row for row in services if x[8167]-T<row[1]<x[8170]-T]
    assert ''.join(k for k,_ in after)=='--0F++0+0'
    assert after[1][1]<after[2][1]<at(8169)[0]
    assert at(8169)[0]<x[8168]-T<after[3][1]
    assert [net(t) for t in x[8167:8171]]==[782,780,782,783]
    assert prior[3]==profile[2]==0
    assert at(8169)[0]<after[3][1]<after[6][1]<at(8170)[0]<after[8][1]<at(8171)[0]
    result.update(restartOff=[after[i][1] for i in (2,6,8)])
    if ms==275:
        assert left==6 and services[:7]==[('+',5624),('0',8119),('+',31888),('H',34382),
                                          ('R',60190),('-',63054),('0',65527)]
        assert x[8092]-T<services[1][1] and d['rows']['22'][33625][-1]-T==29226<at(8100)[1]
        cuts=[services[1][1],at(8103)[0],at(8106)[2],at(8108)[0]]
        assert cuts==[8119,42111,55999,63713] and cuts[-1]<81261
        assert packet(242)-T<=cuts[-1]<packet(243)-T and T-C-27547637==-12852
        assert profile==(228570,1984,0,0,147)
        result.update(cuts=cuts)
    else:
        assert left==0 and profile==(228570,3037,0,2947,147)
        W=warm[0][2]
        assert [f for p,r,f in warm]==[71567+i*100001 for i in range(4)]
        assert warm[0][0]<pub==71480<W and pub<d['acknowledgements'][225][1]-T<packet(245)-T
        A=W+400004
        assert at(8169)[0]==A+47339 and d['rows']['22'][34612][0]-T==A+19
        assert any(f-T==A and r<packet(253)-640 for f,s,r in d['rows']['17'])
        assert d['packets'][252-15][2]-T+1919<A<packet(253)-T
        assert W+T-C==31206352 and A+T-C==31606356 and packet(253)-C==31624460
        assert packet(254)-T==534882 and x[8168]-C==31654404
        assert packet(253)-T-A==18104 and d['packets'][253-15][2]-T+1919<at(8169)[0]
        assert after[6][1]<packet(254)-T<at(8170)[0]<after[8][1]<end-T<at(8171)[0]
        # Three acceleration slots below the cap and outside the braking horizon.
        acc,vmax,entry,exit_rate,gain=profile
        assert 4*2*acc<exit_rate**2<vmax**2 and 31-3>(vmax**2-1)//(2*acc)+1
        lead=[isqrt(k*2*acc)*gain//65536 for k in (1,2,3)]
        assert lead==[1,2,2] and [(31-k*4)%31 for k in (1,2,3)]==[27,23,19]
        assert [net(packet(254)),net(end)]==[e0+1+lead[j] for j in (0,1)]
        result.update(warm=warm,W=W+T-C,A=A+T-C,X8169=x[8168]-C,
                      N253=packet(253)-C,N254window=[packet(254)-T,end-T],lead=lead)
    return result


def verify_pair(z):
    pins = FINAL if sha256(z[0].read_bytes()).hexdigest() == FINAL[0] else ARCH
    for path,pin in zip(z,pins,strict=True):vector(path,pin)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    a,b,c,d,*z=map(Path,sys.argv[1:])
    verify_pair(z)
    out={}
    for ms,pin in PINS.items():
        name=str(ms)+'.json'
        raw=((a if ms<275 else b)/name).read_bytes()
        assert sha256(raw).hexdigest()==pin and raw.count(PILOT.encode())==1
        assert ((c if ms<275 else d)/name).read_bytes()==raw.replace(PILOT.encode(),NATIVE.encode())
        out[ms]=check(json.loads(raw))
    assert sum(v['groups'] for v in out.values())==129
    print(json.dumps(dict(resume=out,releaseProof=False),sort_keys=True))
