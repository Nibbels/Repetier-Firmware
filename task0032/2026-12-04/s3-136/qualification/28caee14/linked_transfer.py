#!/usr/bin/env python3
"""Compare complete linked board results across consecutive Canonical builds."""
from pathlib import Path
from zipfile import ZipFile
import argparse
import hashlib
import json


def debt_scope(archive,name):
    marker=b'\n  "releaseProof": false,\n  "timer0CompareFlagDelayCycles"'
    h=hashlib.sha256();buf=b'';total=0
    with archive.open(name) as src:
        while block:=src.read(1<<20):
            buf+=block
            pos=buf.find(marker)
            if pos>=0:
                h.update(buf[:pos]);return h.hexdigest(),total+pos
            avail=len(buf)-len(marker)
            if avail>0:
                h.update(buf[:avail]);total+=avail;buf=buf[avail:]
    raise ValueError('Missing linked report metadata boundary')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('old',type=Path);p.add_argument('new',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    reports={}
    with ZipFile(a.old) as old,ZipFile(a.new) as new:
        ids=[json.loads(z.read('summary.json'))['sha'] for z in (old,new)]
        assert ids==['08f0646f5ef908519e28084682b695f7d5085530','28caee14df690d09f87afebafa87893c3a98e1d6']
        debt='task0032/linked-advance-debt.json'
        baseline,current=(debt_scope(z,debt) for z in (old,new));assert baseline==current
        reports[debt]={'scopeAndFourBoardCasesBytes':baseline[1],'sha256':baseline[0],'identical':True}
        for name in ('task0032/joint-chain-window.json','task0032/linked-transport.json','task0032/irq-cpu.json'):
            first,second=(json.loads(z.read(name))['boards'] for z in (old,new))
            assert set(first)==set(second)=={'RF1000','RF2000','RF2000v2','RF2000-X44'}
            if name.endswith('linked-transport.json'):
                for board in first:
                    f,s=first[board],second[board];assert f.keys()==s.keys()
                    assert [k for k in f if f[k]!=s[k]]==['disassembly_sha256']
                reports[name]={'onlyDifferentFieldsForEachBoard':['disassembly_sha256']}
            else:
                assert first==second;reports[name]={'wholeBoardObjectsEqual':True}
    a.output.write_text(json.dumps(reports,indent=2)+'\n')


if __name__=='__main__':main()
