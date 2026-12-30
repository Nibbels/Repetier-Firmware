"""X44 #2995. Checked foreground costs N219 through N234."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxflowcut as cut, wait_rxfullfg as common

PINS = {
    'RUNFG':'662cd8a58c2d3781782d328b6a6cc2361712051e4951d5289a359ee1e3992be6',
    'FLOWGRID':cut.INPUTS['FLOWGRID'],
    'FLOWCUT':'953616575d4371d7adf8ca998e7a0c289eca1c63a86f3d727fb0e02a1ce222b9',
}
AT,END = cut.HEADS[0],cut.grid.END
INTERVALS = common.intervals(cut.block)


def window(start,stop):
    return common.window(start,stop,cut.block)


def curve(row):
    return common.curve(row,cut.block)


def run(*files):
    return common.check(cut.block,PINS,files)


if __name__=='__main__':
    print('WAIT_RXFLOWFG',cut.p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
