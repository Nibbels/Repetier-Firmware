"""Reconcile all streams with the linked program, guard decisions and actual movements."""
from hashlib import sha256
import json,re,struct,sys
from pathlib import Path
from unittest.mock import patch
import solo_rate_check as checks
from solo_feed_debt_check import trace, controls, endpoint
from solo_queue_reserve import clocks,path
from solo_prepare_run import IMAGES,group
from collections import Counter
from solo_gain_check import parameters

SITES={'pgd':(0x1707a,0x2856c)}
TEXT={'pgd':(IMAGES['pgd'],247548,'52083efc3b9fda681f412a8ca5e4727e527f98473d451cf7f7c114a96fe49923')}
RECORDS={'pgd':'a38160b625f301266de170ad1688e0dbb8829623ab9f98e6921a35bb120dda07'}

def materialized(d,rates):
    # All requested gains are derived independently of the queue, including
    # repeated slots, the first reverse move and the 500 ms warmups.
    first=[r for r in d['guards'] if r[2]==0x170ee]
    assert [r[1] for r in first]==list(range(15,271))
    failures=[]
    for row,(n,slot,pub,size,gain,segment),pre in zip(first,parameters(d),d['rateTrace']['pre'],strict=True):
        t,k,pc,depth,read,p,z,irq,index,raw=row
        assert n==k==pre[1] and index==pre[2]
        assert pre[0]<t<segment[0] and not irq and z==0xc63+65*index
        m=bytes.fromhex(raw)
        assert len(m)==65 and m[2]==0 and m[3]==(0x9e if n==15 else 0x9f)
        assert struct.unpack_from('<I',m,4)[0]==size==struct.unpack_from('<I',m,60)[0]
        assert struct.unpack_from('<HHHH',m,52)==(rates[n][0],0,0,gain)
        if depth<3:
            failures.append(n)
    print('PREPARED',d['ms'],len(first),'under three',failures,'paths',Counter(hex(r[2]) for r in d['guards']))

def decision(d,n,rates):
    cmd=d['commands']
    start=cmd[n-8]
    x=[t for t,a,s,r,p,k in d['pulses'] if t>cmd[7] and a==0 and r]
    cut=path(n-1)
    gap=x[cut]-x[cut-1]
    arrival=d['packets'][n-15][1]
    assert arrival<start
    rows=[r for r in d['guards'] if r[1]==n]
    pubs=[r for r in d['rateTrace']['pub'] if r[1]==n]
    assert pubs and rows
    pub=pubs[-1][0]
    assert start<rows[0][0]<pub<cmd[n-7]
    assert all(a[0]<b[0] for a,b in zip(rows,rows[1:]))
    for t,k,pc,depth,read,p,z,irq,index,slot in rows:
        assert k==n and not irq and index==pubs[-1][2]
        assert depth==next(b for a,_,b,_ in reversed(d['depths']) if a<=t)
        expected=(index-1)%40 if pc==0x171f4 and len(pubs)==5 else index
        assert z==0xc63+65*expected
        m=bytes.fromhex(slot)
        assert len(m)==65 and m[2]==0 and m[3]==0x9f
        assert struct.unpack_from('<4i',m,4)==({238:(31,0,0,4),239:(30,0,0,4)}[n])
        assert struct.unpack_from('<H',m,52)[0]==rates[n][0]
        assert struct.unpack_from('<H',m,58)[0]=={238:147,239:152}[n]
        if pc in (0x170f2,0x175e8):
            assert read==depth
    pcs=[r[2] for r in rows]
    assert pcs[:2]==[0x170ee,0x170f2] and rows[1][0]==rows[0][0]+2
    checks=[rows[0]]
    if rows[0][3]<3 or len(pubs)==5:
        assert pcs[2:]==[0x171f4]
        label='warmup' if len(pubs)==5 else 'first'
        exit=0
    else:
        assert pcs[2:4]==[0x175e4,0x175e8] and rows[3][0]==rows[2][0]+2
        checks.append(rows[2])
        if rows[2][3]<3:
            assert pcs[4:]==[0x17600,0x17604]
            assert struct.unpack_from('<H',bytes.fromhex(rows[-1][-1]),54)[0]==0
            label='second'
            exit=0
        else:
            assert pcs[4:]==[0x175ec]
            exit=rows[-1][5]
            assert exit>0
            label='join'
    return dict(n=n,decision=label,q=[r[3] for r in checks],exit=exit,requested=rates[n],
                first=rows[0][0]-arrival,gap=gap,own=[clocks(d['rows'],start,r[0])[0] for r in checks],
                before=pub-arrival,reverse=sum(a<0 and r and x[cut-1]<t<x[cut] for t,a,r,k in d['extruder']))

def reject(d,n,rates):
    rows=[r for r in d['guards'] if r[1]==n]
    for index,key in ((0,3),(0,6),(0,7),(0,8),(1,4),(1,0),(-1,2)):
        row=rows[index]
        row[key]^=1
        try:
            decision(d,n,rates)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged trace',n,index,key))
        finally:
            row[key]^=1
    for byte in (4,16,52,58):
        old=rows[0][-1]
        edit=bytearray.fromhex(old)
        edit[byte]^=1
        rows[0][-1]=edit.hex()
        try:
            decision(d,n,rates)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged slot',n,byte))
        finally:
            rows[0][-1]=old

def validate(objdump,root,folder,booking):
    with patch.dict(group.HEX,IMAGES):
        name=group.identify(root)
    with patch.dict(checks.EXTRA,TEXT),patch.dict(checks.SITES,SITES):
        linked=checks.sites(objdump,root,name)
    assert sorted(p.name for p in folder.glob('*.json'))==['pause200.json','pause275.json','pause500.json','wet.json']
    actual=sha256(b''.join(sha256(f.read_bytes()).digest() for f in sorted(folder.glob('*.json')))).hexdigest()
    assert actual==RECORDS[name],actual
    board=root/group.joint_auto.BOARD
    entry,=re.findall(r'^([0-9a-f]+) 00000040 [tT] ExtrusionOutput::drain\(\).*$',(board/'symbols.txt').read_text(),re.M)
    pc=int(entry,16)+32
    assert re.search(rf'^\s*{pc-4:x}:\s+80 93 43 0a\s+sts\s+0x0A43, r24', (board/'disassembly.txt').read_text(),re.M)
    endpoint.terms(booking)
    timing=json.loads(booking.read_bytes())['timing']
    ref=checks.read(folder)
    for ms in (0,200,275,500):
        d=checks.read(folder,'pause'+str(ms)) if ms else ref
        assert all(not (s['lines'] or s['queued'] or s['terminal'] or s['loss'] or s['e']) for s in d['states'])
        summary=checks.inspect(d,ms,ref,**linked)
        print('FEED',json.dumps(summary),flush=True)
        rates=checks.test(d,summary)
        materialized(d,rates)
        for n in (238,239):
            print('JOIN',ms,json.dumps(decision(d,n,rates)),flush=True)
            reject(d,n,rates)
        result=trace(d,d['eLog'],pc,timing)
        result['controls']=controls(d,d['eLog'],pc,timing)
        print('E',json.dumps(result),flush=True)
        window=checks.scan(d)
        checks.dense(d,window)
        print('WINDOW',json.dumps(window),flush=True)

if __name__=='__main__':
    assert __debug__ and len(sys.argv)==5
    validate(*(Path(x).resolve() for x in sys.argv[1:]))
