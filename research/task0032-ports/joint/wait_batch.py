"""X44. Verify the Z transitions, heater entry, and the sender before and after G1."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import solo_auto_cache as checkout
from joint import wait_grant_pair as pair, zqueue_sense as sense

PINS = dict(
    overlap_rx='10bccca13be6d6c887d31fcd1bf14e96ab8231fd5807302d88a275d1a7ea6f7a',
    column='458d82a707d691dd276d8b4d8baf814ac2ac78de9b642c01dd2937856b2065c1',
    targetflow='39b9b4ed7bead9bf7dbec1e504c836b450a8d4f477d8b33b67f66f96f44b8f1d',
    stall='9812695c6cd3025e0a301b89681936f61cdcc393894a32225f83547a08d44397',
    powered='5793a9703aef0bdbe1b64415ea7d45da282881a1f6156c4fb10ecb467e2fa371',
    ackgap='878ae4270294728b8f3005386de7a7ef44e7a0be7d8380bb74b548b07528c428',
    oldpwm='6c201db8fae7785e9eefc43f57d9691d9191df67cd98cfc9e27cdd78223391c7',
    directrx='98f8de34749598fb636b7cde309238775efbc2560d44c8c33e32a2a9dab8a8bd',
    preheat='9c60c548039368534ebf9a59f16795ee13f29519e769702fc6007b41a7cd879b',
    firstpump='3a9d18b9c48ad84b05ced7d23840a1d8caa01c52ca863d49392c87a620c7bf09',
    xdrain='7a701aef6fbbddb672fbe925e01fe30a72fa49e313a580aa62d9fd4645902406')
FLAGS = dict(conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


def read(name,raw):
    if name not in PINS or sha256(raw).hexdigest()!=PINS[name]:
        raise ValueError(f'Unrecognized report or SHA-256 for {name}')
    row = json.loads(raw)
    assert row['builds']==list(pair.ORDER) and all(row[k] is v for k,v in FLAGS.items())
    if name in ('overlap_rx','targetflow','preheat'):
        assert row['source']==sense.DIGEST
    return row


def args(name,source,observer,images):
    if name not in PINS or len(images)!=4:
        raise ValueError('Need a known check and four images')
    extra = [observer] if name in ('oldpwm','xdrain') else []
    return [HERE/f'wait_{name}.py',source,*extra,*images]


def collect(name,command,folder,*,fresh=False):
    """Only reuse reviewed bytes. An interrupted or concurrent writer cannot replace a report."""
    path = folder/(name+'.json') if folder else None
    cached = path and path.is_file()
    if cached:
        previous = read(name,path.read_bytes())
        if not fresh:
            print('verified',name,file=sys.stderr,flush=True)
            return previous
    print('running',name,file=sys.stderr,flush=True)
    raw = subprocess.check_output([sys.executable,'-B',*command])
    data = read(name,raw)
    if path and not cached:
        with NamedTemporaryFile(dir=folder) as pending:
            pending.write(raw)
            pending.flush()
            try:
                path.hardlink_to(pending.name)
            except FileExistsError:
                read(name,path.read_bytes())
    return data


def sender(rows):
    first,gap,direct = [rows[name]['perImage'] for name in ('firstpump','ackgap','directrx')]
    assert first['splits']==gap['partitions']==direct['partitions']==2**21
    assert gap['chunks']==direct['chunks']==363 and gap['budgetHash']==direct['priorPrices']
    assert first['profiles']==gap['profiles'] and first['required']==gap['lines']['16']['writes']
    assert set(gap['lines'])==set(direct['lines'])==set(map(str,range(16,22)))
    for n,line in direct['lines'].items():
        assert line['old']==gap['lines'][n]['writes'][1]
        assert line['regular'][0]==7
    drain = rows['firstpump']['drain']
    assert rows['firstpump']['route']['wait']-drain['work']==drain['margin']==8545
    assert len({rows[k]['graphAddresses'] for k in ('oldpwm','firstpump','directrx')})==1
    old = rows['oldpwm']['bounds']
    bed = rows['stall']['bounds']['lf']['dualBed']
    assert bed['five']['margin']==rows['oldpwm']['perImage']['withB']==-293
    assert bed['fiveNoCarryB']['margin']==old['lfMargin']==132
    assert old['cut']-old['latest']==old['margin']==132
    return dict(preN15Margin=drain['margin'],partitionsPerPacket=first['splits'],
                regularWritesOrEmpty=7,oldPwmMargin=old['margin'],lf16Margin=old['lfMargin'])


def transitions(rows):
    flow = rows['targetflow']
    rx = rows['overlap_rx']['perImage']
    ages = {}
    for key,case in flow['perImage'].items():
        row, = [r for r in rx['rows'] if r['history']==key and r['long'] and not r['left']]
        assert case['late']['exit']==case['pending']['exit']
        assert row['latest']==case['late']['exit']['origin']
        ages[key] = case['late']['exit']['age17']
    proof = flow['proof']
    assert set(ages)==set(proof['quiet'])=={'five','four','one'}
    assert min(proof['quiet'].values())-proof['limit']==proof['margin']==479297
    missing = min(r['missing'][0] for r in rx['rows'])
    assert missing==48 and rx['charged'][1]-rx['charged'][0]==rows['column']['perImage']['tx']
    return dict(lateAges=ages,twoUpdatesMargin=proof['margin'],minimumRxShortfall=missing)


def heating(rows):
    col = rows['column']['perImage']
    pre = rows['preheat']['perImage']
    active = rows['powered']['perImage']
    assert not rows['powered']['simultaneousOrderProved']
    assert col['spans']==[p[0] for p in rows['ackgap']['perImage']['profiles'][::2]]
    grants = col['grantEntries']
    assert len(grants)==9
    for name,row in grants.items():
        required = 14 if name.startswith('bed-') else 7
        assert min(row[mode]['offThrough'] for mode in ('mixed','wait'))>=required
    assert len(pre['samples'])==12
    for sample in pre['samples']:
        start,cli = sample['start'],sample['cli']
        target = 'dual-first' if sample['dual'] else 'solo-first'
        assert cli[0]-start[0]==col['rows'][target]['own']+col['tx']*(cli[1]-start[1])
        left = (2 if sample['dual'] else 3) if sample['age']==2000 else 0
        assert cli[2]-cli[1]==left
    # A size comparison only. The samples do not replay this many X steps.
    assert rows['xdrain']['pwmAddresses']==rows['oldpwm']['pwmAddresses']
    x = rows['xdrain']['proof']
    heads = {sample['start'][2] for sample in pre['samples']}
    assert max(heads)-min(heads)==x['ringLimit']==18
    assert x['afterArm']==x['afterByte']==x['afterSpanThrough11']==20
    assert x['afterSpanThrough18']==27
    assert min(r['bounds'][0]['through'] for r in pre['rows'].values())==25
    assert pre['wall14']>max(pre['host'])
    assert sum(active['main']['groups'].values())==active['main']['cases']
    assert active['control']['fifthStartObserved']
    return dict(plannerCases=sum(r['cases'] for r in pre['rows'].values()),
                plannerWallIfStillActive14=pre['wall14'],hostEnds=pre['host'],
                xAfterArm=x['afterArm'],xAfterFullSpan=x['afterSpanThrough18'],
                idleCases=active['main']['cases'],priorControls=active['control']['cases'])


def join(rows):
    assert set(rows)==set(PINS)
    return dict(builds=list(pair.ORDER),source=sense.DIGEST,reports=PINS,
                sender=sender(rows),transitions=transitions(rows),heating=heating(rows),
                unconditionalPairReduction=0,combinedJob=False,**FLAGS)


def bind(source,observer,images):
    pair.bind(images)
    sense.sources(source)
    return checkout.inputs(source,observer,images[0])


def run(source,observer,images,cache=None,*,fresh=False):
    if not __debug__ or len(images)!=4:
        raise ValueError('Active assertions and four images required')
    source,observer,*images = [Path(p).resolve() for p in (source,observer,*images)]
    before = bind(source,observer,images)
    folder = Path(cache).resolve() if cache else None
    if folder:
        folder.mkdir(parents=True,exist_ok=True)
    rows = {k:collect(k,args(k,source,observer,images),folder,fresh=fresh) for k in PINS}
    assert bind(source,observer,images)==before
    return join(rows)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('observer')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--cache',help='Reuse byte-exact reports outside the repository')
    parser.add_argument('--fresh',action='store_true',help='Recompute all checks including verified reports')
    a = parser.parse_args()
    print(json.dumps(run(a.source,a.observer,a.images,a.cache,fresh=a.fresh),sort_keys=True))
