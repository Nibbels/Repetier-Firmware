"""Credit and append checks on #2995 with the original phase predictions."""
from pathlib import Path
import sys
from unittest.mock import patch
import tempfile

import joint_auto
import joint_credit138
import joint_dated
import joint_tail271
from solo_endpoint_audit import prepare
from solo_endpoint_inputs import PINS, FLASH, ELF
from solo_endpoint_stream import BUDGET


def validate(root, archive):
    with tempfile.TemporaryDirectory() as work:
        ref = Path(work)/'input'
        prepare(archive, ref)
        for file in ref.rglob('*'):
            if file.is_file():
                assert (root / file.relative_to(ref)).read_bytes() == file.read_bytes()


def main(case, args):
    assert case in ('N138','x45','phase29')
    script = joint_credit138 if case == 'N138' else joint_tail271
    with patch.multiple(joint_dated, PINS=PINS, ELF=ELF, FLASH=FLASH), \
         patch.object(joint_auto, 'PATH_BUDGET', BUDGET), patch.object(script, 'validate', validate):
        if len(args) == 1:
            log = Path(args[0])
            data = log.read_text().splitlines()
            assert [s for s in data if s.startswith('ARDUINO SOLO ')] == ['ARDUINO SOLO ' + ELF]
            assert [s.split()[1] for s in data if s.startswith('APPEND ')] == ([] if case == 'N138' else [case])
            script.audit(log, entry_pc='0xe7a0')
        else:
            with patch.object(sys, 'argv', [script.__file__, *args]):
                if case == 'N138':
                    script.run()
                else:
                    script.run(case)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3, 8):
        raise SystemExit('Supply N138|x45|phase29, then FW2992 OBS ZIP2992 SHA2992 prepared-dir ZIP2995 or LOG')
    main(sys.argv[1], sys.argv[2:])
