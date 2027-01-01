"""X44 contour observer preflight for an independent candidate build.

python3 -B contour_sites.py 2992.zip 1436.zip avr-objdump 3000.zip [IMAGE ...]
IMAGE is a CI ZIP or an extracted RF2000-X44 directory. Output hashes are
observations to compare against independently obtained pins. No release claim.
"""
from contextlib import ExitStack, contextmanager
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from joint import solo_native_contours as model

route, pair = model.route, model.pair
# An optional observer subclass also defines read(), but only the
# original admission observer contains the two post-LDS sites.
ADMISSION = model.admit.Measure
BOARD = pair.pair.BOARD
BASE = '12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1'
ELF = 'build/Repetier.ino.elf'
HEX = 'build/Repetier.ino.hex'
DIS = 'disassembly.txt'
SYMS = 'symbols.txt'
VERIFY = pair.pair.solo_compare.verify


def tools_for(source, original, objdump):
    VERIFY(source,BASE)
    VERIFY(original,model.NATIVE)
    with ZipFile(original) as z:
        tools = json.loads(z.read('summary.json'))['toolchain_sha256']
    assert objdump.name == 'avr-objdump'
    for tool in ('avr-nm','avr-objdump','avr-objcopy'):
        VERIFY(objdump.with_name(tool),tools[tool])


def load_image(path,objdump):
    files=(ELF,HEX,DIS,SYMS)
    gates=None
    meta={}
    if path.is_dir():
        members={name:(path/name).read_bytes() for name in files}
    else:
        with ZipFile(path) as z:
            assert len(z.namelist()) == len(set(z.namelist()))
            members={name:z.read(BOARD+'/'+name) for name in files}
            status=json.loads(z.read('summary.json'))
            assert not status['failures']
            assert status['targets'][BOARD]['elf_sha256']==sha256(members[ELF]).hexdigest()
            meta={'BUILD':status['sha'],'ARCHIVE':sha256(path.read_bytes()).hexdigest()}
            if 'task0032/irq-cpu.json' in z.namelist():
                irq=json.loads(z.read('task0032/irq-cpu.json'))
                assert irq['testedMerge']==status['sha']
                vector=irq['boards'][BOARD]['17']
                assert vector['conditionalOwnCpuBudget']['elfSha256']==status['targets'][BOARD]['elf_sha256']
                gates=vector['pendingAdvanceGate']
    with TemporaryDirectory() as work:
        elf=Path(work)/'image.elf'
        hx=Path(work)/'image.hex'
        elf.write_bytes(members[ELF])
        assert check_output([objdump.with_name('avr-nm'),'-a','-S','-C',elf])==members[SYMS]
        check_output([objdump.with_name('avr-objcopy'),'-O','ihex','-R','.eeprom',elf,hx])
        assert hx.read_bytes()==members[HEX]
        machine=re.compile(rb'^[ \t]*[0-9a-f]+:[ \t]+(?:[0-9a-f]{2}[ \t]+)+.*$',re.M)
        listing=check_output([objdump,'-d','-C','-z',elf])
        assert machine.findall(listing)==machine.findall(members[DIS])
    raw=BytesIO()
    with ZipFile(raw,'w') as z:
        for name,value in members.items():
            z.writestr(BOARD+'/'+name,value)
    img=route.cold_boot.linked.Image(raw,BOARD)
    _,members[DIS]=members[DIS].split(b'Disassembly of section .text:\n')
    pins={'FLASH':sha256(img.flash).hexdigest(),'ELF':sha256(members.pop(ELF)).hexdigest(),
          'PINS':{name:sha256(data).hexdigest() for name,data in members.items()}}
    return img,meta,pins,gates


def sites(img):
    def owner(start):
        name,=[n for n in img.symbols if n.startswith(start)]
        first=img.symbols[name]
        return range(first,first+img.sizes[name])
    def access(area,op,addr):
        return sorted(pc for pc in area if pc in img.code and img.code[pc][:2]==(4,op)
                      and int(img.code[pc][2][int(op=='lds')],0)==addr)
    def named(pc,text):
        width,op,args,comment=img.code[pc]
        assert width==4 and op=='call' and text in comment
        assert int(args[0],0)==owner(text).start
    # UART and motion observers see the PC *after* the data instruction.
    rx=owner('__vector_25')
    status,=access(rx,'lds',0xc0)
    read,=access(rx,'lds',0xc6)
    assert status+4==read
    retire,=access(owner('MoveQueue::retireFront()'),'sts',0x168f)
    assert img.code[retire+4][:2]==(2,'ret')
    move=owner('long StepExecutor::performMove<(unsigned char)1>(')
    first,second=access(move,'sts',0xa35)
    for pc in (first,second):
        assert pc-4 in access(move,'sts',0xa36)
        assert pc+4 in access(move,'lds',0x6e)
        assert img.code[pc+8][2]==(img.code[pc+4][2][0],'1')
        if img.code[pc+8][:2]==(2,'sbrs'):
            named(pc+10,'ExtrusionOutput::startTimer(')
        else:
            assert img.code[pc+8][:2]==(2,'sbrc')
            assert img.code[pc+10][:2]==img.code[pc+16][:2]==(2,'rjmp')
            targets=[at+2+int(img.code[at][2][0][1:]) for at in (pc+10,pc+16)]
            assert targets==[int(img.code[at][3].split()[0],16) for at in (pc+10,pc+16)]
            assert targets[0]==targets[1] and targets[0] in move
            named(pc+12,'ExtrusionOutput::startTimer(')
    duty=owner('HAL::setHeaterDuty(')
    cli,=[pc for pc in duty if pc in img.code and img.code[pc][:2]==(2,'cli')
          and 'checkHeaterLeases()' in img.code[pc+2][3]]
    named(cli+2,'(anonymous namespace)::checkHeaterLeases()')
    temp=owner('Extruder::manageTemperatures()')
    # Temperature observers run before the instruction.
    return {0x29f80:status+4,0x29f84:read+4,0x28484:retire+4,
            0x2d454:first+4,0x2d4f4:second+4,0xe3de:duty.start,0xe438:cli,0x2b740:temp.start}


def layout(img):
    start,end=img.symbols['__ctors_start'],img.symbols['__ctors_end']
    assert (start,end)==(0x5092,0x5094)
    entry=2*int.from_bytes(img.flash[start:end],'little')
    target=img.find('global constructors keyed to ')
    assert img.code[entry][:3]==(4,'jmp',(hex(target),))
    pos=img.symbols['Com::tFirmware']
    text=img.flash[pos:pos+img.sizes['Com::tFirmware']]
    date,=re.finditer(rb' COMPILED:([A-Z][a-z]{2} [ 0-3][0-9] [0-9]{4}) FIRMWARE_URL:',text)
    return dict(constructor=target,trampoline=entry,day=pos+date.start(1)+5,
                timer1=img.symbols['__vector_17'])


def replace(stack,fn,mapping):
    # Some membership tests are compiled to one tuple constant.
    old=fn.__code__
    seen=set()
    def change(item):
        if type(item) in (tuple,frozenset):
            return type(item)(change(x) for x in item)
        if type(item)==int and item in mapping:
            seen.add(item)
            return mapping[item]
        return item
    const=change(old.co_consts)
    assert seen==set(mapping),(fn.__qualname__,mapping.keys()-seen)
    stack.callback(setattr,fn,'__code__',old)
    fn.__code__=old.replace(co_consts=const)


@contextmanager
def observers(table):
    with ExitStack() as stack:
        def update(fn,*keys):
            replace(stack,fn,{key:table[key] for key in keys})
        update(ADMISSION.read,0x29f80,0x29f84)
        update(pair.focus.warm.host.contour.Run.write,0x28484,0x2d454,0x2d4f4)
        update(pair.focus.warm.heat.Bed.boundary,0xe3de,0xe438,0x2b740)
        update(pair.focus.Focused.boundary,0xe438,0x2b740)
        yield


def ram(img):
    raw=route.joint_auto.sram(img)
    result={re.sub(r'\.lto_priv\.\d+$','',name):pair for name,pair in raw.items()}
    assert len(result)==len(raw)==202
    return result


def aliases(ref,img):
    # Old startup hooks use two exact GCC-generated clone names. Provide
    # aliases only when the corresponding function is unambiguous.
    view=copy(img)
    view.symbols,view.sizes=img.symbols.copy(),img.sizes.copy()
    for prefix in ('UIDisplay::acknowledgeRecoveryDialog()','UIDisplay::executeAction(int)'):
        old,=[k for k in ref.symbols if k.startswith(prefix+' [clone .constprop.')]
        new,=[k for k in img.symbols if k.startswith(prefix+' [clone .constprop.')]
        assert re.fullmatch(re.escape(prefix)+r' \[clone \.constprop\.\d+\]',new)
        view.symbols[old],view.sizes[old]=img.symbols[new],img.sizes[new]
    # The startup loop calls one service whose suffix can also change.
    # Require the address operand, target and mnemonic independently.
    view.code=img.code.copy()
    prefix='serviceTransportFailure() [clone .lto_priv.'
    old,=[k for k in ref.symbols if k.startswith(prefix)]
    new,=[k for k in img.symbols if k.startswith(prefix)]
    assert re.fullmatch(re.escape(prefix)+r'\d+\]',new)
    pc=img.symbols['main']+0x6b20-ref.symbols['main']
    width,op,args,comment=img.code[pc]
    assert (width,op)==(4,'call') and int(args[0],0)==img.symbols[new]
    assert comment.endswith('<'+new+'>')
    view.code[pc]=(width,op,args,comment.replace(new,old))
    return view


def preflight(ref,img,gates):
    table=sites(img)
    result=layout(img)
    assert img.initial==ref.initial and ram(img)==ram(ref)
    with ExitStack() as stack:
        route.base.observers(stack,ref,aliases(ref,img))
        stack.enter_context(observers(table))
        # Permits a moved vector, retains all original relative-offset,
        # byte-sequence and IRQ-report checks. Stop on any internal shift.
        replace(stack,route.joint_auto.check_gates,{0xe5ba:result['timer1']})
        route.joint_auto.check_gates(img,gates)
    return {**{k:hex(v) for k,v in result.items()},
            'observers':{hex(k):hex(v) for k,v in table.items()}}


def controls(img):
    # Mutations are made after the file/hash checks, on a private decoder
    # table. They isolate the semantic conditions used to derive the PCs.
    trial=copy(img)
    trial.code=img.code.copy()
    table=sites(img)
    for pc in (table[0x29f84]-4,table[0x28484]-4,table[0x2d4f4]+4,table[0xe438]):
        old=trial.code[pc]
        trial.code[pc]=(old[0],'nop',(),old[3])
        try:
            sites(trial)
        except (AssertionError,ValueError):
            pass
        else:
            raise AssertionError(('accepted missing observer',hex(pc)))
        trial.code[pc]=old
    entry=layout(img)['trampoline']
    trial.code[entry]=(4,'jmp',('0x0',),'')
    try:
        layout(trial)
    except AssertionError:
        pass
    else:
        raise AssertionError('accepted changed constructor')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<5:
        raise SystemExit(__doc__)
    source,original,objdump,*paths=[Path(p).resolve() for p in sys.argv[1:]]
    tools_for(source,original,objdump)
    ref=route.s.candidate_image(source)
    VERIFY(paths[0],model.ARDUINO)
    active=None
    for index,path in enumerate(paths):
        img,meta,pins,gates=load_image(path,objdump)
        print(path.name,json.dumps({**meta,**pins}),flush=True)
        if gates:
            active=meta['BUILD'],gates
        if path==original:
            assert pins==model.IMAGES[1]
        if not index:
            assert pins==model.IMAGES[0]
            assert all(old==new for old,new in sites(img).items())
        controls(img)
        pilot=not meta or meta['BUILD']!=active[0]
        print('structural check only' if pilot else 'paired IRQ report',
              json.dumps(preflight(ref,img,active[1])),flush=True)
