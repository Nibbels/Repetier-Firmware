"""X44 Timer1 windows from unmodified Task0034 inventories, including rejects."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import runpy
import sys
import networkx as nx

BOARD='RF2000-X44'
PINS={
    '2995': ('20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d',
        'd175cd2be4d14b8853822f1f3a341b790753414395d04a70e8aa6d009ec368ca'),
    'triple': ('953fbd40e878ca1a708e5ececaaf00fc224b6576c0dd11171e45258b6a794cfe',
        '844b3e414604e80b786139f2b6b0d88ac69cab193c6060c5d8cef7f3d45bcbf1'),
    'due': ('81d1678ab726651ab469beba1c801e8953d72c8b37b55118bf2eb0b6eba71c75',
        'b4b4c8e177003226d2c367856811a215f6be48742826bc765971cf7d3c99084e'),
    'stack': ('7d5fae2f6f38f59cd70933d33a31f17b0be276dfbd5a78fa467bf5954d711481',
        '6d02ef2ba7e6187a6bfec5c956047830b20fcf6367078af7f184fe0e3b5ec57d'),
    'steady': ('7eea263f223a727b0c72495b0dbb2bba37a0b2a8ccf94aa038a4bf3234c44cdc',
        '3b61e6bb257cc0a1b1d447c10b06fabaa10d63984d6d62f87fae6e3a8256c844'),
    'sooner': ('1c97606963df1db87fa1c23701cc0323ac030f8d31446eaeacdcc35efd80620e',
        'f614d917ce31622963b43285669746559752cdd530620d3d311b9ba4bfdbf2c0'),
    'level': ('e2bd88f25a78b8b137a9471a2945488980076f7c931c635095b395c69129cfc1',
        '186f6b64e916f2a8cbd82ee63b133f33483a493709053d21b8e7967be797ab1f'),
    'ahead': ('cb5e1828585f2f5b75fcbb50c67e237e3701b64e9fd53f4a8e6d41d02790195a',
        'e0fc62c336e4f53cebc6601ece338a7265a5f7bd1a35a4545f7b34aeb62c9179'),
}


class Observe:
    """Read the exact files. Save references to Timer1 data before the next vector."""
    def __init__(self,source,inventory):
        self.z=ZipFile(source) if source.is_file() else None
        self.source=source
        self.inventory=inventory
        self.state=None

    def read(self,name):
        if self.state is None and name.endswith('/StepExecutor.cpp'):
            frame=sys._getframe(1)
            while frame and frame.f_code!=self.inventory.__code__:
                frame=frame.f_back
            if frame and frame.f_locals.get('v')==17:
                self.state={k:frame.f_locals[k] for k in ('g','ins','labels','name','dump','results')}
        return self.z.read(name) if self.z else (self.source/name).read_bytes()


def windows(g,ins,name,blocked,cost,report):
    # No PC merging. Prefix and suffix meet in the same full return/SREG state.
    h=g.subgraph(blocked).copy()
    order=list(nx.topological_sort(h))
    weight={x:cost(ins[x[0]][1]) for x in h}
    left={}
    for x in order:
        left[x]=weight[x]+max((left[t] for t in h.predecessors(x)),default=0)
    opens,returns={},{}
    for x in reversed(order):
        for d,valid in ((opens,any(t not in blocked for t in g[x])),(returns,ins[x[0]][1]=='reti')):
            choices=[d[t] for t in h[x] if t in d]
            if valid:
                choices.append(0)
            if choices:
                d[x]=weight[x]+max(choices)
    assert opens.keys()|returns.keys()==blocked
    maximum=max(left.values())
    assert maximum==report['acyclicAdmissionMaskedBodyCycles']
    assert maximum==report['cumulativeAdmission']['maxOwnClocksByOpenInstructionCount'][0]
    bounds=report['admissionBoundaries']
    assert maximum==bounds['lastMaskedSuffixToReturnCycles']
    pieces=bounds['maximumMaskedCfgPath']['segments']
    adv='StepExecutor::updateAdvanceSteps('
    part,=[s['upperCycles'] for s in pieces if s['owner'].startswith(adv)]
    bypc=defaultdict(list)
    for x in g:
        bypc[x[0]].append(x)
    def span(states,d):
        return max((left[x]+d[x]-weight[x] for x in states if x in d),default=None)
    e={}
    locks={}
    for pc,states in bypc.items():
        width,op,arg=ins[pc]
        owner=name(pc)
        if op=='lds' and '<Printer::extrusionOutput+0xf>' in arg:
            for n in (0,1):
                if owner.startswith(f'long StepExecutor::performMove<(unsigned char){n}>'):
                    assert n not in e and set(states)<=blocked
                    e[n]=(span(states,opens),span(states,returns))
        if op=='cli' and owner.startswith(adv):
            # An admissible CLI belongs to the in-flight instruction, so the
            # local blackout starts at its successor. Also keep inherited locks.
            _,ld,field=ins[pc+width]
            assert ld=='lds'
            key='check' if '<Printer::extrusionOutput+0x2>' in field else 'publish'
            assert key=='check' or '<Printer::extrusionOutput+0x10>' in field
            fresh=[t for x in states if x not in blocked for t in g[x]]
            inherited=set(states)&blocked
            assert fresh and inherited and key not in locks
            assert set(fresh)<=blocked and not (set(fresh)|inherited)&returns.keys()
            locks[key]=(max(opens[x] for x in fresh),span(inherited,opens))
    return (maximum,part,e[0],e[1],locks['publish'],locks.get('check'))


def linked(a,irq,blocked,symbols):
    import timer1_own_budget as own
    import timer1_path_budget as path
    g,ins,labels,name,dump=(a[k] for k in ('g','ins','labels','name','dump'))
    cuts,markers=own.witnesses(dump,ins,labels,name,irq['target'],True)
    own.completed_slot_bound(g,markers)
    cycles,used=own.bound(g,ins,irq['cost'],cuts,1)
    roles={w['role'] for w in used}
    assert {'directRetry','division16','division32','sqrt15','periodIndexShift','queuedExitShift5'} <= roles
    assert not {'gainShift6','constantDelay'} & roles
    paths=path.analyze(g,ins,labels,name,dump,cuts,irq['cost'],{'1':cycles},blocked,
                       symbols,unified_energy=True)
    assert paths['closedConditionalPaths']


def run(irq,source):
    z=Observe(source,irq['inventory'])
    pins=(sha256(z.read(BOARD+'/build/Repetier.ino.hex')).hexdigest(),
          sha256(z.read(BOARD+'/disassembly.txt').split(b'\n',2)[2]).hexdigest())
    mode,=[m for m,data in PINS.items() if data==pins]
    accepted=mode in ('2995','due')
    try:
        irq['inventory'](z,BOARD,constant_pwm=True,timer1_budget=True)
    except AssertionError as error:
        assert not accepted and 'queuedOnRamp=false' in str(error),str(error)
    else:
        assert accepted
    a=z.state
    report=a['results'][17]
    assert report['conditionalOwnCpuBudget']['closedConditionalGraph']==accepted
    blocked=irq['admission_blocked_states'](a['g'],a['ins'])
    result=windows(a['g'],a['ins'],a['name'],blocked,irq['cost'],report)
    expected_e=((201,784),(144,721)) if mode in ('2995','triple') else ((209,795),(153,733))
    if mode in ('2995','triple','due','stack'):
        lead=(228,556) if accepted else (232,560)
        expected=(1378,34,*expected_e,lead,None)
    else:
        expected=(1411,67,*expected_e,(254,609),(6,345))
    assert result==expected,(mode,result)
    print(mode,len(a['g']),'inventory',('PASS' if accepted else 'REJECT'),result,flush=True)
    stale={'level':{0x2d744,0x2dc1e},'ahead':{0x2d73e,0x2dc10}}
    if not accepted:
        try:
            linked(a,irq,blocked,z.read(BOARD+'/symbols.txt').decode())
        except AssertionError as error:
            assert mode in stale and error.args==(('queued cadence write',stale[mode]),)
            for pc in stale[mode]:
                assert a['ins'][pc][:2]==(4,'sts')
                assert a['ins'][pc][2].startswith('0x020D, r24')
                assert '<ZMotion::correctionCadence_>' in a['ins'][pc][2]
                assert a['ins'][pc-2][:2]==(2,'ldi')
                assert a['ins'][pc-2][2].startswith('r24, 0x0F')
            print(mode,'loop and slot PASS, linked path REJECT',str(error),'releaseProof=False',flush=True)
            return
    assert mode not in stale
    print(mode,'loop, slot and linked path checks PASS, releaseProof=False',flush=True)


def setup(checkout):
    tools=checkout/'tools'
    for name,digest in [('timer1_path_budget.py','df6a08187f62c3882bf644dada6eb96a72bb50c6ca6da4fa9edb7cf94e4a21f0'),
                        ('timer1_own_budget.py','f4785fd3cb09f904703c13c883d4e7d8533a965c50b0b3e091d88c064ef9ba3a'),
                        ('irq-mask-cfg.py','dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56')]:
        assert sha256((tools/'task0034'/name).read_bytes()).hexdigest()==digest
    sys.path[:0]=[str(tools/name) for name in ('task0034','task0032')]
    return runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<3:
        raise SystemExit('Supply checker checkout 22defc36 and X44 build dirs or #2995 archive')
    irq=setup(Path(sys.argv[1]).resolve())
    for item in sys.argv[2:]:
        run(irq,Path(item).resolve())
