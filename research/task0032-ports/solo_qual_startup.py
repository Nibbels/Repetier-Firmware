"""X44 #2997 and #1433, pre-initialization reachability and strain sample frames."""
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import solo_qual_report as report
from solo_qual_offset import frame, irq, word, straight

INIT = 0x35e8a
EARLY = {0x27ba4,*range(0x27bc2,0x27bca,2),*range(0x27c1a,0x27c22,2),
         *range(0x27c3c,0x27c4c,2)}
SAMPLE = set(range(0x1eee8,0x1eef0,2))


def before(graph, zero):
    _,edges,_,calls = graph
    seen,work = set(),[frame.fg.MAIN]
    while work:
        k = work.pop()
        if k not in seen:
            seen.add(k)
            if k != INIT:
                work.extend({0x1f614} if zero and k==0x1f5e8 else edges[k])
                if k in calls:
                    work.append(calls[k])
    return seen


def startup(code,graph):
    _,edges,rev,_ = graph
    # r1 is zero throughout the CRT clear. The data copy ends before
    # 0x4a8. The only constructor was resolved by the raw entry graph.
    assert code[0x5094:0x50e8] == bytes.fromhex(
        '11241fbecfefd1e2debfcdbf00e00cbff89484b78093d517877f84bfa89588e1809360001092600080e0'
        '27e1a8eab4e001c01d92a53db207e1f714e0a0e0b2e0e4e1f6ec03e00bbf02c007900d92a83ab107d9f7')
    assert 0x4a8 <= 0x870 < 0x17d5
    assert code[0x50e8:0x510c] == bytes.fromhex(
        '18e2cae4d8e200e006c021970109802ffe010f947de1c934d10780e00807a9f70f94e6ac')
    assert code[0x3c2fa:0x3c30a] == bytes.fromhex('ee0fff1f881f8bbf0790f691e02d1994')
    assert irq.direct(code,2*word(code,0x5092))==0x3b2ec
    assert code[0x3b2ec:0x3b2f0]==bytes.fromhex('cf93df93')
    for p in range(0x3b2f0,0x3b390,4):
        assert word(code,p)==0x9210 and 0xc10<=word(code,p+2)<=0x16ec
    report.prior.media(code)
    # The rest of the constructor writes media, including six bytes at Y+.
    assert code[0x3b566:0x3b5ac]==bytes.fromhex(
        'edeef6e1b183a08312821382148215821682178210861186128613861486aaefb6e186e0ed0119928a95e9f7'
        '138a148a158a168a178a108e118e128e138e148edf91cf910895')
    straight(code,rev,0x35e82,'81ea92e090939b0880939a08')
    straight(code,rev,0x36274,'81e080937008')
    straight(code,rev,0x1f5e2,'809170088823a9f0')
    assert edges[0x1f5e8]=={0x1f5ea,0x1f614} and word(code,0x1f614)==0x9508
    # First prove absence of the sole writer with no branch restriction.
    full = before(graph,False)
    assert 0x36276 not in full and EARLY<=full and len(full)==13606
    guarded = before(graph,True)
    assert {INIT,0x1f5e8,0x1f614}<=guarded and len(guarded)==2685
    assert not guarded.intersection(EARLY|{0x1f5ea,0x9034,0x27b9c})
    return EARLY.copy()


def sample(code,graph):
    _,_,rev,_ = graph
    assert rev[0x1ee96]=={0x90e4,0x92d8,0x17016,0x1cc84,0x2ef7a,0x31e52}
    assert rev[0x1700a]=={0x2485e,0x248ea,0x31e0c}
    # Ring head starts at zero. Its only update increments modulo nine.
    straight(code,rev,0x9502,
        '909122044090140450901504609016047090170420911c0430911d042f5f3f4f30931d0420931c04'
        '0ce0909ff0011124e756fc4f43865486658676868786908aa18ab28a348b238b568b458b9f5f993009f490e0')
    assert rev[0x9556]=={0x9552,0x9554}
    straight(code,rev,0x9556,'209123043fb7f89490932204')
    straight(code,rev,0x1ee96,'0f931f93cf93df938b019c01ea01809124048130e1f5809123048823b9f1')
    assert rev[0x1eeb4]=={0x1eeb2}
    straight(code,rev,0x1eeb4,'509122045150852f052e000c990b57fd0996')
    assert rev[0x1eec6]=={0x1eec2,0x1eec4}
    straight(code,rev,0x1eec6,'4ce0489ff001499ff00d1124ec55fc4fde01')
    assert rev[0x1eed8]=={0x1eed6,0x1eede}
    straight(code,rev,0x1eed8,'01900d924a95e1f7e0911e04f0911f0488819981aa81bb81')
    assert 0x399+11==0x3a4 and 0x3a4+9*12==0x410
    for head in range(9):
        # SUBI, sign extension via ADD/SBC, and ADIW 9 for a negative index.
        low=(head-1)&255
        old=(low+(0xff00+9 if low&128 else 0))&65535
        assert old==(head-1)%9
        assert 0x3a4<=0x3a4+12*old<=0x410-12
        assert (head+1 if head+1!=9 else 0)==(head+1)%9
    frames = ((0x9066,40),(0x1cad2,40),(0x24836,115),(0x2ef70,12),(0x31df8,12))
    assert report.trace(code,graph,SAMPLE)=={(p,n,k) for p,n in frames for k in range(1,5)}
    assert all(n>=12 for p,n in frames)
    return SAMPLE.copy()


def writers(code,graph,interrupts):
    slots = {p for p in set(graph[1])|interrupts if word(code,p)&0xfe0f==0x9200 and
             word(code,p+2) in (0x870,0x89a,0x89b,0x422)}
    assert slots=={0x35e86,INIT,0x36276,0x955e} and not slots&interrupts


def verify(code,graph):
    writers(code,graph,set().union(*(irq.audit(code,v)[1] for v in irq.VECTORS)))
    startup(code,graph)
    return sample(code,graph)


def controls(code,graph):
    cases = ((0x50c6,0x922d,startup),(0x3b2f2,0x870,startup),
             (0x1f5e4,0x871,startup),(0x1f5e8,0xf4a9,startup),
             (0x9550,0x309a,sample),(0x1eec6,0xe04d,sample),
             (0x2ef66,0x972b,sample),(0x1eea2,0x01ec,sample))
    for p,x,fn in cases:
        assert word(code,p)!=x
        mutated = bytearray(code)
        mutated[p:p+2] = x.to_bytes(2,'little')
        try:
            fn(mutated,graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation',hex(p)))
    return len(cases)


def run(arduino,native):
    results = []
    for path,pins in zip((arduino,native),irq.PINS,strict=True):
        code = irq.image(path,pins)
        with ZipFile(path) as z:
            symbols = z.read(irq.BOARD+'/symbols.txt').decode().splitlines()
            assert any(line.startswith('00800870 00000001 B ') and
                       'runtimeServicesReady' in line for line in symbols)
            assert '00800399 0000008f D Printer::strainGauge' in symbols
            assert z.read(irq.BOARD+'/build/Repetier.ino.elf')[247464+0x422-0x200]==0
        prior = report.prior
        graph,interrupts = prior.prior.check(code)
        prior.absolute(code,graph,interrupts)
        previous = prior.prior.targets(code,graph,prior.prior.objects(path))
        known = prior.offsets(code,graph,previous)
        new = verify(code,graph)
        full=before(graph,False)
        early = {p for p,(tag,_) in known.items() if tag=='extruder' and p in full}
        assert EARLY==early and not new.intersection(previous.keys()|known.keys())
        results.append({p:word(code,p) for p in new|EARLY})
        print('STARTUP',path.name,'earlyExcluded',len(early),'read',len(new),
              'controls',controls(code,graph),flush=True)
    assert results[0]==results[1]
    print('STARTUP_BOTH','releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
