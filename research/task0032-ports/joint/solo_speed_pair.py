"""Measure the unchanged 80 mm X+E reference with each official X44 executable.
Supply arduino|native, 35798809, #2992, boot HEX, avr-objdump, #3000, #1436,
and a separate fresh output path for each build. PyPy 3.11+, Linux.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_native_contours as contours
from solo_group_long import Long

pair=contours.pair
route=contours.route


def run(kind,source,previous,loader,objdump,arduino,native,out):
    assert kind in ('arduino','native') and not out.exists()
    gates=contours.verified_gates(loader,objdump,arduino,native)
    factory,archive,index=partial(contours.image,gates),native,1
    if kind=='arduino':
        factory=partial(pair.pair.image,gates=gates,native=False)
        archive,index=arduino,0
    with patch.object(pair.pair,'BUILD',contours.BUILD), \
            patch.multiple(pair.pair.reference,**contours.IMAGES[0]), \
            patch.object(route.base,'image',factory), \
            patch.object(route.start,'synthetic',partial(route.start.synthetic,with_bed_pid=True)):
        route.simulate(source,previous,loader,objdump,archive,'mesh',out,
                       contours.IMAGES[index]['PINS'],0x3b2ec,partial(Long,case='wet'))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit(__doc__)
    run(sys.argv[1],*(Path(p).resolve() for p in sys.argv[2:]))
