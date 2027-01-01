"""X44. The first regular pump between M400 return and the next dispatch.
Arguments as for reloc_drain_progress.py. No assumption of fresh Z target
at dispatch, no inference of Timer5 non-expiry from the conditional bound.
"""
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import networkx as nx
import reloc_drain_progress as progress

reg=progress.reg
PUMP=0x112ba
GAUGE=0x104fc
TAKE=0x10906
RESET=0x10660


def target(arg):
    return int(re.search(r';\s*0x([a-f0-9]+)',arg)[1],16)


def require(d,pc,text):
    _,op,arg=d[pc]
    assert (op+' '+arg.split(';')[0]).strip()==text,hex(pc)


def call(d,pc,dst):
    size,op,arg=d[pc]
    assert (size,op,target(arg))==(4,'call',dst),hex(pc)


def segment(d,start,end,picks):
    # Intraprocedural graph. A call has its ordinary return as successor.
    # No path can silently leave the segment, hit RET or loop forever.
    g=nx.DiGraph()
    todo=[start]
    while todo:
        pc=todo.pop()
        if pc in g and g.out_degree(pc) or pc==end:continue
        w,op,arg=d[pc]
        assert w in (2,4) and not op.startswith('.')
        assert op not in ('ijmp','eijmp','icall','eicall','break','ret','reti','sleep')
        following=pc+w
        if op in ('jmp','rjmp'):options={target(arg)}
        elif op.startswith('br'):options={following,target(arg)}
        elif op in ('sbrc','sbrs','sbic','sbis','cpse'):options={following,following+d[following][0]}
        else:options={following}
        if pc in picks:
            assert picks[pc] in options and len(options)==2
            options={picks[pc]}
        for v in options:
            g.add_edge(pc,v);todo.append(v)
    assert set(picks)<=set(g)
    assert nx.is_directed_acyclic_graph(g) and {v for v in g if not g.out_degree(v)}=={end}
    return g


def proof(d):
    # Command-loop caller and the two epilogues are distinct from the M400 wait.
    call(d,0x64e8,0x1f410)
    call(d,0x1fcbe,0x2088e)
    for entry,ret in ((0x20910,0x20942),(0x1fcc2,0x1f4b2)):
        g=segment(d,entry,ret,{})
        assert d[ret][1]=='ret' and all(d[x][1] not in ('call','rcall') for x in g)
    call(d,0x64ec,0x2cc3c)
    require(d,0x64f0,'lds r24, 0x0455')
    require(d,0x64f4,'and r24, r24')
    assert d[0x64f6][1]=='breq'
    outer=segment(d,0x64ec,0x6506,{0x64f6:0x6502})
    require(d,0x6502,'ldi r24, 0x01')
    require(d,0x6504,'ldi r25, 0x00')
    call(d,0x6506,PUMP)
    assert {v for v in outer if d[v][1]=='call'}=={0x64ec,0x6506}
    pop=reg.walk(d,[0x2cc3c])
    assert 0x2cc58 in pop and not any(d[v][1] in ('call','rcall') for v in pop)

    # In a nonterminal pump every serviceTransportFailure returns false.
    # Keep both outcomes of compensation, regulation and each UI test.
    picks={}
    for pc in (0x112cc,0x1131c,0x11388,0x11394,0x113a6,0x113bc,0x1140e):
        call(d,pc,0xe83e)
        if pc==0x112cc:
            require(d,pc+4,'and r24, r24')
            assert d[pc+6][1]=='breq'
            picks[pc+6]=0x112e8
        else:
            require(d,pc+4,'cpse r24, r1')
            picks[pc+4]=pc+8
    pump=segment(d,PUMP,0x11416,picks)
    call(d,0x11336,0x2b692)
    call(d,0x11390,0xeb96)
    call(d,0x11416,GAUGE)
    assert 0x11390 in pump and nx.has_path(nx.subgraph_view(pump,filter_node=lambda u:u!=0x11390),PUMP,0x11416)
    regular=reg.walk(d,[PUMP],set(progress.SKIP))
    assert 0x1f410 not in regular and 0x1f410 not in reg.walk(d,reg.IRQ)
    assert progress.head.stores(d,0x438)=={0x1090a,0x36390}
    assert d[0x36390][2].startswith('0x0438, r24')
    # Nonterminal print job, foreground not editing the offset. Nonzero
    # ZStage survives revokeObservationLocked (3 maps to 2).
    for pc,text in [(0x10570,'lds r24, 0x0AAA'),(0x10574,'subi r24, 0x01'),
                    (0x10576,'cpi r24, 0x06'),(0x105b8,'cli'),
                    (0x105c0,'lds r24, 0x0444'),(0x105c4,'cpse r24, r1'),
                    (TAKE,'lds r24, 0x0438'),(0x1090a,'sts 0x0438, r1'),
                    (0x1090e,'and r24, r24'),(0x10918,'ldi r24, 0x01'),
                    (0x105f2,'lds r25, 0x0444'),(0x105f6,'and r25, r25'),
                    (0x105fc,'cpse r24, r1'),(0x10618,'sts 0x0444, r1'),
                    (0x1061c,'ldi r24, 0x01'),(0x1061e,'out 0x3f, r15'),
                    (0x10644,'and r24, r24'),(0x10658,'ldi r23, 0x00'),
                    (0x1065a,'ldi r22, 0x00'),(0x1065c,'ldi r24, 0x01'),
                    (0x1065e,'ldi r25, 0x09'),(0x1d306,'ldi r24, 0x02'),
                    (0x1d308,'sts 0x0444, r24')]:
        require(d,pc,text)
    assert d[0x10578][1]=='brcc' and d[0x10910][1]==d[0x105f8][1]=='brne'
    assert d[0x10646][1]=='breq'
    before=segment(d,GAUGE,TAKE,{0x10578:0x1057c,0x105c4:0x105c6})
    def mandatory(graph,first,last,nodes):
        for v in nodes:
            assert v in graph and not nx.has_path(nx.subgraph_view(graph,filter_node=lambda u:u!=v),first,last)
    mandatory(before,GAUGE,TAKE,[0x10570,0x105b8,0x105c0,0x105c4])
    locked=nx.descendants(before,0x105b8)
    assert not any(d[v][1]=='sei' or (d[v][1]=='out' and d[v][2].startswith('0x3f,')) for v in locked)
    assert {v for v in locked if d[v][1]=='call'}=={0x105bc}
    after=segment(d,TAKE,RESET,{0x10910:0x10914,0x105f8:0x105fc,0x105fc:0x105fe,0x10646:0x10648})
    mandatory(after,TAKE,RESET,[0x1090a,0x10914,0x10918,0x105f2,0x105fc,0x10614,0x1061c,0x10644,0x10658,0x1065a])
    for pc in (0x105bc,0x10914,0x10614):call(d,pc,0x1d2e0)
    call(d,RESET,0x1d644)
    revoke=reg.walk(d,[0x1d2e0])
    assert progress.head.stores(d,0x444)&revoke=={0x1d308}
    assert not any(d[x][1] in ('sei','call','rcall') for x in revoke)
    assert {x for x in after if d[x][1]=='call'}=={0x10914,0x10614,RESET}
    assert not any(d[x][1]=='sei' or (d[x][1]=='out' and d[x][2].startswith('0x3f,'))
                   for x in revoke|set(after)-{0x1061e})
    # On a successful effectiveSteps conversion, publish sense = 0.
    call(d,0x1d678,0xfa82)
    require(d,0x1d662,'movw r12, r22')
    require(d,0x1d67c,'and r24, r24')
    assert d[0x1d67e][1]=='breq' and target(d[0x1d67e][2])==0x1d6b0
    require(d,0x1d690,'sts 0x090A, r13')
    require(d,0x1d694,'sts 0x0909, r12')
    assert not reg.walk(d,[GAUGE])&{0xeb96,0x1f410}
    later=reg.walk(d,[0x1141a],set(progress.SKIP))
    assert not later&{0xeb96,GAUGE,0x1f410,progress.WRITE}
    assert not pop&{0xeb96,GAUGE,0x1f410,progress.WRITE}
    assert 0x11336 in pump and nx.has_path(pump,0x11336,0x11390)
    call(d,0x10678,0x1d2e0)
    for i in range(4):
        require(d,0x10668+i*4,f'lds r{12+i}, 0x{0x90b+i:04X}')
        require(d,0x1067c+i*4,f'sts 0x{0x445+i:04X}, r{12+i}')
    require(d,0x1068c,'ldi r24, 0x01')
    require(d,0x1068e,'sts 0x0444, r24')
    return tuple(map(len,(outer,pump,before,after,regular,later)))


def run(fw,dump,oa,on,fa,fn):
    progress.drain.source_check(fw,fa)
    progress.head.archive_pair(dump,(oa,on),(fa,fn))
    for f in (fa,fn):
        with ZipFile(f) as z,TemporaryDirectory() as tmp:
            p=Path(tmp)/'X44.elf'
            p.write_bytes(z.read('RF2000-X44/build/Repetier.ino.elf'))
            d=reg.parse(subprocess.check_output([dump,'-zCd',p],text=True))
        progress.timer(d);progress.chain(d)
        print('outer pump gauge-before gauge-after regular after-service',proof(d))
        for pc,ins in [(0x6506,(4,'call','0x1f410 ; 0x1f410')),
                       (0x113c8,(2,'rjmp','; 0x113e4')),
                       (0x1090a,(4,'sts','0x0439, r1')),
                       (0x105fe,(2,'rjmp','; 0x10694')),
                       (0x1065a,(2,'ldi','r22, 0x01'))]:
            bad=dict(d);bad[pc]=ins
            try:proof(bad)
            except AssertionError:continue
            raise AssertionError(hex(pc))
    print('additional conditional horizon',progress.G,'negative controls 10 releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
