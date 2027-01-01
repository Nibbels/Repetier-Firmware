"""Finite RF2000-X44 M112 admission at the two EEPROM phases, image #3003."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from parallel.d import recheck

BOARD = recheck.BOARD
MODULES = """advance-debt-linked advance_arrival advance_chain_linked advance_service
avr_peripherals command_foreground current-direct-energy-linked current-stop-tail-linked
current-transport-linked dms_foreground ecmp_float_linked ecmp_rounding_proof foreground_fixture
g1_cost_partition mesh_fault_linked mesh_host_credit mesh_lcd_gpio mesh_live_linked mesh_powered
mesh_profile_seed nested_e_linked peripheral_fixture planner_foreground printline_layout
reset_replay thermal_layout timer0_compare twi_peripheral uart_fifo2 usart_rx usart_tx""".split()
PIN = 'a4e61596dbbb38a229ef361b92f657697fec7b006cd507f64d01ef79b2646e7c'


def load(source):
    files = ['Repetier/Ui.h','research/task0032-step-output/linked_timer1.py',
             'tools/avr-motion-diagnostics/linked_motion.py']
    files += ['tools/task0032/'+name+'.py' for name in MODULES]
    assert sha256(b''.join(p.encode()+b'\0'+sha256((source/p).read_bytes()).digest()
                           for p in sorted(files))).hexdigest()==PIN
    sys.path.insert(0,str(source/'tools/task0032'))
    return runpy.run_path(str(source/'tools/task0032/advance-debt-linked.py'))['load_energy']()


def witness(log):
    tag = 'Mesh live first failure '
    rows = (json.loads(l[len(tag):]) for l in log.splitlines() if l.startswith(tag))
    one, = (r for r in rows if r['board']==BOARD)
    return one


def inputs(source,archive,root):
    el = load(source)
    from foreground_fixture import required_layout
    from dms_foreground import required_layout as dms_layout
    from command_foreground import required_layout as command_layout
    from planner_foreground import required_layout as planner_layout
    with ZipFile(archive) as z:
        assert json.loads(z.read('summary.json'))['sha']==recheck.SHA
        irq = json.loads(z.read('task0032/irq-cpu.json'))['boards'][BOARD]
        tx = json.loads(z.read('task0032/linked-transport.json'))['boards'][BOARD]
        ci = witness(z.read('task0032/linked-advance-debt.log').decode())
        for part in ('Repetier.ino.elf','sketch/ExtrusionCompensation.h','sketch/PreparedDirectProfile.h'):
            z.extract(BOARD+'/build/'+part,root)
    elf = root/BOARD/'build/Repetier.ino.elf'
    assert sha256(elf.read_bytes()).hexdigest()==irq['17']['conditionalOwnCpuBudget']['elfSha256']==tx['elf_sha256']
    with patch.object(el.sl.lt,'BOARDS',(BOARD,)):
        mod = el.load_interpreter(root)
    el.original_layout(elf,{**required_layout(BOARD),**dms_layout(),**command_layout(),**planner_layout()})
    return ci,(mod,mod.Image(archive,BOARD),irq,tx)


def late(mesh,state,ci):
    stream = StringIO()
    try:
        with redirect_stdout(stream):
            mesh.replay_fault_case(*state,'M112','early',True)
    except AssertionError as fault:
        tb = fault.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        assert tb.tb_frame.f_code is mesh.FaultWitness.finish.__code__ and tb.tb_lineno==156
        w = tb.tb_frame.f_locals['self']
    else:
        raise AssertionError('missing 107 ms failure')
    assert witness(stream.getvalue())==ci
    assert ci['cycle']==1724239 and ci['instruction']['pc']=='0x334d8'
    assert ci['rxWireFrames']==ci['rxUdrReads']==20 and not ci['rxDropped']
    assert not ci['irqEnabled'] and ci['vector'] is None and not ci['state']['UsbSerial::lossFlags_']
    assert w.powered and w.reset==0x70a0 and ci['twiPhase']=='idle'
    assert w.fg.dms.twi.transaction is None and w.eeprom.pending is None
    # The physical STOP is complete. Firmware still owns the zero-length
    # address probe until TwiTransfer::service observes that STOP.
    fg,c = w.fg,w.fg.c
    owner = fg.dms.external_owner(c.symget('TwiTransfer::active_',2))
    frame = fg.dms.external_frames[-1]
    assert frame['owner']==owner and 'completion' not in frame and not fg.dms.external_resets
    assert c.symget('TwiTransfer::activeBuffer_',2)==owner+4
    assert c.mem[owner+10]==5 and c.mem[owner+8]==0
    assert not any(c.mem[w.offset:w.offset+14])
    assert bytes(c.mem[w.mesh:w.mesh+w.mesh_size])==w.mesh_initial
    write,*polls = fg.dms.twi.transactions
    assert frame['id']==polls[-1]['id'] and not ci['twiControl']&16
    header = mesh.verify_header_program(w.eeprom,write['stopComplete'],polls,ci['cycle'],False)
    assert header['committedImageVerified'] and not header['finalPollAck']
    assert header['lastPollStop']<header['readyCycle']<ci['cycle']
    power = w.fg.peripherals.power
    assert w.fg.c.mem[power.duty]==255 and w.fg.c.mem[0x25]&16 and w.fg.c.mem[0x71]==2
    assert len(power.grants)==len(power.deadlines)==len(w.fg.peripherals.watchdog_resets)==1
    power.check_live()
    read = ci['rxLastReads'][-1]
    return dict(pollOwner=owner,pollState=c.mem[owner+10],stop=header['stopCycle'],lastPoll=header['lastPollStop'],ready=header['readyCycle'],
                entry=ci['cycle'],afterReady=ci['cycle']-header['readyCycle'],read=read['readComplete'],
                wireToEntry=ci['cycle']-read['complete'],grant=power.grants[0]['maskCycle'],
                leftTicks=power.min_left,maximumReadAge=max(b['readComplete']-b['complete']
                                                        for b in w.fg.clock.rx.reads))


def early(mesh,state):
    with redirect_stdout(StringIO()):
        row, = mesh._fault_at(*state,'M112','early',True,106*16000)
    assert row['noDOR'] and not row['controlReadTies'] and row['endpointPc']=='0x70a0'
    assert len(row['actualRxReads'])==20 and row['poweredAdmission']['heaterPinHighAtEndpoint']
    ready = row['externalTransactions'][0]['stopComplete']+80000
    assert row['endpointCycle']<ready
    return dict(ready=ready,entry=row['endpointCycle'],beforeReady=ready-row['endpointCycle'],
                wireToEntry=row['wireCompleteToAdmissionCycles'],
                grant=row['poweredAdmission']['grant']['maskCycle'],
                leftTicks=row['poweredAdmission']['minimumObservedLeaseLeftTicks'],
                maximumReadAge=max(b['readComplete']-b['complete'] for b in row['actualRxReads']))


def check(source,archive):
    if not __debug__ or sha256(Path(archive).read_bytes()).hexdigest()!=recheck.PINS[0]:
        raise ValueError('enable assertions and use #3003')
    with TemporaryDirectory() as folder:
        ci,state = inputs(Path(source).resolve(),Path(archive).resolve(),Path(folder))
        import mesh_fault_linked as mesh
        late_row = late(mesh,state,ci)
        early_row = early(mesh,state)
        return dict(ms107=late_row,ms106=early_row,runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
