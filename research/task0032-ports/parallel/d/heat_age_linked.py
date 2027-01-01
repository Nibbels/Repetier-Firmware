"""Measure the X44 temperature tick, converter restart and two fail-off branches."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import x_pair, x_topology

BOARD=x_pair.BOARD
SHA,PINS=x_pair.INPUTS['3006']


def prefixes(g,root,ins,cost,target):
    """Longest elapsed time to each marked instruction, including its cost."""
    from pwm_sample_state import edge_cycles
    marks={0x2bb5c:'tick',0x2b764:'ocr',0x2b9b6:'restart'}
    contexts={0x2b760:'timer3',0x2b7b2:'timer5'}
    result={}
    distance={root:10}
    for u in nx.topological_sort(g):
        pc=u[0]
        if pc in marks or (pc==0x2b3d2 and u[1][-1] in contexts):
            event=marks[pc] if pc in marks else contexts[u[1][-1]]
            result[event]=max(result.get(event,0),distance[u]+cost(ins[pc][1]))
        for v in g[u]:
            d=distance[u]+edge_cycles(ins,cost,target,u,v)
            distance[v]=max(distance.get(v,0),d)
    assert set(result)==set(marks.values())|set(contexts.values()),result
    return result


def linked(z,irq):
    used=set()
    found={}

    def capture(archive,p,g,root,ins,labels,cost,target):
        assert archive is z and p==BOARD+'/' and not found
        def seq(pc,expected):
            for text in expected:
                width,op,arg=ins[pc]
                operand=arg.split(';')[0].strip().lower()
                if op in ('call','rjmp') or op.startswith('br'):
                    operand=hex(target(arg))
                assert (op+' '+operand).strip()==text,(hex(pc),op,operand,text)
                used.add(pc)
                pc+=width
        assert root[0]==0x2b70a and ins[88][1]=='jmp' and target(ins[88][2])==root[0]
        used.update({88}|{u[0] for u in g})
        seq(0x2b3d0,['cbi 0x05, 4','cbi 0x0e, 2'])
        seq(0x2b750,['in r24, 0x18','lds r25, 0x0071','and r24, r25','andi r24, 0x06',
                     'breq 0x2b760','call 0x2b3c6','in r24, 0x28','subi r24, 0xc0',
                     'out 0x28, r24'])
        seq(0x2b796,['lds r24, 0x0503','cpse r24, r1','rjmp 0x2b7d6','lds r24, 0x04de',
                     'and r24, r24','breq 0x2b7b2','call 0x2ab0c','cpse r24, r1',
                     'rjmp 0x2b7b2','call 0x2b3c6'])
        seq(0x2b7fa,['lds r24, 0x0503','subi r24, 0xfe','sts 0x0503, r24'])
        seq(0x2b85e,['lds r24, 0x04fd','lds r25, 0x04fe','adiw r24, 0x01',
                     'sts 0x04fe, r25','sts 0x04fd, r24','cpi r24, 0xc4','cpc r25, r1',
                     'breq 0x2b878','rjmp 0x2bb4a'])
        seq(0x2bb4a,['cpi r24, 0x87','sbci r25, 0x01','brge 0x2bb52','rjmp 0x2b87e',
                     'sts 0x04fe, r1','sts 0x04fd, r1','ldi r24, 0x01','sts 0x04d8, r24',
                     'rjmp 0x2b87a'])
        seq(0xe828,['lds r28, 0x04d8','and r28, r28','breq 0xe838',
                    'sts 0x04d8, r1','call 0x3516a'])
        assert any('Extruder::manageTemperatures()' in s and pc==0x3516a
                   for s,pc in labels.items())
        seq(0x2b88e,['lds r24, 0x007a','andi r24, 0xd0','cpi r24, 0x90',
                     'breq 0x2b89a','rjmp 0x2b9ba','lds r14, 0x0078','lds r15, 0x0079'])
        seq(0x2b8ae,['lds r24, 0x04d5','subi r24, 0xff','cpi r24, 0x20',
                     'brcc 0x2b8ba','rjmp 0x2bbba','lds r17, 0x04d4'])
        seq(0x2b8cc,['call 0x2b6c6'])
        seq(0x2b92a,['sts 0x04fa, r21','sts 0x04f9, r20'])
        seq(0x2b94e,['call 0x1001c'])
        seq(0x2b97a,['sts 0x04d5, r1','cpi r17, 0x02','brcs 0x2b984','rjmp 0x2bbb2',
                     'subi r17, 0xff','sts 0x04d4, r17'])
        seq(0x2bbb2,['ldi r17, 0x00','rjmp 0x2b986'])
        seq(0x2bbc2,['sts 0x04d5, r24','rjmp 0x2b9b0'])
        seq(0x2b9b0,['lds r24, 0x007a','ori r24, 0x50','sts 0x007a, r24'])
        for addr,sites in {0x4d8:{0x2bb5c,0xe830},0x503:{0x2b800},
                           0x4d4:{0x5ef0,0x2b986},0x4d5:{0x5ef4,0x2b97a,0x2bbc2},
                           0x4fd:{0x2b86c,0x2bb56},0x4fe:{0x2b868,0x2bb52},
                           0x7a:{0x5ac4,0x5f4a,0x5f8c,0x2b9b6}}.items():
            actual={pc for pc,(_,op,arg) in ins.items() if op=='sts' and
                    int(arg.split(',')[0],0)==addr}
            assert actual==sites,(hex(addr),actual)
            used.update(actual)
        found.update(prefixes(g,root,ins,cost,target))
        return {}
    with patch.dict(irq['inventory'].__globals__,event_costs=capture):
        vectors=irq['inventory'](z,BOARD,constant_pwm=True)
    q=vectors[22]
    assert q['states']==17013 and not q['interruptOpenSites']
    code=x_topology.code(z)
    for m in re.finditer(r'^[ \t]*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)[ \t]*\t',
                         z.read(BOARD+'/disassembly.txt').decode(),re.M):
        pc=int(m[1],16)
        if pc in used:
            raw=bytes.fromhex(m[2])
            assert code[pc:pc+len(raw)]==raw
            used.remove(pc)
    assert not used
    return found


def run(source,arduino,native):
    irq=x_topology.tools(source)
    rows=[]
    for path,pin in zip((arduino,native),PINS,strict=True):
        if sha256(Path(path).read_bytes()).hexdigest()!=pin:
            raise ValueError('wrong X44 input archive')
        with ZipFile(path) as z:
            x_pair.verify(z,SHA)
            if path==arduino:
                p=BOARD+'/build/sketch/'
                hal=(Path(source)/'Repetier/HAL.cpp').read_bytes()
                assert z.read(p+'HAL.cpp').split(b'\n',1)[1]==hal
                for item in (b'heaterLeaseDuration = 12500',b'heaterLeaseGuard = 4',
                             b'watchdogProgressDuration=12500',b'watchdogProgressGuard=4',
                             b'heaterSampleMaxAge=6250'):
                    assert item in hal
                hdr=z.read(p+'TemperatureReading.h')
                assert b'controlMaxAgeMs = 100' in hdr and b'displayMaxAgeMs = 150' in hdr
                cpp=z.read(p+'TemperatureControl.cpp')
                assert b'now - reading.publishedAt > TemperatureReading::displayMaxAgeMs' in cpp
                clock=z.read(p+'AvrClock.cpp')
                assert b'f = remainder + 3' in clock and b'if (f >= 125)' in clock
            rows.append(linked(z,irq))
    assert rows[0]==rows[1]
    return dict(sha=SHA,cycles=rows[0],conditional=True,releaseProof=False,runHistory=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('supply f37aed6b sources, 3006.zip, 1442.zip')
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
