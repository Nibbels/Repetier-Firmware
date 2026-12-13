"""Summarise the replay CSV. Optional local native-* folders add cost deltas."""
import json
from pathlib import Path
import sys
import pandas as pd
from policies import POLICIES


def signs(x):
    return '/'.join(str(int(v)) for v in ((x>0).sum(),(x==0).sum(),(x<0).sum()))


def report(rows):
    assert set(rows.variant)=={'wide','fine','endpoints','floor','backstop'}
    assert len(rows)==3732*5 and not rows.duplicated().any()
    for name,q in rows.groupby('variant'):
        assert len(q)==3732
        print(name,'increases/unchanged/decreases')
        print('speed', signs(q.speed), q.speed.max(), q.speed.min(),
              'spread',signs(q.spreadDelta),q.spreadDelta.max(),q.spreadDelta.min(),
              'admission changed',sum(q.admDiff>0))
        for k in ('empty','idle','rev','mid','tail','samples','short','q0','q1'):
            a,b=q[k+'Base'],q[k]
            print(k,a.sum(),b.sum(),signs(b-a))
        print('MAE',q.absErrBase.sum()/q.samplesBase.sum(),q.absErr.sum()/q.samples.sum())
        for k in ('vmax','rate','accel','brake','period','gap','path','X','Y','v0','v1'):
            print(k,*(round(q[k+suffix].agg(func),4) for suffix,func in
                      [('Plus','max'),('Minus','min'),('Up','max'),('Down','min')]))
        for profile,g in q[q.group.isin(('axis','diag'))].groupby('arrival'):
            print(profile,len(g),signs(g.speed),round(g.speed.max(),3),round(g.speed.min(),3),
                  signs(g.spreadDelta),round(g.spreadDelta.max(),3),g['empty'].sum(),
                  g.revBase.sum(),g.rev.sum(),g.midBase.sum(),g.mid.sum(),
                  round(g.absErrBase.sum()/g.samplesBase.sum(),3),round(g.absErr.sum()/g.samples.sum(),3))
        print('prefix',q[q.group=='prefix'].spread.tolist())
        print('matched arrivals',signs(q[q.admDiff==0].spreadDelta))
        print('excluding shallow',q[q.group!='shallow'].speed.agg(['min','max']).to_dict())
        for k in ('speed','spreadDelta','mid','rev'):
            s=q[k] if k in ('speed','spreadDelta') else q[k]-q[k+'Base']
            print(k,q.loc[[s.idxmin(),s.idxmax()],['group','arrival','shape','interval','pause',
                  'L','offset','initial','speed','spreadDelta','rev','mid','revBase','midBase']].to_string(index=False))


def native(root):
    for p in POLICIES:
        s=json.loads((root/('native-'+p)/'summary.json').read_text())
        assert not s['failures'] and len(s['targets'])==4
        for board,t in s['targets'].items():
            gap=t['recovery_verification']['padding_bytes']
            flash=t['flash_bytes']
            assert gap>=256 and flash+256<=253952
            print(p,board,flash,gap,flash-gap,253952-256-flash,t['global_sram_bytes'])


if __name__=='__main__':
    report(pd.read_csv(sys.argv[1]))
    if len(sys.argv)>2:
        native(Path(sys.argv[2]))
