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
    'keyphase': '3d53ffcf180e0a4ef698079c306f1ced787cea6f',
    'space512': '9a99237c5a94c85dfbf8a30b86d34cfcd800cec1',
    'phasebase': 'd68bba1bfddab7edc9f885734546dd471e0f372b',
    'equal': 'f19ec3cd69f769d9e01c074c28be4ef8386e2b3e',
    'pwm159': '688acc4876cc0b1259f8558c55bbbc24eb1d108a',
    'slotcurve': '735d68a441c15927f4130e2b3575b6529d6e90f1',
    'slotaxis': 'ee47e570c43d5ee5585fcf548b7d31baea9d89df',
    'fold': '287bcd533b0f2e3c156512ae9cc60ce3ecc699ab',
    'curve': 'e058368274b230aefb02854371d9239e70a975b3',
    'axis': '3b8187123c5851084856e3159c45cb94dc803743',
    'entry': 'e8a93250ff67f7846d7e51fa9f10180fc3c945c8',
    'three': '81d1a8180aecd5f4e1f35553b9c6ab837fe9348c',
    'grant': 'a7a5e0d36936950c5225d1b1bc46a794f60db101',
    'projecteq': '44ec982d1c1118740583c9126498abdbb5194d09',
    'plateau': '22fdf1cb5c082b9042cf2db0d98429421b867354',
    'tapclock': '104b875b65536de5a9179ee6563e171f30da6e29',
    'edgehandoff': '38c0d32408dd7fc99a237867a0a9c40e76c01e85',
    'resendhandoff': 'b0d7fd4a5f2bd3d902e89072197a60be3f878e89',
    'paneledge': '7ae5c447ab87e919f91c7aa789c3b7959baf6483',
    'paired': '1de495b61a629bef56d3779cf75572a3a48600de',
    'gate': '38d27a69897b629afbb3697b6fe17e1cc77aeacf',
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
def bind(bench,out,variant,*,trial=None):
    dest=Path(out)
    assert not dest.exists()
    shutil.copytree(bench,dest,ignore=shutil.ignore_patterns('.git','__pycache__'))
    build=Path('build-'+variant)
    meta=json.loads((build/'summary.json').read_bytes())
    assert not meta['failures']
    assert sp.check_output(['git', '-C', variant, 'rev-parse', 'HEAD'], text=True).strip() == meta['sha']
    if variant in TRIALS:
        tree = sp.check_output(['git', '-C', variant, 'rev-parse', 'HEAD:Repetier'], text=True).strip()
        # Joint captures keep the paired/ layout across reviewed experiments.
        assert tree == TRIALS[trial or variant]
        sp.run(['git', '-C', variant, 'diff', '--quiet', 'HEAD', '--', 'Repetier'], check=True)
    else:
        assert meta['sha'] in BUILDS[variant]
    if variant == 'wide':
        tree = sp.check_output(['git', '-C', variant, 'rev-parse', 'HEAD^{tree}'], text=True).strip()
        assert tree == '87908b31a4b7300eeef69757b87ac80b3cd14416'
    for name in ('MotionPlanner.cpp','MotionNumericDomain.h','HAL.cpp','UsbSerial.h','GCodeInput.cpp','Commands.cpp','Printer.cpp','StepExecutor.cpp','PressureFeatures.cpp'):
        assert (build/'RF2000/build/sketch'/name).read_bytes().split(b'\n',1)[1]==(Path(variant)/'Repetier'/name).read_bytes()
    if (trial or variant) in ('pwm159','equal','phasebase','space512','keyphase'):
        start = (Path(variant)/'Repetier/FirmwareMain.cpp').read_bytes()
        assert start.count(b'OCR0B = 159;') == 1
        assert (build/'RF2000/build/sketch/FirmwareMain.cpp').read_bytes().split(b'\n',1)[1] == start
    if (trial or variant) in ('paired','paneledge','resendhandoff','edgehandoff','tapclock'):
        for name in ('Ui.cpp','Ui.h','FirmwareMain.cpp','ResendPolicy.h','PanelJogKeys.h'):
            assert (build/'RF2000/build/sketch'/name).read_bytes().split(b'\n',1)[1] == (Path(variant)/'Repetier'/name).read_bytes()
    if (trial or variant) == 'slotcurve':
        for name in ('Extruder.h', 'TemperatureControl.cpp', 'TemperatureSensors.cpp'):
            assert (build/'RF2000/build/sketch'/name).read_bytes().split(b'\n', 1)[1] == (Path(variant)/'Repetier'/name).read_bytes()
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
    assert b in (0,31,64,96,128,148,159,160)
    assert not dest.exists()
    shutil.copytree(src,dest,ignore=shutil.ignore_patterns('__pycache__','.git'))
    set_ocr(dest,b)


def set_ocr(dest,b):
    # Only on a disposable copy of the pinned meter.
    for name,pairs in {'peripheral_fixture.py':[('ocr=(0, 64)',f'ocr=(0, {b})'),('0x48: 64,',f'0x48: {b},'),('timer0Ocr=[0, 64]',f'timer0Ocr=[0, {b}]')],'g1_ratio_services.py':[('range(4160,end+1,4096)',f'range({64*(b+1)},end+1,4096)')]}.items():
        f=dest/'tools/task0032'/name
        s=f.read_text()
        for old,new in pairs:
            assert s.count(old)==1
            s=s.replace(old,new)
        f.write_text(s)
def expose_checked_orders(d):
    # The old PR281 checker verifies every row, then asserts a single
    # result. Keep its default contract. Let this meter retrieve both.
    edit(d/'g1_combined_check.py', [
        ('def verify(path,job,elf):', 'def verify(path,job,elf,*,all_orders=False):'),
        ('    single,=results', '    if all_orders:return results\n    single,=results')])


def orders(rows):
    assert len(rows) in (1,2)
    if len(rows)==1:
        assert not rows[0].get('actualTx',{}).get('emptyCompletionStore')
        return [None]
    ties=[r['actualTx']['emptyCompletionStore'] for r in rows]
    assert [t['order'] for t in ties]==['complete-before-store','store-before-complete']
    left,right=({k:v for k,v in t.items() if k!='order'} for t in ties)
    assert left==right and left['cycle']>0 and left['completedFrameId']>=0
    return ties


def run(kind,b,mode,feed,d,archive,evidence,verify_only=False,*,board='RF2000'):
    root, out = Path('.'), Path('pairs')
    meter=root/f'{kind}-{b}'
    s=(meter/'tools/task0032').resolve()
    sys.path.insert(0,str(s))
    import g1_combined_matrix as g
    from g1_rx_uart import margin
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==g.DIGEST
    meta=json.loads(zipfile.ZipFile(archive).read('summary.json'))
    assert meta['sha']==g.SHA and not meta['failures']
    assert board in ('RF2000','RF2000v2')
    job=(board,'sweep',mode,feed,940,d)
    dest=out/f'{kind}-{b}'
    dest.mkdir(exist_ok=True,parents=True)
    file=dest/g.name(job)
    if not verify_only:
        assert not file.exists()
        sp.run([sys.executable,'-B',s/'g1_combined_sweep.py','--archive',archive,'--evidence',evidence,'--advance',mode,'--feed',str(feed),'--offset',str(d),'--out',file],check=True)
    rows=json.loads(zlib.decompress(file.read_bytes()))['rows']
    ties=orders(rows)
    results=g.verify(file,job,meta['targets'][job[0]]['elf_sha256'],all_orders=True)
    assert len(results)==len(rows)
    values=[]
    for raw,r,tie in zip(rows,results,ties):
        m=margin(raw,job,r)
        stats=dict(releaseProof=False, elf=meta['targets'][job[0]]['elf_sha256'],adc=kind,B=b,mode=mode,feed=feed,offset=d,sha=g.SHA,**m)
        if r['status']=='completed':
            p=raw['actualPeripherals']
            pwm=p['actualPwmServices']
            assert p['initialState']['timer0Ocr']==[0,b]
            spacing = 8192 if kind in ('space512-fixed','space512-ramp') else 4096
            assert [x['due'] for x in pwm]==list(range(64*(b+1),raw['elapsedCycles']+1,spacing))
            assert not raw['actualRx']['dorEvents']
            assert r['motion']['x']==3072 and r['motion']['e']['net']==384 and not r['motion']['stops']
            assert all(c['value']==512-(0 if kind.endswith('fixed') else (c['cycle']+800000)//1600000) for c in p['adc']['completions'])
            stats.update(peak=r['transport']['udrToCommitBacklog'],rearm=p['maximumObservedPwmRearmCycles'],stamp=r['transport']['inputSha256'])
        else:
            assert r['status']=='rx-loss'
            stats.update(loss=r['loss']['offered'],peak=r['loss']['offered']-r['loss']['consumed'])
        if board=='RF2000v2':
            assert r['status']=='completed' and len(raw['actualRx']['byteReads'])==10108
            assert r['motion']['e']['negative']==7
            stats.update(motion=r['motion'],capture=hashlib.sha256(file.read_bytes()).hexdigest())
        if tie:stats['txTie']=tie
        values.append(stats)
    report=values[0] if len(values)==1 else dict(orders=values,releaseProof=False)
    print(json.dumps(report),flush=True)
    if not verify_only:
        file.with_suffix('.stats').write_text(json.dumps(report))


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
        parser.add_argument('b', type=int, choices=(0, 31, 64, 96, 128, 148, 159, 160))
    binder.add_argument('--extended-offsets', action='store_true')
    probe.add_argument('--verify-only', action='store_true')
    probe.add_argument('mode', choices=('on', 'off'))
    probe.add_argument('feed', type=int)
    probe.add_argument('offset', type=int)
    a = arg.parse_args()
    kind = a.variant + '-' + a.profile
    if a.operation == 'bind':
        base = Path(kind + '-64')
        if a.extended_offsets and (a.b!=64 or a.profile!='fixed'):
            arg.error('Extend only the base fixed 64 meter')
        if a.b == 64:
            bind('fixsim' if a.profile == 'fixed' else 'fixramp', base, a.variant)
            d = base/'tools/task0032'
            expose_checked_orders(d)
            if a.extended_offsets:
                edit(d/'g1_combined_sweep.py', [('choices=(0,640,4096,16000)',
                    'choices=(0,1,80,160,320,480,640,800,1280,2048,4096,4800,8000,12000,15360,15920,16000,16080,16640,32000)')])
        else:
            prepare(base, Path(f'{kind}-{a.b}'), a.b)
            if a.variant == 'space512':
                assert a.b == 159
                from g1_pwm_spacing import configure
                configure(Path(f'{kind}-{a.b}/tools/task0032'))
    else:
        folder = Path('build-' + a.variant)
        run(kind, a.b, a.mode, a.feed, a.offset, folder.with_suffix('.zip'), folder, a.verify_only)


if __name__ == '__main__':
    main()
