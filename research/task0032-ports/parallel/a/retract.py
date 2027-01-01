"""Replay the closed G1/M400 mesh pair from B on the linked X44 executor.

Inputs: directory parallel/b at 60c16d1e, firmware checkout, archive and
expected SHA-256, 'before' or 'after'. Software service model, no IRQ timing.
"""
from hashlib import sha256
from pathlib import Path
import sys
import types
from zipfile import ZipFile

B = '60c16d1eca19c3043942773b6e27ff15f11cfa28'
FILES = {
    'images':'df7e5c91fa4dd656069c055ae3192ce47bf15afe3dbf913788b2ac712bdef71f',
    'planned':'d76c4eaf5a8679c212ed7299695d4f56046c37c6ad719f1f8ca8748a17720ba1',
    'balance':'d18bbc6a34f812d76208b51027429b5be68d4f950466c5a433c8138073aecfb4',
    'mesh_pair':'e96320de8099f701c073f62c91983fa98a68ab2633793eef4c9ff8b168f5361b',
}


def run(directory, checkout, archive, digest, mode):
    assert __debug__ and mode in ('before','after')
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(root))
    import solo_handoff as hand
    assert sha256(Path(archive).read_bytes()).hexdigest() == digest
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        print('ELF',sha256(z.read(hand.BOARD+'/build/Repetier.ino.elf')).hexdigest(),flush=True)
    img = hand.cold_boot.linked.Image(archive,hand.BOARD)
    assert img.addr('Printer::extrusionOutput') == hand.E
    assert img.find('recalculateZCompensation(') == 0x7442
    move = img.find('StepExecutor::performQueueMove(')
    drain = img.find('ExtrusionOutput::drain(')
    assert (move,drain) == ((0x313ca,0x2eeb0) if mode=='before' else (0x31364,0x2ee4a))
    assert img.code[0x7910][1:3] == ('sts', ('0x07DA','r22'))
    assert img.code[0xb372][1:3] == ('call', ('0x7442',))
    # Adapt two addresses and the oracle only. The original, hash-bound
    # fixture checks both travels, DIR, pulse widths, queue and carry.
    package = types.ModuleType('b_retract')
    package.__path__ = []
    sys.modules[package.__name__] = package
    for name,pin in FILES.items():
        path = Path(directory).resolve()/(name+'.py')
        raw = path.read_bytes()
        assert sha256(raw).hexdigest()==pin
        text = raw.decode()
        if name == 'planned':
            assert text.count('0x313ca')==1
            text = text.replace('0x313ca',hex(move))
        if name in ('balance','mesh_pair'):
            assert '0x2eeb0' in text
            text = text.replace('0x2eeb0',hex(drain))
        if name=='mesh_pair' and mode=='after':
            old = 'extra, rem = divmod(280*balance.RATIO, UNITS)\n    assert fwd==280+extra==293'
            assert text.count(old)==1
            text = text.replace(old,'rem = 0\n    assert fwd==280')
        mod = types.ModuleType(package.__name__+'.'+name)
        mod.__file__,mod.__package__ = str(path),package.__name__
        setattr(package,name,mod)
        sys.modules[mod.__name__] = mod
        exec(compile(text,str(path),'exec'),mod.__dict__)
    row = package.mesh_pair.evaluate(img,checkout)
    assert row['net']==(13 if mode=='before' else 0)
    print(mode,row,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    run(*sys.argv[1:])
