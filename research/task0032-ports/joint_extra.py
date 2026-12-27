"""Experimental comparison on a locally linked binary. No CI or release claim."""
import copy, hashlib, json, os, sys
import packet_phase as pp
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO

def data():
    root=local_root
    buf=BytesIO()
    board='RF2000-X44'
    with ZipFile(buf,'w') as archive:
        for path in ('symbols.txt','disassembly.txt','build/Repetier.ino.hex'):
            blob=(root/board/path).read_bytes()
            if path.endswith('hex'):
                assert hashlib.sha256(blob).hexdigest()=='16caa850afba6c17298eb3c77d9856b0dd7f21fce35cc1afecc1aaee5b778723'
            if path=="symbols.txt":
                assert hashlib.sha256(blob).hexdigest()=="93daf92174d6d39cbbfd656ae930e079c82f409a3d4a0abfa7a02eecdee344b5"
            if path=="disassembly.txt":
                # Build-directory length changes DWARF section offsets.
                # Pin the complete text listing and never parse the header.
                _, code = blob.split(b"Disassembly of section .text:\n")
                assert hashlib.sha256(code).hexdigest()=="869bacd185838109220784bad83f10d9623362326d1ecbbefa61f1880fcbfd13"
                blob = code
            archive.writestr(board+'/'+path,blob)
    return buf

def replace_inputs(mod,img,irq,transport,*args):
    target=data()
    alt=mod.Image(target,img.board)
    assert alt.initial==img.initial
    assert img.flash[0x292a2:0x292a8]==bytes.fromhex("78 94 00 00 f8 94")
    assert alt.flash[0x292a2:0x292aa]==bytes.fromhex("78 94 00 00 00 00 f8 94")
    key=copy.deepcopy(irq)
    remap=lambda n: hex(int(n,16)+2*int(int(n,16)>=0x292a6))
    for k in ('cmpPreServiceAdmissionGate','cmpServiceAdmissionGate','idleCorrectionAdmissionGate','idleCorrectionReturnGate'):
        old=key['17']['pendingAdvanceGate'][k]
        key['17']['pendingAdvanceGate'][k]=remap(old)
        assert img.code[int(old,16)][1]==alt.code[int(remap(old),16)][1]=='sei'
    paths=key["17"]["conditionalOwnCpuBudget"]["pathBudget"]
    for name,p in paths["landmarks"].items():
        paths["landmarks"][name]=[remap(i) for i in p]
    # Compare against unchanged bounds. No candidate certification.
    print("LOCAL DIAGNOSTIC",hashlib.sha256(alt.flash).hexdigest(),flush=True)
    return (mod,alt,key,transport,*args)


alt = None


def check_cut(d, obj):
    assert obj["hold"] == 0 and obj["e"] == [[17281888,17282033]]
    assert obj["reads"][0][0:2] == [0,17282067]
    assert obj["top"] > obj["done"] - 17281427
    for j, (i,t,age) in enumerate(obj["reads"]):
        assert i == j and age == t - (17280617+d+640*i) and 33 <= age <= 1167


def choose(host, now, begin):
    assert pp.case==(154,None) and now==17280000 and begin==17280001 and pp.child is None
    assert host.received[149]["wireComplete"]==17264832
    assert host.outstanding==110
    for d in range(283,344):
        rd,wr=os.pipe()
        pid=os.fork()
        if not pid:
            os.close(rd)
            pp.child=host.rx,begin,d,wr
            return begin+d
        os.close(wr)
        _,code=os.waitpid(pid,0)
        with os.fdopen(rd,"rb") as f:
            assert code==0,(d,code)
            obj=json.load(f)
        check_cut(d, obj)
        print("CUT",d,json.dumps(obj),flush=True)
    raise pp.Complete


def install():
    global alt
    from nested_e_linked import NestedE
    pp.choose=choose
    execute=NestedE.run
    def timer(clock,vector,entry,*args,**kw):
        global alt
        if alt is None:
            c=clock.c
            target=data()
            alt=type(c.img)(target,c.img.board)
            stock=type(c.img)(base_zip,c.img.board)
            assert alt.initial==stock.initial and c.img.flash==stock.flash
            assert alt.flash[0x292a2:0x292aa]==bytes.fromhex("78 94 00 00 00 00 f8 94")
            print("COUNTERFACTUAL",hashlib.sha256(alt.flash).hexdigest(),flush=True)
        if not pp.child or vector!=17 or entry<17281700:
            return execute(clock,vector,entry,*args,**kw)
        assert entry==17281723
        c=clock.c
        rx,begin,d,wr=pp.child
        assert clock.rx is rx and rx.reads[-1]["id"]==3387
        assert c.symget('ZMotion::physicalClock_',4,signed=True)==-555
        assert c.get(0x88,2)==1169, (c.get(0x88,2),entry,args)
        assert len(rx.fifo)==2 and not rx.dropped
        assert [x["complete"] for x in rx.fifo]==[begin+d+616,begin+d+1256]
        # CPU and peripherals are the actual baseline state. Use the
        # alternate code only for this single vector and its children.
        for field in ('cmp_pre_gate','cmp_gate','idle_gate'):
            n=getattr(clock,field)
            assert alt.code[n+2][1]==c.img.code[n][1]=='sei'
            setattr(clock,field,n+2)
        assert alt.code[clock.entry_gate][1]==c.img.code[clock.entry_gate][1]=='sei'
        c.img=alt
        done=execute(clock,vector,entry,*args,**kw)
        assert not rx.dropped
        rows=rx.reads[3388:]
        assert rows and all(v["status"]==0 for v in rows)
        result=dict(done=done,e=[[r['start'],r['end']] for r in clock.records],
                    reads=[[r['id']-3388,r['readComplete'],r['readComplete']-r['complete']] for r in rows],
                    pulses=c.edges,hold=rx.max_shift_hold,top=c.get(0x88,2))
        msg=json.dumps(result).encode()
        assert len(msg)<4096 and os.write(wr,msg)==len(msg)
        os._exit(0)
    NestedE.run=timer

def experiment():
    global local_root, base_zip
    from joint_z import run
    from timer3_prefix import CANDIDATE, IMAGES
    assert IMAGES.get(sys.argv[4]) is CANDIDATE
    local_root = Path(sys.argv[5]).resolve()
    base_zip = Path(sys.argv[3]).resolve()
    print("LOCAL ONLY: INPUT and JUNCTION identifiers name the reference only. No qualification of alternate code.", flush=True)
    run(19, 0, 14528, sweep=sys.argv[6])


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=7 or sys.argv[6] not in ("local-sweep","local-cut","local-whole"):
        raise SystemExit("Supply four joint_z inputs, local parent of RF2000-X44 and local-sweep, local-cut or local-whole")
    # Keep one module instance when the temporary observer imports this name.
    sys.modules["joint_extra"] = sys.modules[__name__]
    experiment()
