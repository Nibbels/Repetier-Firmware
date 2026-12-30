"""X44 #2995. Keep the third E booking beyond the entire N45 receive horizon."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxsecondgap as gap

w,s,v = gap.service.z.w,gap.s,gap.v
PIN = '520ebbaaf93f8e9b3f7bb30fb025fa7d4af75a6a9e8b1846bb48608bc0024c0b'
PULSE = 0x2d65e


def shortest(graph,start,end,pulse,cost):
    if start==end or pulse in (start,end):
        raise ValueError('Expected an interior pulse')
    if any(nx.has_path(graph,u,pulse) for u in graph[pulse]):
        raise ValueError('A single service might emit multiple X pulses')
    return [nx.shortest_path_length(graph,a,b,weight=cost) for a,b in ((start,pulse),(pulse,end))]


def linked(root,archive,sources):
    files = w.job.sense.sources(sources)
    gap.service.z.e.profile(files)
    w.job.mesh.ordered(files,'StepExecutor.cpp','const fast8_t max_loops = 1;',
                       'for (; completed < max_loops;)', 'Printer::startXStep(dir);','++completed;')
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    build = w.fault.builds.inspect(archive)
    graph,_ = w.work.phase.irq_graph(build.flash[:build.text_size],17)
    assert len(graph)==22101 and {u for u in graph if not graph[u]}=={w.END}
    assert w.fault.dms.axes.op(ins,PULSE)==('sbi','0x11, 0')
    assert ins[w.END[0]][1]=='reti' and irq['cost']('reti')==w.RETI==5 and w.ADMIT==8
    pulse, = (u for u in graph if u[0]==PULSE)
    def lower(u,v,_):
        size,op,args = ins[u[0]]
        if op.startswith('br') and op!='break' and irq['target'](args)==u[0]+size:
            return 1
        return edge_cycles(ins,irq['cost'],irq['target'],u,v)
    pair = shortest(graph,w.START,w.END,pulse,lower)
    assert pair==[381,286]
    return pair


def window(begin,end,off,earliest,step):
    if not off<begin<=end or type(step) is not int or step<1:
        raise ValueError('Expected completed E service before the first byte end')
    ready = earliest+(702-488)*step
    if ready<=end+gap.prior.prev.TAIL:
        raise ValueError('The third E booking is not excluded')
    return dict(first=begin,last=end,through=end+gap.prior.prev.TAIL,x702=ready)


def run(root,archive,sources,traces,previous,service,credit):
    if not __debug__:
        raise ValueError('Assertions required')
    prior = s.load('SECONDGAP',previous.read_bytes(),PIN)
    timing = s.load('SECONDSERVICE',service.read_bytes(),gap.PINS['SECONDSERVICE'])
    e = s.load('FIRSTE',credit.read_bytes(),gap.service.PINS['FIRSTE'])
    assert e['credits']==[1,351,702,1052] and prior['rxProof'] is timing['rxProof'] is False
    start = prior['nextEnd']
    end = start+21*v.FRAME
    assert s.packets(traces,end,45)==(682,end,2527344)
    pair = linked(root,archive,sources)
    step = sum(pair)+w.ADMIT+w.RETI
    span = window(start,end,prior['limits']['off'],timing['timer']['x488'][0],step)
    return dict(build=2995,pulse=pair,step=step,window=span,conditional=True,rxProof=False,
                releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXTHIRDFLOOR',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
