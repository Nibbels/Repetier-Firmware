"""Recompute productive X paths from a pinned pair. See x_pair.md."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx
from parallel.d import (arm_current as arm, current, first_e, recheck, revisions,
                        x_heater, x_memory, x_services, x_stores, x_topology as topo,
                        x_work)

BOARD=first_e.BOARD
CONTROL=revisions.INPUTS['3005'][:2]
INPUTS={
    '3005':CONTROL,
    '3006':('f37aed6bc53913fe7100cc0869e352e302e53b6a',
            ('5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb',
             'ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73')),
}


def verify(z,commit):
    info=json.loads(z.read('summary.json'))
    assert info['sha']==commit and not info['failures']
    assert len(set(z.namelist()))==len(z.namelist())
    assert json.loads(z.read(BOARD+'/verification.json'))['status']=='verified'
    elf=sha256(z.read(BOARD+'/build/Repetier.ino.elf')).hexdigest()
    assert info['targets'][BOARD]['elf_sha256']==elf
    return elf


def motion(old,actual,states,irq):
    """Use verified old names for cuts only. Rebuild the graph from new states."""
    g,masked,edge,_=actual
    back={v:u for u,v in states.items()}
    norm=nx.relabel_nodes(g,back,copy=True)
    assert next(iter(norm))==back[next(iter(g))]
    blocked={back[v] for v in masked}
    def price(u,v):
        return edge(states[u],states[v])
    # x_memory establishes symbol/operand correspondence. These names
    # refer to the same checks, e.g. a store to the extrusion output.
    labels=old[3]
    report=arm.motion(norm,blocked,price,labels,irq)
    work=x_work.productive(norm,blocked,price,labels,report)
    slots=x_stores.inspect(norm,blocked,price,labels)
    assert work['wide']==slots['wide']['slots'] and work['regular']==slots['line']['slots']
    return dict(motion=report,work=work,paths=slots)


def wire(fg,price,rx,pwm,n=16):
    """Maximum first phase plus idle gaps excluding m pending ends, m=3,2,1."""
    if min(fg,price,rx,pwm)<=0 or not 3<=n<=255:
        raise ValueError('unsupported wire inputs')
    def term(k):
        base=fg+price+k*rx
        t=base
        if pwm>=4096:
            raise ValueError('B grid')
        while True:
            future=base+((t-1)//4096)*pwm
            if future==t:
                paid=max(0,(k-1)*640//4096)
                return max(t,base+paid*pwm)-k*640
            t=future
    return [min(term(k) for k in range(n-m+1)) for m in (3,2,1)]


def combine(row,services,heat,a_max):
    a=services['compa']
    tx=services['tx']
    rx,read=services['rx']
    assert services['rxPublish']<=rx and services['pwmMin']<=heat['b']['minimum']
    assert len(a['tails'])==3 and max(a['maxima'].values())<=a_max
    after=37*64+1-max(a['tails'])
    tail=row['motion']['tail'][0]
    def bound(key):
        return x_heater.window(row['paths'][key]['slots'],heat['heat']['grant'],
                               heat['b']['maximum'],after=after,tx=tx,tail=tail,
                               a=a_max,ovf=services['ovf'],rx=rx,read=read)
    work=min(row['work']['productive'].values())
    prices=[work,work+row['work']['withX'],work+a['minimum']]
    return dict(after=after,a_max=a_max,wireAt6698=[wire(6698,p,services['rxPublish'],
                            services['pwmMin']) for p in prices],
                gap={key:bound(key) for key in ('wide','line','noZStep')})


def linked(irq,ref,z,native):
    first_e.stationary(z)
    step=z.read(BOARD+'/build/sketch/StepExecutor.cpp').decode()
    seq=step.split('Printer::extrusionOutput.addSteps(dir);')
    assert len(seq)==3 and 'if (forQueue && forward)' in seq[1]
    assert 'if (move->isXOrYMove() && Printer::extrusionCompensation.addDepositionStep())' in seq[1]
    old,_=topo.capture(irq,ref)
    actual,q=topo.capture(irq,z,native)
    flash,states=topo.match(old,actual)
    pcs={u[0] for table in states.values() for u in table}
    assert len(pcs)==7849
    memory=x_memory.check(ref,z,flash.__getitem__,pcs)
    assert memory['checked']>=len(pcs)
    memory['targets']=len(memory['targets'])
    services={}
    for v in x_services.SERVICES:
        services.update(x_services.measure(*actual[v],irq))
    report=motion(old[17],actual[17],states[17],irq)
    # Both linked listings and both raw ELF images participate in the bound.
    heat=x_heater.linked(z,irq)
    assert heat==x_heater.linked(native,irq)
    assert heat['heat']['cli']==memory['sites'][x_memory.GRANT]
    assert not q[21]['unresolvedOwnCpuCycles']
    high=q[21]['ownCpuBodyCycles']+10
    slots=combine(report,services,heat,high)
    labels={hex(p):hex(flash[p]) for p in (arm.TX,arm.SAMPLE,arm.ARM,0xe7a0,
                  0x2d5f8,0xe8d0,0x2d216,0x2d2d2,0x2d45a,0x2d500,0x312ae)}
    return dict(labels=labels,graphs=topo.summary(states),memory=memory,
                services=services,heater=heat,limits=slots,**report)


def run(number,source,ref,arduino,native):
    commit,pins=INPUTS[number]
    for path,pin in zip((ref,arduino,native),(current.PINS[0],*pins),strict=True):
        if sha256(Path(path).read_bytes()).hexdigest()!=pin:
            raise ValueError(f'wrong archive {path}')
    irq=topo.tools(source)
    with ZipFile(ref) as r, ZipFile(arduino) as z, ZipFile(native) as n:
        verify(r,current.CURRENT)
        pair=[verify(archive,commit) for archive in (z,n)]
        recheck.evidence(z,commit)
        report=linked(irq,r,z,n)
    return dict(sha=commit,elf=pair,conditional=True,runHistory=False,releaseProof=False,
                **report)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
