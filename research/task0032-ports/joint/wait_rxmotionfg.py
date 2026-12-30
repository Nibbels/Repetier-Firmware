"""X44 #2995. Foreground limits across a change of queue.active()."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfront as front

sense = front.sense
EEPROM = (0x1f5e2,1)
QUEUE = (19,21,23,24,26,31,33)
ZERO = (208,210,212,213,215,220,222)
CURVES = {
    'general': (449,451,502,503,507,509,511),
    'zeroE': (392,394,502,503,507,509,511),
    'queued': (392,394,502,503,507,509,511),
    'zeroEBedOff': (377,378,502,503,507,509,511),
    'queuedBedOff': (377,378,502,503,507,509,511),
}


def bound(j,mode='general'):
    """Own foreground time for j displacements, including the instruction in flight."""
    if type(j) is not int or not 0<=j<7 or mode not in CURVES:
        raise ValueError('Expected 0..6 displaced admissions and a reviewed mode')
    return CURVES[mode][j]+6


def same_entry(service,other):
    """The second context tail-jumps into the full DMS routine at its entry."""
    graph,alias = service['graph'],other['graph']
    assert set(graph)<=set(alias)
    for u in graph:
        assert set(graph[u])==set(alias[u])
        assert service['calls'].get(u)==other['calls'].get(u)
    into = {(u,v) for u,v in alias.edges if u not in graph and v in graph}
    (jump,start), = into
    assert start==service['entry'] and jump[0][0]==0x1f610 and jump[1:]==(1,False)


def moving(rows,ins,contexts,closed,sites,cost,target):
    # Check that every open instance of a repriced PC belongs to this code.
    args = ins,contexts,closed,sites,cost,target,rows
    raw = sense.rows(*args,mode='raw')
    active = sense.rows(*args,mode='any')
    assert len(raw)==31 and raw.keys()==active.keys()
    owners = {key for key,ctx in contexts.items()
              if any(u[1] and u[0][0] in raw for u in ctx['graph'])}
    assert owners=={sense.SERVICE,EEPROM}
    assert front.fault.dms.axes.op(ins,0x1f610)==('jmp','0x9034')
    same_entry(contexts[sense.SERVICE],contexts[EEPROM])
    assert [active[p][0] for p in sense.FIRST]==[286,297,323,377,244]
    assert (raw[0x9d1e][2],active[0x9d1e][2])==(698,502)
    return active


def replace(prices,active,wait):
    """Never use a minimum with the old null-pointer DMS prices."""
    if prices.keys()-{front.WAIT,front.HEAT}!=active.keys():
        raise ValueError('Not all DMS origins were replaced')
    updated = active | {front.HEAT:prices[front.HEAT]}
    if wait is not None:
        updated[front.WAIT] = wait
    return updated


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    null,combine = front.dms.foreground,front.combine
    observed,results = [],{}
    def capture(rows,ins,labels,contexts,closed,sites,cost,target,cumulative):
        observed.append(moving(rows,ins,contexts,closed,sites,cost,target))
        return null(rows,ins,labels,contexts,closed,sites,cost,target,cumulative)
    def adjust(rows,arcs,stop,prices):
        normal = combine(rows,arcs,stop,prices)
        if front.WAIT not in prices:
            assert prices[front.HEAT]==front.CURVES['zeroE']
            modes = {'general':None,'zeroE':ZERO,'queued':QUEUE}
        elif prices[front.HEAT]==front.CURVES['bedOff'] and front.HEAT not in stop:
            modes = {'zeroEBedOff':ZERO,'queuedBedOff':QUEUE}
        else:
            return normal
        active, = observed
        assert stop==front.ABSENT|front.FAILURE and not results.keys()&modes.keys()
        for mode,wait in modes.items():
            results[mode] = combine(rows,arcs,stop,replace(prices,active,wait))
        return normal
    with patch.object(front.dms,'foreground',capture),patch.object(front,'combine',adjust):
        base = front.run(root,archive,traces)
    assert base['curves']['idleWait']==ZERO and base['curves']['queuedWait']==QUEUE
    assert {k:tuple(t for t,_ in row) for k,row in results.items()}==CURVES
    assert results['queued']==results['zeroE']
    assert results['queuedBedOff']==results['zeroEBedOff']
    assert all(row[2]==(502,['0x9d1e']) for row in results.values())
    return dict(build=base['build'],routes=base['routes'],wraps=base['wraps'],curves=results,
                dmsOrigins=len(observed[0]),conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXMOTIONFG',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
