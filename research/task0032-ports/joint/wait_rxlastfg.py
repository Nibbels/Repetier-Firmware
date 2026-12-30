"""X44 #2995. Checked foreground costs N235 through N237."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlastcut as cut, wait_rxfullfg as common

PINS = {
    'FLOWFG':'9478ad242a383ae646a6dbfa9d6f369df08a8cedbf7101c703e73cb1736153d2',
    'LASTGRID':cut.INPUTS['LASTGRID'],
    'LASTCUT':'25a1a4da963f3f58d28786cb1d1fa21d999346b2950adadbf30d294b95309b67',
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
    print('WAIT_RXLASTFG',cut.p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
