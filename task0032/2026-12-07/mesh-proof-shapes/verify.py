#!/usr/bin/env python3
"""Reproduce the finite linked-shape checks on the two original CI ZIPs.

Usage: verify.py CANDIDATE_CHECKOUT MESH_2202_ZIP Q18_2264_ZIP
Only the exact helper source and old artifact instruction shapes are checked;
register preconditions are constructed, not observed in a full linked replay.
"""
import ast, hashlib, re, sys, zipfile, types
from pathlib import Path

root, mesh, q18 = map(Path, sys.argv[1:])
for path, expected in (
        (mesh, '738c293e93e1dfbaf74ebce5932c6bcfe7570b495fea3fd372efeda66b2b0ccd'),
        (q18, '9f5cf56c3db70fc38ab2b698a41795f8c2e0d31b7dc9854a61c2ce9b05ab9027')):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected


def load_helper(path, name, expected=None):
    source = (root/path).read_text()
    node, = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name]
    text = ''.join(source.splitlines(keepends=True)[node.lineno-1:node.end_lineno]).encode()
    if expected:
        assert hashlib.sha1(f'blob {len(text)}\0'.encode()+text).hexdigest() == expected
    exec(compile(ast.Module(body=[node],type_ignores=[]), str(path), 'exec'), globals())


load_helper('tools/task0039-compare-builds.py','word')
load_helper('tools/task0039-compare-builds.py','cold_zero_watchdog_branch','01d5509edc1ddd1e9d95bb9a2adc79c1c671b194')
load_helper('tools/task0032/dms_foreground.py','discarded_data_path','a611b624481b8facab46535aa6c93ab789964068')


def reject(fn):
    try:fn()
    except (AssertionError,KeyError,ValueError,IndexError):return
    raise AssertionError('mutation accepted')

boards=('RF1000','RF2000','RF2000v2','RF2000-X44')

def load(z,b):
    p=b+'/'
    image={};upper=0
    for line in z.read(p+'build/Repetier.ino.hex').decode().splitlines():
        x=bytes.fromhex(line[1:]);assert not sum(x)&255
        n,hi,lo,k=x[:4]
        if k==4:upper=int.from_bytes(x[4:6],'big')<<16
        elif k==2:upper=int.from_bytes(x[4:6],'big')<<4
        elif k==0:image.update((upper+hi*256+lo+i,v) for i,v in enumerate(x[4:4+n]))
    s=z.read(p+'disassembly.txt').decode();code={};raw={};args={}
    for line in s.splitlines():
        m=re.match(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s+([a-z][a-z0-9]*)\s*(.*)$',line)
        if m:
            a,r,op,tail=m.groups();a=int(a,16);r=bytes.fromhex(r)
            if any(image.get(a+i)!=v for i,v in enumerate(r)):continue
            v,_,comment=tail.partition(';');v=v.strip();raw[a]=r;args[a]=v
            code[a]=len(r),op,tuple(x.strip() for x in v.split(',')) if v else (),comment.strip()
    sy={};sizes={}
    for line in z.read(p+'symbols.txt').decode().splitlines():
        m=re.match(r'^([0-9a-f]+) (?:([0-9a-f]+) )?[a-zA-Z] (.+)$',line)
        if m:
            a,n,k=m.groups();sy[k]=int(a,16);sizes[k]=int(n or '0',16)
    return image,code,args,sy,sizes

def actual_cold(z,b):
    image,code,args,sy,sizes=load(z,b)
    main=sy['main'];started,= [a&65535 for k,a in sy.items() if 'watchdogStarted' in k];active,=[a&65535 for k,a in sy.items() if 'watchdogActive' in k];duty,n=[(a&65535,sizes[k]) for k,a in sy.items() if 'requestedDutyE' in k][0]
    loads=[pc for pc,(w,o,a,c) in code.items() if main<=pc<main+sizes['main'] and o=='lds' and a[0]=='r24' and int(a[1],0)==started];assert len(loads)>=1
    start=loads[0];assert code[start+4][1:3]==('and',('r24','r24'))
    pc=start+6
    def read(a):return code[a][0],code[a][1],args[a]
    def target(a):return int(code[a][3].split()[0],16)
    dest,cycles=cold_zero_watchdog_branch(image,read,target,pc)
    assert code[dest][1:3]==('sts',(f'0x{active:04X}','r1'))
    # Independent check of actual remaining fail-off sequence.
    a=dest+4;g=('0x08','0') if b=='RF1000' else ('0x02','7');d=('0x07','0') if b=='RF1000' else ('0x01','7')
    assert code[a][1:3]==('cbi',g);assert code[a+2][1:3]==('cbi',d)
    assert code[a+4][1]=='rjmp';p=target(a+4)
    for i in range(n):assert code[p+4*i][1:3]==('sts',(f'0x{duty+i:04X}','r1'))
    assert code[p+4*n][1]=='sei'
    wrong=dict(image);wrong[pc]^=1;reject(lambda:cold_zero_watchdog_branch(wrong,read,target,pc))
    reject(lambda:cold_zero_watchdog_branch(image,read,lambda a:target(a)+2,pc))
    print(b,'cold',hex(pc),code[pc][1],hex(dest),cycles,'cycles; actual fail-off path verified')

def make_cpu(code,sizes,base,gauge,index,form):
    mem=bytearray(0x2200);mem[gauge+8]=3;mem[gauge+9]=index+1
    r=bytearray(32);r[30:32]=gauge.to_bytes(2,'little')
    if form=='ACK':r[26:28]=base.to_bytes(2,'little');r[18]=index
    elif form=='NACK':r[18:20]=base.to_bytes(2,'little');r[26]=index
    else:r[26]=index
    return types.SimpleNamespace(img=types.SimpleNamespace(code=code,sizes=sizes),mem=mem,r=r,symget=lambda k,n:{'TwiTransfer::active_':gauge,'TwiTransfer::activeBuffer_':base}[k])

def check_values(c,reg,path,store,index,gauge):
    # Independent small straight-line evaluator; not a linked timing replay.
    code=c.img.code
    for byte in range(256):
        r=c.r[:];r[int(reg[1:])]=byte;carry=0;written=None
        for pc in path:
            _,op,args,_=code[pc];a=args[0] if args else ''
            if op in ('add','adc','mov'):
                x,y=map(lambda s:int(s[1:]),args)
                if op=='mov':r[x]=r[y]
                else:
                    v=r[x]+r[y]+(carry if op=='adc' else 0);r[x]=v&255;carry=v>>8
            elif op=='adiw':
                x=int(a[1:]);v=r[x]+256*r[x+1]+int(args[1],0);r[x:x+2]=v.to_bytes(2,'little')
            elif op=='st':
                assert pc==store and a=='X';written=(r[26]+256*r[27],r[int(args[1][1:])])
            elif op=='ldd':r[int(a[1:])]=c.mem[r[30]+256*r[31]+int(args[1].split('+')[1])]
            elif op=='ldi':r[int(a[1:])]=int(args[1],0)
            elif op=='rjmp':pass
            else:raise AssertionError(op)
        assert written==(gauge+4+index,byte)
        expected=c.mem[gauge+9] if code[path[-1]][2][1]=='Z+9' else 3 if code[path[-1]][2][1]=='Z+8' else 0
        assert r[int(reg[1:])]==expected

def actual_dms(z,b,borrowed):
    image,code,args,sy,sizes=load(z,b);n=next(k for k in sy if k.startswith('TwiTransfer::service('));start=sy[n];gauge=sy['Printer::strainGauge']&65535
    loads=[p for p,(w,o,a,c) in code.items() if start<=p<start+sizes[n] and o=='lds' and int(a[1],0)==0xbb]
    assert len(loads)==2
    for p in loads:
        form='ACK' if code[p+6][1]=='adc' else 'NACK' if borrowed else 'old'
        if not borrowed:
            # Original proof only permits the observed ACK/RJMP/LDI path.
            if code[p+14][1]!='rjmp':continue
        for i in (0,1):
            c=make_cpu(code,sizes,gauge+4,gauge,i,form)
            reg,path,store=discarded_data_path(c,p,gauge,i)
            check_values(c,reg,path,store,i,gauge)
            for site in path:
                bad=dict(code);w,op,a,k=bad[site];bad[site]=(w,'nop',(),k);cc=make_cpu(bad,sizes,gauge+4,gauge,i,form)
                reject(lambda:discarded_data_path(cc,p,gauge,i))
            if borrowed:
                cc=make_cpu(code,sizes,gauge+5,gauge,i,form);reject(lambda:discarded_data_path(cc,p,gauge,i))
                cc=make_cpu(code,sizes,gauge+4,gauge,i,form);cc.mem[gauge+9]=i;reject(lambda:discarded_data_path(cc,p,gauge,i))
                cc=make_cpu(code,sizes,gauge+4,gauge,i,form);cc.r[30]^=1;reject(lambda:discarded_data_path(cc,p,gauge,i))
        print(b,form,hex(p),'512 byte/index checks and mutations PASS')

with zipfile.ZipFile(mesh) as z:
    for b in boards:actual_cold(z,b);actual_dms(z,b,True)
with zipfile.ZipFile(q18) as z:
    for b in boards:actual_dms(z,b,False)
