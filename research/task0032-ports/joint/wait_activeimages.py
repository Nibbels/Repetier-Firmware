"""Static X44 transfer for the two direct masks, with no history replay."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_live as live, wait_activesettings as settings
import solo_auto_transfer as date

pair,board = live.pair,live.BOARD
fg,irq = date.fg,date.irq
TEXT,END = 247316,247996
STUBS = fg.flash.STUBS
DIGIT = date.DIGIT


def sources(paths):
    prefix = board+'/build/sketch/'
    project = '/home/runner/work/Repetier-Firmware/Repetier-Firmware/Repetier/'
    for i in (0,2):
        with ZipFile(paths[i]) as z:
            files = {k[len(prefix):]:z.read(k) for k in z.namelist()
                     if k.startswith(prefix) and k.endswith(('.cpp','.h','.ino'))}
            assert len(files)==200
        if not i:
            original = files
        assert files==original
        with ZipFile(paths[i+1]) as z:
            report = json.loads(z.read(board+'/native-input-audit.json'))
            deps = {k[len(project):]:v for k,v in report['dependencies'].items()
                    if k.startswith(project)}
        assert len(deps)==196 and files.keys()-deps.keys()=={
            'RF1000.h','RampArithmetic.h','PreparedStepCadence.h','Repetier.ino.cpp'}
        for name,pin in deps.items():
            line,body = files[name].split(b'\n',1)
            assert line==('#line 1 "'+project+name+'"').encode()
            assert sha256(body).hexdigest()==pin
    return len(files),len(deps)


def ram(img):
    # The zero placeholder outside .data and .bss in Image.initial
    # does not validate any retained RAM, in particular .noinit.
    assert [img.symbols[k] for k in ('__data_load_start','__data_load_end',
            '__data_start','__data_end','__bss_start','__bss_end','.noinit','_end')]==[
        TEXT,END,0x800200,0x8004a8,0x8004a8,0x8017d5,0x8017d5,0x8017da]
    assert img.flash[0x50be:0x50e8]==bytes.fromhex(
        '27e1a8eab4e001c01d92a53db207e1f714e0a0e0b2e0e4e1f6ec03e00bbf02c007900d92a83ab107d9f7')
    assert img.initial[0x200:0x4a8]==img.flash[TEXT:END]
    assert img.initial[0x4a8:0x17d5]==bytes(4909)
    return 680,4909


def delta(ref,img,index):
    assert img.symbols==ref.symbols and img.sizes==ref.sizes
    assert img.symbols['Com::tFirmware']==date.TEXT and img.sizes['Com::tFirmware']==188
    assert img.initial==ref.initial and len(img.flash)==len(ref.flash)==262144
    assert ref.flash[DIGIT-5:DIGIT+6]==b'Dec 27 2026'
    assert img.flash[DIGIT-5:DIGIT+6]==(b'Dec 28 2026' if index>=2 else b'Dec 27 2026')
    # Change a private copy for the narrow raw comparison only. All graph
    # walks, instruction checks and data reads use the original bytes.
    trial = bytearray(img.flash)
    trial[DIGIT] = ref.flash[DIGIT]
    counts = fg.flash.compare(ref.flash,trial)
    assert counts==([421,1,108] if index%2 else [0,0,0])
    return counts+[int(index>=2)]


def routes(code,tables):
    # Preserve the intermediate JMP cost for each table slot, even
    # when two slots have the same final destination.
    def target(p):
        return (fg.direct(code,p),True) if p in STUBS else (p,False)
    slots = [target(t) for pc in sorted(tables) for t in tables[pc]]
    assert target(2*fg.word(code,0x5092))==(0x3b2ec,True)
    assert len(slots)==269 and sum(far for _,far in slots)==75
    return slots


def masks(code,graph):
    # Settings includes discardScans and the short branch through the
    # first eight pushes after 10836. Stop before error output. Check
    # the complete second stop from IN through the outer RET.
    _,g,_,c = graph
    assert [c[p] for p in (0x116b2,0x116b8,0x10836)]==[0x24546,0x10816,0x2b168]
    assert all(g[p]=={p+2} and fg.word(code,p)==0x920f+(i+8)*16
               for i,p in enumerate(range(0x2b168,0x2b178,2)))
    reach = settings.fault.ticket.reachable
    first = reach(graph,settings.SET,{0x116bc,0x1083a,0x2b178})
    second = reach(graph,0x27810,set())
    assert {0x116b2,0x116b8,0x10836,0x24570,0x2b176}<=first
    assert {0x27812,0x27846,0x2786e,0x2b31a}<=second
    assert not (first|second)&(set(graph[0])|set(STUBS))
    assert not any(date.lpm(code,p) for p in first|second)
    assert (len(first),len(second))==(409,934)
    return len(first),len(second)


def interrupts(code):
    graphs,sites,rev = {},set(),defaultdict(set)
    for v,start in irq.VECTORS.items():
        assert fg.direct(code,4*v)==start
        edges = graphs[v] = {}
        sites.update(irq.audit(code,v,edges=edges)[1])
        for (u,*_),children in edges.items():
            for child in children:
                rev[child[0]].add(u)
    assert len(sites)==8670 and not sites&set(STUBS)
    # This verifies every LPM address range, including the three-byte
    # reads. All lie after tFirmware and before the constructor pointer.
    assert date.interrupt_reads(code,sites,rev)==10
    return graphs,sites


def controls(img,graph):
    # Mutate actual bytes below the archive check. Preserve the reference.
    probes = [0x104,0x5092,0xe802,0x27812,0x1168a,TEXT,DIGIT,DIGIT+1]
    probes += [lo for lo,_ in fg.flash.TABLES]
    from copy import copy
    trial = copy(img)
    for p in probes:
        trial.flash = bytearray(img.flash)
        trial.flash[p] ^= 1
        try:
            delta(img,trial,0)
        except AssertionError:
            continue
        raise AssertionError('Changed image accepted at '+hex(p))
    # Additional LPM in a mask must fail independently of the raw diff.
    for p in (0x1168a,0x27812):
        trial.flash = bytearray(img.flash)
        trial.flash[p:p+2] = bytes.fromhex('c895')
        try:
            masks(trial.flash,graph)
        except AssertionError:
            continue
        raise AssertionError('Extra flash read accepted')
    return len(probes)+2


def check(paths):
    if not __debug__ or len(paths)!=4:
        raise ValueError('Use assertions and #2995 #1431 #3000 #1436')
    pair.bind(paths)
    inputs = sources(paths)
    ref = pair.base.cold_boot.linked.Image(paths[0],board)
    diffs = {}
    for i,path in enumerate(paths):
        img = pair.read(path,i,ref)
        diffs[pair.ORDER[i]] = delta(ref,img,i)
        memory = ram(img)
        code = bytes(img.flash[:TEXT])
        date.payload(code)
        graph = fg.graph(code)
        tables,g,_,calls = graph
        assert (len(tables),len(g),len(calls))==(13,89940,4678)
        ordinary = set(g)-set(STUBS)
        assert len(ordinary)==89867
        counts = masks(code,graph)
        irqs,sites = interrupts(code)
        current = (fg.normalized(code,*graph),routes(code,tables),irqs)
        if not i:
            original = current
            rejected = controls(img,graph)
        assert current==original
        instructions = pair.Instructions(img,ref)
        pcs = ordinary|sites|{4*v for v in irq.VECTORS}
        for pc in pcs:
            assert pc>=date.END or pc+fg.width(fg.word(code,pc))<=date.TEXT
            assert instructions[pc][0]==fg.width(fg.word(code,pc))
        assert instructions.used==pcs and len(pcs)==97427
    pair.bind(paths)
    return dict(builds=list(pair.ORDER),changedBytes=diffs,sketchAndDependencies=inputs,
                dataAndBss=memory,foreground=len(ordinary),interrupts=len(sites),
                instructionUnion=len(pcs),switchTables=len(tables),orderedSlots=269,byteControls=rejected,
                indirectViaJmp=75,irqFlashReads=10,maskSizes=counts,
                conditional=True,firstGapOnly=True,runHistory=False,physicalAcceptance=False,
                unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check([Path(p).resolve() for p in sys.argv[1:]]),sort_keys=True))
