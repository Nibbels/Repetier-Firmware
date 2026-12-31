"""Rebuild X44 via CMake and native script, compare both with #1433 or #1436.
Usage: python3 -B solo_cmake_repeat.py CLEAN_SOURCE NATIVE_ZIP AVR_BIN BOOT_HEX CMAKE
Use the trusted project checkout and the pinned AVR installation.
"""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from subprocess import check_output, run, STDOUT, PIPE
import sys
from tempfile import TemporaryDirectory
from typing import NamedTuple
from zipfile import ZipFile

BOARD = 'RF2000-X44'


class Reference(NamedTuple):
    sha: str
    epoch: int
    image: str
    stripped: str


# Use each recorded source, date and expected output only with its original archive.
REFERENCES = {
    '623b472ddb69950ab0dc4dacf5f2fcca96f46da36d6cdf79649624a791e03429': Reference(
        '22defc3618ba3445c4eafe324529fe8e9aa73f17', 1798372800,
        '1f3b835b15290be18ddb04e9163bf8bb9f54fb282b7752df3dd169fcee4a194b',
        '2d8ca9d5ccdebc282d0c66e573864777efae35c99fc3705178a53a0587d69ce3'),
    '3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc': Reference(
        'c48c392c0f0d8cd2fa074e57079126c48d5ed70c', 1798495572,
        '4805741a9bc46c7045b69656be4b73e8dc7c3e08040b3f5061acf5d00893fc5e',
        '94dbba8dc585d45a53adedc64a5d416da301ae631ce7392832883418a533f84f'),
}


def digest(data):
    return sha256(data).hexdigest()


def stable(report,ref):
    result = deepcopy(report)
    assert result['sha']==ref.sha and not result['failures']
    target = result['targets'][BOARD]
    result['targets'] = {BOARD:target}
    for key in ('elf_sha256','map_sha256','native_input_audit_sha256'):
        assert re.fullmatch('[a-f0-9]{64}',target.pop(key))
    sections = target['sections']
    target['sections'] = {k:v for k,v in sections.items() if not k.startswith('.debug_')}
    assert target['flash_bytes']==247996 and target['global_sram_bytes']==5594
    assert target['image_sha256']['Repetier.ino.hex']==ref.image
    return result


def compare_inputs(read,report,source,tools,tmp,label,ref):
    target = report['targets'][BOARD]
    def get(file):
        return read(BOARD+'/'+file)
    elf = get('build/Repetier.ino.elf')
    image = get('build/Repetier.ino.hex')
    audit = get('native-input-audit.json')
    assert digest(elf)==target['elf_sha256']
    assert digest(image)==ref.image
    assert digest(audit)==target['native_input_audit_sha256']
    meta = json.loads(audit)
    assert digest(get('build/firmware.map'))==target['map_sha256']==meta['map_sha256']
    assert meta['arduino_core_input'] is False
    commands = json.loads(get('build/compile_commands.json'))
    assert len(commands)==len(meta['objects'])==51
    assert len(meta['link_inputs'])==74
    assert len(meta['dependencies'])==220 and len(meta['librariesAndCrt'])==5
    for name,value in meta['objects'].items():
        assert re.fullmatch(r'build/sketch/[\w.]+\.o',name) and digest(get(name))==value
    checkout,compiler = commands[0]['directory'],str(Path(meta['compiler_bin']).parent)
    work = commands[0]['arguments'][-1].split('/build/sketch/')[0]
    assert work.endswith('/'+BOARD) and all(c['directory']==checkout for c in commands)
    for name,value in (meta['dependencies']|meta['librariesAndCrt']).items():
        if name.startswith(checkout+'/Repetier/'):
            here = source/Path(name).relative_to(checkout)
        else:
            here = tools.parent/Path(name).relative_to(compiler)
        assert digest(here.read_bytes())==value
    # Retain exact commands, ordering and per-file hashes. Only the three
    # roots and the compiler's random LTRANS stem may vary across machines.
    def normalize(obj):
        data = json.dumps(obj,sort_keys=True)
        for root,key in ((compiler,'@compiler'),(work,'@build'),(checkout,'@checkout')):
            data = data.replace(json.dumps(root)[1:-1],key)
        stems = set(re.findall(r'@build/tmp/(cc\w+)\.ltrans\d+\.ltrans\.o',data))
        if stems:
            stem, = stems
            data = data.replace('@build/tmp/'+stem+'.ltrans','@build/tmp/@stem.ltrans')
        return json.loads(data)
    paths = normalize({k:v for k,v in meta.items() if k not in ('map_sha256','objects')})
    local = tmp/(label+'.elf')
    local.write_bytes(elf)
    stripped = tmp/(label+'.stripped')
    check_output([tools/'avr-objcopy','--strip-debug',local,stripped])
    assert digest(stripped.read_bytes())==ref.stripped
    print(label,digest(image),digest(elf),flush=True)
    return (stable(report,ref),normalize(commands),paths,sorted(meta['objects']),image,
            stripped.read_bytes(),get('symbols.txt'),get('recovery-text.bin'),get('verification.json'))


def verify(archive,source,tools,tmp,direct,cmake,ref):
    with ZipFile(archive) as z:
        ci = json.loads(z.read('summary.json'))
        from_ci = compare_inputs(z.read,ci,source,tools,tmp,'CI',ref)
        pinned = json.loads(z.read('cmake-reports/'+BOARD+'.json'))
        assert set(pinned['targets'])=={BOARD} and stable(pinned,ref)==stable(ci,ref)
        assert pinned['targets'][BOARD]['elf_sha256']==ci['targets'][BOARD]['elf_sha256']
    for label,folder in (('CLI',direct),('CMake',cmake/'native-evidence')):
        read = lambda name:(folder/name).read_bytes()
        report = json.loads(read('summary.json'))
        assert set(report['targets'])=={BOARD}
        local = compare_inputs(read,report,source,tools,tmp,label,ref)
        for i,(a,b) in enumerate(zip(local,from_ci,strict=True)):
            assert a==b,(label,i)
    assert (cmake/'Repetier.hex').read_bytes()==from_ci[4]
    assert (tmp/'CLI.elf').read_bytes()==(tmp/'CMake.elf').read_bytes()
    print('MATCH X44 commands 51 dependencies 220 libraries/CRT 5 inputs 74',flush=True)


def rebuild(source,archive,tools,boot,cmake):
    ref = REFERENCES.get(digest(archive.read_bytes()))
    if ref is None:
        raise ValueError('Unrecognized native archive')
    def clean():
        assert check_output(['git','rev-parse','HEAD'],cwd=source).decode().strip()==ref.sha
        assert not check_output(['git','status','--porcelain'],cwd=source)
    clean()
    env = dict(os.environ,SOURCE_DATE_EPOCH=str(ref.epoch),PYTHONDONTWRITEBYTECODE='1')
    env['PATH'] = str(tools)+os.pathsep+env['PATH']
    def call(*args,error=None):
        p = run(args,cwd=source,env=env,stdout=PIPE,stderr=STDOUT)
        if error is None:
            assert p.returncode==0,p.stdout[-1200:]
        else:
            assert p.returncode and error in p.stdout,p.stdout[-1200:]
        return p.stdout
    print(call(cmake,'--version').splitlines()[0],flush=True)
    with TemporaryDirectory() as name:
        tmp = Path(name)
        direct,via = tmp/'native',tmp/'cmake'
        paths = ('-DAVR_BIN_DIR='+str(tools),'-DRFX_BOOTLOADER_HEX='+str(boot))
        x44 = '-DRF2000_X44=ON'
        for case,flags in [('none',()),('two',(x44,'-DRF2000=ON'))]:
            call(cmake,'-S','Repetier','-B',tmp/case,*flags,*paths,error=b'Select exactly one')
        for case,keep in [('no_bin',paths[1]),('no_boot',paths[0])]:
            call(cmake,'-S','Repetier','-B',tmp/case,x44,keep,
                 error=b'Set AVR_BIN_DIR and RFX_BOOTLOADER_HEX')
        print('CMake configuration controls 4',flush=True)
        call(sys.executable,'-B','tools/task0039-native-build.py',direct,
             '--avr-bin',tools,'--bootloader',boot,'--board',BOARD)
        call(cmake,'-S','Repetier','-B',via,x44,*paths)
        call(cmake,'--build',via)
        verify(archive,source,tools,tmp,direct,via,ref)
        # Rebuilding an unchanged project must leave both outputs alone.
        outputs = (via/'Repetier.hex',via/'native-evidence/summary.json')
        def state():
            return [(p.stat().st_mtime_ns,digest(p.read_bytes())) for p in outputs]
        before = state()
        call(cmake,'--build',via)
        assert state()==before
    clean()
    print('Rebuild stable, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    rebuild(*(Path(p).resolve() for p in sys.argv[1:]))
