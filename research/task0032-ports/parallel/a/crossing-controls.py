"""Only the fast geometry and erasure controls. Same CLI as verify-crossing.py."""
from pathlib import Path
from runpy import run_path

if __name__=='__main__':
    run_path(str(Path(__file__).with_name('verify-crossing.py')))['main'](controls_only=True)
