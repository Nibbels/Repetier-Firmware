"""X44 Arduino #3000. Recheck the post-home pin choices on the current CI image."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbuild as build, wait_rxpins as pins, wait_rxprefix as prefix


def compare(result):
    """Match every field of the earlier report before labeling the new image."""
    if 'build' in result or 'archive' in result:
        raise ValueError('Expected an untagged result')
    reference = 'WAIT_RXPINS '+json.dumps(dict(result,build=2995),sort_keys=True)+'\n'
    prefix.accept('pins',reference.encode())
    return dict(result,build=3000,archive=build.CURRENT['CI_SHA'])


def run(source,previous,loader,objdump,archive,out,jobs):
    if not __debug__:
        raise ValueError('Active assertions required')
    with TemporaryDirectory() as work, patch.multiple(build.audit,**build.CURRENT), \
            patch.object(build.win.watch,'PINS',build.PINS):
        root = Path(work)/'app'
        build.audit.prepare(archive,root)
        result = pins.run(source,previous,loader,objdump,root,archive,out,jobs)
    return compare(result)


if __name__=='__main__':
    args = ArgumentParser(description=__doc__)
    for key in ("source","previous","loader","objdump","archive","out"):
        args.add_argument(key,type=Path)
    # The same reference folder is used for the all-high comparison.
    args.add_argument('--jobs',type=int,default=4)
    options = vars(args.parse_args())
    print('WAIT_RXCURRENT',json.dumps(run(**options),sort_keys=True))
