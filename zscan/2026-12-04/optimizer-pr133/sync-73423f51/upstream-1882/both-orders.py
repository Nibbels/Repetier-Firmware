from pathlib import Path
import importlib.util
import json
import sys
from hashlib import sha256

src = Path(sys.argv[1])
board = 'RF2000v2'
archive = Path(sys.argv[2])
inputs = Path(sys.argv[3])
assert sha256(archive.read_bytes()).hexdigest() == '4b699e78d6396391b9af2d83507c46ca32c2907da279e9f8fb2f950232f5218f'
assert json.loads((inputs / 'summary.json').read_text())['sha'] == 'b168c1a5604b3b05fe3c98d2b9ed087341d03975'
sys.path.insert(0,str(src))
spec = importlib.util.spec_from_file_location('debt',src / 'advance-debt-linked.py')
debt=importlib.util.module_from_spec(spec)
spec.loader.exec_module(debt)
el=debt.load_energy()
mod=el.load_interpreter(inputs)
from foreground_fixture import required_layout
from dms_foreground import required_layout as dms_layout
from command_foreground import required_layout as command_layout
from planner_foreground import required_layout as planner_layout
from nested_e_linked import replay_checked_commands
from usart_tx import UsartTx
el.original_layout(inputs/board/'build/Repetier.ino.elf',
    {**required_layout(board),**dms_layout(),**command_layout(),**planner_layout()})
img=mod.Image(archive,board)
irq=json.loads((inputs/'task0032/irq-cpu.json').read_text())['boards'][board]
transport=json.loads((inputs/'task0032/linked-transport.json').read_text())['boards'][board]
flags=UsartTx.flags
counts = {}
def sensitivity(order):
    def tied_flags(self,cycle,end=None):
        pending=self.next_event
        before=(self.txc,self.udre)
        try:
            return flags(self,cycle,end)
        except AssertionError:
            assert board=='RF2000v2' and cycle==pending==self.last_event==1962944
            assert end == 1962945 and before == (True,False) and (self.txc,self.udre)==(True,True)
            counts[order]=counts.get(order,0)+1
            return 0x40 if order=='event-after-read' else 0x60
    UsartTx.flags=tied_flags
    rows=replay_checked_commands(mod,img,irq,transport,False,command_modes=('binary-v2',))
    assert len(rows)==1 and counts[order]==1
    print(order, 'complete', rows[0]['actualTx']['wireBytes'],flush=True)
    (inputs.parent/(order+'.json')).write_text(json.dumps(rows,sort_keys=True))
    return rows
after, before = (sensitivity(order) for order in ('event-after-read', 'event-before-read'))
assert after == before
expected = '4b66bb90881a01abfcf690151682b0b49f21d067061ca533176a927c52056055'
assert sha256(json.dumps(after, sort_keys=True).encode()).hexdigest() == expected
print('Identical diagnostic rows:', expected)
