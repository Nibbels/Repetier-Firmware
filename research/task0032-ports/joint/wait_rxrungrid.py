"""X44 #2995. B31671 through the last clock before B32062."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfullgrid as common, wait_rxrisegrid as old

base,t,v,lease,post,core = common.base,common.t,common.v,common.lease,common.post,common.core
PINS = {
    'RISEGRID':'2e49020ea7a6be79a71736b1326d03a21b354c9c9485cda27b6ed8bacf80d13d',
    'RISEFG':'8801621a694451ecd26998c59ac92e0f49157853a91e6d19f6e6483d69658997',
}
PACKET = 203
TIMES = (19587755,19732115,19815038,19899793,20016780,20113494,20227254,20330810,
         20433309,20539789,20636203,20755916,20845775,20954078,21051183,21160435)
block = common.Block(old,19579546,TIMES,PACKET,(31671,31776,31867,31904,32000,32001),
                     (343,488,330,485,552,364,718,771))
BEGIN,END,FIRST,LAST = block.begin,block.end,block.first,block.last
table,calendar,pairs = block.table,block.calendar,block.pairs
coverage,linked,windows,observed = block.coverage,block.linked,block.windows,block.observed
checked,extend = common.checked,common.extend


def run(*files):
    result = block.run(PINS,*files)
    assert result['ticks']==[(31671,19591898,349),(31867,20394714,336)]
    assert [r for r in result['adc'] if r[-1]>578]==[(32000,20939482,8629,641)]
    assert result['ordinary']==[407,415]
    return result


if __name__=='__main__':
    print('WAIT_RXRUNGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
