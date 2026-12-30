"""X44 #2995. B31280 through the last clock before B31671."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfullgrid as common

old = common
base,t,v,lease,post,core = common.base,common.t,common.v,common.lease,common.post,common.core
PINS = {
    'FULLGRID':'0be51e6ff709bbd12bc0c6793f5aced77e5010dcc3bfd8e15f12837ab51712dd',
    'FULLFG':'cdb260c911821c7f02ce4688c878855d3fd14250defba0d5191935bd0696eaa5',
}
PACKET = 188
TIMES = (17986252,18114434,18200645,18297185,18414213,18514533,18620680,18739178,
         18840509,18969977,19052964,19159358,19263706,19375161,19487347)
block = common.Block(old,17973914,TIMES,PACKET,(31279,31280,31476,31488,31520,31648),
                     (333,274,261,488,485,485,671,738))
BEGIN,END,FIRST,LAST = block.begin,block.end,block.first,block.last
table,calendar,pairs = block.table,block.calendar,block.pairs
coverage,linked,windows,observed = block.coverage,block.linked,block.windows,block.observed
checked,extend = common.checked,common.extend


def run(*files):
    result = block.run(PINS,*files)
    assert result['ticks']==[(31280,17990362,280),(31476,18793178,267)]
    assert [r for r in result['adc'] if r[-1]>578]==[]
    assert result['ordinary']==[407,418]
    return result


if __name__=='__main__':
    print('WAIT_RXRISEGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
