"""Cross-check COMPA including the full 254-count path and the final short tail."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile
from parallel.d import x_services as s, x_topology, solo6_fg


def paths(vec,irq,service):
    g,masked,price,ins=vec
    root=next(iter(g))
    end,=(u for u in g if not g[u])
    assert service==s.measure(*vec,irq)['compa']
    sites={k:int(p,16) for k,p in service['sites'].items()}
    dec,lease=sites['dec'],sites['lease']
    assert ins[dec+2][1]=='brne' and irq['target'](ins[dec+2][2])==dec
    # Successful lease check, positive interval. Both chunk branches remain open.
    seq={u[0] for u in g}
    nz,=(p for p in seq if ins[p][1]=='brne' and
         [ins[q][1] for q in range(p-8,p,2) if q in seq]==['cp','cpc','cpc','cpc'])
    choice={dec+2:dec+4,lease:irq['target'](ins[lease][2])}
    choice[nz]=irq['target'](ins[nz][2])
    peak={}
    samples={name:[] for name in ('wait','step','turn')}
    total=0
    for trace,finish in s.paths(g,root,end,price,choice,{dec:21}):
        total+=1
        found=[k for k in samples if sites[k] in trace]
        assert len(found)==int(sites['write'] in trace)
        kind=found[0] if found else 'off'
        # Entry charged at 10 rather than the awake minimum of 8.
        peak[kind]=max(peak.get(kind,0),finish+2)
        if found:
            age=trace[sites[kind]]
            samples[kind].append(age-s.ENTRY)
            assert finish-age<=48
    assert [min(x) for x in samples.values()]==[101,175,119]
    assert total==44 and peak==dict(off=170,wait=161,step=236,turn=188)
    return dict(peak=peak,paths=total)


def run(source,ref,arduino,native,report):
    data=solo6_fg.inputs(ref,arduino,native,report)
    irq=x_topology.tools(source)
    with ZipFile(arduino) as z,ZipFile(native) as n:
        graphs,_=x_topology.capture(irq,z,n)
        result=paths(graphs[21],irq,data['services']['compa'])
    return dict(sha=data['sha'],conditional=True,releaseProof=False,**result)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('SOURCE 3002.zip 3006.zip 1442.zip x_pair.json')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
