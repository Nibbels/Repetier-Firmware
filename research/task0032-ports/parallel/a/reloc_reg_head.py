"""X44 #3007/#1443: pre-N59 regulator, existing Z head and TX invariant.
Use with C's paired 16 histories checked by current_check on #3006/#1442.
No changed interrupt schedule is claimed to have been executed.
"""
from bisect import bisect_right
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import reloc_reg_queue as reg
from joint import solo_host_frames as frames

ELFS=('b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb',
      '5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297')
TRACE='89ad7c16aa8e7fd70c2cb1b4982635038517a2744e975ecaa299aa0fafa9ba85'
AUDIT='ca0f9302c06db7994d8099985093c2aa5410b7bc757536724cba1b742bd73c36'
R0=144860601
CUT=143800000
Z_END=715


def stores(d,address):
    return {pc for pc,(_,op,ad) in d.items() if op=='sts' and int(ad.split(',')[0],16)==address}


def tx_invariant(d):
    reg.check(d)
    front=reg.walk(d,[reg.R],{reg.WATCH})
    # Check all IRQs, even the TX ISR which is not selectable in the case.
    interrupts=reg.walk(d,reg.IRQ)
    assert stores(d,0xc1)=={0x5ac8,0x33942,0x33a6a,0x33af2}
    assert not front&stores(d,0xc1)
    assert interrupts&stores(d,0xc1)=={0x33942}
    assert d[0x3393c][1]=='lds' and d[0x3393c][2].startswith('r24, 0x00C1')
    assert d[0x33940][1]=='andi' and d[0x33940][2].startswith('r24, 0xDF')
    assert d[0x33942][2].startswith('0x00C1, r24')
    assert (front|interrupts)&stores(d,0xc6)=={0x33966}
    assert not (front|interrupts)&stores(d,0x672)
    assert 0x33942 in reg.walk(d,[4*26])
    assert not (front|reg.walk(d,[v for v in reg.IRQ if v!=4*26]))&{0x33942,0x33966}
    # Enabling publication from the controller would invalidate the invariant.
    for pc in (0x33a6a,0x33af2):
        changed=dict(d); changed[reg.R]=(4,'jmp','; '+hex(pc))
        assert pc in reg.walk(changed,[reg.R],{reg.WATCH,pc+4})


def archive_pair(dump,old,new):
    assert sha256(dump.read_bytes()).hexdigest()=='13c4ffa412cee486da9b4a55293e5db5800f1f3984b277165de98e3120b977a2'
    for previous,current,older_pin,new_pin,elf_pin in zip(old,new,reg.ref.ARCH,reg.ref.FINAL,ELFS,strict=True):
        assert sha256(previous.read_bytes()).hexdigest()==older_pin
        assert sha256(current.read_bytes()).hexdigest()==new_pin
        with ZipFile(previous) as a,ZipFile(current) as b,TemporaryDirectory() as tmp:
            name='RF2000-X44/build/Repetier.ino.elf'
            data=b.read(name)
            assert data==a.read(name) and sha256(data).hexdigest()==elf_pin
            p=Path(tmp)/'X44.elf'; p.write_bytes(data)
            tx_invariant(reg.parse(subprocess.check_output([dump,'-zCd',p],text=True)))


def geometry():
    width,packets=frames.make('buffer')
    assert width==5
    # Verify the actual numeric input, not a bare command number.
    _,n,op=struct.unpack_from('<HHB',packets[56-15])
    z,f=struct.unpack_from('<ff',packets[56-15],5)
    assert (n,op,f)==(56,1,300.0) and abs(z-.56)<1e-6
    assert len(packets[56-15])==15
    assert frames.host.verify_move(packets[56-15],56,40)==1
    assert frames.host.MOVES[40]==('Z',56,None)
    assert frames.host.MOVES[41][0]=='X' and frames.host.MOVES[41][2] is not None
    assert frames.host.verify_move(packets[57-15],57,41)==1


def prefix_rows(d):
    dispatch59=d['commands'][59-8]
    result=[]
    for r in d['samples']:
        t=r['t']
        if r['event']!='regulator' or not CUT<=t<dispatch59:continue
        assert r['n'] in (57,58) and r['pc']==reg.R and not r['loss'] and not r['irq']
        count=bisect_right(d['retired'],[t+1])
        # Prior C audit binds publication/retirement to the physical path;
        # the previous move's exact nominal endpoint is the anchor.
        assert d['retired'][42][2:5]==[5054,194,561]
        assert d['retired'][43][2:5]==[5054,194,Z_END]
        assert d['retired'][44][2:5]==[5134,194,717]
        assert struct.unpack_from('<hh',bytes.fromhex(r['e']))==(0,0)
        assert r['timsk0']==5
        h=[s for s in d['samples'] if s['event']=='heater' and t<s['t']<dispatch59 and s['t']<t+100000]
        assert len(h)==2 and all(s['pc']==0x2bcb0 for s in h)
        duration=h[-1]['t']-t
        assert duration>0 and all(s['timsk0']==5 for s in h)
        assert not any(t<b[0]<=h[-1]['t'] for b in d['book'])
        assert not any(t<b[0]<=h[-1]['t'] for b in d['extruder'])
        assert all(struct.unpack_from('<hh',bytes.fromhex(s['e']))==(0,0) for s in h)
        no_tx=r['ctrl']==0x98
        if no_tx:
            assert not r['tx'] and r['udrEnd']<t
            assert not any(t<b[0]<=h[-1]['t'] for b in d['txSelections'])
        else:
            assert r['ctrl']==0xb8 and r['tx']
        if count==43:
            assert r['motion']==2 and r['xyz'][:2]==[5054,194] and r['n']<=58
            nominal=r['z'][0]
            assert nominal==r['xyz'][2] and nominal in (666,668,669,670)
            assert r['z'][3]-r['z'][4]==1
            # Grant one logical step immediately and count only interior
            # periods (no claim about the final slot/next-line handoff).
            early=(Z_END-nominal-1)*2500
            assert early>duration and early<=d['retired'][43][0]-t
            assert all(s['motion']==2 and s['xyz'][:2]==r['xyz'][:2] for s in h)
            assert not any(t<b[0]<=h[-1]['t'] and b[1]==0 for b in d['pulses'])
            result.append((t,'Z',nominal,duration,early,early-duration,no_tx))
        else:
            assert count==45 and r['motion']==0 and r['xyz']==[5134,194,717]
            assert all(s['motion']==0 for s in h)
            result.append((t,'idle',None,duration,None,None,no_tx))
    return result


def controls(d):
    idx=next(i for i,s in enumerate(d['samples']) if s['event']=='regulator' and s['t']==144873649)
    t=d['samples'][idx]['t']
    # Deliberately break independent premises, not only the archive digest.
    mutations=(lambda x:x['samples'][idx].update(ctrl=0x98),
               lambda x:x['samples'][idx].update(e='0100'+x['samples'][idx]['e'][4:]),
               lambda x:x['samples'][idx].update(motion=1),
               lambda x:x['samples'][idx].update(xyz=[5054,194,714],z=[714,716,0,-1,-2]),
               lambda x:x['book'].append([t+1,0,0,0]),
               lambda x:x['pulses'].append([t+1,0,True,True,0,0]))
    for change in mutations:
        bad=deepcopy(d);change(bad)
        try:prefix_rows(bad)
        except AssertionError:pass
        else:raise AssertionError('mutated entry accepted')
    print('entry counterchecks',len(mutations))


def paired(a,n,audit):
    assert sha256(audit.read_bytes()).hexdigest()==AUDIT
    checks={row['start']:row for row in map(json.loads,audit.read_text().splitlines())}
    keys={int(f.name) for f in a.iterdir() if f.name.isdigit()}
    assert keys=={int(f.name) for f in n.iterdir() if f.name.isdigit()}==checks.keys()
    digest=sha256(); result={}
    for s in sorted(keys):
        x=(a/str(s)).read_bytes(); assert x==(n/str(s)).read_bytes()
        assert sha256(x).hexdigest()==checks[s]['sha256'] and checks[s]['releaseProof'] is False
        digest.update(x)
        d=json.loads(x); assert d['start']==s and d['done'] and d['releaseProof'] is False
        rows=prefix_rows(d); result[s]=rows
        if s==144798601:controls(d)
    assert digest.hexdigest()==TRACE
    allrows=[r for rows in result.values() for r in rows]
    print('histories',len(keys),'entries',len(allrows),'classes',Counter((r[1],r[-1]) for r in allrows))
    z=[r for r in allrows if r[1]=='Z']
    print('min Z margin',min(r[5] for r in z),'max H2',max(r[3] for r in z))
    assert all(r[1]=='Z' and r[-1] for r in allrows if r[0]==R0)
    assert len({r for r in z if r[0]==R0})==2  # one with RX, one without
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:raise SystemExit(__doc__)
    dump,old_a,old_n,new_a,new_n,a,n,audit=map(Path,sys.argv[1:])
    archive_pair(dump,(old_a,old_n),(new_a,new_n))
    geometry()
    paired(a,n,audit)
