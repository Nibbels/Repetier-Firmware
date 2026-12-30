"""X44 #2995. Joint deadlines through N175, including the pending B30694 feature bit."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxtailspan as prior, wait_rxnexttailfg as fg

x=fg.cut.motion
PINS={
    'TAILSPAN':'48e1f929ef5ad2f2984931c9cda3ff158afe8bac6d542ecf77cd42fed6eb17ba',
    'NEXTTAILCUT':'9a43da3bf57b04c74c435afc4e004d8cc4629ea1f01530ab8888711774b6e29c',
    'NEXTTAILX':'ee72c9564d39a883c1f15cdce0ec5f10a37325b2a0ab62b5399c82560917095a',
    'NEXTTAILGRID':'89f9b47d7baeae009bbf99707d9f1352263cf8f5e75e8aea6f265e2dbfe23d01',
    'NEXTTAILFG':'5900228235aeb6fe13f56b9506945c12e0b15b1a582d3fc0749d832c4e7ab1dd',
    'BRAKETX':prior.PINS['BRAKETX'],
}
PAIRS={160:(30536,8263,270),171:(30768,8321,270),173:(30836,8338,270),175:(30888,8351,276)}


def run(traces,*inputs):
    reports=prior.load(PINS,inputs)
    state=reports[1]
    head=state['dispatchers'][0]
    assert [fg.curve(row,head) for row in state['cuts']]==reports[4]['curves']
    proof=prior.height.check(172,state,x,inputs[len(PINS):])
    return prior.batch(traces,reports,x,fg,PAIRS,[3168,14752500,14836617],16497559,proof)


if __name__=='__main__':
    print('WAIT_RXNEXTTAILSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
