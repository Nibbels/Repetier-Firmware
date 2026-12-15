"""Reproduce with python3 -B compare.py [path/to/visit].
A new folder requires the source argument. Existing immutable snapshots run without it.
Only native host code, one process at a time. Never use as real AVR timing evidence.
"""
from pathlib import Path
import contextlib, csv, hashlib, io, json, os, shutil, subprocess, sys, tempfile
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ.update(TMPDIR=str(ROOT), PYTHONDONTWRITEBYTECODE="1", MAKEFLAGS="-j1")
tempfile.tempdir=str(ROOT)
HERE='research/task0044-lookahead'
MOTION='Repetier/MotionPlanner.cpp'
MODELS=('ms8','ms16')
def h(x): return hashlib.sha256(x).hexdigest()
def snapshot():
    first,second=(ROOT/m for m in MODELS)
    if not first.exists():
        src=Path(sys.argv[1]).resolve()
        for d in ('Repetier',HERE): shutil.copytree(src/d,first/d,ignore=shutil.ignore_patterns('__pycache__'))
        # Exact upstream host fixture dependencies, without unrelated tests.
        for f in [*(src/'tests').glob('*.inc'),*(src/'tests'/name for name in
             ('pause-sense-offset.cpp','pause-sense-offset.py','start-line-motion.py','scan_settings_variant.py')),
             src/'research/task0039/FastRoot98.h']:
            dest=first/f.relative_to(src)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(f,dest)
    if not second.exists():
        shutil.copytree(first,second)
        f=second/MOTION
        b=f.read_bytes()
        assert b.count(b'uint32_t(now-last)<=8;')==1
        f.write_bytes(b.replace(b'uint32_t(now-last)<=8;',b'uint32_t(now-last)<=16;'))
    digests=[]
    for base in (first,second):
        files={str(f.relative_to(base)):h(f.read_bytes()) for f in sorted(base.rglob('*')) if f.is_file()}
        digests.append(files)
    assert list(digests[0])==list(digests[1])
    assert [k for k in digests[0] if digests[0][k]!=digests[1][k]]==[MOTION]
    assert (first/MOTION).read_bytes().replace(b'uint32_t(now-last)<=8;',b'uint32_t(now-last)<=16;')==(second/MOTION).read_bytes()
    return {m:{'planner':d[MOTION], 'allSources':h(json.dumps(d,sort_keys=True).encode())} for m,d in zip(MODELS,digests)}
# No changes to the common host fixture. Pauses are added each nth admission (after the staged first 20).
CASES=[(str(us),us,1000,0) for us in (8000,9000,16000,17000,7999,8001,15999,16001)]
CASES+=[('alt7_9',7000,2,2000),('alt15_17',15000,2,2000),('every8_16',6000,8,10000),
        ('every8_17',6000,8,11000),('every8_9',6000,8,3000),('burst32',1100,256,32000),
        ('drain120',1100,256,120000)]
FIELDS='capacity L us burst pause samples low high variation valleys stops empty warmups idle X E forward reverse retire drain'.split()
def worker(model,cap):
    sys.path.insert(0,str(ROOT/model/HERE))
    import refill_replay as ref, mixed_refill as mix
    scheduled={}
    def add(name,cmd,d=5000):
        assert name not in scheduled
        scheduled[name]=(cmd,d)
    def mixed(name,interval,burst,pause):
        for period,longer in mix.PROFILES:
            d,cmd=mix.path(period,longer)
            add(f'mixed/{name}/{period}/{longer}',f'1 1000 0 20 10 10 0 {interval} {burst} {pause} {cmd}\n',d)
    if cap==40:
        for name,interval,burst,pause in CASES:
            for L,s in zip((0,20),ref.schedules([(name,60,interval,burst,pause)])):
                add(f'fixed/{name}/{L}',s)
            mixed(name,interval,burst,pause)
    for case in ref.CASES:
        for L,s in zip((0,20),ref.schedules([case])):
            add(f'stock/{cap}/{case[0]}/{L}',s)
    if cap==40:
        for us in (1100,1850,2600,3200,4100,4750,6250): mixed('stock'+str(us),us,1000,0)
    inputs=[v[0] for v in scheduled.values()]
    print(model,cap,len(inputs),h(''.join(inputs).encode())[:16],flush=True)
    results=ref.replay((),capacity=cap,schedules=inputs)
    rows=[s for s in results.splitlines() if s.startswith('pace ')]
    assert len(rows)==len(inputs)
    byInput=dict(zip(inputs,rows))
    assert len(byInput)==len(rows)
    data={}
    for (name,(cmd,d)),row in zip(scheduled.items(),rows):
        vals=list(map(int,row.split()[1:]))
        assert len(vals)==len(FIELDS)
        rec=dict(zip(FIELDS,vals))
        assert vals[:6]==[cap,int(cmd.split()[3]),*map(int,cmd.split()[7:10]),6096]
        assert rec['X']==round((1000+d)*15238/10000)-1524
        assert rec['E']==rec['forward']-rec['reverse']==round(d*256/2500)
        assert 0<=rec['low']<=rec['high'] and rec['retire']<=rec['drain']
        data[name]=rec
    # Invoke upstream assertion suites on the exact same raw rows, keyed by complete input.
    def reuse(paths,*,capacity,schedules):
        assert capacity==cap
        return '\n'.join(byInput[s] for s in schedules)+'\n'
    ref.replay=mix.replay=reuse
    status={}
    sys.argv=['refill_replay.py','--capacity',str(cap)]
    for suite in ([ref,mix] if cap==40 else [ref]):
        try:
            with contextlib.redirect_stdout(io.StringIO()): suite.main()
            status[suite.__name__]='passed'
        except AssertionError as ex:
            import traceback
            status[suite.__name__]=traceback.format_exc(limit=1)
    print(model,cap,status,flush=True)
    (ROOT/f'{model}-{cap}.json').write_text(json.dumps(dict(inputSHA256=h(''.join(inputs).encode()),status=status,data=data),separators=(',',':'))+'\n')
def run():
    hashes=snapshot()
    for cap in (40,24,32):
        for model in MODELS:
            subprocess.run([sys.executable,'-B',__file__,'worker',model,str(cap)],check=True)
    (ROOT/'hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    if (ROOT/'summary.py').exists():
        subprocess.run([sys.executable,'-B',ROOT/'summary.py'],check=True)
if __name__=='__main__':
    assert __debug__
    if sys.argv[1:2]==['worker']: worker(sys.argv[2],int(sys.argv[3]))
    else: run()
