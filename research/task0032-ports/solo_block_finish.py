"""Follow both sides of all N176 transitions from the local capture through M400."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
import solo_block_phase_check as phase
from solo_block_pair import GROUPS,ticks
from solo_block_gap_check import same_prefix
from solo_block_serial_check import check,controls,config
from solo_block_supply_check import audit
import solo_block_visibility as visibility
import solo_block_wait as wait

PIN='cdff2bd3856c64c4e429b923b1db926d3f5e98f129b8e05d10cb807285fdaa37'


def records(folder):
    digest=sha256()
    for batch,cases in GROUPS.items():
        dest=folder/batch
        paths={tag+str(i) for tag in cases for i in range(2)}
        assert {f.stem for f in dest.glob('*.json')}==paths|{'wait400'}
        for tag in cases:
            for i in range(2):
                key=tag+str(i)
                raw=(dest/(key+'.json')).read_bytes()
                digest.update(sha256(raw).digest())
                yield key,json.loads(raw)
    assert digest.hexdigest()==PIN


def matching(d,local):
    same_prefix(local,d)
    assert local['guards']==[r for r in d['guards'] if r[1]==176]
    assert local['pub']==[r for r in d['rateTrace']['pub'] if r[1]==176]
    assert local['rx']==d['rows']['25'][71+161*22:71+166*22]
    assert local['depths']==[r for r in d['depths'] if r[0]<=local['cut']][-100:]


def run(folder,gap,sites,timing):
    phase.prior(gap)
    partials={}
    for kind in phase.LEFT:
        partials.update(phase.verify(folder,kind,gap,sites))
    for batch in GROUPS:
        assert (folder/batch/'wait400.json').read_bytes()==(gap/'wait400.json').read_bytes()
    reports={}
    total=0
    for key,d in records(folder):
        tag,i=key[:-1],int(key[-1])
        local=partials.pop((tag,i))
        matching(d,local)
        delay=ticks(tag,i)
        assert delay==local['ms']*16000+local['shift']
        extra=(150,150,Fraction(delay,16000),150)
        info=check(d,5880,timing,extra)
        # Reconstruct the sampling windows and planner caps before using them
        # to rebuild each squared speed and the actual lead arguments.
        offers=audit(d,'reference')
        x,rows=visibility.construct(d)
        visibility.base.compare(d,x,rows)
        assert len(offers)==256 and not info['drains'] and not info['deep']
        result=phase.inspect(local,sites)
        assert result[0]==(info['speed'],info['lead'],info['goal'])
        assert offers[176][0]==result[5] and info['pending']==0
        assert bool(info['early'])==(result[7]>0)
        stopped=not result[6]
        assert info['cuts']==([176] if stopped else [])
        assert len(rows)==6393+int(stopped)
        assert info['reverse']==17+2*stopped and len(info['near'])==5+2*stopped
        assert (info['rx'],info['ack'],info['pwm'])==(948,950,668)
        assert info['free']==[0,0,490,6285]
        assert result[8]==x[4937]-x[4936]
        last=wait.longest(d)
        assert last['age']==info['longestLater']
        assert controls(d,5880,extra)==7 and wait.negatives(d,last)==6
        visibility.negatives(d,x,rows)
        total+=len(rows)
        reports[key]=info
        print(key,delay,result[8],info['reverse'],info['peak'],last['age'],last['hold'],
              last['dir'],last['step'],last['lines'],info['xTicks'],info['rx'],info['ack'],
              info['pwm'],info['busy'],info['free'],info['lastE'],flush=True)
    assert not partials and len(reports)==16 and total==102290
    assert {k for k,r in reports.items() if r['cuts']}=={'join1','joinA0'}
    assert min(r['peak'][0] for r in reports.values())==-3
    assert max(r['peak'][1] for r in reports.values())==3
    assert max(r['busy'] for r in reports.values())==5770
    assert min(r['lastE'] for r in reports.values())==17385
    print(total,'calls, 16 full prints, 400 full-trace changes rejected, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('Supply OBJDUMP original-build reference-gap phase-root booking.json')
    objdump,original,gap,folder,booking=map(Path,sys.argv[1:])
    _,sites,_,_,timing=config(objdump.resolve(),original.resolve(),'reference',booking.resolve())
    run(folder,gap,sites,timing)
