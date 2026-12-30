"""X44 #2995. Checked foreground costs N188 through N202."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrisecut as cut, wait_rxfullfg as common

PINS = {
    'FULLFG':'cdb260c911821c7f02ce4688c878855d3fd14250defba0d5191935bd0696eaa5',
    'RISEGRID':cut.INPUTS['RISEGRID'],
    'RISECUT':'e3f71d374514eca5c7018b9469b6fe75dd4e9714699f55f4cdad82e273a39617',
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
    print('WAIT_RXRISEFG',cut.p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
