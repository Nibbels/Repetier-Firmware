"""X44 #2995. Checked foreground costs N203 through N218."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxruncut as cut, wait_rxfullfg as common

PINS = {
    'RISEFG':'8801621a694451ecd26998c59ac92e0f49157853a91e6d19f6e6483d69658997',
    'RUNGRID':cut.INPUTS['RUNGRID'],
    'RUNCUT':'c015d220b495d614c8f551134d8929a100636da9ae1b0bda49e72db3c9d9e76e',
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
    print('WAIT_RXRUNFG',cut.p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
