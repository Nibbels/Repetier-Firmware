"""Compare two complete outputs from low-fill or junction-flow.

Pass host, startup or burst and two directories of GROUP.jsonl from task0032-low-fill.py,
or wire and two directories of BOARD-MODE from task0032-junction-flow.py.
No blending of tie orders. Aggregate once per case using complete first.
"""
from pathlib import Path
from statistics import mean
import json
import runpy
import sys

LOW = runpy.run_path(str(Path(__file__).with_name('task0032-low-fill.py')))
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
MODES = ('v2-100','v2-20k','v2-75')


def host(before, after, sizes=LOW['SIZES']):
    groups = {'all': []}
    for group, size in sizes.items():
        def read(root):
            return [json.loads(line) for line in (root/(group+'.jsonl')).read_text().splitlines()]
        a,b = read(before),read(after)
        cases = list(LOW['cases'](group))
        assert len(a)==len(b)==len(cases)==size
        for case,(key,x),(new_key,y) in zip(cases,a,b):
            assert list(case)==key==new_key
            assert len(x)==len(y)==(26 if group=='jump' else 20)
            assert x[14:16]==y[14:16]
            assert all(v[15]==v[16]-v[17] and 0<v[18]<=v[19] for v in (x,y))
            name = 'basic' if group=='basic' and key[0]!='pause' else key[0]
            groups.setdefault(name,[]).append((key,x,y))
            groups['all'].append((key,x,y))
        if group=='jump':
            for data in a,b:
                rates = [r for key,v in data for r in v[20:]]
                print('jump',len(rates),'minimum',min(rates),'under 448',sum(r<448 for r in rates))
    for label,rows in groups.items():
        print(label,len(rows))
        for field,j in [('drains',11),('zeros',10),('reverse',17),('motion cycles',18)]:
            x,y = (sum(r[i][j] for r in rows) for i in (1,2))
            print(field,x,y,'increases',sum(v[j]>u[j] for _,u,v in rows),
                  'percent',round(100*(y/x-1),3) if x else None)
            if label=='all':
                print('max increase',max((v[j]-u[j],k,u[j],v[j]) for k,u,v in rows))
        print('max ratio',max((v[18]/u[18],k,u[18],v[18]) for k,u,v in rows))


def traces(path):
    selected,identities = {},set()
    for board in BOARDS:
        elfs = set()
        for mode in MODES:
            name = board+'-'+mode
            rows = [json.loads(s[9:]) for s in (path/name).read_text().splitlines()
                    if s.startswith('JUNCTION ')]
            assert len(rows) in (1,2)
            if len(rows)==2:
                assert [r['work']['txOrder']['order'] for r in rows]==[
                    'complete-before-store','store-before-complete']
                print('tie',path,name,'unequal sections',[k for k in rows[0] if rows[0][k]!=rows[1][k]])
                assert rows[0]['segments']==rows[1]['segments']
            else:
                assert not rows[0]['work']['txOrder']
            for record in rows:
                identities.add((record['sha'],record['zip']))
                elfs.add(record['elf'])
                w,c,m = record['wire'],record['work'],record['motion'][1]
                assert w['board']==board and c['mode']==mode and w['bytes']==5632
                assert not w['earlyEmpty'] and w['fifoSlack']>0 and w['ringUpper']<=127
                assert len(record['segments'])==256 and m['window']=='N17-269'
                assert c['balance']['net']==m['E_net_all'] and m['ACKs_all']==256
                assert not any(v['above_vmax'] or v['earlier_than_armed'] or v['empty_before_tail']
                               for v in record['motion'])
                print(name,c['g1LessWait'],c['exclusiveG1']['lookahead'],c['elapsed'],
                      *(round(m[k],4) for k in ('X_mm_s','min8_mm_s','cv8_pct','gap_cv_pct',
                                              'p99_us','max_us','E_back_all','E_net_all')),w['fifoSlack'])
            selected[name] = rows[0]
        assert len(elfs)==1
    assert len(identities)==1
    print(path,identities.pop())
    for k,fn in [('bytes',sum),('udr',max),('fifoSlack',min),('ringUpper',max),('ackEnd',max),
                 ('nestedRx',sum),('pwm',max),('ovf',max),('icl',max),('queueMax',min)]:
        print(k,fn(r['wire'][k] for r in selected.values()))
    for k,fn in [('blockedCalls',sum),('maxBlocked',max),('maxAckGap',max)]:
        waits = [r['wire']['waits'][k] for r in selected.values() if r['wire']['waits']]
        print(k,fn(waits or [0]))
    for k,fn in [('low',min),('high',max),('peakLead',max),('sameSignAtLeastTwoCycles',max),
                 ('sameSignExactlyOneCycles',max)]:
        print(k,fn(r['work']['balance'][k] for r in selected.values()))
    return selected


def wire(before, after):
    a,b = traces(before),traces(after)
    for name in b:
        assert a[name]['work']['wire']==b[name]['work']['wire']
        assert a[name]['motion'][1]['E_net_all']==b[name]['motion'][1]['E_net_all']
        assert [s[:3] for s in a[name]['segments']]==[s[:3] for s in b[name]['segments']]
    for key in ('X_mm_s','min8_mm_s','cv8_pct','gap_cv_pct','p99_us','max_us','E_back_all',
                'g1LessWait','lookahead','elapsed'):
        def value(r):
            m,c = r['motion'][1],r['work']
            return m.get(key,c.get(key,c['exclusiveG1'].get(key)))
        x,y = ([value(t[name]) for name in b] for t in (a,b))
        ratios = [100*(v/u-1) for u,v in zip(x,y) if u]
        print(key,round(mean(x),4),round(mean(y),4),'smaller',sum(v<u for u,v in zip(x,y)),
              'percent',round(100*(sum(y)/sum(x)-1),4) if sum(x) else None,
              'range',round(min(ratios),4) if ratios else None,round(max(ratios),4) if ratios else None)


def startup(before, after):
    host(before,after,{'startup':LOW['UNPRIMED']['startup']})


def burst(before, after):
    host(before,after,{'burst':LOW['UNPRIMED']['burst']})


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Pass host, startup, burst or wire, then before and after directories')
    {'host':host,'startup':startup,'burst':burst,'wire':wire}[sys.argv[1]](Path(sys.argv[2]),Path(sys.argv[3]))
