"""Independent application and LTO pins for the two single-hotend diagnostics.

Only run as part of task0032-single-cut.py on a trusted fresh build.
The canonical four-board qualification gate is neither called nor changed.
"""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch

REFERENCE = '0fc2cbc951f9b37ade708c03baea22b35a63c94d'
SINGLE = 'RF2000-Single'
CONTROL = 'RF2000-X44'
# Direct PC/target/bytes, indirect PC/word/role, volatile object expressions.
PINS = {
    SINGLE: ('50d51c9a7b57eb180ef2fead53dc31e6caa8099fcd68abbe8cbcefbe4ce1a7f8',
             '3ac46c5aee822040db692db0b47fc9354ff52ccaabf9cf0d926ddd42aa410115',
             'dc820a7a04be62f5a85b97d106d22c8ab7be12eed39c4fcbe8e344dc0677b215'),
    CONTROL: ('2c970ecd29c826ddd2d5023256b5f02efe74f04ee2209f572f155e586aea147c',
              '9e8671cc23e187adcb5e3180379dc5abbea0d155196b440edf12d1171d5bb1cd',
              'ac6508d796c589d2dc3c12772eea14000537f874532e3eef6f987b2dc2f7e263'),
}
SINGLE_WRITES = '3ae4ed05f5464f999af081e7a50aa6c0c310e1584dc2e7c991612bdaa6ddc780'


def review(reference, tools, pair, z, board, row, code, symbols, ins, labels, tables, target, progress, source):
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=reference, text=True).strip()

    assert git('rev-parse', 'HEAD') == REFERENCE and not git('status', '--porcelain')
    cfg = reference.resolve()/'tools/task0034'
    sys.path.insert(0, str(cfg))
    import linked_ownership as owner
    import linked_response as response
    import linked_structure as structure
    for module in (owner, response, structure):
        assert Path(module.__file__).resolve().parent == cfg
    assert source == structure.SOURCE
    assert row['hashes']['build/Repetier.ino.hex'] == pair['EXPECTED'][board]
    store = runpy.run_path(str(Path(__file__).with_name('task0032-single-stores.py')))
    assert store['profile'](code, ins, labels, symbols) == store['INPUTS'][board]
    rtl = runpy.run_path(str(cfg/'review-lto-stores.py'))
    with tempfile.TemporaryDirectory() as work:
        image, marked = rtl['replay'](z, board, tools.resolve(), Path(work))
    assert image[:len(code)] == code
    entries = response.transfer_entries(ins, tables, target)
    irq = {int(k):v for k,v in row['interrupts'].items()}
    # Both single-tool sources select the same physical set of peripheral
    # stores here. Require every compiler destination to confirm this
    # hypothesis on its own ELF, including cold stores. No cross-board PCs.
    literals = owner.literal_sites(CONTROL, labels)
    with patch.dict(structure.START_STOP, {SINGLE:(0x50aa,)}), \
         patch.dict(response.WRITES, {SINGLE:SINGLE_WRITES}), \
         patch.object(owner, 'literal_sites', lambda b, names: literals.copy()):
        direct = owner.direct(board, code, ins, row, irq)
        roles = owner.indirect(board, code, ins, labels)
    counts, volatile = rtl['classify'](marked, ins, roles)
    assert counts == dict(object=4740 if board == SINGLE else 4746, mmio=26, step=1, pendingSteps=2)
    assert len(volatile) == 124
    indirect = [(p, response.word(code,p), role) for p,role in roles.items()]
    assert tuple(map(owner.digest, (direct, indirect, volatile))) == PINS[board]
    owner.pending_steps(code, ins, symbols, entries, roles)
    owner.step(board, code, ins, symbols, entries)

    # The short BREQ is specific to the Solo link of this pair. Preserve
    # the RF2000 WDI and heater pin checks and both actual control flows.
    pub = pair['adapted'](cfg/'linked_publication.py', "if board == 'RF1000':",
                          "if board in ('RF1000', 'RF2000-Single'):", 'single_publication')
    pub.PATHS[SINGLE] = (0x110c8,0x110f8,0x111f2, (0x10ac6,0x10aca), (0x10bce,0x10bdc), 557,385,719,176)
    data = dict(row, interrupts=irq, progressGrantDiagnostic=dict(verified=True, **progress))
    assert pub.verify(board, data, code, symbols, ins, entries) == progress
    start, _, grant, wdi, highs, *_ = pub.PATHS[board]
    for pc in (start-16, start-6, start+4, grant, *wdi, *highs):
        broken = bytearray(code)
        broken[pc] ^= 1
        try:
            pub.verify(board, data, broken, symbols, ins, entries)
        except AssertionError:
            continue
        raise AssertionError((board, 'publication mutation accepted', hex(pc)))
    for pc in literals:
        bad = dict(roles)
        bad[pc] ^= 1
        try:
            rtl['classify'](marked, ins, bad)
        except AssertionError:
            continue
        raise AssertionError((board, 'wrong register accepted', hex(pc)))
    print('OWNERS', board, row['hashes']['build/Repetier.ino.elf'], 'direct', len(direct),
          'indirect', len(roles), 'LTO', counts, 'guard', progress, 'rejected', len(literals)+8,
          'releaseProof=False', flush=True)
