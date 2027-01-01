"""X44 H1. Functional replays of B's M400, joins and reprimes.
Same arguments as verify-crossing.py, using parallel/b at d9390045.
"""
from contextlib import ExitStack
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
from runpy import run_path
from types import CodeType
from unittest.mock import patch
from zipfile import ZipFile

cross=run_path(str(Path(__file__).with_name('verify-crossing.py')))
G1='4f3af907df8f3fdbe235320c8f9bc189419e012f3749bc20429fd89c5a9ba96c'
FILES='images balance drain pressure restart restart_tail v1_flow density drain_gate drain_mesh drain_rounds contour_period hop final_arm revised'.split()


def inputs(args):
    files=[args.partner/(k+'.py') for k in FILES]+[args.ports/'joint/solo_host_job.py']
    digest=sha256(b''.join(sha256(p.read_bytes()).digest() for p in files)).hexdigest()
    assert digest=='53581a5132a29c7f9e98c94aa92bb3cb7857ed879a046e19b0fddc2c605b3663',digest
    seed,meta=cross['setup'](args)
    assert meta['g1']==G1
    with ExitStack() as stack:
        if args.image.is_dir():
            def sketch(name):
                return (args.image/'build/sketch'/name).read_bytes()
        else:
            path=args.canonical[0] if args.canonical else args.image
            z=stack.enter_context(ZipFile(path))
            def sketch(name):
                return z.read('RF2000-X44/build/sketch/'+name)
        for name in ('HAL.cpp','ExtrusionOutput.h','GCodeCommands.cpp','Commands.cpp'):
            first,body=sketch(name).split(b'\n',1)
            assert first.startswith(b'#line 1 ') and body==(args.source/'Repetier'/name).read_bytes()
    # M400 and pressure start from the original .data, not the planner seed.
    import contour_sites as site
    img,_,pins,_=site.load_image(args.image,args.objdump)
    assert pins['ELF']==meta['ELF'] and img.symbols==seed.symbols
    def load(name):
        mod=import_module(args.partner.name+'.'+name)
        assert Path(mod.__file__).resolve()==args.partner/(name+'.py')
        return mod
    modules={k:load(k) for k in FILES+['planned']}
    return img,seed,modules,meta


def replace(stack,fn,mapping):
    # As in contour_sites.replace, also supporting a nested pump, frozen
    # sets of PCs, and the AVR address strings checked by B's assertions.
    found=set()
    def move(x):
        if isinstance(x,CodeType):
            return x.replace(co_consts=move(x.co_consts))
        if type(x) in (tuple,frozenset):
            return type(x)(move(i) for i in x)
        if x in mapping:
            found.add(x)
            return mapping[x]
        return x
    code=move(fn.__code__)
    assert found==set(mapping),(fn.__qualname__,mapping.keys()-found)
    stack.callback(setattr,fn,'__code__',fn.__code__)
    fn.__code__=code


def bind(stack,img,b):
    # Do not edit the executable image. Confirm the new site owners and
    # literal operands before relocating the observers in the Python tests.
    def owner(prefix,size):
        name,=[k for k in img.symbols if k.startswith(prefix) and ')::' not in k[len(prefix):]]
        assert img.sizes[name]==size,(name,size,img.sizes[name])
        return img.symbols[name]
    def call(pc,target):
        assert img.code[pc][:3]==(4,'call',(hex(target),)),(hex(pc),img.code[pc])
    machine=owner('GCodeCommands::(anonymous namespace)::dispatchMachine(',0x21c6)
    wait=owner('Commands::waitForMotion(',0x106)
    period=owner('Commands::checkForPeriodicalActions(',0x19e)
    recalc=owner('recalculateZCompensation(',0x692)
    drain=owner('ExtrusionOutput::drain(',0x40)
    assert (machine,wait,period,recalc,drain)==(0x2088e,0x11458,0x112ba,0xeb96,0x18346)
    call(machine+0x3d6,wait)
    call(machine+0x3fa,recalc)
    call(machine+0x3fe,img.find('Printer::needsCMPwait('))
    call(wait+0xa8,period)
    call(wait+0xb6,drain)
    call(period+0xd6,recalc)
    call(period+0x5e,img.symbols['GCodeInput::keepAlive(FirmwareState)'])
    call(0xee68,img.find('(anonymous namespace)::WorkingBedMesh::shapeCorrectionAt('))
    assert img.code[machine+0x3ce][1:3]==('ldi',('r23','0x00'))
    assert img.code[machine+0x3da][1:3]==('and',('r24','r24'))
    assert img.code[machine+0x82][1:3]==('subi',('r28','0xAD'))
    assert img.code[wait+0x50][1]=='cli' and img.code[period+0x16][1]=='and'
    assert img.code[wait+0x76][1:3]==('sts',('0x0A4B','r1'))
    assert img.code[0xf0d8][1:3]==('sts',('0x0472','r12'))
    assert img.addr('Printer::printJob')+5==0xaaa
    assert img.addr('Printer::zMotion')==0x466
    assert img.addr('motorWake')+5==0x67b
    assert img.addr('(anonymous namespace)::compensationTick')==0x504
    flag,=[k for k in img.symbols if k.endswith('::drainingOutputs')]
    assert img.addr(flag)==0x4c0
    assert owner('_ZN12_GLOBAL__N_19jogLedgerE.',1)==0x80020e
    plan=b['planned']
    assert (plan.Q,plan.COUNT,plan.ACTIVE,plan.E)==(0xc6b,0x1697,0x1693,0xa3d)
    assert b['pressure'].E==b['restart'].E==plan.hand.E==plan.E
    assert img.addr('Printer::extrusionCompensation')==0x7e2
    for m in ('balance','contour_period','hop'):
        stack.enter_context(patch.object(b[m],'ECMP',0x7e2))
    def fix(fn,mapping):
        replace(stack,fn,mapping)
    fix(plan.hand.Cpu.__init__,{v:v+8 for v in (0x45e,0x47e,0x482,0x487)})
    fix(b['images'].drain_entry,{0x2eeb0:drain,0x2ee4a:drain})
    fix(b['images'].lead_store_end,{'0x0A35':'0x0A3D'})
    assert b['images'].lead_store_end(img)==0x1833a and b['images'].lead_open(img)==0x1a744
    d=b['drain']
    for module in (d,b['drain_gate'],b['drain_mesh'],b['drain_rounds']):
        for base,new,names in ((0xaf78,machine,'M400 AFTER RECALC RECHECK EXIT'),
                               (0x9f90,wait,'PUMP AGAIN CLI CANCEL')):
            for name in names.split():
                if hasattr(module,name):
                    stack.enter_context(patch.object(module,name,getattr(module,name)-base+new))
    assert d.poll.__defaults__==(0xa03c,)
    stack.callback(setattr,d.poll,'__defaults__',d.poll.__defaults__)
    d.poll.__defaults__=(d.AGAIN,)
    fix(d.run,{'0x9df2':hex(period),'0x7442':hex(recalc)})
    fix(d.poll,{0x46a:0x472,0x4b8:0x4c0})
    fix(d.prepare,{0x673:0x67b,0x488:0x490})
    fix(b['pressure'].wait,{0xb346:d.M400,0xaffa:d.EXIT})
    fix(b['drain_gate'].admission,{0x9fcc:0x11494,0x9fd0:0x11498,'0x0AA2':'0x0AAA',
                                    0xe7a0:0x2c018,0xe7aa:0x2c022})
    fix(b['balance'].prepared,{0x7442:recalc})
    fix(b['drain_mesh'].witness,{0x4fc:0x504,0x673:0x67b,0x9e08:period+0x16,
                                 0x9ec8:period+0xd6,0x7692:0xee68,0x7900:0xf0d8,
                                 0x46a:0x472,0x46e:0x476})
    fix(b['drain_rounds'].late_service,{0x9e08:period+0x16,0x9e50:period+0x5e})
    fix(b['contour_period'].period,{0x9ec8:period+0xd6,0x7442:recalc})


def reprime(seed,b,ref,when):
    # B's hop.run command order. Reproduce the resting state with the two
    # additional layer words actually written by the preceding G1 planner.
    h=b['hop']
    plan=h.plan
    c=plan.start(seed,(65.,40.,2.25),0,0,0,1)
    mesh,=[k for k in seed.symbols if 'workingMesh' in k]
    for symbol in (mesh,'Printer::layers'):
        start=seed.addr(symbol)
        end=start+seed.sizes[symbol]
        c.mem[start:end]=ref.mem[start:end]
    c.symput('Printer::zMotion',1,offset=42)
    layers=cross['layers']
    settled=h.LAYERS+(2560,2880)
    lifted=h.PENDING+(2560,2880)
    assert layers(c)==settled
    c.symput(h.TICK,1)
    h.period(c)
    line=plan.command(c,100,'X',65.25,1/8,150)
    assert c.get(line+4,4)==38 and c.get(line+16,4)==35 and cross['ledger'](c)==(h.RATIO,0)
    retract=plan.command(c,101,'',0,0,300)
    assert c.get(retract+16,4)==35 and not c.get(retract+3)&8
    plan.command(c,102,'Z',2.50,None,300)
    assert layers(c)==lifted
    if when=='xy':
        # A true deposition path on the lifted plane must accept it.
        xy=plan.command(c,103,'X',65.50,1/8,150)
        assert c.get(xy+4,4)==38 and c.get(xy+16,4)==35 and c.get(xy+3)&8
        assert layers(c)==h.NEXT+(2560,2880)
        return layers(c)
    def suffix():
        if when=='down':
            plan.command(c,103,'Z',2.25,None,300)
        before=layers(c)
        assert before==(settled if when=='down' else lifted)
        prime=plan.command(c,103+int(when=='down'),'',0,1/8,300)
        assert c.get(prime+16,4)==35 and c.get(prime+3)&8 and not c.get(prime+3)&0x70
        assert layers(c)==before
        if when!='down':
            plan.command(c,104,'Z',2.25,None,300)
        assert layers(c)==settled
    shape=bytes(c.mem[line:line+65])
    if when!='late':
        suffix()
    assert bytes(c.mem[line:line+65])==shape
    plan.activate(c,True)
    motor=0
    for j in range(38):
        assert c.get(plan.ACTIVE,2)==line
        plan.perform(c)
        assert [(a,b) for a,b,_ in c.edges]==[('X',1),('X',0)]
        motor+=h.compare(c)
        if j==0:
            assert cross['ledger'](c)==(h.RATIO,h.RATIO)
            c.symput(h.TICK,1)
            h.period(c)
            assert cross['ledger'](c)==(h.RATIO,h.RATIO)
    if when=='late':
        suffix()
    assert not c.get(plan.ACTIVE,2) and c.get(plan.COUNT)==4
    assert c.symget('Printer::xyMotion',4)==9943 and c.symget('Printer::zMotion',4)==2880
    assert motor==36 and c.state()[:2]==(0,0)
    assert cross['ledger'](c)==(h.RATIO,35*h.RATIO%h.UNIT)
    return motor,c.get(h.ECMP+4,4),layers(c)


def main():
    args=cross['arguments']()
    img,seed,b,meta=inputs(args)
    with ExitStack() as stack:
        bind(stack,img,b)
        print('BOUND',meta['ELF'],flush=True)
        result={}
        def add(key,value):
            result[key]=value
            print(key,json.dumps(value,sort_keys=True),flush=True)
        add('M400',dict(b['drain'].run(img)))
        assert result['M400']==dict(finished=474,held=448,step=5724,dir=384,wait=108,off=922)
        assert b['drain_gate'].admission(img)==192
        b['drain_mesh'].witness(img)
        add('late',{n:[b['drain_rounds'].late_service(img,n,stop) for stop in (False,True)]
                    for n in (1,2,7,39)})
        add('join',b['pressure'].run(img,args.source))
        add('restart',b['restart'].evaluate(img,args.source))
        add('tail',b['restart_tail'].check(img,args.source))
        add('arm',{key:b['final_arm'].cuts(seed,warm) for key,warm in
                   (('direction',False),('pulse',True))})
        add('flow',b['v1_flow'].test(img,args.source))
        ref,_=cross['start'](seed,cross['pending'](seed))
        add('hop',{k:reprime(seed,b,ref,k) for k in ('early','late','down')})
        assert len(set(result['hop'].values()))==1
        add('deposition',reprime(seed,b,ref,'xy'))
    print('RESULT',json.dumps(dict(elf=meta['ELF'],tests=result,continuousTime=False,
                                   releaseProof=False),sort_keys=True),flush=True)


if __name__=='__main__':
    main()
