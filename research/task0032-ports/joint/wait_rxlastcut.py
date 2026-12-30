"""X44 #2995. Verified entries N235 through N237."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxflowcut as prior, wait_rxlastx as motion, wait_rxlastgrid as grid
from joint import wait_rxfullcut as common

p,date,turn = common.p,common.date,common.turn
INPUTS = {
    'FLOWCUT':'953616575d4371d7adf8ca998e7a0c289eca1c63a86f3d727fb0e02a1ce222b9',
    'LASTGRID':'b5c155b53d54c863c0613d61a56c897a6713356626ad201e015dbbeff758a7fb',
}
TICKS = (32453,)
TARGETS = (7659,7667)
DEPTHS = dict(minimum=39,last=39,removed=4,published=3,
              windows=[39,39,39])
FIRST = (22876310, 22956067, 23057735)
STEPS = (6713, 6735, 6765)
CUTS = (22875629, 22951641, 23054408)
HEADS = (22859835,)
PINS = {
    22859835:(0x36304,8687,'86186a039d207081e57447fd2d87659a403d977851a9d87abc59f9ccee82593f'),
    22875629:(0x344fa,8612,'a8bc1bc2a8c14b6295bf3bdf773a7f06b26ab399e9460c8acda9ab96d3dfbe78'),
    22951641:(0xd434,8623,'e3af6ef7e1beecdc7883fd016c5df428060f2cdeeddea3ab4ca310f32234eeb6'),
    23054408:(0x27942,8609,'20d7afafe2cb40233563f3e11b481fa7e95cff51494911f85ad6cbb7aae45ba5'),
}
# RX packet, completed X, next T1, B, O, commands, UCSR0B, occupancy.
CLOCKS = {
    22875629:(235,6713,22877499,22876890,22889114,223,0x98,39),
    22951641:(236,6735,22953101,22954714,22954650,223,0xb8,40),
    23054408:(237,6765,23056213,23057114,23069338,225,0xb8,40),
}
EXTRA = {
}

block = common.Block('LAST',prior,motion,grid,INPUTS,FIRST,STEPS,CUTS,HEADS,PINS,CLOCKS,TICKS,
                     TARGETS,22835574,(2,0),DEPTHS,-7,237,
                     (23035874,23035875,23038094,23036789,224),EXTRA,23146906)
chain = (*prior.chain,block)


def run(*files):
    return common.replay(chain,files)


if __name__=='__main__':
    print('WAIT_RXLASTCUT',p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
