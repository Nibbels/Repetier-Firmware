"""X44 #2995. Regenerate the N238..273 report chain from five verified inputs."""
from contextlib import redirect_stdout
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkcomplete as complete, wait_rxforkfg as fg, wait_rxforkm400 as wait
from joint import wait_rxfork252 as warm, wait_rxfork269 as thermal, wait_rxfork33626 as burst

SEEDS={'LASTSPAN':complete.PINS['LASTSPAN'],'LASTFG':fg.PINS['LASTFG'],
       'LASTCUT':fg.PINS['LASTCUT'],'FORKGRID':complete.PINS['FORKGRID'],
       'BRAKETX':complete.rank.PINS['BRAKETX']}


def cuts(snapshots,output):
    """Reuse the verified N238 pages of FORKFGBOOT. Avoid a second forked boot."""
    for ms,pin in fg.HISTORY.items():
        history=fg.boot.read(snapshots,ms,pin)
        at,_=fg.boot.boot.motion.CUTS[ms]
        row=history[at]
        page=f'{ms}-{at}'
        raw=(snapshots/page).read_bytes()
        fg.boot.boot.checked(ms,row,raw)
        (output/page).write_bytes(raw)
        (output/f'{ms}.json').write_text(json.dumps(row,sort_keys=True)+'\n')


def plan(source,archive,traces,pages,entries):
    """Arguments before the ordered report inputs of each original verifier."""
    machine=source,archive,source,pages
    groups=[
        ((traces,source,entries),'X'),((traces,entries),'CUT'),((source,archive,traces),'FGQUIET'),
        ((pages,),'FG'),((pages,traces),'FGSPAN IDLEARM'),((traces,pages),'SPAN Z'),
        (machine,'MOVE MOVEZERO MOREMOVE RISE IDLEUP IDLEPEAK IDLEFLAT'),
        ((source,archive,source,entries),'IDLE'),(machine+(traces,),'DECEL DOWN'),((),'MOVETIME'),((archive,source,traces),'IDLEWAIT'),
        ((traces,),'LEVEL EDGE FLAT CLEAR MODES RISERX IDLERX IDLEUPRX IDLEPEAKRX')]
    return {'FORK'+name:args for args,names in groups for name in names.split()}


def stages(plan):
    """Start at the final consumers, reject inconsistent pins before any work."""
    order=[]
    pins=dict(SEEDS)
    def visit(name,digest):
        if name in pins:
            if pins[name]!=digest:
                raise ValueError('Conflicting pin',name)
            return
        if name not in plan:
            raise ValueError('Missing stage',name)
        module=import_module('joint.wait_rx'+name.lower())
        for key,pin in getattr(module,'PINS',{}).items():
            visit(key,pin)
        pins[name]=digest
        order.append((name,module))
    for consumer in (complete,complete.later,wait,warm,thermal,burst):
        for name,digest in consumer.PINS.items():
            visit(name,digest)
    if {name for name,_ in order}!=set(plan):
        raise ValueError('Unexpected stage')
    return order,pins


def publish(dest,raw,digest):
    """An incomplete or stale file must never be treated as a verified result."""
    if sha256(raw).hexdigest()!=digest:
        raise ValueError('Wrong report digest',dest.name)
    with dest.open('xb') as f:
        f.write(raw)


def alternatives(traces,pages,directory):
    """Report each sufficient condition separately. No repricing across different histories."""
    results={}
    for name,module,args,pin in (
          ('FORK252',warm,(traces,pages),'fa585fb8690084d90ca2363c3a8a438bbb1de551ac2ff86a4a772eb42c3ea617'),
          ('FORK269',thermal,(traces,),'d27b1be6ee54b7e173683116629bd4d1bc1d49301480c0e8d70ea7c946d5176b'),
          ('FORK33626',burst,(traces,pages),'4305bab94308b3e38edbb615e6d2448291b59e5408871d26f1f092821959d2e4')):
        row=module.run(*args,*(directory/(k+'.out') for k in module.PINS))
        raw=('WAIT_RX'+name+' '+json.dumps(row,sort_keys=True)+'\n').encode()
        if sha256(raw).hexdigest()!=pin:
            raise ValueError('Different alternative',name)
        results[name]=row['byRun']
    return results


def run(source,archive,traces,pages,directory):
    if not __debug__:
        raise ValueError('Enable assertions')
    def file(name):
        return directory/(name+'.out')
    complete.rank.prior.load(SEEDS,[file(name) for name in SEEDS])
    with TemporaryDirectory() as work,redirect_stdout(sys.stderr):
        args=plan(source,archive,traces,pages,Path(work))
        order,pins=stages(args)
        cuts(pages,Path(work))
        for name,module in order:
            target=file(name)
            if target.exists():
                complete.rank.prior.load({name:pins[name]},[target])
                continue
            print(name,flush=True)
            dependencies=[file(key) for key in getattr(module,'PINS',{})]
            result=module.run(*args[name],*dependencies)
            raw=('WAIT_RX'+name+' '+json.dumps(result,sort_keys=True)+'\n').encode()
            publish(target,raw,pins[name])
        return dict(complete=complete.run(traces,directory),m400=wait.run(source,archive,directory,pages),
                    alternatives=alternatives(traces,pages,directory),releaseProof=False,
                    physicalAcceptance=False,conditional=True,build=2995)


if __name__=='__main__':
    print('WAIT_RXFORKCHECK',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
