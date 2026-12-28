"""X44 #2995, panel jog admitted before a regular Timer1 WAIT return.

Run after the object, interrupt, pause and WAIT checks in solo_tx_dms_zstage.
"""
from functools import cache, partial
from pathlib import Path
import re
import runpy
import sys
from zipfile import ZipFile

import solo_auto_build as builds
import solo_native_stack as fg
from solo_auto_uart import chain, dms, m, prices, reject_changes

CLI = 0x1e712
WAIT = {0xec24,0xec26}


def anchors(ins):
    op = partial(dms.axes.op,ins)
    # Start of observation, then either publish a busy frame or enter
    # a nonzero phase before the next foreground call.
    assert [op(p) for p in (0x14eb2,0x14eb4,0x14ec6,0x14f86,0x14fa8,0x14f88)] == [
        ('ldi','r25, 0x01'),('sts','0x0a9b, r25'),('sts','0x0a6c, r25'),
        ('ldi','r24, 0x0c'),('ldi','r24, 0x0d'),('sts','0x0a6a, r24')]
    assert [op(p) for p in (0x333aa,0x333ae,0x14eec,0x14ef0,0x14f72,0x14f78)] == [
        ('lds','r24, 0x0a6c'),('cpse','r24, r1'),('lds','r25, 0x0a9b'),
        ('and','r25, r25'),('sts','0x0a9b, r1'),('sts','0x0a6c, r1')]
    # Cancellation clears the observation before returning to Running.
    assert [op(p) for p in (0x1ec00,0x1ec02,0x1ec06,0x1ec1a)] == [
        ('ldi','r30, 0x6a'),('ldi','r31, 0x0a'),('std','z+49, r1'),('st','z, r1')]
    assert [op(p) for p in (0x1e708,0x1e70c,CLI-2,CLI,0x1e78a,0x1e78e)] == [
        ('call','0x20a68'),('and','r24, r24'),('in','r30, 0x3f'),('cli',''),
        ('lds','r24, 0x0a9b'),('and','r24, r24')]
    assert [op(p) for p in (0x20a72,0x20ac2,0x20ac6,0x20ac8,0x20acc,
                             0x20ae4,0x20ae8,0x1e656,0x1e65a,0x1e65e,0x1e664)] == [
        ('ldi','r28, 0x00'),('lds','r24, 0x0a6a'),('subi','r24, 0x06'),
        ('cpi','r24, 0x02'),('mov','r24, r28'),('call','0x1e656'),
        ('cpse','r24, r1'),('lds','r24, 0x0a6a'),('cpse','r24, r1'),
        ('lds','r24, 0x0a6c'),('ldi','r24, 0x01')]


def owners(ins,g,r,c):
    op = partial(dms.axes.op,ins)
    def writes(addr):
        return {p for p in ins if ins[p][1]=='sts' and op(p)[1].startswith(addr+',')}
    assert writes('0x0a9b') == {0x14eb4,0x14f72,0x17a26}
    assert op(0x17a26)==('sts','0x0a9b, r1')
    assert writes('0x0a6c') == {0x14ec6,0x14f78,0x333dc,0x333e4}
    assert op(0x333dc-2)==('ldi','r24, 0x01') and r[0x333dc]=={0x333da}
    # Every direct phase store is nonzero. The three calls on the
    # backwards r16 slice preserve r16 under the existing ABI premise.
    def constants(p,reg,seen):
        assert r[p] and p not in seen
        for q in r[p]:
            code,arg = op(q)
            if code=='ldi' and arg.startswith(reg+','):
                assert int(arg.split(',')[1],16)>0
                continue
            if code=='call':
                assert reg=='r16' and c[q] in (0x2225e,0x27a8c,0x2222c)
            else:
                assert code in ('brne','brcs','cpse','cpi','rjmp','and','subi','in','cli','lds')
                assert not arg.startswith(reg+',')
            constants(q,reg,seen|{p})
    sites = writes('0x0a6a')
    assert len(sites)==18 and 0x1a112 in sites
    for p in sites:
        constants(p,op(p)[1].split(', ')[1],set())
    assert r[0x14eb4]=={0x14eb2}
    for lo,hi in ((0x1ec00,0x1ec1c),(0x14eb2,0x14ee8),(0x14ee8,0x14f7c),
                  (0x333aa,0x333e8),(0x1e708,0x1e80e),(0x20a68,0x20af8)):
        assert all(lo<=q<hi for p in g if lo<p<hi for q in r[p])
    assert all(g[p]=={p+2} and op(p)[0]=='std' for p in range(0x1ec04,0x1ec1a,2))
    assert g[0x14ec2]=={0x14ec4,0x14ec6} and g[0x14ec4]=={0x14f7e}
    assert g[0x14f84]=={0x14f86,0x14fa8} and g[0x14faa]=={0x14f88}
    assert all(p not in c and 'r25' not in op(p)[1] for p in g if 0x14eb8<=p<0x14ec6)
    assert ins[0x14ef2][1]=='brne' and g[0x14ef2]=={0x14ef4,0x14ef6}
    assert r[0x14f76]=={0x14f72,0x14ef4} and g[0x14ef4]=={0x14f76}
    assert not any(0x14ee8<=p<0x14f7c for p in c)
    assert g[0x333ae]=={0x333b0,0x333b2} and g[0x333b0]=={0x333e8}

    def reach(start,stop=()):
        seen,todo = set(),[start]
        while todo:
            p = todo.pop()
            if p in seen or p in stop:
                continue
            seen.add(p)
            todo.extend(g[p])
            if p in c:
                todo.append(c[p])
        return seen
    # Follow the last publication only. Reaching another 14eb4 starts
    # a new proof. A busy service skips dispatch and its paired clear.
    assert {p for p in c if 0x14eb4<=p<0x14ee8}=={0x14ede,0x14ee4}
    for p in (0x14ede,0x14ee4):
        assert not reach(c[p],{0x333ae,0x14eb4}) & {0x333e4,0x14f78}
    # Success via 20aca would require pause 6/7. This contradicts
    # phase zero at e8ba, since only a foreground cancellation can clear.
    # All other successes have passed the service and phase check.
    assert not any(op(p)[0] in ('st','std','sts') for p in reach(0x20a68))
    assert r[0x20acc]=={0x20a74,0x20aca,0x20af4} and r[0x20a74]=={0x20a72}
    assert ins[0x20aca][1]=='brcc' and g[0x20aca]=={0x20acc,0x20adc}
    assert 0x20af4 not in reach(0x20a68,{0x20ae8})
    assert g[0x20ae8]=={0x20aea,0x20aec} and g[0x20aea]=={0x20a72}
    assert g[0x1e65a]=={0x1e65c,0x1e65e} and g[0x1e65c]=={0x1e664}
    assert ins[0x1e70e][1]=='breq' and g[0x1e70e]=={0x1e6dc,CLI-2}


class Proof:
    def __init__(self,limit):
        self.limit=limit

    def refine(self,case):
        _,tx,first,pairs,table,adjusted,short,_,rows,fees,_,inside,gap,pending = case
        group = {k for k in pairs if k[0] in WAIT and k[1] in (CLI-2,CLI)}
        if not group:
            return dict(pairs)
        cap = table | adjusted
        new = {}
        for _,p in group:
            prefix = (1,) if p==CLI-2 else ()
            n = len(prefix)
            assert tuple(cap[p][:n+2])==prefix+(126+n,127+n)
            new[p] = prefix+(self.limit+n,self.limit+n+1)+tuple(cap[p][n+2:])
        def check(curves,limit):
            model = {0xec24:{1:limit+1},0xec26:{0:limit}}
            return chain.check(group,rows,fees,curves,short,{},model,gap,pending,
                               allowed=partial(prices.allowed,tx=tx,earliest=first),prefixes=inside)
        other,long = check(cap,522),check(new,625)
        out = dict(pairs)
        for k in group:
            out[k] &= other.get(k,0) | long.get(k,0)
            if not out[k]:
                del out[k]
        return out


def prepare(archive,root):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build = builds.inspect(archive)
    assert build.info['archiveSha256']==m.ARCHIVE and build.parts['elf']==m.ELF
    with ZipFile(archive) as z:
        assert b'00800a6a 00000033 B Printer::pause' in z.read('RF2000-X44/symbols.txt').splitlines()
    root = Path(root).resolve()
    sys.path[:0] = [str(root/'tools/task0034'),str(root/'tools/task0032')]
    irq = runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
    from pwm_sample_state import edge_cycles
    pattern = r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$'
    ins = {int(hit[1],16):(len(bytes.fromhex(hit[2])),hit[3],hit[4])
           for line in build.listing.decode().splitlines() if (hit:=re.match(pattern,line))}
    _,g,r,c = fg.graph(build.flash[:build.text_size])
    anchors(ins)
    reject_changes(anchors,ins,{0x14eb2:'r25, 0x00',0x14ec6:'0x0a6d, r25',0x1ec06:'Z+48, r1',
        0x333aa:'r24, 0x0a6a',0x14f72:'0x0a9c, r1',0x20ac8:'r24, 0x03',
        0x1e65e:'r24, 0x0a6b',0x1e78a:'r24, 0x0a9c'})
    owners(ins,g,r,c)
    assert ins[0x1e790][1]=='breq' and g[0x1e790]=={0x1e792,0x1e7fa}
    assert [dms.axes.op(ins,p) for p in (0x1e754,0x1e756,0x1e768,0x1e80a,0x1e80c)] == [
        ('in','r18, 0x3f'),('cli',''),('out','0x3f, r18'),('out','0x3f, r30'),('subi','r17, 0x06')]
    assert dms.axes.op(ins,0x1e80e)==('ldi','r24, 0x01') and irq['cost']('ldi')==1
    @cache
    def cost(p,tight):
        if p==0x1e80e:
            return 0
        assert CLI<=p<0x1e80e and p not in c
        return max(edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))+cost(q,tight)
                   for q in g[p] if not (tight and p==0x1e790 and q==0x1e792))
    assert (cost(CLI,False),cost(CLI,True))==(126,75)
    return Proof(cost(CLI,True))
