"""Paired X44 #2997/#1433, four Y loads in the bed offset calculation."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import solo_qual_offset as prior
from solo_qual_temperature import sources,straight,frame,word
from solo_irq_preserve import PINS,image,BOARD


def verify(code,graph):
    _,edges,rev,calls=graph
    straight(code,rev,0x82cc,'ec0188819981aa81bb81')
    assert sources(code,graph,0x82cc,24)=={(0x8216,24,True)}
    seen,active,origins=set(),set(),{}
    def trace(pc,r,add):
        key=pc,r,add
        assert key not in active and 0<=add<=42
        if key in seen:
            return
        active.add(key)
        for k,i,entry in sources(code,graph,pc,r):
            if entry:
                assert rev[k] and k!=frame.fg.MAIN
                for caller in rev[k]:
                    assert calls.get(caller)==k or (caller,k)==(0x1fcf2,0x1ef32)
                    trace(caller,i,add)
                continue
            # The first four bytes are read through Y. Reserve space
            # for the four bytes also read via X from this same record.
            width=8+add
            x=word(code,k)
            if k in (0x985a,0x9196,0x1ad74,0x23b78):
                straight(code,rev,k-2,'89ef98e0')
                assert i==24 and width<=14
                item=('static',0x8f9,width)
            else:
                if k==0x1fab0:
                    assert i==8
                    start,offset=0x1faaa,94
                    straight(code,rev,start,'4e01bee58b0e911c')
                elif k==0x255ea:
                    assert i==16
                    straight(code,rev,k-2,'03511109')
                    assert sources(code,graph,k-2,i)=={(0x255be,16,False)}
                    start,offset=0x255ba,20-19
                    straight(code,rev,start,'8e010c5e1f4f')
                elif k==0x2eb90:
                    assert i==24
                    start,offset=0x2eb88,29-28
                    straight(code,rev,start,'ce014d969c8f8b8f4c97')
                elif x&0xff30==0x9600:
                    assert i==24
                    n=(x&15)|((x>>2)&48)
                    if k in (0x8372,0x1fd66,0x2ed18):
                        assert n==(42 if k==0x2ed18 else 3)
                        trace(k,i,add+n)
                        continue
                    assert rev[k]=={k-2} and word(code,k-2)==0x01ce
                    start,offset=k-2,n
                else:
                    assert i in (16,18,20,22,24),(hex(k),i)
                    assert rev[k]=={k-2} and rev[k-2]=={k-4}
                    assert word(code,k-4)==0x010e | i<<3
                    assert word(code,k-2)&0xf0f0==0x5000 | (i-16)<<4
                    assert x&0xf0f0==0x4000 | (i-15)<<4
                    start=k-4
                    offset=65536-frame.immediate(word(code,k-2))-256*frame.immediate(x)
                item=prior.caller_window(code,graph,start,offset,width)
            assert origins.setdefault((k,add),item)==item
        active.remove(key)
        seen.add(key)
    trace(0x82cc,24,0)
    assert len(seen)==44 and len(origins)==29
    assert Counter(n for _,n in origins)=={0:14,3:14,42:1}
    assert sum(i[0]=='static' for i in origins.values())==4
    print('BED_PATHS',len(seen),len(origins),Counter(k for _,k in origins),flush=True)
    return set(range(0x82ce,0x82d6,2))


def run(arduino,native):
    results=[]
    for path,pin in zip((arduino,native),PINS,strict=True):
        code=image(path,pin)
        with ZipFile(path) as z:
            assert '008008f9 0000000e B Printer::zOffset' in z.read(BOARD+'/symbols.txt').decode().splitlines()
        graph=frame.fg.graph(code)
        obs={}
        frame.audit(code,graph,inspect=obs.update)
        sites=verify(code,graph)
        assert sites<=obs['other_r']
        results.append(sites)
        for pc in (0x82cc,0x9194,0x1faac,0x255e8,0x2eb90,0x2ed18):
            changed=bytearray(code)
            changed[pc]^=1
            try:
                verify(changed,graph)
            except AssertionError:
                continue
            raise AssertionError(('accepted',hex(pc)))
        print('BED_Y',path.name,len(sites),'controls',6,flush=True)
    assert results[0]==results[1]
    print('BED_Y_BOTH',4,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
