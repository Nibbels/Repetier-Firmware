"""Prepare the exact failed #1893 attempt for its independent diagnostic only."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('archive',type=Path)
p.add_argument('source',type=Path,help='Task0032 firmware fixture checkout')
p.add_argument('tuned',type=Path,help='S3.136 tuned-profile directory')
p.add_argument('out',type=Path)
a=p.parse_args()
a.out.mkdir(exist_ok=True,parents=True)
digest=lambda b:hashlib.sha256(b).hexdigest()
fail="host/task0032-refill-arrival: Command '['/usr/bin/python3', '/home/runner/work/Repetier-Firmware/Repetier-Firmware/tests/task0032-refill-arrival.py']' returned non-zero exit status 1."
assert digest(a.archive.read_bytes())=='52a74f6c2796c3989655a37cbeedf9abe3545aa4adf75a9040183b356c65960a'
with ZipFile(a.archive) as raw:
    meta=json.loads(raw.read('summary.json'))
    assert meta['sha']=='d259b0805b3c1554ae595702d1fc867f0a850eca' and meta['failures']==[fail]
    assert 'task0032/linked-transport.json' not in raw.namelist()
    # Keep the exact failing hosted status and validate the same source-specific
    # ELF, disassembly and vector guards in the local per-image transport walk.
    path=a.source.resolve()/'tools/task0032/current-transport-linked.py'
    script=path.read_text()
    old='assert not summary["failures"] and summary["build_profile"]=="standard-recovery"'
    assert script.count(old)==1
    new='assert summary["failures"]=='+repr([fail])+' and summary["build_profile"]=="standard-recovery"'
    namespace={'__file__':str(path),'__name__':'t32_exact_local_uart_walk'}
    exec(compile(script.replace(old,new),str(path),'exec'),namespace)
    linked=namespace['analyze'](raw.read)
    with ZipFile(a.out/'diagnostic.zip','w',compression=ZIP_DEFLATED) as z:
        z.writestr('summary.json',raw.read('summary.json'))
        z.writestr('task0032/linked-transport.json',json.dumps(linked))
        for board in linked['boards']:
            name=board+'/build/sketch/ExtrusionCompensation.h'
            z.writestr(name,raw.read(name))
        for file in ('symbols.txt','disassembly.txt','build/Repetier.ino.elf','build/Repetier.ino.hex'):
            name='RF2000/'+file
            z.writestr(name,raw.read(name))
driver=(a.tuned/'replay.py').read_text()
old="and not meta['failures']"
assert driver.count(old)==1
driver=driver.replace(old,'and meta["failures"]=='+repr([fail]))
driver=driver.replace('    out.write_text(','''    result['hostedWorkflowFailures']=meta['failures']
    out.write_text(''')
(a.out/'replay.py').write_text(driver)
for helper in ('credit_sender.py','cost_partition.py'):
    (a.out/helper).write_bytes((a.tuned/helper).read_bytes())
