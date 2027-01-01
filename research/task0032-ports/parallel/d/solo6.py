"""Combine independent new X44 graph runs. See solo6.md for prerequisites."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from parallel.d import floor15, solo6_fg, timer_floor, wrap_early, x_required

PINS=(x_required.PAIRS['3006'],
      '9d1114116ba41a693ad0e8670424874303225bb59ed1b9a50d045e83d1208c77',
      '0f94ab74b405093649ef4f583e8df4d245b8606ea36e402878314f650d7da75a',
      'f27c23f8a504f8f7fda23962d73c1b075934f56721bad0df8fa628ad37fafd88',
      '3d44e9115413b4836e6fdc9fbd087b28a78906a29662c10e629a2179dabe56c9')
DIGEST='052b888794b064a8cc593af331fa313b3b01013e167a131c534e5c8027f7a8b1'


def read(path,pin):
    data=Path(path).read_bytes()
    if sha256(data).hexdigest()!=pin:
        raise ValueError(f'wrong X44 data {path}')
    row=json.loads(data)
    if row['sha']!=solo6_fg.BUILD or not row['conditional'] or row['releaseProof']:
        raise ValueError('incompatible X44 report')
    return row


def load(path):
    return read(path,DIGEST)


def gaps(data):
    a=data['services']['compa']
    # The longest complete lease-valid path uses a positive interval
    # without an additional 254 chunk. Add the separate entry reserve.
    body=a['minimum']-8
    assert a['sample']==[101,175,119] and body==113
    assert max(a['tails'])==48
    assert max(a['maxima'].values())+2<=236
    assert max(v for k,v in a['maxima'].items() if k!='pulse')+2<=202
    return dict(samples=a['sample'],body=body)


def combine(data,fg,sites,irq,full):
    assert full['paths']==44 and full['peak']==dict(off=170,wait=161,step=236,turn=188)
    proof=fg['curves']+irq['curves']
    assert sha256(json.dumps(proof).encode()).hexdigest()==wrap_early.CURVES
    assert sites['wait']=='0xa46' and sites['pointers']==270 and sites['stubs']==177
    costs=gaps(data)
    assert (irq['coarse'],irq['base'],irq['tail'])==(1402,690,112)
    assert data['heater']['b']['maximum']==irq['coarse']
    one=dict(bound=irq['heavy'],ordinary=irq['ordinary'],releaseProof=False,
             bodies=[max(t for word,t in irq['paths'].items() if word.count('W')==n)
                     for n in range(3)])
    # Keep the no-extra-chunk, one-TOV3 and unrestricted bounds separate.
    bounds=timer_floor.compute(proof,one)
    def row(name):
        return [bounds[name][key]['bound'] for key in ('direct','prior','ack')]
    short=floor15.compute(proof,one,costs)
    long=wrap_early.compose(proof,data)['legalLongWaitFrom30']
    direct,prior,ack=row('once')
    return dict(sha=data['sha'],conditional=True,releaseProof=False,runHistory=False,
                proof=proof,ticks=16,ocr=max(direct,prior),prior=prior,ack=ack,
                ticks15=[short[k] for k in ('direct','prior','ack')],ticks18=row('original'),
                wide=long,**{k:irq[k] for k in ('heavy','ordinary','coarse','base','tail')})


def run(*paths):
    if not __debug__:
        raise ValueError('enable assertions')
    return combine(*(read(p,d) for p,d in zip(paths,PINS,strict=True)))


if __name__=='__main__':
    if len(sys.argv)!=6:
        raise SystemExit('3006.json foreground.json sites.json irq.json long.json')
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
