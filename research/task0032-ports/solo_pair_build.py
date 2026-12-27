"""Combine previously measured changes on local X44 builds only."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_cruise_build as phase

KINDS={'early':(1,'prefix'),'pair':(2,'plain'),'pairlead':(2,'prefix')}


def generate(src,tree,group,kind):
    count,schedule=KINDS[kind]
    assert count==group
    def insert(root,dest,size,mode):
        assert size==1 and mode=='plain'
        phase.original(root,dest,count,schedule)
    with patch.object(phase.paired.xy,'original',insert):
        phase.generate(src,tree,1,'triple')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in KINDS:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir early|pair|pairlead')
    kind=sys.argv[4]
    with patch.object(phase.base,'generate',generate):
        phase.base.build(*(Path(x).resolve() for x in sys.argv[1:4]),KINDS[kind][0],kind)
