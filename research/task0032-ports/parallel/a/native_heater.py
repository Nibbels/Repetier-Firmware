"""X44 #1436 against #3000. No additions to the canonical P0 allowlists.

Fresh Python 3.12 process with NetworkX 3.4.2 and assertions. Arguments in
order: c48c392c checkout, Arduino ZIP and Native ZIP. The reference is
the archived A73 report. Its strict replay remains a separate requirement.
"""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

REV = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
BOARD = 'RF2000-X44'
ROOT = BOARD + '/'
PINS = (
    'a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a',
    '3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc',
)
REPORT = 'e8367c84e1040e7c351909a41bcf3739803f886ae0cc8f616c8c31c9de0c0e1a'
TOOLS = '00d0e18bb2e4a2e1d07a43219397a3e399bb0115fb9cccd30fb8481be31e99ab'


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


class Native:
    """The native ZIP keeps source hashes. Supply only matching source files."""
    def __init__(self, src, a, n):
        self.zip = n
        self.sources = {}
        deps = json.loads(n.read(ROOT+'native-input-audit.json'))['dependencies']
        for name in ('HAL.cpp', 'TemperatureAdcDomain.h', 'HotendCoolers.cpp'):
            path, = [p for p in deps if p.endswith('/Repetier/'+name)]
            raw = (src/'Repetier'/name).read_bytes()
            member = ROOT+'build/sketch/'+name
            assert member not in n.namelist() and sha256(raw).hexdigest() == deps[path]
            assert a.read(member) == f'#line 1 "{path}"\n'.encode() + raw
            self.sources[member] = raw

    def read(self, member):
        return self.sources[member] if member in self.sources else self.zip.read(member)


def reject(call):
    try:
        call()
    except AssertionError:
        return
    raise AssertionError('mutation accepted')


def compare(inputs, tools, ref, *, rev=REV, stack_check=None):
    sys.path.insert(0, str(tools))
    import linked_ownership as owner
    import linked_publication as publication
    import linked_response as response
    import linked_structure as structure
    from lease_gpio_latency import gpio_latency
    from lease_response_bound import compose

    def tool(name):
        return runpy.run_path(str(tools/(name+'.py')))

    fg = tool('contextual-stack-diagnostic')['fg']
    irq = tool('irq-mask-cfg')
    code = tool('startup-stack')['elf_text'](inputs.read(ROOT+'build/Repetier.ino.elf'))
    listing = inputs.read(ROOT+'disassembly.txt').decode()
    symbols = inputs.read(ROOT+'symbols.txt').decode()
    ins, tables, labels = fg.decode_linked(listing, BOARD, code)
    assert len(tool('switch-table-guards')['prove_tables'](ins, tables, labels, fg.target)['tables']) == 13
    entries = response.transfer_entries(ins, tables, fg.target)
    vectors = irq['inventory'](inputs, BOARD, constant_pwm=True)
    mask = tool('foreground-irq-masks')['inventory'](inputs, BOARD, fg, irq, price_eeprom=True)
    assert structure.inventory(BOARD, vectors)
    if rev==REV:
        assert structure.terminal(BOARD, mask)
    else:
        assert structure.crossing(BOARD, ref) and structure.terminal(BOARD, mask, ref)
    assert json.loads(json.dumps(vectors)) == ref['interrupts']
    assert json.loads(json.dumps(mask)) == ref['foregroundMask']
    terminal = mask['terminalHeaterOffProof']
    gpio = gpio_latency(BOARD, ins, labels, fg.target, require_priority_fallback=True)
    assert gpio == response.raw_cuts(BOARD, code, symbols, terminal) == ref['leaseGpio']
    # The canonical digest selects the reviewed address set only. Native
    # instructions, stores and terminal paths come from the second image.
    row = dict(foregroundMask=mask, interrupts=vectors, leaseGpio=gpio, hashes=ref['hashes'])
    response.timers(code, symbols, ins, tables, fg.target, mask, vectors)
    sites = response.direct_writes(mask, vectors)
    direct = owner.direct(BOARD, code, ins, row, vectors)
    roles = owner.indirect(BOARD, code, ins, labels)
    owner.pending_steps(code, ins, symbols, entries, roles)
    review = ref['reviewedImageOwnership']
    assert [list(pin) for pin in owner.step(BOARD, code, ins, symbols, entries)] == review['stepPins']
    assert response.digest(sites) == review['writeSiteSha256']
    assert owner.digest(direct) == review['directSha256']
    assert owner.digest([(p, response.word(code, p), role) for p, role in roles.items()]) == review['indirectSha256']

    priced = response.charged(row)
    result = compose(priced)
    assert compose(row) == ref['conditionalLeaseResponse']
    assert response.envelope(priced['foregroundMask'], vectors, gpio) == result['fromCompareEqualityCycles']
    # The canonical listing fingerprint stays with the canonical report.
    expected = ref['checkedLeaseResponse'].copy()
    assert expected.pop('inputDigest') == structure.listing_digest(BOARD, ref)
    assert dict(result, gpio=gpio, eeprom=mask['eepromAdmission'], directWrites=response.digest(sites)) == expected
    progress = tool('progress-grant-bound')['verify'](ins, labels, fg.target, irq['cost'], mask)
    row['progressGrantDiagnostic'] = dict(progress, verified=True)
    row['progressGrantBound'] = publication.verify(BOARD, row, code, symbols, ins, entries)
    row['renewBound'] = tool('renew-bound')['audit'](listing)
    assert publication.accepted(BOARD, row)
    assert all(row[k] == ref[k] for k in ('progressGrantBound', 'progressGrantDiagnostic', 'renewBound'))

    # Independent corruptions after archive checks, including a cut and a HIGH.
    def changed(pc):
        buf = bytearray(code)
        buf[pc] ^= 1
        return buf

    for offset in (10, 12):
        reject(lambda: response.raw_cuts(BOARD, changed(terminal['leaf']+offset), symbols, terminal))
    for site in progress['pwmHighSites']:
        reject(lambda: publication.verify(BOARD, row, changed(int(site, 16)), symbols, ins, entries))
    reject(lambda: compose(dict(row, foregroundMask=dict(mask, unresolvedContexts=1))))
    reject(lambda: compose(dict(row, interrupts={**vectors, 25: dict(vectors[25], interruptOpenSites=1)})))
    if stack_check is not None:
        stack_check(inputs, tools, ref, fg, code, ins, labels, symbols, vectors)
    print('X44_NATIVE_HEATER', rev, 'contexts', mask['contexts'], 'MMIO', len(direct),
          'indirect', len(roles), 'lease', result['fromCompareEqualityCycles'],
          'grant', progress['progressCheckToGrantCycles'], 'controls 6 releaseProof=False')


def run(src, arduino, native):
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    assert tuple(map(digest, (arduino, native))) == PINS
    tools = src/'tools/task0034'
    fingerprint = sha256()
    for path in sorted(tools.glob('*.py')):
        fingerprint.update(path.name.encode()+b'\0'+sha256(path.read_bytes()).digest())
    assert fingerprint.hexdigest() == TOOLS
    with ZipFile(arduino) as a, ZipFile(native) as n:
        raw = a.read('a73-linked.json')
        assert sha256(raw).hexdigest() == REPORT
        report = json.loads(raw)
        assert report['merge'] == REV and report['releaseProof'] is True
        summary = json.loads(n.read('summary.json'))
        assert summary['sha'] == REV and not summary['failures']
        assert a.read(ROOT+'symbols.txt') == n.read(ROOT+'symbols.txt')
        compare(Native(src, a, n), tools, report['boards'][BOARD])


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(p).resolve() for p in sys.argv[1:]))
