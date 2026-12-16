"""Finite real main-loop continuation on the existing linked AVR interpreter.

The explicit warm state is conditional, not an executed EEPROM/boot path.
Only real instruction execution consumes RX bytes or completes services.
"""
import copy
import hashlib
import struct
import re
from functools import lru_cache
from pathlib import Path
from peripheral_fixture import ram_symbol
from command_foreground import GCODE_SLOT_BYTES
from usart_rx import rx_ring_size
from thermal_layout import TEMPERATURE_CONTROLLER, EXTRUDER, HEATER_SIZE, HEATER, TUNE_START, TUNE_END


# ATmega2560 layout, independently checked against each linked image below.
PANEL_JOG_KEY_LAYOUT = (4, {'state_': 0, 'brake_': 1, 'tap_': 2})


def same_observed_call(active, pc, returns):
    """An entry backedge is still the same physical call; recursion is not."""
    return bool(active and returns and active[-1]['function'] == pc
                and active[-1]['returnPc'] == returns[-1]
                and active[-1]['depth'] == len(returns) - 1)


@lru_cache(maxsize=4)
def ui_layout(board):
    """Derive reviewed AVR offsets from the source declarations; callers verify ELF DWARF."""
    assert board in ('RF1000','RF2000','RF2000v2','RF2000-X44'),board
    columns = 16 if board == 'RF1000' else 20
    header = (Path(__file__).resolve().parents[2] / 'Repetier/Ui.h').read_text()
    levels = int(re.search(r'^#define MAX_MENU_LEVELS (\d+)$', header, re.M)[1])
    widths = {'bool': 1, 'char': 1, 'uint8_t': 1, 'int': 2, 'void*': 2, 'const void*': 2, 'const char*': 2, 'millis_t': 4,
              'int32_t': 4, 'PanelJogKeys': PANEL_JOG_KEY_LAYOUT[0]}
    sizes = {None: 1, '3': 3, '4': 4, 'MAX_MENU_LEVELS': levels, 'UI_COLS + 1': columns + 1}
    declaration = re.compile(r'    (?:volatile )?(const void\*|const char\*|void\*|\w+) (\w+)(?:\[([^\]]+)\])?(?: = \w+)?;')
    body = header.split('class UIDisplay {', 1)[1].split('\n};', 1)[0]
    offset, fields = 0, {}
    for raw in body.splitlines():
        line = raw.split('//', 1)[0].rstrip()
        # Member functions and the nested ScopedActionExclusion have no object storage.
        if not re.match(r'^    \w', line) or '(' in line or not line.endswith(';'):
            continue
        # A reviewed static constexpr is class-owned, not object storage.
        # Do not silently skip unknown declarations or nonstatic constexpr.
        if line == '    static constexpr millis_t menuAutoReturnDelayMs = 120000;':
            continue
        match = declaration.fullmatch(line)
        assert match, ('unrecognized UIDisplay member', line)
        ctype, name, count = match.groups()
        assert ctype in widths and count in sizes and name not in fields, line
        fields[name] = offset
        offset += widths[ctype] * sizes[count]
    assert {'flags', 'lastSwitch', 'lastRefresh', 'normalCharacters_', 'menuPos', 'printCols', 'statusMsg',
            'messageLine1', 'messageLine2', 'messageLine3', 'messageLine4'} <= fields.keys()
    return offset, fields


def mesh_layout(board):
    # Independent reviewed format-10 AVR array dimensions, with one
    # coordinate header and the permitted extra dual-X support. Check
    # every member location against the exact linked DWARF.
    nx,ny={'RF1000':(13,12),'RF2000':(12,12),'RF2000v2':(11,14),
           'RF2000-X44':(12,12)}[board]
    cells=2*nx*ny
    return cells+11,{'cells_':0,'lastIndex_':cells,
        'referenceZSteps_':cells+2,'reliefSteps_':cells+4,
        'payloadCrc_':cells+6,'slot_':cells+10}


def required_layout(board):
    return {
        'WorkingBedMesh':mesh_layout(board),
        'ZOffset':(14,{'saved_':0,'senseMicrometers_':8,'effectiveSteps_':10}),
        'StrainGauge':(143,{'transfer_':0,'history_':11,'nextAt_':119,'startedAt_':123,
            'busyUntil_':127,'sequence_':131,'sampleIntervalMs_':133,'zeroOffset_':135,
            'historyNext_':137,'historySize_':138,'availability_':139,
            'phase_':140,'awaitingTransfer_':141,'triggered_':142}),
        'TwiTransfer':(11,{'lastEventAt_':0,'bytes_':4,'addressByte_':7,'length_':8,'position_':9,'state_':10}),
        'IdleStatus':(5,{'startAt_':0,'pending_':4}),
        'PrintJob':(6,{'phase_':0,'phaseSince_':1,'terminal_':5}),
        # One private byte per physically fitted hotend. Board counts and
        # offsets are independent expectations, checked against linked DWARF.
        # Task0043 moved sticky interruption authority to SenseOffsetControl;
        # the retired pause-sample byte is absent, not a permissive dummy.
        'PrintPause':(51 if board in ('RF1000','RF2000-X44') else 52,
            {'phase_':0,'parked_':1,'servicingMotion_':2,
             'standbyAt_':3,'parkMm_':7,'returnPosition_':23,'extruderReturnSteps_':35,
             'returnBeforeJog_':39,'manualTravelSteps_':43,'manualPendingBefore_':47,
             'manualTravelActive_':49,'temperatureRestore_':50}),
        'TemperatureController':TEMPERATURE_CONTROLLER,
        'ControllerReading':(5,{'publishedAt':0,'state':4}),
        'DigitCompensation':(23,{'forceSum_':6,'filteredDigits_':10,'sampleCount_':12,
            'extrusionFactor_':13,'feedrateFactor_':17,'intervalScale_':21}),
        'Extruder':EXTRUDER,
        'PanelJogKeys':PANEL_JOG_KEY_LAYOUT,
        'UIDisplay':ui_layout(board)}


def main_successors(code,pc):
    size,op,args,_=code[pc]
    after=pc+size
    if op=='jmp': return (int(args[0],0),)
    if op=='rjmp': return (after+int(args[0][1:]),)
    if op.startswith('br'): return after,after+int(args[-1][1:])
    if op in ('cpse','sbrc','sbrs','sbic','sbis'): return after,after+code[after][0]
    assert op not in ('ret','reti','ijmp','eijmp'),(hex(pc),op)
    return (after,)


def review_outlined_fifo(img, code, reachable, queue):
    # LTO may keep the FIFO head computation as an ordinary function.
    # Recognize its complete linked body, not merely the symbol name.
    name='GCodeInput::peekCurrentCommand()'
    sites=[pc for pc in sorted(reachable)
           if code[pc][1]=='call' and '<'+name+'>' in code[pc][3]]
    if not sites:
        return False
    assert len(sites)==2 and not any(code[pc][1]=='mul' for pc in reachable),sites
    entry=img.symbols[name]
    assert all(int(code[pc][2][0],0)==entry for pc in sites)
    assert img.sizes[name]==32
    base=img.addr(queue)
    stride=GCODE_SLOT_BYTES
    neg=(-base)&0xffff
    expected=[
        (0,4,'lds',('r24',base+2*stride+2)),
        (4,2,'and',('r24','r24')),
        (6,2,'breq',('.+18',)),
        (8,4,'lds',('r24',base+2*stride)),
        (12,2,'ldi',('r18',stride)),
        (14,2,'mul',('r24','r18')),
        (16,2,'movw',('r24','r0')),
        (18,2,'eor',('r1','r1')),
        (20,2,'subi',('r24',neg&255)),
        (22,2,'sbci',('r25',neg>>8)),
        (24,2,'ret',()),
        (26,2,'ldi',('r25',0)),
        (28,2,'ldi',('r24',0)),
        (30,2,'ret',())]
    assert {pc-entry for pc in img.code if entry<=pc<entry+32}=={row[0] for row in expected}
    for offset,size,op,args in expected:
        n,actual_op,actual_args,_=img.code[entry+offset]
        assert (n,actual_op,len(actual_args))==(size,op,len(args)),(name,offset,actual_op,actual_args)
        for actual,want in zip(actual_args,args):
            assert (int(actual,0) if isinstance(want,int) else actual)==want,(name,offset,actual,want)
    assert main_successors(img.code,entry+6)==(entry+8,entry+26)
    # First peek's result lives in a call-saved pair until actual dispatch;
    # the second peek is the final FIFO-empty gate before pending output.
    first,second=sites
    ins=code[first+4][:3]
    assert ins[:2]==(2,'movw') and ins[2][1]=='r24'
    pair=int(ins[2][0][1:])
    assert pair in (*range(2,18,2),28)
    assert code[first+6][:3]==code[second+4][:3]==(2,'or',('r24','r25'))
    return True


def main_entry(img):
    main=img.symbols['main'];end=main+img.sizes['main']
    code={pc:ins for pc,ins in img.code.items() if main<=pc<end}
    head=min(pc for pc,ins in code.items()
             if ins[1]=='call' and '<serviceTransportFailure()' in ins[3])
    queue=ram_symbol(img,'commandQueue')
    stride=GCODE_SLOT_BYTES
    assert img.sizes[queue]==2*stride+3
    read_index=img.addr(queue)+2*stride
    reachable=set();todo=[head]
    while todo:
        pc=todo.pop()
        if pc in reachable: continue
        assert head<=pc<end,(hex(pc),'unreviewed loop exit')
        reachable.add(pc)
        todo.extend(main_successors(code,pc))
    outlined=review_outlined_fifo(img,code,reachable,queue)
    boot_entries=set();boot_guard_edges=set();boot_guard_nodes=set()
    if outlined:
        # No synthesized stride register. Begin at the actual outer-loop
        # transport check after the reviewed startup tail. CU067's final
        # boot-eye call may expose its inactive guard through partial inlining.
        prelude,reg=head,None
        boot,=[pc for pc,ins in code.items() if pc+ins[0]==head]

        def boot_call(pc, owner):
            size,op,args,text=code[pc]
            assert (size,op,len(args))==(4,'call',1),(hex(pc),owner)
            label=re.search(r'<([^>]+)>',text)
            assert label and (label[1]==owner or label[1].startswith(owner+' [clone ')),(hex(pc),owner,text)
            assert int(args[0],0)==img.symbols[label[1]],(hex(pc),'boot call target')

        boot_entries.add(boot)
        if '<UIDisplay::finishBootEye()' in code[boot][3]:
            boot_call(boot,'UIDisplay::finishBootEye()')
            boot_call(boot-10,'IdleStatus::schedule(unsigned long)')
            assert code[boot-2][:3]==(2,'cpse',('r24','r1'))
            n,op,args,_=code[boot-6]
            assert (n,op,len(args),args[0])==(4,'lds',2,'r24')
            flag=img.addr('uid')+ui_layout(img.board)[1]['bootEyeActive_']
            assert int(args[1],0)==flag,(hex(boot-6),'boot active flag')
            # Only this authenticated guard may skip the final boot call.
            # No unrelated setup edge may enter partway through the guard.
            boot_entries.add(boot-2)
            boot_guard_nodes={boot-6,boot-2,boot}
            boot_guard_edges={(boot-10,boot-6),(boot-6,boot-2),(boot-2,boot)}
        else:
            # Retained qualified reference images end at the schedule call.
            boot_call(boot,'IdleStatus::schedule(unsigned long)')
    else:
        last=code[head-2][:3]
        if last[:2]==(2,'ldi') and int(last[2][1],0)==stride:
            prelude,reg=head-2,last[2][0]
            assert int(reg[1:])>=16,last
        else:
            assert last[:2]==(2,'mov'),last
            init=code[head-4][:3]
            assert init[:2]==(2,'ldi') and init[2][0]==last[2][1] and int(init[2][1],0)==stride,(init,last)
            assert int(last[2][1][1:])>=16,last
            prelude,reg=head-4,last[2][0]
        # The stride crosses calls in the main loop, so it must live in an
        # AVR-GCC call-saved register even when allocation changes.
        assert 2<=int(reg[1:])<=17,(hex(prelude),reg)

    terminal_boot=[]
    # Only a previous loop iteration may branch past the stride initializer.
    # A boot branch to the MOV would likewise bypass the LDI.
    for pc in set(code)-reachable:
        if pc in range(prelude,head) or code[pc][1] in ('ret','reti','ijmp','eijmp'): continue
        for dest in main_successors(code,pc):
            if dest in boot_guard_nodes:
                assert (pc,dest) in boot_guard_edges,(hex(pc),hex(dest),'unreviewed boot guard entry')
            if outlined and dest==head:
                if pc in boot_entries: continue
                # The terminal boot path skips ordinary setup and joins the
                # same outer-loop head. It needs no initialized stride.
                # CU062: (uint8_t)(terminal - 1) < 6 accepts exactly the
                # restricted protocol reasons 1..6. Idle, settings and the
                # three mechanical states continue ordinary local startup.
                assert img.sizes['Printer::printJob']==6
                assert all(pc-off in code for off in (10,6,4,2)),hex(pc)
                n,op,args,_=code[pc-10]
                assert (n,op,len(args),args[0])==(4,'lds',2,'r24')
                assert int(args[1],0)==img.addr('Printer::printJob')+5
                assert code[pc-6][:3]==(2,'subi',('r24','0x01'))
                assert code[pc-4][:3]==(2,'cpi',('r24','0x06'))
                assert code[pc-2][:3]==(2,'brcc',('.+2',))
                assert code[pc][:2]==(2,'rjmp')
                # No jump may bypass the load, subtraction or upper bound.
                guard={pc-6:pc-10,pc-4:pc-6,pc-2:pc-4,pc:pc-2}
                for src in code:
                    if code[src][1] in ('ret','reti','ijmp','eijmp'): continue
                    for target in main_successors(code,src):
                        if target in guard: assert src==guard[target],(hex(src),hex(target))
                terminal_boot.append(pc)
                continue
            assert dest not in reachable and not prelude<dest<head,(hex(pc),hex(dest))

    if outlined: assert len(terminal_boot)==1,terminal_boot
    uses=[]
    if not outlined:
        predecessors={pc:set() for pc in reachable}
        for pc in sorted(reachable):
            _,op,args,_=code[pc]
            for dest in main_successors(code,pc):
                predecessors[dest].add(pc)
            if op=='movw':
                assert int(args[0][1:])+1!=int(reg[1:]),(hex(pc),'overwritten stride pair')
            if reg in args:
                assert op=='mul' and args[0]!=args[1],(hex(pc),op,args)
                uses.append(pc)

        def linear(*pcs):
            for src,dest in zip(pcs,pcs[1:]):
                assert predecessors[dest]=={src} and src+code[src][0]==dest,(hex(src),hex(dest))

        def read_at(pc,index):
            size,op,args,_=code[pc]
            assert (size,op)==(4,'lds') and args[0]==index and int(args[1],0)==read_index,(hex(pc),op,args)

        def direct_mul(pc):
            args=code[pc][2]
            assert args[1]==reg,(hex(pc),args)
            read_at(pc-4,args[0]);linear(pc-4,pc)

        if len(uses)==2:
            for pc in uses: direct_mul(pc)
        else:
            # The maintenance status-command dispatch can reuse the byte index
            # as a zero-extended, call-saved pair. Check the actual low/high
            # multiplies, the dominating read and both copies; no implicit new
            # input is injected into the warm main loop.
            assert len(uses)==4,uses
            first,lo_mul,hi_mul,last=uses
            index,stride_reg=code[first][2]
            assert stride_reg==reg
            read_at(first-8,index)
            low=code[first-4][2][0];high=code[first-2][2][0]
            assert code[first-4][:3]==(2,'mov',(low,index))
            assert code[first-2][:3]==(2,'mov',(high,'r1'))
            assert len({low,high,index,reg})==4
            assert 2<=int(low[1:])<int(high[1:])<=17 and int(high[1:])==int(low[1:])+1
            linear(first-8,first-4,first-2,first)
            assert code[lo_mul][:3]==(2,'mul',(reg,low))
            assert code[lo_mul+2][:3]==(2,'movw',('r30','r0'))
            assert hi_mul==lo_mul+4 and code[hi_mul][:3]==(2,'mul',(reg,high))
            assert code[hi_mul+2][:3]==(2,'add',('r31','r0'))
            assert code[hi_mul+4][:3]==(2,'eor',('r1','r1'))
            linear(lo_mul,lo_mul+2,hi_mul,hi_mul+2,hi_mul+4)
            # On every path to the repeated index computation, the copied
            # pair must come from the first MUL's predecessor sequence. No
            # intervening instruction may access the pair (including MOVW's
            # implicit high destination); calls preserve these ABI registers.
            todo=list(predecessors[lo_mul]);seen=set()
            while todo:
                pc=todo.pop()
                if pc==first or pc in seen: continue
                assert pc!=head and predecessors[pc],(hex(pc),'copy does not dominate')
                seen.add(pc)
                _,op,args,_=code[pc]
                assert low not in args and high not in args,(hex(pc),'copied index used or overwritten',op,args)
                if op=='movw':
                    assert int(args[0][1:])+1 not in (int(low[1:]),int(high[1:])),(hex(pc),'copied pair overwritten')
                todo.extend(predecessors[pc])
            direct_mul(last)
    # Accept only the reviewed AVR-GCC prologues, authenticated against
    # the linked opcodes. RCALL .+0 reserves three bytes on ATmega2560.
    frame_end=main
    if code[main][1]=='push':
        def expect(pc, op, args, raw):
            assert code[pc][:3]==(2,op,args),(hex(pc),op,args)
            assert bytes(img.flash[pc:pc+2])==raw,(hex(pc),raw)
        expect(main,'push',('r28',),b"\xcf\x93")
        expect(main+2,'push',('r29',),b"\xdf\x93")
        frame_end=main+4
        calls=pushes=0
        while code[frame_end][1]=='rcall':
            assert calls<3
            expect(frame_end,'rcall',('.+0',),b"\x00\xd0")
            frame_end+=2;calls+=1
        while code[frame_end][1]=='push':
            assert pushes<2
            expect(frame_end,'push',('r1',),b"\x1f\x92")
            frame_end+=2;pushes+=1
        assert (calls,pushes) in ((0,2),(1,0),(3,2)),(calls,pushes)
        expect(frame_end,'in',('r28','0x3d'),b"\xcd\xb7")
        expect(frame_end+2,'in',('r29','0x3e'),b"\xde\xb7")
        frame_end+=4
        assert (img.symbols['_end']&0xffff)<=0x21fc-2-3*calls-pushes
    for pc,(_,op,args,_) in code.items():
        if pc<frame_end: continue
        assert op not in ('push','pop') and not (op=='rcall' and args==('.+0',))
        assert not (op=='out' and args[0] in ('0x3d','0x3e'))
        assert not (op=='sts' and int(args[0],0) in (0x5d,0x5e))
    caller,=[pc for pc,ins in img.code.items() if ins[1]=='call' and int(ins[2][0],0)==main]
    return prelude,head,caller+img.code[caller][0],frame_end,reg,uses


def enter_main_frame(c,end,crt,stack_read=None):
    class FrameEntered(Exception): pass
    def stop(pc):
        if pc==end: raise FrameEntered
    main=c.img.symbols['main'];previous=c.boundary
    assert c.sp==0x21ff and not c.return_stack
    # The prologue's only IN operands are the architectural SPL/SPH. It
    # precedes the timed peripheral schedule, which has no current opcode yet.
    original_read=c.read
    def read_sp(address):
        assert address in (0x5d,0x5e)
        return (stack_read or original_read)(address)
    c.boundary=stop
    c.read=read_sp
    try:
        c.run(main,limit=(end-main)//2+1,return_pc=crt)
        raise AssertionError('main prologue did not reach its reviewed boundary')
    except FrameEntered:
        pass
    finally:
        c.boundary=previous
        c.read=original_read
    # The entry parser authenticated each instruction; derive actual stack
    # reservation from this prefix, not a historical five-byte constant.
    frame_ops=[c.img.code[pc][1] for pc in range(main,end,2)]
    expected=0x21fc-frame_ops.count('push')-3*frame_ops.count('rcall')
    assert c.sp==expected and c.return_stack==[crt]
    if end!=main: assert c.pair(28)==expected
    return expected


def prepare_image(mod,img):
    """Run actual global/PID initialization before any queue is prepared."""
    seeded=copy.copy(img)
    c=mod.CPU(img)
    start,end=img.symbols['__ctors_start'],img.symbols['__ctors_end']
    assert end-start==2
    constructor=int.from_bytes(img.flash[start:end],'little')*2
    c.run(constructor)
    assert c.r[1]==0
    constructor_cycles=c.cy
    controllers=[c.get(img.addr('tempController')+2*i,2)
                 for i in range(img.sizes['tempController']//2)]
    assert img.sizes['heatedBedController']==HEATER_SIZE
    init=img.find('TemperatureController::updateTempControlVars()')
    init_cycles=[]
    for controller in controllers:
        c.setpair(24,controller);c.cy=0;c.run(init)
        init_cycles.append(c.cy)
    # Compiled profiles admitted by assumption. No EEPROM validation is
    # invented, and zero targets do not require a fabricated PID tune stamp.
    for name in ('outputsAdmitted','loaded'):
        c.symput(ram_symbol(img,name),1)
    c.symput(ram_symbol(img,'settingsFaultLatched'),0)
    pending=[name for name,addr in img.symbols.items()
             if addr>=0x800200 and '17pendingE' in name and img.sizes[name]==4]
    assert len(pending)==1
    c.symput(pending[0],0,4)
    c.symput(ram_symbol(img,'runtimeServicesReady'),1)
    # This warm-motion fixture assumes an already admitted configuration.
    # It must likewise assume an explicitly commissioned flat profile;
    # format zero is now an invalid calibration, NOT the Off profile.
    # Do not bypass the production guard or synthesize a loaded measured
    # mesh. The actual storage/reboot and invalid-profile admission are
    # separate host gates. The linked shape is verified by required_layout.
    mesh_name=ram_symbol(img,'workingMesh')
    mesh_size,mesh_fields=mesh_layout(img.board)
    assert img.sizes[mesh_name]==mesh_size
    mesh=img.addr(mesh_name)
    assert not any(c.mem[mesh:mesh+mesh_size])
    assert img.sizes['Printer::zOffset']==14
    offset=img.addr('Printer::zOffset')
    assert not any(c.mem[offset:offset+14])
    c.put(mesh+mesh_fields['cells_'],10,2)  # admitted format-10 marker
    c.put(mesh+mesh_fields['payloadCrc_'],0xffffffff,4)  # empty payload
    c.symput('Printer::idleStatus',0,4);c.symput('Printer::idleStatus',1,1,4)
    c.symput('Printer::printJob',1);c.symput('Printer::printJob',0,4,1)
    c.symput('Printer::printJob',0,1,5)
    c.symput(ram_symbol(img,'movementUnlocked'),1)
    # A real trigger transfer has just completed, but its first ADC status
    # poll is due at 120ms. This is active Waiting, never a fabricated sample
    # or the Off state. Its wire transaction is declared prehistory.
    assert img.sizes['Printer::strainGauge']==143
    gauge=img.addr('Printer::strainGauge')
    c.mem[gauge:gauge+11]=bytes([0,0,0,0,0x9c,0,0,0x92,1,1,4])
    c.put(gauge+119,120,4);c.put(gauge+123,0,4);c.put(gauge+127,200,4)
    c.put(gauge+131,0,2);c.put(gauge+137,0);c.put(gauge+138,0)
    c.put(gauge+139,0);c.put(gauge+140,4);c.put(gauge+141,0);c.put(gauge+142,1)
    c.symput('TwiTransfer::active_',0,2)
    assert not c.symget('TwiTransfer::activeBuffer_',2)
    ui_size,ui_fields=ui_layout(img.board)
    assert img.sizes['uid']==ui_size
    c.symput('uid',0,4,ui_fields['lastSwitch'])
    c.symput('uid',0,4,ui_fields['lastRefresh'])
    c.symput('uid',1,1,ui_fields['normalCharacters_'])
    seeded.initial=img.initial[:]
    last=img.addr('__bss_end')
    seeded.initial[0x200:last]=c.mem[0x200:last]
    seeded.foreground_initial=dict(constructorEntry=hex(constructor),
        constructorCycles=constructor_cycles,controllerInitializationCycles=init_cycles,
        settings='conditional admitted compiled-profile snapshot; no executed EEPROM load or boot',
        calibration='conditional verified Off profile (format 10, empty shape, reference/user/SenseOffset zero); no executed EEPROM load',
        motion='Printing/unlocked with explicitly prepared queue; no host-ingress or PID-tune admission proof',
        dms='single-shot trigger transfer completed at time zero; Waiting with no history, first status at120ms',
        dmsBytes=bytes(c.mem[gauge:gauge+143]).hex(),
        ui='released keys; normal character set and last display refresh at time zero',
        initializedDataSha256=hashlib.sha256(bytes(seeded.initial[0x200:last])).hexdigest())
    return seeded


class InterruptReady(Exception):
    def __init__(self,vector):
        self.vector=vector


class Foreground:
    dms = None
    commands = None
    planner = None
    scope_ms = 120
    expected_thermal_passes = 1

    def __init__(self,c,clock,*,dms=False,commands=(),command_mode='ascii',planner_initial=None):
        self.c=c;self.clock=clock;self.peripherals=clock.peripherals
        self.prelude,self.head,self.crt_return,frame_end,self.stride_reg,self.stride_uses=main_entry(c.img)
        self.main_sp=enter_main_frame(c,frame_end,self.crt_return,clock.original_read)
        self.started=False;self.finished=False;self.t1_due=0;self.may_finish=lambda:False
        self.rounds=0;self.slices=[];self.interruptions=[];self.executed=0
        self.mask_start=None;self.masked_intervals=[]
        self.calls={};self.active=[]
        self.fifo_peek=None
        if self.stride_reg is None:
            self.fifo_peek=c.img.symbols['GCodeInput::peekCurrentCommand()']
            self.fifo_base=c.img.addr(ram_symbol(c.img,'commandQueue'))
        tokens=('GCodeInput::readFromSerial()', 'Extruder::manageTemperatures()',
                      'Commands::checkForPeriodicalActions(', 'Commands::serviceStrainGauge()',
                      'UIDisplay::slowAction(', 'DiagnosticHistory::service(',
                      'tryThermalWatchdogFeed(')
        if self.fifo_peek is not None:
            tokens += ('GCodeInput::peekCurrentCommand()',)
        if dms:
            from dms_foreground import DmsForeground
            tokens += DmsForeground.EXTRA_CALLS
            self.scope_ms=200
        if commands:
            from command_foreground import CommandForeground
            tokens += CommandForeground.EXTRA_CALLS
        if planner_initial is not None:
            from planner_foreground import PlannerForeground
            tokens += PlannerForeground.EXTRA_CALLS + PlannerForeground.COST_CALLS
            if 'appendExtrusion' in planner_initial:
                tokens += PlannerForeground.calibration_observation(c.img)[0]
        for token in tokens:
            found=[name for name,addr in c.img.symbols.items()
                   if addr<0x40000 and c.img.sizes[name] and token in name and '::__c' not in name]
            if not found:continue # LTO may inline a small foreground service.
            assert len(found)==1,(token,found)
            name=found[0];self.calls[c.img.symbols[name]]=dict(name=name,completed=[])
        self.thermal=c.img.find('Extruder::manageTemperatures()')
        self.feed=c.img.find('tryThermalWatchdogFeed(')
        self.init_rx_observer()
        power=getattr(self.peripherals,'power',None)
        if power is not None:
            ptr=c.get(c.img.addr('tempController'),2)
            assert c.mem[ptr+HEATER['pwmIndex']]==0 and c.mem[ptr+HEATER['pidMax']]==255
            if planner_initial is not None and 'appendExtrusion' in planner_initial:
                assert c.mem[ptr+TUNE_START:ptr+TUNE_END] == bytes((c.mem[ptr+HEATER['sensorType']],255))
            else:
                assert not any(c.mem[ptr+TUNE_START:ptr+TUNE_END])
            assert struct.unpack('<f',bytes(c.mem[ptr+HEATER['pidPGain']:ptr+HEATER['pidPGain']+4]))[0]*80>255
            c.mem[ptr+HEATER['targetTemperatureC']:ptr+HEATER['targetTemperatureC']+4]=struct.pack('<f',200)
            c.mem[ptr+TUNE_START:ptr+TUNE_END]=bytes([c.mem[ptr+HEATER['sensorType']],255])
            c.img.foreground_initial=dict(c.img.foreground_initial,power='conditional legal calibrated hotend0 200C target, initial duty off')
        self.initial_tune=[tuple(c.mem[c.get(c.img.addr('tempController')+2*i,2)+TUNE_START:
                                       c.get(c.img.addr('tempController')+2*i,2)+TUNE_END])
                           for i in range(c.img.sizes['tempController']//2)]
        if power is not None:
            assert self.initial_tune[0][0]>0 and self.initial_tune[0][1]==255
            if planner_initial is None or 'appendExtrusion' not in planner_initial:
                assert all(stamp==(0,0) for stamp in self.initial_tune[1:])
        if planner_initial is not None and 'appendExtrusion' in planner_initial:
            assert self.initial_tune==[(row['sensor'],row['power']) for row in
                planner_initial['appendExtrusion']['calibratedHeaterOffControllers']]
        elif power is None:
            assert all(stamp==(0,0) for stamp in self.initial_tune)
        c.sreg=128;c.pc=self.prelude;c.mem[0x6f]=2
        c.watchdog_reset=self.watchdog_reset
        clock.foreground=self
        if dms:self.dms=DmsForeground(self)
        if commands:self.commands=CommandForeground(self,commands,command_mode,
            planner_initial['motionX'] if planner_initial is not None else None,
            planner_initial.get('motionE') if planner_initial is not None else None)
        if planner_initial is not None:self.planner=PlannerForeground(self,planner_initial)

    def observe_mask(self,now,enabled):
        if not enabled and self.mask_start is None:self.mask_start=now
        elif enabled and self.mask_start is not None:
            assert now>=self.mask_start
            self.masked_intervals.append((self.mask_start,now));self.mask_start=None

    def watchdog_reset(self):
        clock=self.clock;c=self.c
        assert self.active and self.active[-1]['function']==self.feed
        assert any(row['function']==self.thermal for row in self.active)
        assert c.img.code[clock.instruction_pc][1]=='wdr'
        self.peripherals.watchdog_reset(clock.now(),clock.instruction_pc)

    def boundary(self,pc):
        c=self.c;clock=self.clock;now=clock.now()
        assert now<self.scope_ms*16000,'main fixture exceeds its declared wall-time scope'
        assert self.peripherals.get('elapsedMs',4)<self.scope_ms,'main fixture exceeds its declared firmware-time scope'
        while self.active and pc==self.active[-1]['returnPc'] and len(c.return_stack)==self.active[-1]['depth']:
            row=self.active.pop();row['end']=now
            if row['function']==self.fifo_peek:
                frames,sp=row.pop('_fifoContext')
                assert c.return_stack==frames and c.sp==sp and c.r[1]==0
                q=self.fifo_base;stride=GCODE_SLOT_BYTES
                count,index=c.get(q+2*stride+2),c.get(q+2*stride)
                assert 0<=count<=2 and 0<=index<2
                ptr=c.pair(24)
                assert ptr==(q+stride*index if count else 0),(count,index,ptr)
                row['fifoPeek']=dict(count=count,readIndex=index,address=ptr,callerRestored=True)
            if self.dms is not None:self.dms.returned(row)
            if self.commands is not None:self.commands.returned(row)
            if self.planner is not None:self.planner.returned(row)
            self.calls[row.pop('function')]['completed'].append(row)
        if pc==self.head and self.may_finish() and self.calls[self.thermal]['completed']:
            assert c.sp==self.main_sp and c.return_stack==[self.crt_return]
            assert self.peripherals.select() is None and self.t1_due>now and not clock.rx.pending
            assert c.mem[self.rx_base+self.rx_size]==c.mem[self.rx_base+self.rx_size+1]
            self.finished=True
            raise InterruptReady(None)
        if c.flag(7) and not clock.previous:
            vector=(17 if self.t1_due<=now else self.peripherals.select())
            if vector is None and hasattr(clock,'rx_slot') and c.mem[0xc1]&0x80:
                clock.rx_slot(now,pc,0)
            if vector is None and clock.rx.pending and c.mem[0xc1]&0x80:vector=25
            if vector is None and clock.tx_pending:vector=26
            if vector is not None:
                self.interruptions.append(dict(cycle=now,pc=hex(pc),vector=vector,
                    stackBytes=0x21ff-c.sp,sreg=c.sreg))
                raise InterruptReady(vector)
        # These observations belong to the instruction that will really run.
        # A boundary suspended by a pending IRQ is not counted twice.
        if self.stride_reg is not None and (pc==self.head or pc in self.stride_uses):
            assert c.r[c.reg(self.stride_reg)]==GCODE_SLOT_BYTES
        if len(self.stride_uses)==4 and pc==self.stride_uses[2]:
            assert c.r[c.reg(c.img.code[pc][2][1])]==0,('nonzero high byte of copied FIFO index',hex(pc))
        if pc==self.head:self.rounds+=1
        lcd=getattr(self.peripherals,'lcd',None)
        if lcd is not None:lcd.boundary(pc,now)
        if self.dms is not None and pc==self.dms.gauge_clock_return:
            self.dms.observe_gauge_time()
        if pc in self.calls and not same_observed_call(self.active, pc, c.return_stack):
            assert c.return_stack
            if pc==self.feed:
                assert (c.r[24],c.r[22])==(int(getattr(self.peripherals,'power',None) is not None),1), 'expected completed regular thermal decision'
            self.active.append(dict(function=pc,start=now,returnPc=c.return_stack[-1],
                                    depth=len(c.return_stack)-1))
            if pc==self.fifo_peek:
                self.active[-1]['_fifoContext']=(c.return_stack[:-1],c.sp+3)
            if self.dms is not None:self.dms.enter(self.active[-1])
            if self.commands is not None:self.commands.enter(self.active[-1])
            if self.planner is not None:self.planner.enter(self.active[-1])
        self.executed+=1

    def run_until_interrupt(self,now,t1_due,may_finish):
        c=self.c;clock=self.clock
        assert self.peripherals.current is None and clock.resume is None
        self.t1_due=t1_due;self.may_finish=may_finish
        clock.entry=now;clock.vector=None;clock.stop_pc=self.crt_return;clock.stop_returns=[]
        clock.previous=self.started
        c.cy=0;c.timeline=[];c.edges=[];c.calls=[];c.timer_writes=[]
        self.peripherals.foreground_active=True
        try:
            c.run(c.pc,limit=200000,resume=True,return_pc=self.crt_return)
            raise AssertionError('main unexpectedly returned')
        except InterruptReady as ready:
            end=clock.now()
            assert not c.edges,'foreground changed a STEP output'
            assert not clock.partial and clock.sample is None and clock.arm is None
            assert not any(a in (0x88,0x89,0x6f) for _,a,_ in c.timer_writes), 'foreground changed Timer1'
            self.slices.append((now,end))
            self.started=True
            return ready.vector,end
        finally:
            self.peripherals.foreground_active=False

    def init_rx_observer(self):
        self.rx_base = self.c.img.addr('UsbSerial::rx_')
        self.rx_size = rx_ring_size(self.c.img)
        # LD, SUBI -1, optional ANDI 0x7f, STS. A byte wraps naturally at 256.
        self.rx_store_delta = 6 if self.rx_size == 128 else 4
        self.rx_data_reads = []
        self.rx_reads = []  # Committed at publication; used by DMS overlap witnesses.
        self.rx_tails = []
        self.pending_rx_read = None

    def observe_rx_read(self, pc, cycle, index, value):
        row = dict(cycle=cycle, index=index, value=value, pc=pc)
        self.rx_data_reads.append(row)
        # The inlined UsbSerial::read loads its payload, increments and wraps
        # its tail register, then publishes that register. A preview LD may read
        # the same slot/value, but has no such store. Fail closed if the linked
        # consumer changes: a later unmatched tail write is an error.
        code = self.c.img.code
        store = code.get(pc + self.rx_store_delta)
        if not store or store[1] != 'sts' or int(store[2][0], 0) != self.rx_base + self.rx_size + 1:
            return
        reg = store[2][1]
        assert code[pc][0:2] == (2, 'ld')
        assert code[pc+2][0:3] == (2, 'subi', (reg, '0xFF'))
        if self.rx_size == 128:
            assert code[pc+4][0:3] == (2, 'andi', (reg, '0x7F'))
        assert self.pending_rx_read is None, 'second consumer load before tail publication'
        assert index == self.c.mem[self.rx_base+self.rx_size+1] != self.c.mem[self.rx_base+self.rx_size]
        self.pending_rx_read = row

    def observe_rx_tail(self, pc, cycle, value):
        row = self.pending_rx_read
        assert row is not None and pc == row['pc'] + self.rx_store_delta, 'tail published without matching consumer load'
        assert row['cycle'] < cycle
        old = self.c.mem[self.rx_base+self.rx_size+1]
        assert row['index'] == old and value == (old+1) % self.rx_size
        assert self.c.mem[self.rx_base+old] == row['value']
        self.rx_reads.append(dict(cycle=cycle, index=old, value=row['value'], loadCycle=row['cycle']))
        self.rx_tails.append(dict(cycle=cycle, value=value))
        self.pending_rx_read = None

    def report(self):
        assert self.finished and not self.active
        c=self.c
        assert c.r[1]==0 and c.mem[0x5c]==0 and c.sp==self.main_sp
        assert c.symget('UsbSerial::lossFlags_')==0
        assert not c.symget('Printer::printJob',1,5)
        assert not c.symget('Printer::flag0')&4, 'temperature sensor defect'
        assert c.symget(ram_symbol(c.img,'outputsAdmitted'))==1
        assert c.symget(ram_symbol(c.img,'heaterGrantProgress'))==0
        cookie=ram_symbol(c.img,'heaterResetCookie')
        power=getattr(self.peripherals,'power',None)
        assert c.img.sizes[cookie]==4 and c.symget(cookie,4)==(0xd39a6c51 if power is not None else 0)
        tx=c.img.addr('UsbSerial::tx_')
        assert c.mem[tx+64]==c.mem[tx+65] and c.mem[0xc1]==0x98
        if self.clock.tx is None:assert c.mem[tx+64]==0
        else:assert not self.clock.tx.unfinished
        q=ram_symbol(c.img,'commandQueue')
        assert c.symget(q,1,c.img.sizes[q]-1)==0
        assert self.mask_start is None
        thermal=len(self.calls[self.thermal]['completed'])
        assert thermal==len(self.calls[self.feed]['completed'])==len(self.peripherals.watchdog_resets)
        assert thermal==len(self.peripherals.deadline_writes)==self.expected_thermal_passes
        for thermal_call,feed_call,deadline,reset in zip(self.calls[self.thermal]['completed'],self.calls[self.feed]['completed'],self.peripherals.deadline_writes,self.peripherals.watchdog_resets):
            assert thermal_call['start']<feed_call['start']<deadline['cycle']<reset['cycle']<feed_call['end']<thermal_call['end']
        # The final controller state must match its last completed pass.
        thermal_call=self.calls[self.thermal]['completed'][-1]
        controllers=[]
        readings=ram_symbol(c.img,'controllerReadings')
        assert c.img.sizes[readings]==5*(c.img.sizes['tempController']//2)
        # Every 32nd ADC high-byte read completes a batch in COMPB. Its
        # interrupted firmware clock is the source timestamp used by the HAL.
        batches=[]
        for sample in self.peripherals.adc.reads[31::32]:
            service,=(s for s in self.peripherals.services[22] if s['start']<=sample['highCycle']<s['end'])
            batches.append((sample['channel'],service['end'],service['clockBefore'][0]))
        for i in range(c.img.sizes['tempController']//2):
            ptr=c.get(c.img.addr('tempController')+2*i,2)
            control_state=2  # ReadingState::Control
            assert c.mem[ptr+1] and c.symget(readings,1,5*i+4)==control_state, 'expected a control-valid converted reading'
            assert c.mem[ptr+HEATER['pwmIndex']]==i, 'heater ADC/PWM slot identity'
            channel=self.peripherals.channels[c.mem[ptr+HEATER['pwmIndex']]]
            source=[(end,stamp) for pin,end,stamp in batches if pin==channel and end<=thermal_call['end']]
            prior=[item for item in source if item[0]<thermal_call['start']]
            assert prior
            possible=[stamp for end,stamp in source if end>=prior[-1][0]]
            published=c.symget(readings,4,5*i)
            assert published in possible, ('cached temperature lost its ADC publication time',i,published,possible)
            value=lambda off:struct.unpack('<f',bytes(c.mem[ptr+off:ptr+off+4]))[0]
            row=dict(index=i,raw=c.get(ptr+HEATER['currentTemperature'],2),
                currentC=value(HEATER['currentTemperatureC']),targetC=value(HEATER['targetTemperatureC']),
                integral=value(HEATER['tempIState']),adcPublishedAtMs=published,
                lastUpdateMs=c.get(ptr+HEATER['lastTemperatureUpdate'],4),
                pidHistoryValid=c.mem[ptr+HEATER['pidHistoryValid']],flags=c.mem[ptr+HEATER['flags']],
                tunedSensor=c.mem[ptr+HEATER['tunedSensorType']],tunedPower=c.mem[ptr+HEATER['tunedPowerLimit']])
            assert row['raw']==2048 and 100<row['currentC']<120 and row['integral']==0
            if power is not None and i==0:
                assert row['targetC']==200 and row['flags']==2
            else:
                assert row['targetC']==0 and row['flags']==0
            assert row['pidHistoryValid']==1
            assert 0<row['lastUpdateMs']<=self.peripherals.get('elapsedMs',4)<self.scope_ms
            assert (row['tunedSensor'],row['tunedPower'])==self.initial_tune[i]
            controllers.append(row)
        cooler_names=[name for name,addr in c.img.symbols.items() if addr >= 0x800200
                      and ('hotend0CoolerDuty' in name or 'hotend1CoolerDuty' in name)]
        if c.img.board == 'RF2000-X44':
            assert cooler_names == [ram_symbol(c.img,'hotend0CoolerDuty')]
        else:
            assert not cooler_names, cooler_names
        coolers=[c.symget(name) for name in cooler_names]
        assert all(duty == 255 for duty in coolers)
        return dict(initialState=c.img.foreground_initial,mainEntry=hex(self.prelude),
            loopHead=hex(self.head),crtReturnPc=hex(self.crt_return),mainStackBytes=0x21ff-self.main_sp,
            queueStrideRegister=self.stride_reg,queueStrideUses=[hex(pc) for pc in self.stride_uses],completedMainRounds=self.rounds,
            executedInstructions=self.executed,ownCycles=sum(b-a for a,b in self.slices),
            completedCalls={v['name']:v['completed'] for v in self.calls.values()},
            interruptAdmissions=self.interruptions,foregroundSlices=self.slices,
            jointSpans=self.clock.joint_spans,stackObserved=0x21ff-c.minsp,
            thermalCompletions=thermal,observedIclearIntervals=self.masked_intervals,
            maximumObservedIclearCycles=max(b-a for a,b in self.masked_intervals),
            rxDataReads=self.rx_data_reads,rxCommittedReads=self.rx_reads,rxTailWrites=self.rx_tails,
            finalTransport=dict(txHead=c.mem[tx+64],txTail=c.mem[tx+65],
                commandQueueCount=c.symget(q,1,c.img.sizes[q]-1),ucsr0b=c.mem[0xc1],
                rxHead=c.mem[self.rx_base+self.rx_size],rxTail=c.mem[self.rx_base+self.rx_size+1],
                lossFlags=c.symget('UsbSerial::lossFlags_')),
            temperatureControllers=controllers,coolerPwm=coolers,
            releaseProof=False,scope=('Actual persistent main with conditional warm state; one checked G1 planner append followed by G21/ACK dispatch; no boot, sustained refill or global response proof'
                if self.planner is not None else 'Actual persistent main with conditional warm state; finite checked G21 parser/ACK/dispatch and comment RX; no boot, planner admission/refill or global response proof'
                if self.commands is not None else 'Actual persistent main with conditional warm state; finite comment RX and seeded TX consumer; no command/ACK publication, boot or global response proof'
                if self.clock.tx is not None else 'Actual persistent main with conditional warm state; finite comment RX, no commands/TX, boot or global response proof'))
