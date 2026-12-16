#!/usr/bin/env python3
"""Check the current source/ELF guard and GPIO contracts for #2929.

Run python3 -B tools/task0032/ownership_2929.py PATH/firmware.zip in a
matching checkout. No production writes or release decisions. Foreground
CFG checks use local calls as returning edges. They require the C++ owner
contracts, AVR ABI, no memory corruption or alias outside the intended
objects. They do not prove general data-dependent/indirect MMIO ownership.
"""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import re
import runpy
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT/'tools/task0034'
sys.path.insert(0,str(TOOLS))
CTX = runpy.run_path(str(TOOLS/'contextual-stack-diagnostic.py'))
FG = CTX['fg']
CRT = runpy.run_path(str(TOOLS/'startup-stack.py'))
SWITCH = runpy.run_path(str(TOOLS/'switch-table-guards.py'))
GPIO = runpy.run_path(str(TOOLS/'lease_gpio_latency.py'))['gpio_latency']
ARCHIVE = '85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d'
SHA = '5d4b3a188efc128fde2696e277eb536787b5f308'
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
GUARDS = {
    # Caller, object, byte offset, number of linked calls.
    'dispatchScanWork(': ('handleScanWorkTasks(', 'Calibration::scanSession',3,1),
    'servicePrintFeatures(': ('loopFeatures(', 'loopFeatures()::nEntered',0,1),
    'PrintPause::dispatchPendingMotion(': ('loopFeatures(', 'Printer::pause',2,1),
    'UIDisplay::executeAction(': ('UIDisplay::slowAction(', 'uid',0,3),
}
CONSTRUCTOR = 'UIDisplay::ScopedActionExclusion::ScopedActionExclusion('
DESTRUCTOR = 'UIDisplay::ScopedActionExclusion::~ScopedActionExclusion('
GENERIC = r'digitalRead|digitalWrite|analogWrite|pinMode|(?:port_to|digital_pin_to)_\w+_PGM|digitalPinTo\w+|portOutputRegister'
HEAP = r'malloc|calloc|realloc|alloca|__builtin_alloca|__brkval|__malloc_heap_start|_sbrk|sbrk'


def sources(z,board):
    base = board+'/build/sketch/'
    unit = {name[len(base):]:z.read(name) for name in z.namelist()
            if name.startswith(base) and name.endswith(('.cpp','.h','.c','.ino','.S','.hpp'))}
    local = {p.name:p.read_bytes() for p in (ROOT/'Repetier').iterdir()
             if p.suffix in ('.cpp','.h','.c','.ino','.S','.hpp')}
    ino = unit.pop('Repetier.ino.cpp')
    assert ino.startswith(b'#include <Arduino.h>\n')
    unit['Repetier.ino'] = ino.split(b'\n',1)[1]
    assert set(unit)==set(local) and len(unit)==200
    for name,data in unit.items():
        directive,body=data.split(b'\n',1)
        assert directive.startswith(b'#line 1 "') and directive.endswith(('/Repetier/'+name+'"').encode())
        assert body==local[name]+(b'\n' if name=='Repetier.ino' else b''),name
    scrub = r'''//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*' '''
    clean = {k:re.sub(scrub.strip(),' ',v.decode()) for k,v in local.items()}
    text = '\n'.join(clean.values())
    assert not re.search(r'\b(?:'+GENERIC+'|'+HEAP+r')\b|\bfree\s*\(|\bdelete\s+\w+',text)
    # The only allocation expressions use the local non-allocating placement
    # overload to begin a lifetime in the fixed scan-analysis union.
    placement = sorted((name,line.strip()) for name,src in clean.items() for line in src.splitlines()
                       if not line.startswith('#error ') and re.search(r'\bnew\b',line))
    assert placement==[
        ('ScanProbe.cpp','new (&analysis_) AnalysisStorage(AnalysisStorage::DriftMode{});'),
        ('ScanProbe.cpp','new (&analysis_) AnalysisStorage(traceEpoch_);'),
        ('ScanProbe.h','static void* operator new(size_t, void* address) noexcept { return address; }')]
    # Additional guard writers: manual extrusion may enter its own protected
    # idle branch only if no active motion guard blocks calibration. A nested
    # scoped UI owner must leave any existing slow-action bit untouched.
    compact = {key:re.sub(r'\s+','',src) for key,src in clean.items()}
    for name,needle in [
        ('PrintPause.h','returnisPaused()||servicingMotion_;'),
        ('PrintPause.cpp','if(!steps||!Printer::canStartPanelJog())return;'),
        ('PrintPause.cpp','if(!isSettled()){servicingMotion_=true;'),
        ('PanelMotion.cpp','returnpause.isSettled()||(printJob.isIdle()&&!pause.blocksCalibration()&&!PrintLine::hasLines());'),
        ('Ui.h','owns_(exclude&&!(display.flags&UI_FLAG_SLOW_ACTION_RUNNING)?UI_FLAG_SLOW_ACTION_RUNNING:0)'),
        ('Ui.h','if(owns_)display_.flags&=~owns_;'),
        ('Ui.cpp','if(serviceMaintenanceKeys(buttonAction,buttonStart))'),
        ('Ui.cpp','flags&=~UI_FLAG_SLOW_ACTION_RUNNING;'),
        ('CalibrationScan.h','voidbeginDispatch(){dispatching_=true;}'),
        ('CalibrationScan.h','boolfinishDispatch(){dispatching_=false;')]:
        assert compact[name].count(needle)==1,(board,name,needle)
    for name,n in [('servicingMotion_',7),('dispatching_',5),('beginDispatch',2),('finishDispatch',2),
                   ('serviceMaintenanceKeys',3),('UI_FLAG_SLOW_ACTION_RUNNING',6)]:
        assert len(re.findall(r'\b'+name+r'\b',text))==n,(name,n,len(re.findall(r'\b'+name+r'\b',text)))
    assert not re.search(r'\b(?:executeOutputProgram|executeHardFilament|executeSoftFilament|runOutputProgram)\b',text)


def pin_contract(z):
    # The Arduino runtime tables are gone. Use the independent pre-template
    # pin map and run the actual header against all 256 input byte values.
    fast = runpy.run_path(str(ROOT/'tests/fastio-template.py'))
    fast['no_legacy_production_gpio']()
    fast['host_probe']()
    runpy.run_path(str(ROOT/'tests/gpio-pin-identity.py'))
    oracle = {n:(p,bit) for n,p,_,bit in fast['PINS']}
    src = (ROOT/'Repetier/FastIO.h').read_text()
    entries = re.findall(r'template<> struct Pin<(\d+)> : detail::PortPin<detail::Port::([A-L]), (\d)> \{\};',src)
    assert len(entries)==86 and {int(n):(p,int(bit)) for n,p,bit in entries}==oracle
    assert {p:int(v,16) for p,v in re.findall(r'\b([A-L]) = (0x[\da-f]+)',src)}=={
        p:v for p,(v,_) in fast['PORTS'].items()}
    assert '774/774 identical instruction sequences' in z.read('host/fastio-template.txt').decode()
    for b in BOARDS:
        flags = re.findall(r'^compiler\.cpp\.extra_flags=(.*)$',z.read(b+'/properties.txt').decode(),re.M)
        assert flags == ['-DMOTHERBOARD=DEVICE_TYPE_'+('RF2000 -DNUM_EXTRUDER=1 -DEXT0_EXTRUDER_COOLER_PIN=X44_PIN'
                                                       if b=='RF2000-X44' else b)]


def local_graph(trace):
    # Union of edge successors at each PC preserves all alternatives even
    # where the stack model distinguishes multiple states at that PC.
    edges = defaultdict(set)
    for state,targets in trace['edges'].items():
        edges[state[0]].update(t[0] for t in targets)
    return edges


def branches(edges,start,excluded=None):
    seen=set()
    todo=[start]
    while todo:
        pc=todo.pop()
        if pc in seen:continue
        seen.add(pc)
        todo.extend(nxt for nxt in edges[pc] if (pc,nxt)!=excluded)
    return seen


def check_guards(board,ins,labels,symbols,trace,row):
    syms={m[3]:(int(m[1],16)&0x7fffff,int(m[2],16)) for m in re.finditer(
        r'^([0-9a-f]{8}) ([0-9a-f]{8}) \w (.+)$',symbols,re.M)}
    def function(prefix):
        result, = {v for k,v in syms.items() if (k==prefix if prefix=='main' else k.startswith(prefix)) and '::__' not in k and '::nEntered' not in k}
        return result
    def inst(pc):
        _,op,arg=ins[pc]
        return op,arg.split(';')[0].strip()
    def seq(pc,items):
        for expected in items:
            assert inst(pc)==expected,(board,hex(pc),inst(pc),expected)
            pc+=ins[pc][0]
        return pc
    def writes(obj):
        return {pc for pc,(_,op,arg) in ins.items() if op=='sts' and int(arg.split(',')[0],0)==obj}
    def inside(pc,prefix):
        start,length=function(prefix)
        return start<=pc<start+length
    fg=row['foreground']
    assert not fg['reviewedLifetimeCallers'] and not fg['phaseHypothesesApplied']
    assert not fg['programWorkerCallers'] and set(fg['guardCallers'])==set(GUARDS)
    checked=0
    for worker,(caller,owner,offset,n) in GUARDS.items():
        start,_=function(caller)
        dest,_=function(worker)
        assert fg['guardCallers'][worker]==[labels[start]]
        obj=syms[owner][0]+offset
        assert offset<syms[owner][1]
        edges=local_graph(trace[start])
        hits={state[0] for state,target in trace[start]['calls'].items() if target==dest}
        assert len(hits)==n
        sites=writes(obj)
        setpc,clear=sorted(pc for pc in sites if inside(pc,caller))
        extra=sites-{setpc,clear}
        addr=f'0x{obj:04X}'
        if owner=='uid':
            assert len(extra)==2 and sum(inside(pc,CONSTRUCTOR) for pc in extra)==1
            assert sum(inside(pc,'main') and inst(pc)[1].endswith(', r1') for pc in extra)==1
            # The scoped owner may acquire only a previously clear flag.
            # Its destructor clears only the bits recorded by that owner.
            ctor,size=function(CONSTRUCTOR)
            assert size==42
            seq(ctor,[('movw','r30, r24'),('ldi',f'r24, 0x{obj&255:02X}'),
                      ('ldi',f'r25, 0x{obj>>8:02X}'),('std','Z+1, r25'),('st','Z, r24'),
                      ('and','r22, r22')])
            assert inst(ctor+12)[0]=='breq' and FG.target(ins[ctor+12][2])==ctor+38
            seq(ctor+14,[('lds','r24, '+addr),('sbrc','r24, 2')])
            assert inst(ctor+20)[0]=='rjmp' and FG.target(ins[ctor+20][2])==ctor+38
            seq(ctor+22,[('ldi','r24, 0x04'),('std','Z+2, r24'),('lds','r24, '+addr),
                         ('ori','r24, 0x04'),('sts',addr+', r24'),('ret',''),('std','Z+2, r1'),('ret','')])
            dtor,size=function(DESTRUCTOR)
            assert size==24
            seq(dtor,[('movw','r30, r24'),('ldd','r25, Z+2'),('and','r25, r25')])
            assert inst(dtor+6)[0]=='breq' and FG.target(ins[dtor+6][2])==dtor+22
            seq(dtor+8,[('ld','r0, Z+'),('ld','r31, Z'),('mov','r30, r0'),('ld','r24, Z'),
                        ('com','r25'),('and','r25, r24'),('st','Z, r25'),('ret','')])
            test=setpc-10
            seq(test-4,[('lds','r24, '+addr),('sbrc','r24, 2')])
            seq(setpc-6,[('lds','r24, '+addr),('ori','r24, 0x04'),('sts',addr+', r24')])
            seq(clear-6,[('lds','r24, '+addr),('andi','r24, 0xFB'),('sts',addr+', r24')])
        else:
            if owner=='Printer::pause':
                assert len(extra)==2 and all(inside(pc,'UIDisplay::executeCommandAction(') for pc in extra)
            else:assert not extra
            load,=[pc for pc in edges if inst(pc)[0]=='lds' and inst(pc)[1].endswith(', '+addr) and start<=pc<setpc]
            test=load+4
            reg=inst(load)[1].split(',')[0]
            assert inst(test)==('cpse',reg+', r1')
            seq(setpc-2,[('ldi','r24, 0x01'),('sts',addr+', r24')])
            if owner=='loopFeatures()::nEntered':
                seq(clear-6,[('lds','r24, '+addr),('subi','r24, 0x01'),('sts',addr+', r24')])
            else:assert inst(clear)==('sts',addr+', r1')
        # A nonzero guard executes the jump, zero skips it. Verify every
        # edge in the local CFG, not just lexical order of the calls.
        assert ins[test+2][:2]==(2,'rjmp') and edges[test]=={test+2,test+4}
        assert not hits & branches(edges,start,(test-4,test))
        assert not hits & branches(edges,start,(test,test+4))
        assert not hits & branches(edges,start,(setpc-2,setpc))
        assert not hits & branches(edges,start,(setpc,setpc+4))
        assert not hits & branches(edges,clear)
        assert not hits & branches(edges,test+2)
        assert hits <= branches(edges,start)
        for pc in hits:
            outstanding=branches(edges,pc,(clear,clear+4))
            assert clear in outstanding and all(edges[q] for q in outstanding)
        checked+=len(hits)
    # Resolve the LCD expansion guard: a nested parse is passed false and
    # cannot take the branch that would permit a further recursive call.
    root,_=function('UIDisplay::parse(')
    edges=local_graph(trace[root])
    site,={state[0] for state,target in trace[root]['calls'].items() if target==root}
    save,=[p for p in edges if inst(p)==('std','Y+29, r22')]
    load,=[p for p in edges if inst(p)[0]=='ldd' and inst(p)[1].endswith(', Y+29')]
    assert sum(inst(p)[0]=='std' and inst(p)[1].startswith('Y+29,') for p in edges)==1
    reg=inst(load)[1].split(',')[0]
    assert inst(load+2)==('and',reg+', '+reg) and inst(load+4)[0]=='brne'
    take=FG.target(ins[load+4][2])
    assert inst(site-2)==('ldi','r22, 0x00')
    for edge in [(save,save+2),(load,load+2),(load+4,take),(site-2,site)]:
        assert site not in branches(edges,root,edge)
    return checked


def check(z,board,record):
    sources(z,board)
    base=board+'/'
    assert CTX['owner_fingerprint'](z,base)==record['sourceOwnershipFingerprint']
    for path in ('build/Repetier.ino.elf','disassembly.txt'):
        assert sha256(z.read(base+path)).hexdigest()==record['hashes'][path]
    dis=z.read(base+'disassembly.txt').decode()
    syms=z.read(base+'symbols.txt').decode()
    assert not re.search(r'\b(?:'+GENERIC+'|'+HEAP+r'|free|operator new|operator delete|_Zn[aw]\w*|_Zd[al]\w*)\b',syms)
    exe=z.read(base+'build/Repetier.ino.elf')
    image=CRT['elf_text'](exe)
    assert CRT['verify'](board,image,dis,syms,FG)==record['crt']
    ins,tables,labels=FG.decode_linked(dis,board,image)
    assert len(SWITCH['prove_tables'](ins,tables,labels,FG.target)['tables'])==record['verifiedSwitchTables']
    assert json.loads(json.dumps(GPIO(board,ins,labels,FG.target,require_priority_fallback=True)))==record['leaseGpio']
    assert CTX['inventory'](z,board,False,False)==record['foreground']
    trace={}
    frames=FG.inventory(z,board,True,trace=trace)
    assert not frames['errors']
    count=check_guards(board,ins,labels,syms,trace,record)
    print(board,'200 source units, 86 FastIO pins, no heap symbols,',count,
          'guarded calls, LCD expansion and linked GPIO cutoff PASS; releaseProof=false',flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Python assertions required')
    source=Path(sys.argv[1])
    assert sha256(source.read_bytes()).hexdigest()==ARCHIVE
    with ZipFile(source) as z:
        a73=json.loads(z.read('a73-linked.json'))
        assert a73['merge']==SHA and not a73['archiveFailures']
        pin_contract(z)
        for board in BOARDS:check(z,board,a73['boards'][board])
