"""Replay RF2000 operator excerpts on a supplied canonical application artifact."""
import argparse
import itertools
import re
import subprocess
import shutil
import tempfile
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('driver',type=Path,help='S3.136 tuned-profile replay.py with credit_sender.py and cost_partition.py')
p.add_argument('fixture',type=Path,help='firmware fixture checkout with S3.136 powered-foreground.patch and tuned-fixture.patch')
p.add_argument('artifact',type=Path)
p.add_argument('slice',type=Path)
p.add_argument('out',type=Path,help='local private output directory (trace files contain toolpath)')
p.add_argument('--jobs',type=int,default=1)
args=p.parse_args()
args.out.mkdir(parents=True,exist_ok=True)
audit=Path(__file__).with_name('audit_slice.py')
excerpts={32:(30946,-.22853979468345642),60:(102255,.03870713710784912)}

def replay(case):
    n,advance,mode=case
    first,carry=excerpts[n]
    name=f'{n}-{advance}-{mode}'
    common=[sys.executable,'-B',str(args.driver),str(args.fixture),str(args.artifact)]
    options=['--slice',str(args.slice),'--first',str(first),'--count',str(n),'--carry',str(carry),'--powered','--format',mode,'--advance',str(advance)]
    def invoke(label,extra):
        trace=args.out/(label+'.json')
        result=subprocess.run([*common,str(trace),*options,*extra],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (args.out/(label+'.log')).write_text(result.stdout)
        if result.returncode==0:
            subprocess.run([sys.executable,'-B',str(audit),str(args.driver),str(args.slice),str(trace),str(args.out/(label+'-audit.json'))],check=True)
        return result
    result=invoke(name,[])
    if result.returncode==0:return
    # Only a specifically diagnosed empty-buffer frame-completion/UDR-store overlap.
    tie=re.search(r"usart_tx\.EmptyCompletionStore: \('TX event overlaps MMIO', (\d+), (\d+)\)\s*$",result.stdout)
    if not tie:result.check_returncode()
    for order in ('complete-before-store','store-before-complete'):
        override=['--store-cycle',tie[1],'--store-value',tie[2],'--store-order',order]
        invoke(name+'-'+order,override).check_returncode()

cases=[(n,35,mode) for n,mode in itertools.product(excerpts,('binary-v2','ascii'))]+[(n,0,'binary-v2') for n in excerpts]
# The driver presents every observed signed base/lead counter publication at
# the boundary of its top-level vector. Check the owning Timer1 on each event.
source=args.driver.read_text()
needle='        for j,(t,d) in enumerate(clock.base_stores):\n'
assert source.count(needle)==1
with tempfile.TemporaryDirectory() as tmp:
    patched=Path(tmp)/'replay.py'
    patched.write_text(source.replace(needle,needle+'            assert vector == 17, (vector,t,d)\n'))
    for helper in ('credit_sender.py','cost_partition.py'):
        shutil.copy2(args.driver.parent/helper,patched.parent/helper)
    args.driver=patched
    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        list(executor.map(replay,cases))
