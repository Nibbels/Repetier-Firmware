"""Cross-check Task0039's two final 5d4b3a18 artifacts, both attempt 2."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
COMMIT = '5d4b3a188efc128fde2696e277eb536787b5f308'
CANONICAL = '85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d'
NATIVE = '8f9a99b1d83689f4b1278eba11e51cec8ff1de9f974a1fa0c4f1573a07a49443'


def artifact(filename, expected):
    assert hashlib.sha256(Path(filename).read_bytes()).hexdigest() == expected
    z = zipfile.ZipFile(filename)
    assert len(set(z.namelist())) == len(z.namelist())
    summary = json.loads(z.read('summary.json'))
    assert summary['sha'] == COMMIT and not summary['failures']
    assert set(summary['targets']) == set(BOARDS)
    for board, t in summary['targets'].items():
        members = {'build/firmware.map':t['map_sha256'],'build/Repetier.ino.elf':t['elf_sha256']}
        assert len(t['image_sha256']) == (4 if expected == CANONICAL else 2)
        members.update({'build/'+key:sha for key,sha in t['image_sha256'].items()})
        if expected == NATIVE:
            members['native-input-audit.json'] = t['native_input_audit_sha256']
        for key,digest in members.items():
            raw = z.read(board+'/'+key)
            assert hashlib.sha256(raw).hexdigest() == digest, (board,key)
    return z,summary


def check(canon, native):
    c,cs = artifact(canon, CANONICAL)
    n,ns = artifact(native, NATIVE)
    def report(key):
        return json.loads(n.read(key+'.json'))
    pair = report('build-comparison')
    assert pair['testedMerge'] == COMMIT and pair['arduinoSha256'] == CANONICAL
    assert len(pair['negativeChecks']) == 6 and len(set(pair['negativeChecks'])) == 6
    assert '393216 clock samples, all 36 pairs, all mesh ranges PASS' in c.read('host/task0039-scan-random.txt').decode()
    assert 'positive/negative paths PASS' in c.read('host/task0039-input-gate.txt').decode()
    assert cs['p0_candidate'] and len(ns['toolchain_sha256']) == 28
    for kind,sha in [('canonical',CANONICAL), ('native',pair['nativeSha256'])]:
        inv = report(kind+'-library-inventory')
        assert inv['merge'] == COMMIT and inv['archiveSha256'] == sha
        assert set(inv['boards']) == set(BOARDS)
    assert report('native-library-inventory')['boards'] == report('canonical-library-inventory')['boards']
    for b in BOARDS:
        a, t = cs['targets'][b], ns['targets'][b]
        assert all(a[k] == t[k] for k in ('renewal_bound','recovery_verification','flash_bytes','global_sram_bytes'))
        m = report('cmake-reports/'+b)
        assert not m['failures'] and set(m['targets']) == {b}
        assert all(m[key] == ns[key] for key in ('sha','profile','toolchain_sha256','bootloader_fixture_sha256','toolchain_license_notice_sha256'))
        cm = m['targets'][b]
        assert t.keys() == cm.keys()
        assert {k for k in t if t[k] != cm[k]} == {'map_sha256','native_input_audit_sha256'}
        p = pair['boards'][b]
        assert p['startupArduino'] == p['startupNative'] and p['allDifferencesResolved']
        assert p['arduinoCoreExtractedMembers'] == 0 and p['generatedArduinoWrapperOnly']
        assert not report(b+'/native-input-audit')['arduino_core_input']
        assert p['firmwareTranslationUnits'] == 51
        assert p['flashBytes'] == t['flash_bytes'] and p['staticSramBytes'] == t['global_sram_bytes']
        print(b,p['changedBytes'],p['startupNative']['applicationZeroToWdtDisableCycles'],
              p['startupNative']['recoveryEntryToWdtDisableCycles'],p['startupNative']['mainToFirstAdmissionCycles'])
    print('PASS 20 canonical + 12 native firmware members, eight maps, four native audits, four CMake reports.')
    print('Packaged notices', len(ns['toolchain_license_notice_sha256']), ns['toolchain_license_notice_scope'])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    check(*sys.argv[1:])
