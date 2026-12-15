"""Reproduce the 468-pair short-segment host comparison on the PR 288 sources.

Supply a checkout with Repetier tree ead27a8f and an unused directory
outside Git for the snapshots and results. These are host observations.
"""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    source, work = (Path(s).resolve() for s in sys.argv[1:])
    here = Path(__file__).resolve().parent
    assert not work.is_relative_to(here.parents[2]) and not work.is_relative_to(source)
    tree = subprocess.check_output(['git', '-C', source, 'rev-parse', 'HEAD:Repetier'], text=True)
    assert tree.strip() == 'ead27a8f9e987f7db23bef6cb49dcd14177988f2'
    subprocess.run(['git', '-C', source, 'diff', '--quiet', 'HEAD', '--',
                    'Repetier', 'research', 'tests'], check=True)
    work.mkdir(parents=True, exist_ok=False)
    for name in ('compare.py', 'summary.py', 'observe.py', 'shallow.py'):
        shutil.copyfile(here/name, work/name)
    for name, args in [('compare.py', [source]), ('observe.py', []), ('shallow.py', [])]:
        subprocess.run([sys.executable, '-B', name, *args], cwd=work, check=True)
    for name, digest in (
        ('summary.json','834a9defea0d71cde7fd5347e7fc91db3520f1b1a5a138ee5348af9b0dd0ef9e'),
        ('admission.json','95b32f53c908b031526d59e54c46c181e035e4543449beb71a981e3c10f31ae9'),
        ('shallow-summary.json','34d0fa089fb8f2c2ad8d5965ede3f1365e94ffd15d8a40f321bc7ada381fb927'),
    ):
        assert hashlib.sha256((work/name).read_bytes()).hexdigest() == digest, name


if __name__ == '__main__':
    main()
