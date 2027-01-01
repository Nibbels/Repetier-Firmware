"""X44 timing inputs for the second Task0032 review baseline."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

CURRENT = '1f6acee1620b7bbcfa29eea233b76f39011e60a2'
PINS = ('8b47f4e8edbf6537ed2f4f62ae912f1e442f9608bc302323a9fb4c83cab755c4',
        'bae30778c3fdd80fc294535cbef207846070944f1fc9b962dad0a75951904ee9')


def bind(paths):
    if not __debug__ or len(paths)!=2 or len(PINS)!=2:
        raise ValueError('enable assertions and supply Arduino #3002 then Native #1438')
    for path,pin in zip(paths,PINS,strict=True):
        if sha256(Path(path).read_bytes()).hexdigest()!=pin:
            raise ValueError(f'Unexpected X44 input {path}')
        with ZipFile(path) as z:
            info = json.loads(z.read('summary.json'))
            assert info['sha']==CURRENT and not info['failures']
            assert len(z.namelist()) == len(set(z.namelist()))
