"""X44 #2995. B32062 through the last clock before B32453."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfullgrid as common, wait_rxrungrid as old

base,t,v,lease,post,core = common.base,common.t,common.v,common.lease,common.post,common.core
PINS = {
    'RUNGRID':'08a993a33adaa385e1a8cfa611c661a3d25ea7a608a8419e0aab733cadde1d76',
    'RUNFG':'662cd8a58c2d3781782d328b6a6cc2361712051e4951d5289a359ee1e3992be6',
}
PACKET = 219
TIMES = (21314495,21406754,21493300,21582580,21678437,21796765,21909515,22028962,
         22107678,22209414,22312840,22395550,22484085,22579621,22666729,22745814)
block = common.Block(old,21185178,TIMES,PACKET,(32062,32160,32258,32288,32320,32448),
                     (408,488,330,485,485,494,671,927))
BEGIN,END,FIRST,LAST = block.begin,block.end,block.first,block.last
table,calendar,pairs = block.table,block.calendar,block.pairs
coverage,linked,windows,observed = block.coverage,block.linked,block.windows,block.observed
checked,extend = common.checked,common.extend


def run(*files):
    result = block.run(PINS,*files)
    assert result['ticks']==[(32062,21193434,414),(32258,21996250,336)]
    assert [r for r in result['adc'] if r[-1]>578]==[(32320,22250202,8709,580),(32448,22774490,8741,584)]
    assert result['ordinary']==[414,415]
    return result


if __name__=='__main__':
    print('WAIT_RXFLOWGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
