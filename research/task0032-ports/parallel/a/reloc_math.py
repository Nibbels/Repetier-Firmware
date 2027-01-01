"""Transfer the X44 C27/C28 proof from #2995, then replay paired ramps.
Pass #2995.zip avr-objdump APP_DIR --pilot or
#2995.zip avr-objdump ARDUINO.zip NATIVE.zip --pins COMMIT SHA_A SHA_N.
"""
from argparse import ArgumentParser
from contextlib import ExitStack
from functools import cache
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
from zipfile import ZipFile

import contour_sites as site
import solo_math_pair as old
import joint_arithmetic as ar

linked=site.route.cold_boot.linked
PILOT='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
TOOLS={'avr-objdump':'13c4ffa412cee486da9b4a55293e5db5800f1f3984b277165de98e3120b977a2',
       'avr-nm':'f9543d7711464389af3096cc5ed883ebf152460d95dd0b66a9030158f83876d0',
       'avr-objcopy':'8863def21c72adc22e14241de6bb76b13e9c74734778114afd9c1a3154c3b552'}
MOVED=(0x3647e,0xbad6,0xcad4,0x2b616,0x2ab38,0x2e77,0x3039,0x1c34)


def region(img,starts):
    chunks=[]
    for (name,_,length),pc in zip(old.CODE+old.DATA,starts,strict=True):
        assert {(a,img.sizes[n]) for n,a in img.symbols.items()
                if n.startswith(name) and img.sizes[n]}=={(pc,length)}
        chunks.append(bytes(img.flash[pc:pc+length]))
    return b''.join(chunks)


def users(img,period,root):
    calls={}
    for pc,(width,op,args,_) in img.code.items():
        if op in ('jmp','call'):
            to=int(args[0],0)
        elif op in ('rjmp','rcall'):
            to=pc+width+int(args[0][1:])
        else:
            continue
        if to in (period,root):
            (owner,start),=[(n.split('(')[0],a) for n,a in img.symbols.items() if a<=pc<a+img.sizes[n]]
            key=owner,pc-start,27 if to==period else 28
            assert op=='call' and key not in calls
            calls[key]=pc
    assert len(calls)==8
    return calls


def compare(ref,img):
    original=tuple(pc for _,pc,_ in old.CODE+old.DATA)
    body=region(ref,original)
    moved=region(img,MOVED)
    assert len(body)==2768 and sha256(body).hexdigest()==old.SPAN
    assert sum(a!=b for a,b in zip(body,moved,strict=True))==12
    before=users(ref,original[0],original[3])
    after=users(img,MOVED[0],MOVED[3])
    assert before.keys()==after.keys()
    targets={0x2cba6:('jmp',1),0x3b29e:('call',2),0xddc6:('jmp',4)}
    for key,pc in before.items():
        targets[pc]=('call',0 if key[-1]==27 else 3)
    clocks='StepExecutor::stepClocks'
    assert ref.sizes[clocks]==img.sizes[clocks]==22
    assert (ref.addr(clocks)+19,img.addr(clocks)+19)==(0x6ab,0x6b3)
    def relocated(a,b):
        for view,pos,loc,peak in ((ref,a,original,0x6ab),(img,b,MOVED,0x6b3)):
            if a in targets:
                op,i=targets[a]
                assert view.code[pos][:3]==(4,op,(hex(loc[i]),))
            elif a in (0xd334,0xd336):
                i=int(a!=0xd334)
                byte=(-loc[7]>>(8*i))&255
                assert view.code[pos][:3]==(2,('subi','sbci')[i],('r'+str(30+i),f'0x{byte:02X}'))
            elif a in (0x2ce2a,0x2ce2e):
                i=int(a!=0x2ce2a)
                assert view.code[pos][:3]==(4,'lds',('r'+str(24+i),f'0x{peak+i:04X}'))
            else:
                width=ref.code[a][0]
                assert ref.code[a][:3]==img.code[b][:3]
                assert ref.flash[a:a+width]==img.flash[b:b+width]
        return ref.code[a][0]
    count=0
    for (_,a,size),b in zip(old.CODE,MOVED[:5],strict=True):
        i=0
        while i<size:
            i+=relocated(a+i,b+i)
            count+=1
        assert i==size
    assert count==450 and body[-1862:]==moved[-1862:]
    # Three LPMs and a SUB that replaces all arithmetic flags before BREQ.
    t=MOVED[4]+0x78
    assert img.flash[t:t+8]==bytes.fromhex('2591 3591 8491 821b')
    assert all(not set(img.code[pc][2])&{'r30','r31','Z','Z+'}
               for pc in range(t+6,MOVED[4]+258,2))
    assert MOVED[7]+386<=65536
    for i in range(192):
        p,q=original[7]+2*i,MOVED[7]+2*i
        assert ref.flash[p:p+3]==img.flash[q:q+3]
    for key,pc in before.items():
        relocated(pc,after[key])
    for start,length in ((0x2cc20,12),(0x2cea0,8),(0x2ce2a,20)):
        i=0
        while i<length:
            i+=relocated(start+i,start+i+0x9a2a)
        assert i==length
    with ExitStack() as stack:
        site.replace(stack,old.bridge,{0x6ab:0x6b3,0x2cc20:0x3664a,0x2cc2c:0x36656,
                                       0x2cea0:0x368ca,0x2ce3e:0x36868})
        for x,p,q,rest,total in ((16128,45,126,False,968),(3968,109,62,False,965),(29583,0,171,True,962)):
            assert isqrt(x)==q
            old.bridge(img,linked,x,p,p+q,rest,total)
    return dict(spanSha256=sha256(moved).hexdigest(),instructions=count,
                users=sorted([owner,hex(offset),k,hex(pc)] for (owner,offset,k),pc in after.items()),
                slices=[990,987,975])


def profiles(img):
    @cache
    def ticks(k,x):
        c=linked.CPU(img)
        c.r[2:18]=bytes(range(2,18))
        c.r[28:30]=b'\x55\xaa'
        c.sreg=128
        if k==28:
            c.r[22:26]=x.to_bytes(4,'little')
            c.run(MOVED[3],limit=1000)
            assert c.pair(24)==isqrt(x)
        else:
            c.setpair(24,x)
            assert c.run(MOVED[0],limit=3000)==(32000000+x-1)//x
        assert c.r[1]==0 and c.r[2:18]==bytes(range(2,18)) and c.r[28:30]==b'\x55\xaa'
        assert c.flag(7) and not c.edges and not c.return_stack and c.sp==0x21ff
        return c.cy
    rows=[]
    for speed,acc in ((31250,100000),(31250,228570),(31250,512000),(31250,1500000),
                      (11520,128000),(7000,1680000),(1000,10000)):
        step=2*acc
        e=[*range(0,speed*speed,step),speed*speed]
        p=[ticks(27,isqrt(a)+isqrt(b)) for a,b in zip(e,e[1:])]
        r=[ticks(28,x) for x in e[1:-1]]
        peaks=[max(a+b for a,b in zip(p,d,strict=True)) for d in (r+[0],[0]+r)]
        rows.append([speed,acc,len(p),sum(p),sum(r),*peaks])
    assert [v[2:] for v in rows]==[
        [4883,311190,823220,956,643],[2137,136065,360423,434,434],
        [954,60584,159808,432,431],[326,20795,54627,428,426],
        [519,36205,101764,568,437],[15,1195,3053,425,425],[50,6133,15034,950,944]]
    assert [sum(r[i] for r in rows) for i in range(2,5)]==[8884,572167,1517929]
    assert [max(r[i] for r in rows) for i in (5,6)]==[956,944]
    return rows


if __name__=='__main__':
    if not __debug__:raise SystemExit('active assertions required')
    arg=ArgumentParser(description=__doc__)
    arg.add_argument('base',type=Path)
    arg.add_argument('objdump',type=Path)
    arg.add_argument('paths',nargs='+',type=Path)
    mode=arg.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pilot',action='store_true')
    mode.add_argument('--pins',nargs=3)
    args=arg.parse_args()
    site.VERIFY(Path(old.__file__),'1fc3a50d7b72742426714160fe0be179e7831204856a80dafdc92fc7193ae2d5')
    site.VERIFY(Path(linked.__file__),ar.PRODUCTION['avr-motion-diagnostics/linked_motion.py'])
    for tool,digest in TOOLS.items():
        site.VERIFY(args.objdump.with_name(tool),digest)
    assert args.objdump.name=='avr-objdump'
    site.VERIFY(args.base,old.audit.CI_SHA)
    ref,meta,identity,_=site.load_image(args.base,args.objdump)
    assert meta['BUILD']==old.audit.COMMIT and identity['ELF']==old.audit.ELF
    if args.pilot:
        assert len(args.paths)==1 and args.paths[0].is_dir()
    else:
        build,a,n=args.pins
        assert len(args.paths)==2 and a!=n
        for path,digest in zip(args.paths,(a,n),strict=True):
            site.VERIFY(path,digest)
        with ZipFile(args.paths[1]) as z:
            link=json.loads(z.read('build-comparison.json'))
            assert link['testedMerge']==build and link['arduinoSha256']==a
            assert link['boards'][site.BOARD]['allDifferencesResolved']
    results=[]
    for i,path in enumerate(args.paths):
        img,meta,identity,_=site.load_image(path,args.objdump)
        if args.pilot:
            assert not meta and identity['ELF']==PILOT
        else:
            assert meta==dict(BUILD=build,ARCHIVE=(a,n)[i])
        report=compare(ref,img)
        report['profiles']=profiles(img)
        results.append(report)
        print(json.dumps(dict(**meta,ELF=identity['ELF'],pilot=args.pilot,**report,releaseProof=False),sort_keys=True),flush=True)
    assert results[0]==results[-1]
