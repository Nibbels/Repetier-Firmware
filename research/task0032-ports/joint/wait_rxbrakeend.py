"""X44 #2995. N56 with an ADC publication and N57 before the N15/N16 transition."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbrakehot as hot

t,p,s = hot.gap.t,hot.p,hot.s
PINS = {
    'BRAKEHOT':'7a004363e5a3926559aaf517c41bf34f56ba4d29bfc03551717ef6e0993d85ba',
    'BRAKETIMER':hot.PINS['BRAKETIMER'],
    'BRAKECUT':'4024e0cbf36091ca68f6582343938f06faa9c503ad6f1c17472975d31485a644',
    'BRAKEGRID':hot.PINS['BRAKEGRID'],
    'BRAKELATE':hot.PINS['BRAKELATE'],
}
FIRST = (4289587,4351346)


def apply(first,off,through,clock,prices):
    result = hot.packet(first,off,through,clock,prices)
    result['margin'] = through+1-result['last']-p.TAIL
    assert result['margin']>0
    return result


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    earlier,clock,after,grid,late = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert earlier['observed']==[902,4236159,FIRST[0]]
    assert after['prior']==t.PINS['LATERCUTS'] and after['foreground']==p.PINS['CRUISEFG']
    assert after['off'] and after['exitRate']==clock['exitRate']==987
    assert after['steps']==1263 and after['remaining']==139
    assert after['through']+1==grid['ticks'][1][1]==after['nextFeature']
    at = after['cut']['at']
    assert earlier['off']<at<clock['through'] and at+p.TAIL<earlier['first'][1]
    assert late['motion']==t.late.trajectory()
    flags = t.floor(at,after['steps'],1402,clock['lag'])
    through = min(flags-1,after['through'])
    assert flags==4367800 and clock['through']<through
    prices = p.base.costs([late['paths'][k] for k in ('long','short')],after['curve'])
    assert prices==[555,557,558,734,791]
    adc,plain = [apply(first,at,through,clock['service'],prices) for first in FIRST]
    assert list(adc['pair'])==grid['adc'][5]==[27936,4293338,7613,578]
    assert plain['margin']==1095
    observed = hot.packets(traces,56,FIRST)
    assert observed==[946,4364786,4409339]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                observed=observed,earliestX1402=flags,through=through,
                prices=prices,n56=adc,n57=plain)


if __name__=='__main__':
    print('WAIT_RXBRAKEEND',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
