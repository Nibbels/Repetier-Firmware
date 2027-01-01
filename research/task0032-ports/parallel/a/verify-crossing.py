"""X44 Solo functional check of the final 20 mm deposition. No timing claim.

python3 -B verify-crossing.py FW PORTS B_DIR AVR_OBJDUMP RF2000-X44
python3 -B verify-crossing.py FW PORTS B_DIR AVR_OBJDUMP ARDUINO.zip --build COMMIT --sha256 ZIP_SHA256
"""
import argparse
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import runpy
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

BOARD='RF2000-X44'
PILOT={
    'build/Repetier.ino.elf': '9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375',
    'build/Repetier.ino.hex': '1866fda3f3aae5936a467e21ac00f593881b38000c15f6ed9e91cda32387e326',
    'symbols.txt': '221f02707319e2eda4f0524628153114d81cc4d1a9d6b4a45d5512d7301ab095',
    'disassembly.txt': 'e5a88ac5cf2780fca96d678f1ab04595ded04a9b03c00aed93b25186df65ea87',
}
G1={
    '0badd95f05d9ff70fa0be8f7d0cd490a9f727a5bebbbff9f955c618072a1fc64',
    '42442db885e41f360a5c5dfe76262fa0e5b5c2777c4b3a367ca1d76badf71dd1',
    '4f3af907df8f3fdbe235320c8f9bc189419e012f3749bc20429fd89c5a9ba96c',
}
LAYERS='Printer::layers'
E='Printer::extrusionCompensation'
RATIO,UNIT=419430,1<<23


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def dependencies(args):
    # B's planner fixture originally pinned a 16-byte PrintLayers layout.
    # Require the six-word layout and bind the report-only g1 helper separately.
    ports,b,tools=args.ports,args.partner,args.source/'tools/task0032'
    assert args.objdump.name=='avr-objdump'
    for path,expected in {
        ports/'solo_handoff.py':'c51db57289a43ef8e0a6b2806ec93906c80b722222220a170b00fab1cbeacb14',
        ports/'cold_boot.py':'ba7d56792e27ccfd9d0d417a67a7a3d6ce9370eced1f5063c844eb704e0f5f80',
        ports/'parallel/a/contour_sites.py':'99bc1d274028e20fdcf331d49f6ffc19247fec82f80a2f484336cc740442f6d9',
        b/'planned.py':'7cc7f5ced242d865c49f63a4db0ff89645985f5fe148d466bc82af48aef63d93',
        b/'contour.py':'71048a3124373540ee0bf13b13862b4f2455e4a0ed33aa0448dbf49ac53a8ae3',
        b/'images.py':'a8bc49628dd297b180078ef8f83eac4da8cec8b1e04f780cc398f4cd4c9c03e5',
        b/'balance.py':'f66d084193e28eb47bad9cbd6ad87c49ec98603af1f141c27afea0ce33c7e6e1',
        args.objdump:'13c4ffa412cee486da9b4a55293e5db5800f1f3984b277165de98e3120b977a2',
        args.objdump.with_name('avr-nm'):'f9543d7711464389af3096cc5ed883ebf152460d95dd0b66a9030158f83876d0',
        args.objdump.with_name('avr-objcopy'):'8863def21c72adc22e14241de6bb76b13e9c74734778114afd9c1a3154c3b552',
    }.items():
        assert digest(path)==expected,path
    names=('avr_peripherals command_foreground foreground_fixture peripheral_fixture '
           'planner_foreground printline_layout thermal_layout uart_fifo2 usart_rx current-stop-tail-linked')
    files=[tools/(n+'.py') for n in names.split()]+[args.source/'Repetier/Ui.h']
    stamp=sha256(b''.join(bytes.fromhex(digest(p)) for p in files)).hexdigest()
    assert stamp=='90505de1c2421e0b8746c9cf00ef8b5641f3e40bece760943ef9094adb8c3af8',stamp
    g1=digest(tools/'g1_cost_partition.py')
    assert g1 in G1,('Review g1_cost_partition.py before updating its pin',g1)
    sys.path[:0]=[str(ports/'parallel/a'),str(ports),str(b.parent),str(tools)]
    import foreground_fixture as ff, planner_foreground as planner, printline_layout as slot
    import solo_handoff
    import contour_sites as site
    assert Path(site.__file__).resolve()==ports/'parallel/a/contour_sites.py'
    assert Path(solo_handoff.__file__).resolve()==ports/'solo_handoff.py'
    for name in names.split()[:-1]+['g1_cost_partition']:
        if name in sys.modules:
            assert Path(sys.modules[name].__file__).resolve()==tools/(name+'.py'),name
    plan=import_module(b.name+'.planned')
    contour=import_module(b.name+'.contour')
    assert plan.hand is solo_handoff and contour.plan is plan
    for name in ('planned','contour','images','balance'):
        assert Path(sys.modules[b.name+'.'+name].__file__).resolve()==b/(name+'.py')
    def fixtures(root):
        assert root==args.source
        return ff,planner
    plan.fixtures=fixtures
    return site,plan,contour.compare,ff,planner,slot,g1


def image(args,site):
    pilot=args.image.is_dir()
    if pilot:
        assert args.build is args.sha256 is None
        for name,value in PILOT.items():
            assert digest(args.image/name)==value,name
    else:
        assert args.build and args.sha256 and digest(args.image)==args.sha256
    img,meta,pins,_=site.load_image(args.image,args.objdump)
    if not pilot:
        assert len(args.build)==40 and meta=={'BUILD':args.build,'ARCHIVE':args.sha256}
    # The Arduino archive includes the actual sketch. Ignore the line directive only.
    files=('PrintLayers.h','BedMesh.cpp','Motion.cpp','StepExecutor.cpp','ExtrusionCompensation.h')
    def check(read):
        for name in files:
            first,body=read('build/sketch/'+name).split(b'\n',1)
            assert first.startswith(b'#line 1 ') and body==(args.source/'Repetier'/name).read_bytes(),name
        return read(site.ELF)
    if pilot:
        assert args.canonical is None
        elf=check(lambda name:(args.image/name).read_bytes())
    elif args.canonical:
        path,pin=args.canonical
        path=Path(path).resolve()
        assert digest(path)==pin and pin!=args.sha256
        with ZipFile(path) as a, ZipFile(args.image) as n:
            assert len(a.namelist())==len(set(a.namelist()))
            ar,nr=(json.loads(z.read('summary.json')) for z in (a,n))
            assert ar['sha']==nr['sha']==args.build and not ar['failures'] and not nr['failures']
            assert ar['build_profile']=='standard-recovery' and nr['profile']=='native-avr-recovery'
            linked=json.loads(n.read('build-comparison.json'))
            assert linked['testedMerge']==args.build and linked['arduinoSha256']==pin
            board=linked['boards'][BOARD]
            assert board['allDifferencesResolved'] and board['firmwareTranslationUnits']==51
            assert board['generatedArduinoWrapperOnly'] and not board['arduinoCoreExtractedMembers']
            assert a.read(BOARD+'/'+site.SYMS)==n.read(BOARD+'/'+site.SYMS)
            reference=check(lambda name:a.read(BOARD+'/'+name))
            assert sha256(reference).hexdigest()==ar['targets'][BOARD]['elf_sha256']
            elf=n.read(BOARD+'/'+site.ELF)
        meta.update(canonical=pin)
    else:
        with ZipFile(args.image) as z:
            elf=check(lambda name:z.read(BOARD+'/'+name))
    assert sha256(elf).hexdigest()==pins['ELF']
    return img,elf,dict(pilot=pilot,**meta,**pins)


def machine_sites(img):
    def area(prefix):
        key,=[n for n in img.symbols if n.startswith(prefix)]
        start=img.symbols[key]
        return range(start,start+img.sizes[key],2)
    def access(body,op,start,count,*,nonzero=False):
        result=[]
        for pc in body:
            if pc not in img.code:
                continue
            width,mnemonic,operands,_=img.code[pc]
            if (width,mnemonic)!=(4,op):
                continue
            if nonzero and operands[1]=='r1':
                continue
            addr=int(operands[int(op=='lds')],0)
            if start<=addr<start+count:
                result.append((pc,addr))
        return result
    def block(body,op,start,count,**kw):
        rows=access(body,op,start,count,**kw)
        first=rows[0][0]
        assert rows==[(first+4*i,start+i) for i in range(count)],rows
        return first
    prepare=area('PrintLine::prepareQueueMove(')
    refresh=area('recalculateZCompensation(')
    move=area('long StepExecutor::performMove<(unsigned char)1>(')
    pair=img.addr(LAYERS)+16
    ratio=img.addr(E)
    output=img.addr('Printer::extrusionOutput')
    store=block(prepare,'sts',pair,8,nonzero=True)
    low=block(refresh,'lds',pair,4)
    high=block(refresh,'lds',pair+4,4)
    publish=block(refresh,'sts',ratio,4)
    read=block(move,'lds',ratio,4)
    rest=block(move,'sts',ratio+4,4)
    (base,_),(extra,_)=access(move,'sts',output,1)
    assert base<read<rest<extra and low<high<publish
    # Second RMW on pendingSteps_. Pin the register pair and both stores.
    assert [img.code[extra+i][1] for i in (-16,-12,-8,-6,-4,0)]==['lds','lds','add','adc','sts','sts']
    for pos,reg,addr in ((-16,'r24',output),(-12,'r25',output+1)):
        assert img.code[extra+pos][2]==(reg,f'0x{addr:04X}')
    for pos,reg,addr in ((-4,'r25',output+1),(0,'r24',output)):
        assert img.code[extra+pos][2]==(f'0x{addr:04X}',reg)
    return dict(dispatch=img.symbols['Commands::executeGCode(GCode*)'],prepare=prepare.start,
                store=store,refresh=refresh.start,low=low,high=high,publish=publish,
                queue=img.find('StepExecutor::performQueueMove('),read=read,rest=rest,
                extra=extra-16,extraStore=extra,timer0=img.symbols['__vector_21'])


def setup(args):
    global plan,compare,PC
    site,plan,compare,ff,planner,slot,g1=dependencies(args)
    img,elf,meta=image(args,site)
    layout=runpy.run_path(str(args.source/'tools/task0032/current-stop-tail-linked.py'))
    spec={**planner.required_layout(),**ff.required_layout(BOARD),
        'ExtrusionOutput':(17,{'pendingSteps_':0,'leadSteps_':2,'relaxTicks_':4,'stepInterval_':5,
            'cooldownRemaining_':9,'direction_':13,'draining_':14,'advanceEnabled_':15,'inhibitMask_':16}),
        'ExtrusionCompensation':(8,{'ratio_':0,'remainder_':4}),
        'XYMotion':layout['LAYOUT']['XYMotion'],
        'ZMotion':(43,{**layout['LAYOUT']['ZMotion'][1],'compensationEnabled_':42})}
    with TemporaryDirectory() as work:
        path=Path(work)/'image.elf'
        path.write_bytes(elf)
        verified=layout['dwarf_layout'](path,spec)
    assert len(spec)==26 and verified['PrintLayers']['size']==24
    assert verified['PrintLayers']['members']['crossingCurrentSteps_']==20
    plan.Q=img.addr('PrintLine::queue')
    plan.ACTIVE=plan.Q+slot.QUEUE_METADATA
    plan.COUNT=plan.Q+slot.QUEUE_COUNT
    plan.E=plan.hand.E=img.addr('Printer::extrusionOutput')
    assert img.sizes[LAYERS]==24 and img.sizes[E]==8 and img.sizes['Printer::extrusionOutput']==17
    PC=machine_sites(img)
    meta.update(g1=g1,pc={key:hex(value) for key,value in PC.items()},
                sram={name:hex(img.addr(name)) for name in (LAYERS,E,'PrintLine::queue','Printer::extrusionOutput')})
    print('INPUT',json.dumps(meta,sort_keys=True),flush=True)
    print('DWARF',len(spec),'classes',verified['PrintLayers'],flush=True)
    return plan.seed(img,args.source),meta


def measured_mesh(c,relief):
    # B balance.py's explicitly assumed zero-reference grid with 120 or 128 steps
    # of relief. Measured depth constant for all X65..105 at Y40.
    name,=[k for k in c.img.symbols if 'workingMesh' in k]
    base=c.img.addr(name)
    assert c.img.sizes[name]==299
    c.mem[base:base+299]=bytes(299)
    c.put(base,10,2)
    for i in range(1,12):
        c.put(base+24*i,15+20*(i-1),2)
        c.put(base+2*i,30+20*(i-1),2)
        for j in range(1,12):
            c.put(base+24*i+2*j,relief if i>=3 else 0,2)
    c.put(base+288,0x0b0b,2)
    c.put(base+292,relief,2)
    c.put(base+298,1)
    c.symput('Printer::zMotion',1,offset=42)

def layers(c):return struct.unpack_from('<6i',c.mem,c.img.addr(LAYERS))
def ledger(c):return c.symget(E,4),c.symget(E,4,4)
def refresh(c,expected):
    rest=ledger(c)[1]
    c.edges.clear()
    c.execute(c.img.find('recalculateZCompensation('))
    pcs={pc for pc,_,_ in c.trace}
    assert not c.edges and {PC['publish']+4*j for j in range(4)}<=pcs
    assert c.symget('Printer::zMotion',4,12)==0
    assert ledger(c)==(expected,rest),(layers(c),ledger(c),expected)
    if expected:
        assert {PC[key]+4*j for key in ('low','high') for j in range(4)}<=pcs

def pending(seed,relief=128):
    # Standalone prehistory. Plan the final pure-Z ascent from layer 8.
    # Transfer only the six checked layer words at the new resting point.
    c=plan.start(seed,(65.,40.,2.0),0,0,0,1)
    measured_mesh(c,relief)
    assert layers(c)[4:]==(0,0)
    struct.pack_into('<4i',c.mem,c.img.addr(LAYERS),0,2560,2240,320)
    z=plan.command(c,99,'Z',2.25,0,300)
    assert c.get(z+12,4)==320 and not c.get(z+16,4)
    assert layers(c)==(2880,2560,2240,320,0,0),layers(c)
    return layers(c)

def start(seed,preface,relief=128,expected=RATIO):
    c=plan.start(seed,(65.,40.,2.25),0,0,0,1)
    measured_mesh(c,relief)
    struct.pack_into('<6i',c.mem,c.img.addr(LAYERS),*preface)
    refresh(c,0)
    # The real X G1 at pending Z2.25 creates the crossing cache. Observe
    # all eight actual stores in the admitted planner, no preloaded pair.
    writes=[]
    pair=c.img.addr(LAYERS)+16
    original=plan.linked.CPU.write
    def watch(cpu,addr,value):
        if pair<=addr<pair+8: writes.append([cpu.pc-4,addr,value])
        original(cpu,addr,value)
    plan.linked.CPU.write=watch
    try: a=plan.command(c,100,'X',85,1,150)
    finally: plan.linked.CPU.write=original
    assert [pc for pc,_,_ in writes]==[PC['store']+4*j for j in range(8)],writes
    assert [addr for _,addr,_ in writes]==list(range(pair,pair+8))
    assert layers(c)==(0,2880,2560,320,2560,2880)
    assert (c.get(a+4,4),c.get(a+16,4))==(3047,280)
    assert (c.get(a+52,2),c.get(a+58,2))==(380,120)
    refresh(c,expected)
    return c,a

def execute(seed,preface,early):
    c,a=start(seed,preface)
    def advance(axis=None):
        value=plan.perform(c)
        expected=[] if axis is None else [(axis,1),(axis,0)]
        assert [(u,v) for u,v,_ in c.edges]==expected,(axis,c.edges,c.get(plan.COUNT),hex(c.get(plan.ACTIVE,2)))
        assert c.sp==0x21ff and not c.return_stack
        return value
    def append():
        line=plan.command(c,102,'X',105,2,150)
        assert layers(c)==(0,3200,2880,320,2560,2880)
        assert c.get(line+4,4)==3048 and c.get(line+16,4)==280
        return line
    assert advance()==100000
    z=plan.command(c,101,'Z',2.50,1,300)
    assert c.get(z+12,4)==320 and not c.get(z+16,4)
    assert layers(c)==(3200,2880,2560,320,2560,2880)
    first=bytes(c.mem[a:a+65])
    for _ in range(3): assert advance()==100000
    if early:
        line=append()
        assert bytes(c.mem[a:a+65])==first
    advance()
    assert c.get(plan.ACTIVE,2)==a
    motor=0
    for i in range(1,3048):
        advance('X')
        base=(280*i+3046)//3047
        previous=(280*(i-1)+3046)//3047
        extra,rest=divmod(RATIO*base,UNIT)
        pcs={pc for pc,_,_ in c.trace}
        assert (PC['read'] in pcs)==(PC['rest'] in pcs)==(base!=previous)
        assert (PC['extra'] in pcs)==(PC['extraStore'] in pcs)==(extra>RATIO*previous//UNIT)
        motor+=compare(c)
        assert c.state()[:2]==(0,0) and motor==base+extra,(i,motor,base,extra,c.state())
        assert ledger(c)==(RATIO,rest)
        if i in (1,1524,3047): refresh(c,RATIO)
    assert (motor,rest)==(293,UNIT-112)
    assert c.get(plan.COUNT)==1+early and not c.get(plan.ACTIVE,2)
    assert c.symget('Printer::xyMotion',4)==c.symget('Printer::xyMotion',4,8)==12952
    if not early: line=append()
    print('EARLY' if early else 'LATE', 'first 20 mm',motor,rest,flush=True)
    # Advance to the true next layer and use a foreground sample before
    # its first E step. No claim that this scheduling is automatic.
    # For pure Z, use full Timer1 calls. Only the outer vector advances
    # ComparePhaseClock. With a raw executor-only loop, edge two is held.
    zcount=0
    for i in range(500):
        c.edges.clear()
        c.vector(17)
        if c.edges:
            assert [(u,v) for u,v,_ in c.edges]==[('Z',1),('Z',0)]
            zcount+=1
        assert c.state()[:2]==(0,0)
        if c.get(plan.COUNT)==1:break
        assert c.get(plan.ACTIVE,2)==z
    assert zcount==320 and not c.get(plan.ACTIVE,2),(zcount,c.get(plan.ACTIVE,2))
    assert c.symget('Printer::zMotion',4)==c.symget('Printer::zMotion',4,4)==3200
    refresh(c,0)
    assert ledger(c)==(0,rest)
    advance()
    assert c.get(plan.ACTIVE,2)==line
    next_motor=0
    for i in range(1,3049):
        advance('X')
        base=(280*i+3047)//3048
        pcs={pc for pc,_,_ in c.trace}
        assert (PC['read'] in pcs)==(base!=(280*(i-1)+3047)//3048)
        assert PC['rest'] not in pcs and PC['extra'] not in pcs and PC['extraStore'] not in pcs
        next_motor+=compare(c)
        assert c.state()[:2]==(0,0) and next_motor==base
        assert ledger(c)==(0,rest)
        if i in (1,1524,3048): refresh(c,0)
    assert not c.get(plan.COUNT) and not c.get(plan.ACTIVE,2)
    assert c.symget('Printer::xyMotion',4)==c.symget('Printer::xyMotion',4,8)==16000
    return dict(first=dict(x=3047,base=280,extra=motor-280,net=motor,rest=rest),
                z=320,next=dict(x=3048,base=280,extra=0,net=next_motor,rest=rest))

def controls(seed):
    rows=[]
    for relief,expected in [(128,RATIO),(120,RATIO//2)]:
        c,_=start(seed,pending(seed,relief),relief,expected)
        plan.command(c,101,'Z',2.5,1,300)
        plan.command(c,102,'X',105,2,150)
        assert layers(c)==(0,3200,2880,320,2560,2880)
        refresh(c,expected)
        # Clear only the retained pair in this negative control.
        c.symput(LAYERS,0,8,16)
        refresh(c,0)
        assert ledger(c)==(0,0)
        rows.append(dict(relief=relief,end=320+20*relief,beforeAndAfter=expected,erased=0))
    return rows


def arguments():
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('source','ports','partner','objdump','image'):
        parser.add_argument(key,type=lambda s:Path(s).resolve())
    parser.add_argument('--build',help='Full commit for a CI archive')
    parser.add_argument('--sha256',help='Independent SHA-256 pin for a CI archive')
    parser.add_argument('--canonical',nargs=2,metavar=('ARDUINO_ZIP','ARDUINO_SHA256'),
                        help='Required only when testing the corresponding native archive')
    args=parser.parse_args()
    if args.image.is_dir() and (args.build or args.sha256):
        parser.error('A directory is accepted only as the known pilot, without CI pins')
    if not args.image.is_dir() and not (args.build and args.sha256):
        parser.error('Pass both --build and --sha256 for an Arduino ZIP')
    return args


def main(controls_only=False):
    seed,meta=setup(arguments())
    report=dict(image=meta,controls=controls(seed),releaseProof=False)
    if not controls_only:
        preface=pending(seed)
        result={name:execute(seed,preface,early) for name,early in [('early',True),('late',False)]}
        assert result['early']==result['late']
        report['functional']=result
    print(json.dumps(report,sort_keys=True))


if __name__=='__main__':
    main()
