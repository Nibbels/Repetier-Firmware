"""Build paired, isolated diagnostic meters for the 127/255-slot experiment.

Use a separate working directory. ref and wide are clean source worktrees,
build-ref and build-wide their extracted local builds (with linked transport
and IRQ analysis), with the original build ZIPs next to them. fixsim and
fixramp are the fixed and changing ADC meters pinned in the task record.
The bind subcommand creates disposable copies only. Run one case per
invocation to keep the images and their imported modules isolated.
For the ramp, DMS and TX comparisons use r2, r3, r4 and txtrial with the matching
firmware trees below. The checkout must name the exact build SHA.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import zipfile
import zlib

BUILDS = {
    'ref': ('7cf81d9e89f14f1abb0e68849741b59ea6cfcc35',),
    'wide': ('be46905a7e9cccca0acc000ac8e017e57b55b1c5',
             'e3d7597c7fedbc72b396767213a6acc5f3963f23'),
}
TRIALS = {
    'lean': 'ead27a8f9e987f7db23bef6cb49dcd14177988f2',
    'stepper': '3441f3209575388e3f21aca42db54a01f72cdfbf',
    'scantext': '9257b54571154440be77a70c913782666214dd64',
    'horizon': 'd4ff82ae41d7d90628a58efbbec5c3f56dc69912',
    'combo': '4369f68de52f0e45069baa2a13e1083f57e62968',
    'r2': 'a603b1e75f31053c8e5343f567681f4a65fefd54',
    'r3': 'f06f9a0d53985a2fb5f190d6257910c2c705da48',
    'r4': 'e24d44f954129db38a762d5fdc1afe115ff2c6ec',
    'txtrial': '0ae30b84f04c508bc8309b4d05940af7cb7a8b6b',
}


def edit(path,changes):
    s=path.read_text()
    for before,after in changes:
        assert before in s,(path,before)
        s=s.replace(before,after)
    compile(s,str(path),'exec')
    path.write_text(s)
def bind(bench,out,variant):
    dest=Path(out)
    assert not dest.exists()
    shutil.copytree(bench,dest,ignore=shutil.ignore_patterns('.git','__pycache__'))
    build=Path('build-'+variant)
    meta=json.loads((build/'summary.json').read_bytes())
    assert not meta['failures']
    assert sp.check_output(['git', '-C', variant, 'rev-parse', 'HEAD'], text=True).strip() == meta['sha']
    if variant in TRIALS:
        tree = sp.check_output(['git', '-C', variant, 'rev-parse', 'HEAD:Repetier'], text=True).strip()
        assert tree == TRIALS[variant]
        sp.run(['git', '-C', variant, 'diff', '--quiet', 'HEAD', '--', 'Repetier'], check=True)
    else:
        assert meta['sha'] in BUILDS[variant]
    if variant == 'wide':
        tree = sp.check_output(['git', '-C', variant, 'rev-parse', 'HEAD^{tree}'], text=True).strip()
        assert tree == '87908b31a4b7300eeef69757b87ac80b3cd14416'
    for name in ('UsbSerial.h','GCodeInput.cpp','Commands.cpp','Printer.cpp','StepExecutor.cpp','PressureFeatures.cpp'):
        assert (build/'RF2000/build/sketch'/name).read_bytes().split(b'\n',1)[1]==(Path(variant)/'Repetier'/name).read_bytes()
    d=dest/'tools/task0032'
    edit(d/'g1_ratio_matrix.py',[('2a9faa7748b776846e344bdc8363e7fd20c6e409',meta['sha']),
        ('3ab3f5e7e3be827c7a788e8b85b8e74f9d0e8d4407d33171e7e2e3d682dc4a1f',hashlib.sha256(build.with_suffix('.zip').read_bytes()).hexdigest()),
        ('Canonical 2901','the local '+variant+' build')])
    if variant=='ref':
        return
    edit(d/'nested_e_linked.py',[(prefix+str(k),prefix+str(k+128)) for prefix in ('ring+','base+') for k in (128,129,130)]+[
         ("['UsbSerial::rx_']==130 and len(initial_bytes)<128","['UsbSerial::rx_']==258 and len(initial_bytes)<256"),
         ('=bytes(130)','=bytes(258)'),('%128 for i','%256 for i'),('len(expected)%128','len(expected)%256'),
         ('len(expected)==127','len(expected)==255'),('(0,)*127','(0,)*255'),('peak<=127','peak<=255')])
    edit(d/'foreground_fixture.py',[
        ('rx_base+128','rx_base+256'),('rx_base+129','rx_base+257'),('rx_base + 129','rx_base + 257'),
        ('old+1) & 127','old+1) & 255'),('code.get(pc + 6)','code.get(pc + 4)'),
        ("row['pc'] + 6","row['pc'] + 4"),
        ('increments and masks','increments with byte wrap in'),
        ("assert code[pc+4][0:3] == (2, 'andi', (reg, '0x7F'))","assert self.c.img.sizes['UsbSerial::rx_'] == 258")])
    edit(d/'command_foreground.py',[
        ("ram_symbol(img,'previewedHead')","ram_symbol(img,'admittingFrame')"),
        ('owner brackets it with 0xfe (complete live frame) and 0xff','owner brackets it with true (complete live frame) and false'),
        ('A preview publishes only 0..127 here.','Preview size is now a separate byte.'),
        ('if value==0xfe:', 'if value==1:'),('assert value==0xff and c.get(self.frame)','assert value==0 and c.get(self.frame)')])
    edit(d/'g1_combined_check.py',[('%128','%256'),('len(consumed)+128','len(consumed)+256')])
    edit(d/'g1_combined_sweep.py',[('base+128','base+256'),('base+129','base+257')])
    if variant in TRIALS:
        from g1_rx_cadence import settle
        settle(d)


def prepare(src,dest,b):
    assert b in (64,96,128,148,159,160)
    assert not dest.exists()
    shutil.copytree(src,dest,ignore=shutil.ignore_patterns('__pycache__','.git'))
    for name,pairs in {'peripheral_fixture.py':[('ocr=(0, 64)',f'ocr=(0, {b})'),('0x48: 64,',f'0x48: {b},'),('timer0Ocr=[0, 64]',f'timer0Ocr=[0, {b}]')],'g1_ratio_services.py':[('range(4160,end+1,4096)',f'range({64*(b+1)},end+1,4096)')]}.items():
        f=dest/'tools/task0032'/name
        s=f.read_text()
        for old,new in pairs:
            assert s.count(old)==1
            s=s.replace(old,new)
        f.write_text(s)
def run(kind,b,mode,feed,d,archive,evidence):
    root, out = Path('.'), Path('pairs')
    meter=root/f'{kind}-{b}'
    s=(meter/'tools/task0032').resolve()
    sys.path.insert(0,str(s))
    import g1_combined_matrix as g
    from g1_rx_uart import margin
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==g.DIGEST
    meta=json.loads(zipfile.ZipFile(archive).read('summary.json'))
    assert meta['sha']==g.SHA and not meta['failures']
    job=('RF2000','sweep',mode,feed,940,d)
    dest=out/f'{kind}-{b}'
    dest.mkdir(exist_ok=True,parents=True)
    file=dest/g.name(job)
    assert not file.exists()
    sp.run([sys.executable,'-B',s/'g1_combined_sweep.py','--archive',archive,'--evidence',evidence,'--advance',mode,'--feed',str(feed),'--offset',str(d),'--out',file],check=True)
    raw,=json.loads(zlib.decompress(file.read_bytes()))['rows']
    r=g.verify(file,job,meta['targets'][job[0]]['elf_sha256'])
    m=margin(raw,job,r)
    stats=dict(releaseProof=False, elf=meta['targets'][job[0]]['elf_sha256'],adc=kind,B=b,mode=mode,feed=feed,offset=d,sha=g.SHA,**m)
    if r['status']=='completed':
        p=raw['actualPeripherals']
        pwm=p['actualPwmServices']
        assert p['initialState']['timer0Ocr']==[0,b]
        assert [x['due'] for x in pwm]==list(range(64*(b+1),raw['elapsedCycles']+1,4096))
        assert not raw['actualRx']['dorEvents']
        assert r['motion']['x']==3072 and r['motion']['e']['net']==384 and not r['motion']['stops']
        assert all(c['value']==512-(0 if kind.endswith('fixed') else (c['cycle']+800000)//1600000) for c in p['adc']['completions'])
        stats.update(peak=r['transport']['udrToCommitBacklog'],rearm=p['maximumObservedPwmRearmCycles'],stamp=r['transport']['inputSha256'])
    else:
        assert r['status']=='rx-loss'
        stats.update(loss=r['loss']['offered'],peak=r['loss']['offered']-r['loss']['consumed'])
    print(json.dumps(stats),flush=True)
    file.with_suffix('.stats').write_text(json.dumps(stats))


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = argparse.ArgumentParser(description=__doc__)
    sub = arg.add_subparsers(dest='operation', required=True)
    binder = sub.add_parser('bind')
    probe = sub.add_parser('run')
    for parser in (binder, probe):
        parser.add_argument('variant', choices=tuple(BUILDS) + tuple(TRIALS))
        parser.add_argument('profile', choices=('fixed', 'ramp'))
        parser.add_argument('b', type=int, choices=(64, 96, 128, 148, 159, 160))
    probe.add_argument('mode', choices=('on', 'off'))
    probe.add_argument('feed', type=int)
    probe.add_argument('offset', type=int)
    a = arg.parse_args()
    kind = a.variant + '-' + a.profile
    if a.operation == 'bind':
        base = Path(kind + '-64')
        if a.b == 64:
            bind('fixsim' if a.profile == 'fixed' else 'fixramp', base, a.variant)
        else:
            prepare(base, Path(f'{kind}-{a.b}'), a.b)
    else:
        folder = Path('build-' + a.variant)
        run(kind, a.b, a.mode, a.feed, a.offset, folder.with_suffix('.zip'), folder)


if __name__ == '__main__':
    main()
