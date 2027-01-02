"""Both X44 images, Z servicing sites and clean compare conditions.
Arguments: objdump, 3006 1442 3007 1443, two sweep and two post folders.
"""
from argparse import Namespace
from hashlib import sha256
from itertools import pairwise
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import reloc_lower_tick as tick
import reloc_fan_check as fan
import reloc_fan_post as post
import reloc_idle_z as idle

require=tick.require
call=tick.call
segment=tick.segment
mandatory=tick.mandatory
Z=0x1a4c8


def sites(d):
    # Entry points are local conditions. In particular a rejected
    # E reservation does not imply execution of the XY selector.
    for pc in (0x2c062,0x2c48e,0x375c2):call(d,pc,Z)
    call(d,0x2c054,0x1a334);call(d,0x2c144,0x1a7f4)
    for pc,text in [
        (0x2c060,'sbrc r24, 2'),(0x2c05c,'lds r24, 0x067B'),
        (0x2c458,'lds r24, 0x1693'),(0x2c45c,'lds r25, 0x1694'),(0x2c460,'or r24, r25'),
        (0x371c4,'ldd r24, Y+3'),(0x371c6,'sbrs r24, 6'),(0x375bc,'andi r24, 0x30'),
        (0x1a35a,'ldd r24, Z+3'),(0x1a35e,'andi r18, 0x30'),(0x1a362,'bst r24, 6'),
        (0x1a366,'bld r25, 0'),(0x1a368,'ldi r24, 0x01'),(0x1a36a,'eor r25, r24'),
        (0x1a374,'ldi r25, 0x01'),(0x1a36c,'mov r24, r25'),
        (0x1a4de,'cpse r24, r1'),(0x1a4e6,'cpse r24, r1'),(0x1a4ee,'sbrs r24, 2'),
        (0x1a552,'lds r24, 0x0084'),(0x1a556,'lds r25, 0x0085'),(0x1a55a,'sbic 0x16, 1'),
        (0x1a5a6,'ldi r18, 0xB9'),(0x1a5a8,'ldi r19, 0x0B'),(0x1a5b4,'subi r24, 0x8E'),
        (0x1a5b6,'sbci r25, 0xE8'),(0x1a5da,'cpse r24, r1'),
        (0x1a612,'sbi 0x11, 3'),(0x1a646,'lds r20, 0x0084'),(0x1a64a,'lds r21, 0x0085'),
        (0x1a6be,'sts 0x020D, r28'),(0x1a6c2,'cbi 0x11, 3')]:
        require(d,pc,text)
    assert 0xbb9==3001 and 65536-0xe88e==6002
    for pc,op in [(0x2c03c,'brne'),(0x2c05a,'breq'),(0x2c462,'breq'),(0x375be,'brne'),
                  (0x1a51a,'brne'),(0x1a5c4,'brcc'),(0x1a350,'breq'),(0x1a360,'breq')]:
        assert d[pc][1]==op
    # Rest vector with allowed correction, ready drive. Empty and
    # flat active modes of cmpBetweenSlotsAllowed are checked separately.
    rest=segment(d,0x2c034,0x2c062,{0x2c03c:0x2c040,0x2c05a:0x2c05c,0x2c060:0x2c062})
    mandatory(rest,0x2c034,0x2c062,[0x2c04a,0x2c054,0x2c05a,0x2c060])
    picks={0x1a33a:0x1a33e,0x1a342:0x1a346,0x1a34a:0x1a34e}
    empty=segment(d,0x1a334,0x1a36e,{**picks,0x1a350:0x1a374})
    flat=segment(d,0x1a334,0x1a36e,{**picks,0x1a350:0x1a352,0x1a356:0x1a35a,0x1a360:0x1a362})
    mandatory(empty,0x1a334,0x1a36e,[0x1a374,0x1a36c])
    mandatory(flat,0x1a334,0x1a36e,[0x1a35a,0x1a35e,0x1a362,0x1a366,0x1a36a,0x1a36c])
    none=segment(d,0x2c458,0x2c48e,{0x2c462:0x2c486})
    xy=segment(d,0x371c4,0x375c2,{0x371c6:0x371c8,0x375be:0x375c2})
    assert d[0x1a93a][1]=='jmp' and tick.lower.target(d[0x1a93a][2])==0x36c22
    assert 0x371c4 in tick.reg.walk(d,[0x36c22],{Z})
    assert 0x2c48c in none and 0x375bc in xy
    # Only for a nonzero, elapsed, allowed correction. Both direction
    # changes and no change, and both signs, are retained.
    call(d,0x1a5a0,0x31e10)
    call(d,0x1a5d6,0x1e50c)
    path=segment(d,Z,0x1a550,{0x1a4de:0x1a4e2,0x1a4e6:0x1a4ea,0x1a4ee:0x1a4f2,
                            0x1a51a:0x1a552,0x1a55a:0x1a55e,0x1a5c4:0x1a5c8,0x1a5da:0x1a5de})
    mandatory(path,Z,0x1a550,[0x1a4f2,0x1a502,0x1a51a,0x1a552,0x1a55a,0x1a5a0,0x1a5c4,
                              0x1a5d6,0x1a5da,0x1a612,0x1a636,0x1a646,0x1a672,0x1a6a4,0x1a6be,0x1a6c2])
    for i in range(4):
        for start,addr,reg in [(0x1a636,0x466,20),(0x1a672,0x208,20),(0x1a6a4,0x476,24)]:
            require(d,start+i*4,f'sts 0x{addr+i:04X}, r{reg+i}')
    assert d[0x1a550][1]=='ret' and all(d[x][1]!='sei' for x in path)
    return tuple(map(len,(rest,empty,flat,none,xy,path)))


def bound():
    top=0
    for nominal in range(65537):
        first=nominal if nominal<65280 else 32768
        top=max(top,first,idle.h.H+160)
    assert top==65279
    gap=top+1
    step=51017+gap+idle.h.H
    debt=65535+gap
    assert (debt,step)==(130815,158797)
    print('gap debt step 17 230',gap,debt,step,debt+17*step,debt+230*step)


def clocks(previous,rows):
    data=[]
    for (f,u,v),(g,s,t) in pairwise([previous]+rows):
        assert f<=u<v<g<=s<t<=g+idle.h.H and s-g<=2500
        assert s-g+404<g-f<=65280
        data.append((g-f,s-g,t-g,g-f-(s-g+404),g-v))
    return data


def report(rows):
    return [len(rows),*(max(r[i] for r in rows) for i in range(3)),
            *(min(r[i] for r in rows) for i in (3,4))]


def replay(pa,pn,sa,sn):
    raw=fan.checked_pair(pa,pn,'prefix.json')
    assert sha256(raw).hexdigest()=='08283d0ba32d0c476421bb8e9b3c3136bdd667887ca96654c4303a0a2452022a'
    previous=json.loads(raw)['rows']['17'][-1]
    h=sha256();data=[]
    for pos in fan.ORDER:
        raw=fan.checked_pair(pa,pn,'position-%02d.jsonl'%pos)
        h.update(raw)
        for line in raw.splitlines():
            q,tail=json.loads(line)
            data.extend(clocks(previous,q['rows']['17']+tail['rows']['17']))
    assert h.hexdigest()=='961a774bb8ec443317c66eb15d50941acf4e38a686d026bbf9ffac429f7b1a52'
    print('pairs period selection response margin idle',report(data))
    digest=sha256()
    for start in post.STARTS:
        raw=fan.checked_pair(sa,sn,str(start))
        digest.update(raw)
        trace=json.loads(raw)
        rows=[r for r in trace['rows']['17'] if r[0]>=trace['states'][4]['at']]
        r=report(clocks(rows[0],rows[1:]))
        print('post',start,r)
        assert r[0]==20118 and r[1]<=64378 and r[2]<=491 and r[3:] == [5328,422,17]
    assert digest.hexdigest()=='05b1d43a37b8153a2cce3f6978a685566c17c4790c3e340d4ab5bd30fbb66589'


def run(dump,oa,on,fa,fn,pa,pn,sa,sn):
    tick.p.head.archive_pair(dump,(oa,on),(fa,fn))
    idle.h.demand(Namespace(arduino=fa,native_zip=fn))
    for f in (fa,fn):
        with ZipFile(f) as z,TemporaryDirectory() as tmp:
            image=Path(tmp)/'X44.elf'
            image.write_bytes(z.read('RF2000-X44/build/Repetier.ino.elf'))
            d=tick.reg.parse(subprocess.check_output([dump,'-zCd',image],text=True))
        print('service paths',sites(d))
        for pc,wrong in [(0x375bc,(2,'andi','r24, 0x70')),(0x2c48e,(4,'call','; 0x1a334')),
                         (0x2c060,(2,'sbrs','r24, 2')),(0x1a55a,(2,'sbis','0x16, 1')),
                         (0x1a612,(2,'nop','')),(0x1a6a4,(4,'sts','0x0477, r24'))]:
            bad=dict(d);bad[pc]=wrong
            try:sites(bad)
            except AssertionError:continue
            raise AssertionError(hex(pc))
    bound()
    replay(pa,pn,sa,sn)
    print('negative controls 12 releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
