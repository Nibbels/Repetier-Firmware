"""X44 #2995. Combine the two ASCII receive proofs with the physical Z cut."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpair as pair, wait_rxreview as review, wait_rxphase as phase

PINS = {
    'start':review.PINS['start'],
    'pair':'c7f1401d20ff469bb2a66486f48bc21da698cce215b85969b286d2165e1594bc',
    'phase':'9779eab8b8f7162bfdc41c614c739a7123039b108973c42de0fdbcc6720c85d8',
    'enqueue':'4c54ad126095265d3d12795ab613251eb3c225fc4dd051e56fce797195049cac',
    'planner':'146396574a51ed082693312b5b0603551c7d1cae4a41eb5604646605a738034c',
    'sum':'6af111310ba632afc6b01c7852c4eed7497442c7139a18e528e13628e0c45958',
    'flank':'398350e29845aa1e6c0eecc7d5fb2379971925bdf35b0f148c861fe8c5739567',
    'frame':'fb1e6014701a41db2bb8cac72f2b3924ba134da7afa0b05d3153f07f6e636ac9',
    'tx':'0c72de63e60f795e13f869aa6874a59283f57062d3c9450f8a929aaa1a9ffa1b',
    'txseed':'b07653ba05a2fa73b2d743c81a00aa21d555c12ffd93478d3d8a90b3db82943a',
    'pins':'c46e0ab2c0fe425bd195a304b8a1b271aeba8008cbec8a484defae786e60e3a4',
    'sample':'96f6fd2dabdd2821de259f1e348f08c01d1ddfc3902bee443fdd9ee07d073d64',
    'cut':'2735a38b8c44a5966eb6c7d60b5c66c2d56c0066470b463e6e0150116155af4a',
    'handoff':'b0b4f92e1bc1b4e61d37c0b9becb8b174de1293a8d5c3204f7e03fc41a5722bc',
}


def accept(key,data):
    if key not in PINS or type(data) is not bytes:
        raise ValueError('Unknown report')
    stem = {'planner':'enqueue','txseed':'tx','cut':'sample'}.get(key,key)
    label = ('WAIT_RX'+stem.upper()+' ').encode()
    lines = [line for line in data.splitlines(keepends=True) if line.startswith(label)]
    if len(lines)!=1 or sha256(lines[0]).hexdigest()!=PINS[key]:
        raise ValueError('Missing, duplicate or changed '+key+' report')
    return json.loads(lines[0][len(label):])


def middle(paths,cut,enabled,fg):
    """Bound byte 57 from the split flag. UDRIE0 on an empty ring costs 61."""
    if cut!=62 or enabled!=24 or tuple(fg[:3])!=(208,210,212):
        raise ValueError('Unexpected cut or foreground')
    old = [paths['resume-'+k] for k in ('denied','pulse')]
    own = max(path['reti'] for path in old)
    last = max(path['slots'][-1][1] for path in old)
    assert (own,last)==(1119,640)
    at = 56*pair.t.STEP
    assert phase.F12==34861 and at==35840 and phase.PLAIN>at
    # The unprocessed byte 56 and an empty-ring TX can each enter once.
    prefix = phase.F12+cut+pair.t.RX
    assert prefix+last<at
    reti = prefix+own
    assert reti==36124<36177
    assert pair.t.carry.flags(56,1,True)==[(337,80),(401,517)]
    assert pair.publish.QUIET[8]==493 and pair.t.READ==33
    # After RETI, allow both higher-priority services and a fresh idle.
    fresh = max(paths[k]['slots'][2][1] for k in paths if k.startswith('idle-'))
    assert fresh<=172
    age = reti+fg[2]+172+80+pair.publish.QUIET[8]+pair.t.READ-at
    assert age==1274<=pair.t.LIMIT
    return dict(lastSlot=prefix+last,reti=reti,age=age)


def publication(flank,check,prices):
    # Every shared or carried case paid one complete B25472. Do not
    # subtract from the other two cases (no service needed or both done).
    if prices!=[489,493]:
        raise ValueError('Changed ADC publication')
    save = prices[1]-prices[0]
    shared = max(flank['shared'].values())-save
    later = flank['at58']
    high = max(max(later[case].values()) for case in ('overflow','publication'))
    return {56:max(shared,flank['at56']),57:max(shared,check['age']-save),
            58:max(shared,later['done'],high-save)}


def summarize(rows):
    if set(rows)!=set(PINS):
        raise ValueError('Incomplete ASCII evidence')
    for key,row in rows.items():
        if key in ('planner','txseed','cut'):
            continue
        if row.get('conditional') is not True or row.get('releaseProof') is not False:
            raise ValueError('Changed scope')
        if key!='start' and row.get('build')!=2995:
            raise ValueError('Mixed build')
    start,old,z,q,seed,adc,flank,frame,tx,entry,pins,sample,cut,handoff = (rows[k] for k in PINS)
    assert start['runs']==4 and start['bounds']['udr']==[1210,1047,1047,577]
    assert old['first']==[56,57,58,63,64] and old['second']==[]
    assert old['prior']==pair.before_idle() and old['pair']['maxAgeThree']==1254
    assert phase.start(z['prefix'])==z['age']==40153
    assert z['split']['flags']==[34861,36000] and z['split']['raisedBy']<34861
    assert z['continuations']['noSplitBefore'][0]>q['through']==phase.END==41599
    assert seed['memory']==q['memory']==phase.stop.PIN and seed['at']==phase.shift.MARK
    assert seed['plannerBytes']==q['plannerBytes']==196 and seed['jog']==255
    assert q['positions']==64 and q['last'][-1][-1]==41724>q['through']
    assert entry['memory']==seed['memory'] and entry['at']==seed['at']
    assert tx['contexts']==[24,1] and tx['requiresPrefix']
    timing = tx['timing']
    assert timing['window']==10000+q['through']<min(timing['byteByWork'],timing['lineOwn'])
    assert q['minimum']==[499,232,82] and timing['ms']<201
    assert adc['flag']==phase.F12 and adc['start']==phase.CUT
    assert adc['maxCount']==31 and adc['selectionBy']<adc['firstPublicationFlag']==36241
    assert cut=={k:sample[k] for k in ('phase','memory','bytes','sums')}
    assert sample['memory']==z['prefix'][1]['state'] and sample['phase']==adc['start']
    assert sample['through']==q['through'] and sample['cases']==9208
    assert sample['raw']==[307,1458] and sample['consumers']['channel']==2
    assert handoff['host']['asciiBytes']==4+q['positions']
    assert handoff['ages']['ticks'][1]==timing['window']+pair.t.RX-pair.t.READ
    assert handoff['spare']==31 and handoff['v2RxProof'] is False
    assert flank['requiresEmptyQueue'] and flank['requiresFullCredit'] and frame['requiresFullCredit']
    assert pins['paths']==73728 and pins['reads']==pins['paths']*64
    assert pins['splitPrefixes']==2048 and max(pins['peaks'])==pins['maxAge']<1280
    check = middle(z['paths'],pins['cutCost'],pins['txEnabled'],pair.FG)
    maxima = frame['ages']
    assert max(maxima['direct'],maxima['guarded'])<=62*640+1279
    bound = max(max(maxima['old'].values()),maxima['guarded']-62*640)
    ages = dict(zip(flank['firstExcluded'],flank['ages']['bounds'],strict=True))
    ages[57] = max(check['age'],*flank['ages']['shared'].values())
    ages.update(dict.fromkeys(frame['firstExcluded'],bound))
    assert sorted(ages)==old['first'] and max(ages.values())<=pair.t.LIMIT
    tighter = ages|publication(flank['ages'],check,sample['timing']['quiet'])
    assert [tighter[k] for k in sorted(ages)]==[1130,1270,1264,1276,1276]
    return dict(build=2995,g28=start['bounds']['udr'],secondBlock=q['positions'],
                boundByPosition=tighter,widePublication=ages,split=check,first=[],second=[],maxAllowed=pair.t.LIMIT,
                pinPaths=pins['paths'],pinPeak=pins['maxAge'],reports=len(rows),
                txBudgetSpare=timing['byteByWork']-timing['window'],fixedPhase=True,
                conditional=True,asciiUdrCovered=True,v2RxProof=False,txHandoffSpare=handoff['spare'],
                earlierRxLossExcluded=False,serverProof=False,releaseProof=False,physicalAcceptance=False)


def seeds(seed):
    """One G28 run. Extract the additional three reports before any forks."""
    from joint import wait_rxenqueue as planner, wait_rxtx as tx, wait_rxsample as adc
    x = phase.shift
    assert seed.cy==x.MARK and seed.pc==seed.at_loop==0x36304 and seed.idx==1
    assert not seed.skip and seed.moment and seed.cy-seed.moment>240000
    assert not seed.irq and len(seed.commands)==1 and len(seed.reads)==4
    rows = dict(planner=planner.check(bytes(seed.mem),seed.sp),txseed=tx.initial(seed.mem))
    class Cut(x.win.Decisions):
        def boundary(self,pc):
            if self.cy>=phase.CUT:
                assert self.cy==phase.CUT+1 and pc==phase.SEED[1]['pc'] and self.t==phase.CUT
                rows['cut'] = adc.snapshot(self.mem)
                raise x.Finished
            return super().boundary(pc)
    u = x.win.snapshot(seed)
    u.__class__ = Cut
    u.start_decisions()
    try:
        u.run(u.pc,100000)
    except x.Finished:
        assert len(rows)==3
        return rows
    raise AssertionError('missing cutoff')


def encode(name,row):
    key = {'planner':'enqueue','txseed':'tx','cut':'sample'}.get(name,name)
    line = ('WAIT_RX'+key.upper()+' '+json.dumps(row,sort_keys=True)+'\n').encode()
    accept(name,line)
    return line


def capture(folder,**args):
    from joint import wait_rxpins as pins
    targets = {folder/(k+'.log') for k in ('planner','txseed','cut','pins')}
    for path in targets:
        if path.exists():
            raise FileExistsError(path)
    rows = {}
    def observe(seed):
        rows.update(seeds(seed))
    result = pins.run(**args,observe=observe)
    rows['pins'] = dict(result,build=2995)
    files = {folder/(k+'.log'):encode(k,v) for k,v in rows.items()}
    if set(files)!=targets:
        raise ValueError('Missing seed reports')
    folder.mkdir(parents=True,exist_ok=True)
    for path,data in files.items():
        with path.open('xb') as out:
            out.write(data)


def run(folder):
    if not __debug__:
        raise ValueError('Active assertions required')
    return summarize({k:accept(k,(folder/(k+'.log')).read_bytes()) for k in PINS})


if __name__=='__main__':
    if sys.argv[1:2]==['capture']:
        parser = phase.shift.win.arguments()
        parser.add_argument('folder',type=Path)
        parser.add_argument('--jobs',type=int,default=4)
        capture(**vars(parser.parse_args(sys.argv[2:])))
    else:
        print('WAIT_RXPREFIX',json.dumps(run(Path(sys.argv[1])),sort_keys=True))
