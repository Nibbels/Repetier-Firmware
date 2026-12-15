#!/usr/bin/env python3
"""Independent directed tests of the existing candidate CPU/dispatch APIs.

Synthetic instruction programs use the production interpreter. Selection-only
test doubles supply pending IRQ predicates, not another opcode/peripheral
executor. Real linked OVF handlers additionally exercise actual caller frames,
all 128 lower SREG combinations, nonzero r1, RAMPZ and EIND on all four images.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestImage:
    def __init__(self, code, rx_size=128):
        self.initial = bytearray(0x2200)
        self.code = code
        self.labels = {}
        self.step_pins = {}
        self.foreground_initial = {'scope': 'synthetic control fixture'}
        self.symbols = {'Printer::extrusionOutput': 0x800200, 'UsbSerial::rx_': 0x800300,
                        'UsbSerial::lossFlags_': 0x800410, 'UsbSerial::tx_': 0x800420,
                        'commandQueue': 0x800500}
        self.sizes = {'Printer::extrusionOutput': 17, 'UsbSerial::rx_': rx_size + 2,
                      'UsbSerial::lossFlags_': 1, 'UsbSerial::tx_': 66, 'commandQueue': 5}

    def addr(self, name):
        return self.symbols[name] & 0xffff


class PendingPredicate:
    """Only a controlled admission predicate; no hardware claim."""
    current = None
    foreground_active = False
    e_due = None
    # The synthetic programs exercise dispatch only and contain no E timer owner.
    arm_sites = frozenset()
    start_clear = None
    def __init__(self, vector=23):
        self.vector = vector
        self.now = 0
        self.deadline_writes = []
        self.watchdog_resets = []
    def advance(self, now):
        assert now >= self.now
        self.now = now
    def get(self, name, size=1):
        assert name == 'elapsedMs'
        return 0
    def select(self):
        return self.vector
    def read(self, addr, now, end, operation=None, pc=None):
        return None
    def write(self, addr, value, now, pc=None):
        return False


class NoRx:
    pending = False
    def advance(self, now):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument('--images', type=Path)
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()
    start = time.monotonic()
    sys.path[:0] = [str(args.source/'tools/task0032'), str(args.source/'research/task0032-step-output')]
    lt = load('candidate_loader', args.source/'research/task0032-step-output/linked_timer1.py')
    mod = lt.load_interpreter()
    from nested_e_linked import NestedE, initialize_rx, receiver_result
    from foreground_fixture import Foreground, main_entry, enter_main_frame
    from peripheral_fixture import WarmPeripherals
    sha = lambda data: hashlib.sha256(data).hexdigest()
    watched = ('research/task0032-step-output/linked_timer1.py', 'tools/task0032/nested_e_linked.py',
               'tools/task0032/foreground_fixture.py', 'tools/task0032/peripheral_fixture.py',
               'tools/task0032/ecmp_float_linked.py')
    result = dict(scope=__doc__, sourceFiles={p:sha((args.source/p).read_bytes()) for p in watched},
                  imageZipSha256=sha(args.images.read_bytes()) if args.images else None,
                  driverSha256=sha(Path(__file__).read_bytes()),
                  tests={}, findings=[], releaseProof=False)

    def record(name, fn):
        try:
            value = fn()
            result['tests'][name] = dict(status='PASS', result=value)
            print(name, 'PASS', flush=True)
        except Exception:
            result['tests'][name] = dict(status='FAIL', exception=traceback.format_exc())
            print(name, result['tests'][name]['exception'], flush=True)
        if args.out:args.out.write_text(json.dumps(result, indent=2)+'\n')

    def context(c):
        return (c.pc, c.sp, c.return_stack[:], bytes(c.r), c.sreg,
                bytes(c.mem[0x5b:0x5d]), bytes(c.mem[c.sp+1:0x2200]))

    def foreground(code, *, started=True, pending=23, defer=False, rx_size=128):
        c = mod.CPU(TestImage(code, rx_size))
        c.pc = 0x100
        c.sreg = 0xd5
        c.mem[0xc1] = 0x98
        c.mem[0x6f] = 2
        c.pushreturn(0x400)
        c.r[17]=45  # Independent literal for the new decoded host slot ABI.
        p = PendingPredicate(pending)
        clock = NestedE(c, defer, peripherals=p)
        clock.rx = NoRx()
        fg = Foreground.__new__(Foreground)
        fg.c, fg.clock, fg.peripherals = c, clock, p
        fg.prelude = fg.head = 0x100
        fg.crt_return = 0x400
        fg.main_sp=c.sp
        fg.stride_reg,fg.stride_uses="r17",[]
        fg.started, fg.finished = started, False
        fg.t1_due = 0
        fg.may_finish = lambda:False
        fg.rounds = fg.executed = 0
        fg.mask_start = None
        fg.masked_intervals = []
        fg.slices, fg.interruptions, fg.active = [], [], []
        fg.calls = {}
        fg.thermal = 0x300
        fg.feed = 0x302
        fg.init_rx_observer()
        clock.foreground = fg
        return c, clock, fg

    def rx_payload_retirement(size):
        # Same AVR consumer sequence as the linked images. The peek may touch
        # precisely the byte/value that will be consumed; it never publishes.
        code = {0x100:(2,'ld',('r20','Z'),''),
                0x110:(2,'ld',('r22','Z'),''),
                0x112:(2,'subi',('r24','0xFF'),'')}
        if size == 128:
            code[0x114]=(2,'andi',('r24','0x7F'),'')
            store=0x116
        else:
            assert size == 256
            store=0x114
        code[store]=(4,'sts',(hex(0x300+size+1),'r24'),'')
        count=size+2  # Include the last slot and wrap through indices 0 and 1.
        def run(fault):
            c,clock,fg = foreground(code,rx_size=size)
            fg.commands = fg.planner = None
            rx = clock.rx
            rx.reads = []
            rx.report = lambda:{'lostByteIds':[]}
            for i in range(count):
                index = i % size
                after = (index+1) % size
                byte = 35 + i%3
                start = 10*i
                rx.reads.append(dict(value=byte,readComplete=start))
                clock.rx_invocations += 1
                c.mem[fg.rx_base+index] = byte
                c.mem[fg.rx_base+size] = after
                fg.observe_rx_read(0x100,start+1,index,byte)
                if i==1 and fault=='dropped':
                    continue
                if i==1 and fault=='early-load':
                    rx.reads[-1]['readComplete'] = start+5
                if not (i==1 and fault=='peek-only'):
                    fg.observe_rx_read(0x110,start+3,index^int(i==1 and fault=='wrong-index'),byte)
                if i==1 and fault=='double-load':
                    fg.observe_rx_read(0x110,start+4,index,byte)
                if i==count-1 and fault=='unpublished':
                    break
                fg.observe_rx_tail(store,start+6,index if i==1 and fault=='wrong-tail' else after)
                c.mem[fg.rx_base+size+1] = after
                if i==1 and fault=='duplicate':
                    fg.observe_rx_tail(store,start+7,after)
                if i==1 and fault=='wrong-data':
                    rx.reads[-1]['value'] ^= 1
            assert receiver_result(c,clock)['softwareRingConsumedBytes']==count
            assert len(fg.rx_data_reads)==2*count and len(fg.rx_reads)==count
            end=10*(count-1)
            assert fg.rx_reads[-1]==dict(cycle=end+6,index=1,value=35+(count-1)%3,loadCycle=end+3)
        run(None)
        faults=('peek-only','dropped','double-load','duplicate','wrong-index','wrong-tail',
                'wrong-data','early-load','unpublished')
        for fault in faults:
            try:
                run(fault)
            except AssertionError:
                continue
            raise AssertionError(('receiver observer accepted fault',fault))
        return dict(frames=count, payloadReads=2*count, retirements=count, rejected=list(faults))
    record('rx_tail_publication_separates_payload_peeks_and_retirements',lambda:rx_payload_retirement(128))
    record('rx_byte_wrap_separates_payload_peeks_and_retirements',lambda:rx_payload_retirement(256))

    def warm_main_contract():
        # Synthetic control flow, with independently specified instruction
        # words for all four authenticated prologue shapes. No ELF claim.
        def image(frame):
            framed=bool(frame)
            code={0x80:(4,'call',('0x100',),''),0x100:(2,'nop',(), '')}
            flash=bytearray(0x200)
            pc=0x100
            if framed:
                saved=[('push',('r28',),0x93cf),('push',('r29',),0x93df)]
                rcall=('rcall',('.+0',),0xd000)
                zero=('push',('r1',),0x921f)
                reserve={4:[zero,zero],5:[rcall],13:[rcall]*3+[zero]*2}[frame]
                for op,reg,word in saved+reserve+[
                        ('in',('r28','0x3d'),0xb7cd),('in',('r29','0x3e'),0xb7de)]:
                    code[pc]=(2,op,reg,'')
                    flash[pc:pc+2]=word.to_bytes(2,'little')
                    pc+=2
            else:
                pc+=2
            init=pc
            # A genuine setup branch may enter the initializer but not skip it.
            code[pc]=(2,'rjmp',('.+0',),'');pc+=2
            prelude=pc
            reg='r15' if framed else 'r17'
            code[pc]=(2,'ldi',('r24' if framed else reg,'0x2d'),'');pc+=2
            if framed: code[pc]=(2,'mov',(reg,'r24'),'');pc+=2
            head=pc
            code[pc]=(4,'call',('0x400',),'<serviceTransportFailure()>');pc+=4
            for index in ('r16','r24'):
                code[pc]=(4,'lds',(index,'0x055a'),'');pc+=4
                code[pc]=(2,'mul',(index,reg),'');pc+=2
            code[pc]=(2,'nop',(),'');pc+=2
            back=pc;code[pc]=(2,'rjmp',(f'.{head-pc-2}',),'')
            img=TestImage(code);img.symbols['main']=0x100;img.sizes['main']=pc+2-0x100
            img.sizes['commandQueue']=93
            img.flash=flash
            # Static fixture SRAM ends above the command queue, below SP.
            img.symbols['_end']=0x800600
            return img,init,prelude,head,back
        rejected=0
        for frame in (0,4,5,13):
            framed=bool(frame)
            img,init,prelude,head,back=image(frame)
            expected=main_entry(img)
            _,_,crt,frame_end,reg,uses=expected
            c=mod.CPU(img)
            assert enter_main_frame(c,frame_end,crt)==0x21fc-frame
            # Actual avr-objdump prints 0x2D (uppercase hex digits). The
            # proof must check the immediate's value, not its spelling.
            original=img.code[prelude]
            for spelling in ('0x2D','0x2d','45'):
                img.code[prelude]=(2,'ldi',(original[2][0],spelling),'')
                assert main_entry(img)==expected
            img.code[prelude]=original
            bad=[(prelude,(2,'ldi',('r24' if framed else reg,'0x2e'),'')), # Stale 46-byte stride.
                 (init,(2,'rjmp',(f'.+{head-init-2}',),'')),
                 (uses[0]-4,(4,'lds',('r16','0x055b'),'')),
                 (uses[1],(2,'mul',('r24','r7'),'')),
                 (back-2,(2,'movw',('r14' if framed else 'r16','r20'),'')),
                 (0x100,(2,'push',('r27',),''))]
            if framed:
                bad.append((prelude,(2,'ldi',('r25','0x2D'),'')))
                bad.append((init,(2,'rjmp',('.+2',),'')))
                bad.append((0x104,(2,'rcall',('.+2',),'')))
                bad.append((frame_end-2,(2,'in',('r29','0x3d'),'')))
                if frame==13:
                    bad.append((0x106,(2,'rcall',('.+2',),'')))
                    bad.append((0x108,(2,'rcall',('.+2',),'')))
            for pc,instruction in bad:
                original=img.code[pc];img.code[pc]=instruction
                try: main_entry(img)
                except AssertionError: rejected+=1
                else: raise AssertionError(('accepted main mutation',hex(pc),instruction))
                finally: img.code[pc]=original
            if framed:
                # Reject opcode/text disagreement and a static/stack collision
                # even if the decoded CFG is otherwise unchanged.
                img.flash[0x100]^=1
                try: main_entry(img)
                except AssertionError: rejected+=1
                else: raise AssertionError('accepted mismatched frame opcode')
                finally: img.flash[0x100]^=1
                original_end=img.symbols['_end']
                img.symbols['_end']=0x800000+0x21fc-frame+1
                try: main_entry(img)
                except AssertionError: rejected+=1
                else: raise AssertionError('accepted static/stack collision')
                finally: img.symbols['_end']=original_end
        return dict(reviewedFrames=[0,4,5,13],rejectedMutations=rejected)
    record('warm_main_prologue_stride_definition_and_both_queue_uses',warm_main_contract)

    def outlined_main_boot_contract():
        from foreground_fixture import ui_layout

        def image(board, finished, cloned):
            # Literal opcode/edge oracle, including the complete outlined FIFO.
            # The synthetic flag address stays fixed when independently checked
            # source/DWARF object layouts gain unrelated members.
            schedule = 'IdleStatus::schedule(unsigned long)'
            finish = 'UIDisplay::finishBootEye()'
            if cloned:
                schedule += ' [clone .constprop.467]'
                finish += ' [clone .part.19] [clone .constprop.600]'
            head = 0x11e if finished else 0x114
            code = {
                0x80:(4,'call',('0x100',),''),
                0x100:(2,'nop',(),''), 0x102:(2,'nop',(),''),
                0x104:(4,'lds',('r24','0x0605'),''),
                0x108:(2,'subi',('r24','0x01'),''),
                0x10a:(2,'cpi',('r24','0x06'),''),
                0x10c:(2,'brcc',('.+2',),''),
                0x10e:(2,'rjmp',(f'.+{head-0x110}',),''),
                0x110:(4,'call',('0x500',),f'0x500 <{schedule}>'),
                0x400:(2,'ret',(),''), 0x500:(2,'ret',(),''),
                0x520:(2,'ret',(),''),
                0x600:(4,'lds',('r24','0x055c'),''),
                0x604:(2,'and',('r24','r24'),''),
                0x606:(2,'breq',('.+18',),''),
                0x608:(4,'lds',('r24','0x055a'),''),
                0x60c:(2,'ldi',('r18','0x2d'),''),
                0x60e:(2,'mul',('r24','r18'),''),
                0x610:(2,'movw',('r24','r0'),''),
                0x612:(2,'eor',('r1','r1'),''),
                0x614:(2,'subi',('r24','0x00'),''),
                0x616:(2,'sbci',('r25','0xfb'),''),
                0x618:(2,'ret',(),''),
                0x61a:(2,'ldi',('r25','0x00'),''),
                0x61c:(2,'ldi',('r24','0x00'),''),
                0x61e:(2,'ret',(),'')}
            if finished:
                code.update({0x114:(4,'lds',('r24','0x0766'),''),
                             0x118:(2,'cpse',('r24','r1'),''),
                             0x11a:(4,'call',('0x520',),f'0x520 <{finish}>')})
            code.update({head:(4,'call',('0x400',),'<serviceTransportFailure()>'),
                         head+4:(4,'call',('0x600',),'<GCodeInput::peekCurrentCommand()>'),
                         head+8:(2,'movw',('r16','r24'),''),
                         head+10:(2,'or',('r24','r25'),''),
                         head+12:(4,'call',('0x600',),'<GCodeInput::peekCurrentCommand()>'),
                         head+16:(2,'or',('r24','r25'),''),
                         head+18:(2,'rjmp',('.-20',),'')})
            img = TestImage(code)
            img.board = board
            img.flash = bytearray(0x1000)
            img.symbols.update({'main':0x100, '_end':0x800a00,
                                'Printer::printJob':0x800600,
                                'uid':0x800766-ui_layout(board)[1]['bootEyeActive_'],
                                schedule:0x500, finish:0x520,
                                'GCodeInput::peekCurrentCommand()':0x600})
            img.sizes.update({'main':head+20-0x100, 'commandQueue':93, 'Printer::printJob':6,
                              schedule:2, finish:2,
                              'GCodeInput::peekCurrentCommand()':32})
            return img, head, schedule, finish

        rows = []
        rejected = 0
        for board in ('RF1000','RF2000','RF2000v2','RF2000-X44'):
            for finished in (False, True):
                for cloned in (False, True):
                    img, head, schedule, finish = image(board, finished, cloned)
                    assert main_entry(img) == (head,head,0x84,0x100,None,[])
                    mutations = [
                        ('wrong_schedule_target',0x110,(4,'call',('0x502',),f'0x500 <{schedule}>')),
                        ('non_call_schedule',0x110,(4,'jmp',('0x500',),f'0x500 <{schedule}>')),
                        ('unreviewed_loop_entry',0x102,(2,'rjmp',(f'.+{head-0x104}',),'')),
                        ('loop_interior_entry',0x102,(2,'rjmp',(f'.+{head-0x100}',),'')),
                        ('wrong_terminal_field',0x104,(4,'lds',('r24','0x0604'),'')),
                        ('wrong_terminal_test',0x108,(2,'subi',('r25','0x01'),'')),
                        ('include_idle',0x108,(2,'subi',('r24','0x00'),'')),
                        ('exclude_heatwait',0x10a,(2,'cpi',('r24','0x05'),'')),
                        ('include_settings',0x10a,(2,'cpi',('r24','0x07'),'')),
                        ('reversed_terminal_branch',0x10c,(2,'brcs',('.+2',),'')),
                        ('skip_terminal_load',0x102,(2,'rjmp',('.+4',),'')),
                        ('skip_terminal_range',0x102,(2,'rjmp',('.+10',),'')),
                        ('wrong_fifo_stride',0x60c,(2,'ldi',('r18','0x2e'),'')),
                        ('wrong_fifo_call',head+4,(4,'call',('0x602',),'<GCodeInput::peekCurrentCommand()>'))]
                    if finished:
                        mutations += [
                            ('wrong_boot_flag',0x114,(4,'lds',('r24','0x0767'),'')),
                            ('wrong_boot_flag_register',0x114,(4,'lds',('r25','0x0766'),'')),
                            ('missing_boot_skip',0x118,(2,'cp',('r24','r1'),'')),
                            ('wrong_boot_skip_register',0x118,(2,'cpse',('r24','r0'),'')),
                            ('wrong_finish_target',0x11a,(4,'call',('0x522',),f'0x520 <{finish}>')),
                            ('jump_to_flag_load',0x102,(2,'rjmp',('.+16',),'')),
                            ('jump_to_flag_test',0x102,(2,'rjmp',('.+20',),'')),
                            ('jump_to_finish_call',0x102,(2,'rjmp',('.+22',),''))]
                    for name,pc,instruction in mutations:
                        bad = copy.deepcopy(img)
                        bad.code[pc] = instruction
                        try:
                            main_entry(bad)
                        except AssertionError:
                            rejected += 1
                        else:
                            raise AssertionError(('accepted outlined main mutation',board,finished,cloned,name))
                    rows.append(dict(board=board,boot='guarded_finish' if finished else 'schedule',
                                     cloned=cloned,rejectedMutations=len(mutations)))
        assert len(rows)==16 and rejected==288
        return dict(acceptedBootShapes=rows, independentFifoBodyBytes=32,
                    rejectedMutations=rejected)
    record('outlined_fifo_boot_suffix_and_terminal_entry',outlined_main_boot_contract)

    def caller_context():
        c = mod.CPU(TestImage({0x100:(2,'ldi',('r18','0x42'),''), 0x102:(2,'ret',(),'')}))
        c.pushreturn(0x36168)
        c.pushreturn(0x36dfc)
        original_sp, original_returns = c.sp, c.return_stack[:]
        original_bytes = bytes(c.mem[c.sp+1:0x2200])
        c.run(0x100, return_pc=0x28800)
        assert (c.pc,c.sp,c.return_stack,c.cy,c.r[18]) == (0x28800,original_sp,original_returns,6,0x42)
        assert bytes(c.mem[c.sp+1:0x2200]) == original_bytes
        return dict(restoredSp=hex(c.sp), returnStack=c.return_stack, cycles=c.cy, callerBytes=original_bytes.hex())
    record('normal_call_preserves_nonempty_caller_frames', caller_context)

    def deeper_same_pc():
        code = {0x44:(2,'push',('r16',),''), 0x46:(4,'call',('0x200',),''),
                0x4a:(2,'pop',('r16',),''), 0x4c:(2,'reti',(),''),
                0x200:(2,'ldi',('r16','0x55'),''), 0x202:(2,'ret',(),'')}
        c, clock, fg = foreground(code, pending=None)
        c.pc=0x200;c.r[16]=0xa7;c.mem[0x5b]=3;c.mem[0x5c]=1
        saved = context(c)
        returned = clock.run(17,100,interrupted=True)
        assert context(c) == saved and returned == 125
        visits = [(t,depth) for t,pc,i,mask,sp,depth in c.timeline if pc==0x200]
        assert [d for _,d in visits] == [3,1]
        assert c.hit['ldi']==1 and c.hit['ret']==1 and c.hit['reti']==1
        clock.stop_returns=[999]
        assert not clock.at_return(0x200), 'equal depth but different logical frame must not stop'
        return dict(absoluteEnd=returned, samePcVisits=visits, registersAndFramesRestored=True)
    record('same_return_pc_inside_deeper_isr_call_does_not_stop', deeper_same_pc)

    def before_first_instruction():
        c, clock, fg = foreground({0x100:(2,'nop',(),'')}, started=False)
        number,end=fg.run_until_interrupt(0,0,lambda:False)
        assert number==17 and end==0 and c.pc==0x100 and not c.hit and fg.executed==0
        assert c.return_stack==[0x400] and c.sp==0x21fc and clock.instruction is None
        assert not clock.previous
        return dict(vector=number, cycles=end, executed=fg.executed, returnStack=c.return_stack,
                    boundaryDidNotConsumeInstruction=True)
    record('initial_interrupt_stop_pushes_one_crt_frame_and_executes_nothing', before_first_instruction)

    def usart_priority_and_masks():
        from foreground_fixture import InterruptReady
        class TxPredicate:
            udre=True
        rows=[]
        for high in (17,21,22,23,None):
            for rx in (False,True):
                for ready in (False,True):
                    for enabled in (False,True):
                        for interrupts in (False,True):
                            c,clock,fg=foreground({0x100:(2,'nop',(),'')},pending=None if high==17 else high)
                            fg.t1_due=0 if high==17 else 10000
                            clock.tx=TxPredicate();clock.tx.udre=ready;clock.rx.pending=rx
                            c.mem[0xc1]=0x98|int(enabled)*0x20
                            c.setflag(7,interrupts);clock.previous=False
                            selected=None
                            try:fg.boundary(c.pc)
                            except InterruptReady as event:selected=event.vector
                            expected=(high if high is not None else 25 if rx else 26 if ready and enabled else None) if interrupts else None
                            assert selected==expected,(high,rx,ready,enabled,interrupts,selected)
                            rows.append(selected)
        return dict(cases=len(rows),priority=[17,21,22,23,25,26],maskAndReadinessRequired=True)
    record('actual_foreground_selection_preserves_usart_priority_and_masks', usart_priority_and_masks)

    def tx_reti_then_call():
        from usart_tx import UsartTx
        code={0x44:(2,'reti',(),''),0x100:(4,'call',('0x200',),''),0x200:(2,'nop',(),'')}
        c,clock,fg=foreground(code,pending=None)
        clock.tx=UsartTx();c.mem[0xc1]=0xb8
        saved=context(c)
        end=clock.run(17,100,interrupted=True)
        assert context(c)==saved and end==110
        vector,end=fg.run_until_interrupt(end,10000,lambda:False)
        assert (vector,end,c.pc,fg.executed)==(26,115,0x200,1)
        assert c.return_stack==[0x400,0x104] and c.sp==0x21f9
        return dict(vector=vector,absoluteEnd=end,actualCallBeforeUdrei=True)
    record('pending_udre_executes_real_call_once_after_top_level_reti', tx_reti_then_call)

    def reti_then_call():
        code={0x44:(2,'reti',(),''),0x100:(4,'call',('0x200',),''),0x200:(2,'nop',(),'')}
        c,clock,fg=foreground(code)
        saved=context(c)
        end=clock.run(17,100,interrupted=True)
        assert context(c)==saved and end==110
        number,end=fg.run_until_interrupt(end,10000,lambda:False)
        assert (number,end,c.pc,fg.executed)==(23,115,0x200,1)
        assert c.return_stack==[0x400,0x104] and c.sp==0x21f9
        assert c.hit['call']==1 and c.hit['nop']==0
        assert fg.slices==[(110,115)] and clock.previous is False
        return dict(admissionPc=hex(c.pc), vector=number, absoluteEnd=end, slice=fg.slices,
                    callerFrames=c.return_stack, sreg=c.sreg)
    record('actual_call_executes_once_after_top_level_reti', reti_then_call)

    def reti_then_cli():
        code={0x44:(2,'reti',(),''),0x100:(2,'cli',(),''),0x102:(2,'nop',(),''),
              0x104:(2,'sei',(),''),0x106:(2,'nop',(),''),0x108:(2,'nop',(),'')}
        c,clock,fg=foreground(code)
        end=clock.run(17,100,interrupted=True)
        number,end=fg.run_until_interrupt(end,10000,lambda:False)
        assert (number,end,c.pc,fg.executed)==(23,114,0x108,4)
        assert c.hit['cli']==c.hit['sei']==1 and c.hit['nop']==2
        assert c.sreg==0xd5 and c.return_stack==[0x400]
        return dict(admissionPc=hex(c.pc), absoluteEnd=end, executed=fg.executed, sreg=c.sreg)
    record('cli_after_reti_blocks_pending_irq_until_sei_and_following_instruction', reti_then_cli)

    def absolute_mask_intervals():
        code={0x44:(2,'reti',(),''),0x100:(2,'cli',(),''),0x102:(2,'nop',(),''),
              0x104:(2,'sei',(),''),0x106:(2,'nop',(),''),0x108:(2,'nop',(),'')}
        c,clock,fg=foreground(code)
        end=clock.run(17,100,interrupted=True)
        vector,end=fg.run_until_interrupt(end,10000,lambda:False)
        assert fg.mask_start is None and fg.masked_intervals==[(100,110),(111,113)]
        assert vector==23 and end==114
        return dict(intervals=fg.masked_intervals, maximumCycles=10,
                    hardwareEntryIncluded=True,retiClosedAtItsActualEnd=True)
    record('absolute_mask_observer_includes_hardware_entry_and_reti', absolute_mask_intervals)

    def sreg_restore_defer():
        rows=[]
        for defer in (False,True):
            c,clock,fg=foreground({0x100:(2,'cli',(),''),0x102:(2,'out',('0x3f','r16'),''),
                                  0x104:(2,'nop',(),''),0x106:(2,'nop',(),'')},defer=defer)
            c.r[16]=0xff
            vector,end=fg.run_until_interrupt(200,10000,lambda:False)
            assert end==202+int(defer) and c.pc==0x104+2*int(defer) and c.sreg==0xff
            rows.append(dict(defer=defer, vector=vector,end=end,pc=hex(c.pc),executed=fg.executed))
        return rows
    record('both_declared_sreg_restore_deferral_orders', sreg_restore_defer)

    def stack_commit_deferral():
        # Move the SP up across a page. Before the SPL store the temporary
        # value points at the CRT return slot; a post-SPL IRQ is harmless.
        rows=[]
        for mutate in (None,'no-high','no-low','wrong-source','skipped-high'):
            code={0x100:(2,'cli',(),''),0x102:(2,'out',('0x3e','r29'),''),
                  0x104:(2,'out',('0x3f','r0'),''),0x106:(2,'out',('0x3d','r28'),''),
                  0x108:(2,'nop',(),'')}
            if mutate=='no-high':code[0x102]=(2,'nop',(),'')
            if mutate=='no-low':code[0x106]=(2,'nop',(),'')
            if mutate=='wrong-source':code[0x104]=(2,'out',('0x3f','r16'),'')
            if mutate=='skipped-high':code[0x100]=(2,'rjmp',('.+2',),'')
            c,clock,fg=foreground(code,started=False)
            c.sreg=0x05;c.r[0]=c.r[16]=0x85;c.setpair(28,0x210a)
            c.sp=0x20fd
            frame=bytes(c.mem[0x21fd:0x2200])
            vector,end=fg.run_until_interrupt(200,10000,lambda:False)
            assert vector==23 and c.pc==(0x108 if mutate is None else 0x106)
            if mutate is None:
                assert c.sp==0x210a and end==204
                clock.hardware_entry(c.pc)
                assert c.sp==0x2107 and bytes(c.mem[0x21fd:0x2200])==frame
                assert c.popreturn()==0x108 and c.return_stack==[0x400]
            rows.append(dict(mutation=mutate,at=hex(c.pc)))
        return rows
    record('atomic_gcc_stack_commit_and_early_order_controls', stack_commit_deferral)

    def ecmp_owner_contract():
        from ecmp_float_linked import foreground_owner
        owner='recalculateZCompensation()'
        clone=owner+' [clone .part.19]'
        service='EepromZones::AvrDevice::service() [clone .constprop.477]'
        periodic='Commands::checkForPeriodicalActions(FirmwareState)'
        class OwnerImage(TestImage):
            def find(self,token):
                matches=[address for n,address in self.symbols.items() if token in n]
                assert len(matches)==1
                return matches[0]
        img=OwnerImage({});img.symbols.update({clone:0x500,periodic:0x100,service:0x180,'Printer::zMotion':0x801000})
        img.sizes.update({clone:12,periodic:10,service:10,'Printer::zMotion':43})
        for at in (0x100,0x180):
            img.code.update({at:(4,'lds',('r24','0x102a'),''),at+4:(2,'cpse',('r24','r1'),''),
                             at+6:(4,'call',('0x500',),'')})
        assert foreground_owner(img)==clone
        plain=copy.deepcopy(img);plain.symbols[owner]=plain.symbols.pop(clone)
        plain.sizes[owner]=plain.sizes.pop(clone)
        assert foreground_owner(plain)==owner
        for mutation in ('duplicate','wrong-field','wrong-register','unguarded','unrelated-caller','missing-caller'):
            bad=copy.deepcopy(img)
            if mutation=='duplicate':bad.symbols[owner]=0x550;bad.sizes[owner]=4
            elif mutation=='wrong-field':bad.code[0x100]=(4,'lds',('r24','0x1029'),'')
            elif mutation=='wrong-register':bad.code[0x104]=(2,'cpse',('r25','r1'),'')
            elif mutation=='unguarded':bad.code[0x184]=(2,'nop',(),'')
            elif mutation=='unrelated-caller':bad.symbols[periodic]=0x300
            else:bad.code[0x186]=(4,'call',('0x550',),'')
            try:foreground_owner(bad)
            except AssertionError:continue
            raise AssertionError(('accepted ECMP owner mutation',mutation))
        return dict(acceptedBodies=2,rejectedMutations=6)
    record('ecmp_body_and_both_guarded_foreground_callers', ecmp_owner_contract)

    def wdr_hook():
        c=mod.CPU(TestImage({0x100:(2,'wdr',(),''),0x102:(2,'ret',(),'')}))
        c.sreg=0x75;c.r[:]=bytes(range(32));initial=(bytes(c.r),c.sreg)
        hits=[];c.watchdog_reset=lambda:hits.append((c.cy,bytes(c.r),c.sreg))
        c.run(0x100)
        assert c.cy==6 and len(hits)==1 and hits[0]==(1,*initial)
        assert (bytes(c.r),c.sreg)==initial
        d=mod.CPU(c.img)
        try:d.run(0x100)
        except AssertionError as ex:assert 'explicit watchdog observer' in str(ex)
        else:raise AssertionError('unobserved WDR accepted')
        return dict(wdrEventCycle=hits[0][0], totalIncludingReturn=c.cy, unobservedWdrRejected=True)
    record('wdr_uses_existing_one_cycle_executor_and_explicit_observer', wdr_hook)

    def one_round():
        c,clock,fg=foreground({0x100:(2,'nop',(),''),0x102:(2,'rjmp',('.-4',),'')},
                              started=False,pending=None)
        # Declared finished-service prehistory serves only report preconditions.
        # This control executes the head/backedge, not any thermal function.
        fg.calls={fg.thermal:{'name':'synthetic-precompleted-thermal-predicate','completed':[{'start':0,'end':5}]},
                  fg.feed:{'name':'synthetic-precompleted-feed-predicate','completed':[{'start':1,'end':4}]}}
        fg.peripherals.deadline_writes=[{'cycle':2}]
        fg.peripherals.watchdog_resets=[{'cycle':3}]
        fg.masked_intervals=[(0,1)]
        vector,end=fg.run_until_interrupt(100,10000,lambda:fg.executed>=2)
        assert vector is None and end==103 and fg.finished and fg.rounds==1
        observed=fg.rounds
        assert observed==1
        return dict(completedWholeLoops=1, counter=fg.rounds, reported=observed, cycles=end-100)
    record('completed_main_round_counter_and_stop_boundary', one_round)

    def actual_overflow_contexts():
        rows={}
        for board in ('RF1000','RF2000','RF2000v2','RF2000-X44'):
            img=mod.Image(args.images,board)
            prelude,head,crt,frame_end,_,_=main_entry(img)
            interrupted_pc=img.find('GCodeInput::readFromSerial()')
            prototype=mod.CPU(img);initialize_rx(prototype)
            periph=WarmPeripherals(prototype)
            cycles=set()
            for flags in range(128):
                c=mod.CPU(img);c.mem=prototype.mem[:]
                p=copy.deepcopy(periph,{id(prototype):c})
                c.mem[0x6e]=1 # Isolated OVF context test; other vectors disabled.
                enter_main_frame(c,frame_end,crt);c.pushreturn(head+4)
                c.pc=interrupted_pc
                c.r[:]=bytes((17*i+flags+1)&255 for i in range(32))
                c.sreg=128|flags;c.mem[0x5b]=flags%4;c.mem[0x5c]=flags%2
                saved=context(c)
                clock=NestedE(c,False,peripherals=p)
                end=clock.run(23,16384,interrupted=True)
                assert context(c)==saved
                assert p.get('elapsedMs',4)==1 and p.get('remainder')==3
                assert c.r[1]==(18+flags)&255
                cycles.add(end-16384)
            rows[board]=dict(cases=128, allSregLowerBitPatterns=True, callerDepth=2,
                realCrtReturnPc=hex(crt),realMainCallReturnPc=hex(head+4),interruptedPc=hex(interrupted_pc),
                allRegistersSregFarRegistersStackBytesAndLogicalFramesPreserved=True, observedCycles=sorted(cycles))
            print(board,'actual OVF contexts 128 PASS',flush=True)
        return rows
    if args.images:
        record('four_linked_overflow_handlers_all_sreg_flags_and_far_context', actual_overflow_contexts)

    result['elapsedSeconds']=round(time.monotonic()-start,3)
    result['status']='PASS_WITH_FINDINGS' if result['findings'] else 'PASS'
    if any(v['status']!='PASS' for v in result['tests'].values()):result['status']='FAIL'
    if args.out:args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(output=str(args.out),status=result['status'],findings=result['findings'],
                         testGroups=len(result['tests']),elapsedSeconds=result['elapsedSeconds'],
                         sha256=sha(args.out.read_bytes()) if args.out else None),indent=2),flush=True)
    assert result['status']=='PASS', result['status']


if __name__=='__main__':
    main()
