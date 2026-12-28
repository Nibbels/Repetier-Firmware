"""X44 host comparison of staged and steady-run bonuses. CHECKOUT_1b16d032 ZIP_2995."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from unittest.mock import patch
from solo_rise_control import solo, reserve, standard, extended, FEEDS, summarize


OLD='        if (queued>=MoveQueue::capacity-8) limit+=limit/8;'
TIERS='        if (queued>=MoveQueue::capacity-8) limit+=queued>=MoveQueue::capacity-2 ? limit/8 : limit/16;'
STEADY='        if (queued>=MoveQueue::capacity-8) limit+=stable>=MoveQueue::capacity && limit>=128 ? limit/16 : limit/8;'
CADENCE=STEADY.replace('limit>=128 ?', 'limit>=128 && limit<=n*200U ?')
FIELD='    uint8_t axis, count;'
LEARN='    const uint32_t age=now-supply.windowStart;'
EXTRA="""
    if (!supply.active(motor,age) || n+1<supply.last || n>supply.last+1U)
        supply.stable=1;
    else if (supply.stable<MoveQueue::capacity)
        ++supply.stable;
    supply.last=uint8_t(n);"""


def edit(text,policy):
    replace=solo.study.replace
    if policy=='tiers':
        return replace(text,OLD,TIERS)
    if policy in ('stable','cadence'):
        text=replace(text,FIELD,FIELD+'\n    uint8_t last, stable;')
        text=replace(text,LEARN,LEARN+EXTRA)
        return replace(text,OLD,STEADY if policy=='stable' else CADENCE)
    assert policy=='reference'
    return text


def variant(text,policy):
    return standard(edit(text,policy),'reference')


def score(cases,ref,trial):
    return tuple((sum(trial[k][j]>ref[k][j] for k in cases),
                  sum(trial[k][j]<ref[k][j] for k in cases)) for j in range(3,8))


def verify_group(label,policy,cases,ref,trial):
    same=(0,0)
    unchanged=(same,)*5
    expected={
        'plain':((0,2),same,same,same,(2 if policy=='cadence' else 4,0)),
        'cadence/alternating':unchanged,
        'cadence/blocks':unchanged,
        'cadence/short':unchanged,
        'tiers/alternating':(same,same,same,same,(52,0)),
        'tiers/blocks':((2,12),(0,10),(0,8),(0,39),(18,34)),
        'tiers/short':(same,same,same,(0,52),(4,48)),
        'stable/alternating':unchanged,
        'stable/blocks':unchanged,
        'stable/short':((0,52),same,same,(0,52),(0,52))}
    key='plain' if label=='plain' else policy+'/'+label
    assert score(cases,ref,trial)==expected[key]
    if label=='plain':
        assert len(cases)==2440 and sum(ref[k]!=trial[k] for k in cases)==(2 if policy=='cadence' else 4)
    else:
        assert len(cases)==52
    if label=='blocks':
        k=cases[0]
        assert k[-1]==5880
        assert ref[k][1:]==(6392,734,30,1,5,385527,21998961)
        if policy=='tiers':
            assert trial[k][1:]==(6392,734,29,1,4,304527,22009938)
            assert [c[-1] for c in cases if trial[c][3]>ref[c][3]]==[6060,6120]


def run(root,archive,policies,full):
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    import mixed_refill as replay
    original=replay.timed_path

    def timed(*args):
        *case,f=args
        words=original(*case).split()
        assert len(words)==1289 and words[13::5]==['6000']*256
        words[13::5]=[str(f)]*256
        return ' '.join(words)+'\n'

    extra=extended()
    mixed=tuple(((*k,f),caps) for k,caps in solo.MIXED for f in FEEDS)
    with patch.object(reserve,'variant',variant),patch.object(replay,'timed_path',timed), \
         patch.object(solo,'MIXED',mixed),patch.object(reserve,'GRID',reserve.GRID+extra):
        for policy in ('reference',*policies):
            with redirect_stdout(StringIO()):
                record=reserve.run(root,policy,True,full)
            if policy=='reference':
                ref=record
                print('HOST',len(ref),flush=True)
                continue
            assert list(ref)==list(record)
            assert all(ref[k][:3]==record[k][:3] for k in ref)
            print('TRIAL',policy,flush=True)
            plain=[k for k in record if not isinstance(k[0],str)]
            if full:
                verify_group('plain',policy,plain,ref,record)
            summarize('plain',plain,ref,record)
            for k,_ in mixed[::len(FEEDS)]:
                cases=[(*k[:-1],f) for f in FEEDS]
                verify_group(k[0],policy,cases,ref,record)
                summarize(k[0],cases,ref,record)
                print('F5880',k[0],ref[k][1:],record[k][1:])
                print('extra reverse',k[0],[c[-1] for c in cases if record[c][3]>ref[c][3]])
                print('extra stops',k[0],[c[-1] for c in cases if record[c][5]>ref[c][5]],flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]),('tiers','stable','cadence'),True)
    print('HOST_DONE releaseProof=False')
