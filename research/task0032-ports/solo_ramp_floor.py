"""Necessary costs of keeping the existing X edge path at 1072 clocks.

Run after solo_ramp_check.py and solo_timer_chunks.py on #2995 Solo.
Arguments: clean 1b16d032 checkout, archive and folder with the traces.
"""
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

from solo_ramp_check import Clock, entry, linked


def lower(root,archive):
    linked(archive)
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=root).strip()
    assert git('rev-parse','HEAD').decode()==entry.COMMIT
    assert not git('status','--porcelain','--','tools','Repetier')
    tools=root/'tools'
    sys.path[:0]=[str(tools/'task0034'),str(tools/'task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    result={}
    def blocked(g,ins):
        if len(g) in (38254,17013):
            start,=(u for u in g if not g.in_degree(u))
            # Exclude entry and the selected instruction itself. Pay
            # only one clock even for branches, skips, CALLs and jumps.
            def weight(a,b,v):
                return 2 if ins[a[0]][1] in ('push','pop','ld','ldd','lds','st','std','sts') else 1
            dist=nx.single_source_dijkstra_path_length(g,start,weight=weight)
            assert len(dist)==len(g)
            if len(g)==17013:
                assert start[0]==0xde92
                result[22]=min(t for u,t in dist.items() if ins[u[0]][1]=='reti')
            else:
                assert start[0]==0xe5ba and ins[0x2d65e][1]=='sbi'
                result[17]=min(t for u,t in dist.items() if u[0]==0x2d65e)
        return irq['admission_blocked_states'](g,ins)
    with ZipFile(archive) as z, patch.dict(irq['inventory'].__globals__,admission_blocked_states=blocked):
        code=z.read(entry.BOARD+'/build/Repetier.ino.elf')[148:]
        assert code[0x2d65e:0x2d660].hex()=='889a'
        audit=irq['inventory'](z,entry.BOARD,constant_pwm=True)
        assert [audit[v]['states'] for v in (17,22)]==[38254,17013]
    assert result=={17:338,22:206}
    return result


def compare(folder,cost):
    h=2070*1072
    # In a hypothetical interval of h the last B could still be
    # waiting, and the preceding one could still be executing.
    completed=h//4096-2
    assert completed==539
    for name in ('dry','wet','split'):
        d=json.loads((folder/(name+'.json')).read_text())
        x=[t for t,a,s,r,pc,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
        assert len(x)==3048
        assert {pc for t,a,s,r,pc,n in d['pulses'] if t>d['commands'][7] and a==0 and r}=={0x2d660}
        clock=Clock(d['rows'])
        left,right=clock.irq(x[488]),clock.irq(x[2558])
        assert right-left==2070
        visits=clock.calls[left:right]
        least=min(clock.own(s,e) for _,s,e in visits)
        assert least==(1021 if name=='dry' else 1229)
        for k in range(489,2559):
            due,s,e=clock.calls[left+k-488]
            assert x[k-1]+1072<=due<=s<x[k]<e
            assert clock.own(s,x[k])>=cost[17]
        # The T1 minimum is a hypothesis from these particular paths.
        total=2070*least+completed*cost[22]
        assert total>h
        print(name,'floor before X',cost[17],'before B RETI',cost[22],
              'observed T1 min',least,'conditional demand',total,'budget',h,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    root,archive,folder=(Path(x).resolve() for x in sys.argv[1:])
    compare(folder,lower(root,archive))
