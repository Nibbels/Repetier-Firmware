"""Private offline comparison on disposable source copies, no installation."""
from pathlib import Path
import argparse
import hashlib
import subprocess as sp
import sys
import tempfile
from policies import ROOT, POLICIES, planner

BASE = 'f1895773b9d61255afc4535dc4945d5165905d59'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('policy', choices=POLICIES)
    parser.add_argument('out', type=Path)
    parser.add_argument('avr_bin', type=Path)
    parser.add_argument('bootloader', type=Path)
    parser.add_argument('--board')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        source=Path(work)/'input'
        sp.run(['git','clone','-q','--local','--no-checkout',ROOT,source],check=True)
        def git(*args):
            return sp.check_output(['git',*args],cwd=source,text=True).strip()
        git('checkout','-q','--detach',BASE)
        path=source/'Repetier/MotionPlanner.cpp'
        assert path.read_text()==planner('stock')
        if args.policy!='stock':
            path.write_text(planner(args.policy))
            assert git('diff','--name-only')=='Repetier/MotionPlanner.cpp'
            git('-c','user.name=Diagnostic','-c','user.email=local@example.invalid',
                'commit','-qm','Disposable isolated measurement', '--', 'Repetier/MotionPlanner.cpp')
        print(args.policy,git('rev-parse','HEAD:Repetier'),hashlib.sha256(path.read_bytes()).hexdigest(),flush=True)
        extra=['--board',args.board] if args.board else []
        sp.run([sys.executable,'-B',source/'tools/task0039-native-build.py',args.out.resolve(),
                '--avr-bin',args.avr_bin.resolve(),'--bootloader',args.bootloader.resolve(),*extra],
               cwd=source,check=True)


if __name__=='__main__':
    main()
