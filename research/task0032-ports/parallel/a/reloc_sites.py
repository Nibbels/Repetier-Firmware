"""X44 contour and boot observer relocation. Structural checks only.

Use preflight(ref,img,gates) with a report bound to the current build.
Only a local directory may use preflight(..., pilot=True) and #3000 gates.
The two contexts observers(sites(img)) and reloc_ram.observe(img) remain
separate. Pass startup as route.base.observers with the original image.
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import re

import contour_sites as original
from contour_sites import (BOARD, BASE, ELF, HEX, DIS, SYMS, VERIFY, aliases,
                           load_image, model, observers, pair, ram, replace,
                           route, tools_for)
from reloc_ram import locations


def sites(img):
    # Reuse all instruction- and owner-level checks. Replace only the
    # three SRAM operand literals matched by the original locator.
    address = locations(img)
    with ExitStack() as stack:
        replace(stack,original.sites,{a:address[a] for a in (0x168f,0xa35,0xa36)})
        return original.sites(img)


def layout(img):
    start,end=img.symbols['__ctors_start'],img.symbols['__ctors_end']
    assert (start,end)==(0x5092,0x5094)
    entry=2*int.from_bytes(img.flash[start:end],'little')
    target=img.find('global constructors keyed to ')
    if entry!=target:
        assert img.code[entry][:3]==(4,'jmp',(hex(target),))
    # A constructor may fit inside the direct word-address range again.
    # Check its actual prologue and first write in either layout.
    assert img.code[target][:3]==(2,'push',('r28',))
    assert img.code[target+2][:3]==(2,'push',('r29',))
    dest=img.addr('uid')+0x42
    assert img.code[target+4][:3]==(4,'sts',(f'0x{dest:04X}','r1'))
    assert img.flash[target:target+8]==bytes.fromhex('cf93 df93 1092')+dest.to_bytes(2,'little')
    pos=img.symbols['Com::tFirmware']
    text=img.flash[pos:pos+img.sizes['Com::tFirmware']]
    date,=re.finditer(rb' COMPILED:([A-Z][a-z]{2} [ 0-3][0-9] [0-9]{4}) FIRMWARE_URL:',text)
    return dict(constructor=target,trampoline=entry,day=pos+date.start(1)+5,
                timer1=img.symbols['__vector_17'])


def check_sram(ref,img):
    """Match all 202 symbols and all bytes, including anonymous data."""
    before,after=ram(ref),ram(img)
    layers='Printer::layers'
    assert before[layers]==(0x80022a,16)
    if after[layers]==before[layers]:
        assert after==before and img.initial==ref.initial
        return
    assert after[layers]==(0x80022a,24)
    speed='_ZN13HotendCoolers12_GLOBAL__N_115configuredSpeedE'
    pretty='HotendCoolers::(anonymous namespace)::configuredSpeed'
    if pretty in after:
        assert speed not in after
        after[speed]=after.pop(pretty)
    assert before.keys()==after.keys()
    expected={name:(at+8*(at>=0x80023a),size) for name,(at,size) in before.items()}
    expected[layers]=(0x80022a,24)
    assert ref.initial[-8:]==bytes(8)
    data=bytearray(ref.initial[:-8])
    data[0x23a:0x23a]=bytes(8)

    # LTO can exchange these two independent initialized bytes.
    count='__vector_22::compensationCountdown'
    assert (before[count],before[speed])==((0x800200,1),(0x800201,1))
    if after[speed]==before[count]:
        expected[speed],expected[count]=before[count],before[speed]
        data[0x200],data[0x201]=data[0x201],data[0x200]

    # The five untitled .data bytes may precede the two RGB constants.
    black,white='Lighting::Black','Lighting::White'
    assert (before[black],before[white])==((0x800499,3),(0x80049c,3))
    if after[black]==(0x8004a6,3):
        expected[black],expected[white]=(0x8004a6,3),(0x8004a9,3)
        data[0x4a1:0x4ac]=data[0x4a7:0x4ac]+data[0x4a1:0x4a7]
    assert after==expected

    # Both initialized pointers must still select the same controllers.
    for offset,owner,field in ((0,'extruder',29),(2,'heatedBedController',0)):
        a=img.addr('tempController')+offset
        assert data[a:a+2]==(ref.addr(owner)+field).to_bytes(2,'little')
        data[a:a+2]=(img.addr(owner)+field).to_bytes(2,'little')
    assert data==img.initial


def startup(stack,ref,candidate):
    """Bind the startup PCs from joint_three_start, without its dated clocks."""
    view=aliases(ref,candidate)
    address=locations(candidate)
    moved={}
    def location(pc):
        name,=[n for n,at in ref.symbols.items() if at<=pc<at+ref.sizes[n]]
        assert ref.sizes[name]==view.sizes[name]
        new=view.symbols[name]+pc-ref.symbols[name]
        old,now=ref.code[pc],view.code[new]
        if pc==0x28bfc:
            # At the ADC publication, the high byte is cleared first.
            assert name=='__vector_22'
            for delta,addr in ((0,0x4cf),(4,0x4ce)):
                assert ref.code[pc+delta][:3]==(4,'sts',(f'0x{addr:04X}','r1'))
                dest=address[addr]
                assert view.code[new+delta][:3]==(4,'sts',(f'0x{dest:04X}','r1'))
                assert view.flash[new+delta:new+delta+4]==b'\x10\x92'+dest.to_bytes(2,'little')
        elif old[1]=='call':
            assert old[:2]==now[:2]==(4,'call')
            assert old[3].split('<',1)[1]==now[3].split('<',1)[1]
            if pc==0x664a:
                assert now[2]==(hex(view.symbols['UsbSerial::begin()']),)
            else:
                assert pc==0x6b20  # actual clone operand checked in aliases
        else:
            assert old[:3]==now[:3]
        moved[pc]=new
        return new

    def move(fn,*pcs):
        replace(stack,fn,{pc:location(pc) for pc in pcs})

    base=route.base
    assert location(0x62be)+4==location(0x62c2)
    move(base.s.Serial.__init__,0x62c2,0x664a,0x6b20)
    move(base.s.candidate_boundary,0x6334,0x664a,0x6b20)
    for fn in (base.recovery_panel.Panel.__init__,base.recovery_panel.Panel.boundary):
        move(fn,0x3454a,0x3006c,0x9440,0x12fa0)
    move(base.start.Trial.boundary,0x28bfc)
    return moved


def pilot_gates(img,gates):
    # Exact #3000 pendingAdvanceGate, never transplant budgets or timings.
    assert sha256(json.dumps(gates,sort_keys=True).encode()).hexdigest()==(
        '147665d6de7f1a026bc67c1343b9e36da771033e348b866911168b4fd8867032')
    shift=img.symbols['__vector_17']-0xe5ba
    def move(pc):
        return hex(int(pc,16)+shift)
    result={'pilotOnly':True}
    for key in ('gateEntry','idleCorrectionAdmissionGate','idleCorrectionReturnGate',
                'cmpPreServiceAdmissionGate','cmpServiceAdmissionGate','normalDispatchSuccessor'):
        result[key]=move(gates[key])
    for key in ('gateInstructions','exclusiveRecheckInstructions'):
        result[key]=[move(pc) for pc in gates[key]]
    return result


def preflight(ref,img,gates,*,pilot=False):
    if not __debug__:
        raise RuntimeError('Active assertions required')
    check_sram(ref,img)
    table=sites(img)
    result=layout(img)
    if pilot:
        gates=pilot_gates(img,gates)
    else:
        assert 'pilotOnly' not in gates and gates['releaseProof'] is False
    with ExitStack() as stack:
        boot=startup(stack,ref,img)
        stack.enter_context(observers(table))
        # Pin the relocated vector and retain every raw opcode, offset
        # and report-address check from the original gate verifier.
        replace(stack,route.joint_auto.check_gates,{0xe5ba:result['timer1']})
        route.joint_auto.check_gates(img,gates)
    return {**{k:hex(v) for k,v in result.items()},
            'observers':{hex(k):hex(v) for k,v in table.items()},
            'startup':{hex(k):hex(v) for k,v in boot.items()},
            'gateEntry':gates['gateEntry'],'pilotOnly':pilot}
