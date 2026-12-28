"""Linked continuation of solo_adc_grid.py on #2995. CHECKOUT CI2995_ZIP."""
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile
import networkx as nx
import solo_timer_carry as carry

def fresh(g,root,ins,cost,target):
    from pwm_sample_state import edge_cycles
    entry,=(u for u in g if u[0]==0xe7a0)
    prefix=g.subgraph(nx.ancestors(g,entry)|{entry})
    results=[]
    for gates in ({},{0xe602:0xe608,0xe638:0xe63a,0xe71c:0xe720,0xe724:0xe728,0xe72e:0xe780}):
        price={root:0}
        for u in nx.topological_sort(prefix):
            if u not in price: continue
            for v in prefix[u]:
                if gates.get(u[0],v[0])==v[0]:
                    price[v]=max(price.get(v,0),price[u]+edge_cycles(ins,cost,target,u,v))
        print('FRESH',price[entry]+14,flush=True)
        results.append(price[entry]+14)
    assert results==[378,206]

def refine(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    from solo_short import order
    nodes=[(s[0][0],v['calls'].get(s),s[1]) for v in contexts.values() for s in v['graph']]
    def observe(edges,blocked,charge,limit):
        opened,masked=order(edges,blocked)
        assert len(nodes)==107545 and len(sites)==5 and len(closed)==60
        stop={0x116a0,0x246e6,0x246f2,0x27830,0x3307e,0x27466}
        assert all(ins[p][1]=='sts' and '0x0AA2' in ins[p][2] for p in stop-{0x27466})
        assert target(ins[0xdc16][2])==0xdb4e
        # First use every linked path. Then restrict the foreground to
        # continued queue operation. Masked calls are priced child-first.
        for steady,allowed in ((False,3),(True,1)):
            prices={}
            for key in closed:
                ctx=contexts[key]
                graph=ctx['graph']
                table={}
                for u in reversed(list(nx.topological_sort(graph))):
                    pc=u[0][0]
                    child=ctx['calls'].get(u)
                    consumption=int(child==(0xd13e,0))
                    body=prices.get(child,0)+4*(pc in sites)
                    assert child is None or child in prices
                    for k in range(consumption,allowed+1):
                        tails=[edge_cycles(ins,cost,target,u[0],v[0])+table[v,k-consumption]
                               for v in graph[u] if (v,k-consumption) in table]
                        if steady and pc==0xdc16: continue
                        if not graph[u]: tails=[cost(ins[pc][1])]
                        if tails: table[u,k]=body+max(tails)
                prices[key]=table[ctx['entry'],allowed]
            prev=[0]*len(edges)
            for k in range(3):
                cur=[0]*len(edges)
                def step(i,t):
                    pc,child,flag=nodes[i]
                    arm=pc==0x2ee72
                    body=prices.get(child,0)+4*(pc in sites)
                    if arm or (steady and pc in stop): return 0
                    return body+max((edge_cycles(ins,cost,target,(pc,),(nodes[j][0],))+t[j] for j in edges[i]),default=cost(ins[pc][1]))
                if k:
                    for i in opened:cur[i]=step(i,prev)
                for i in masked:cur[i]=step(i,cur)
                prev=cur
            by_pc={}
            for (pc,child,flag),v in zip(nodes,cur):
                if flag:by_pc[pc]=max(v,by_pc.get(pc,0))
            print('sync',allowed,prices[0xde4e,0],len(by_pc),sorted((hex(p),v) for p,v in by_pc.items() if v>500),flush=True)
            assert len(by_pc)==84515
            if not steady:
                print('ADC_REMAIN',sum(v>398 for v in by_pc.values()),flush=True)
                continue
            assert prices[0xde4e,0]==187 and max(by_pc.values())==by_pc[0xe438]==557
            assert 111+681+236+557+206+724==2515<2529
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=2)

def run(root,archive):
    src=root/'tools/task0034'
    sys.path[:0]=[str(src),str(root/'tools/task0032')]
    load=lambda name:runpy.run_path(str(src/(name+'.py')))
    irq=load('irq-mask-cfg')
    mask=load('foreground-irq-masks')
    ctx=load('contextual-stack-diagnostic')
    complete=[]
    def intercept(g,start,ins):
        fresh(g,start,ins,irq['cost'],irq['target'])
        complete.append('timer')
        return irq['timer1_exclusion'](g,start,ins)
    def via(ins,labels,contexts,cost,terminal,source,sites):
        def collect(ins,contexts,cost,closed,limit=63):
            refine(ins,labels,contexts,closed,sites,cost,irq['target'],mask['cumulative'])
            complete.append('fg')
            return mask['cumulative'](ins,contexts,cost,closed,limit)
        with patch.dict(mask['analyze'].__globals__,cumulative=collect):
            return mask['analyze'](ins,labels,contexts,cost,terminal,source,sites)
    with archive.open('rb') as f:
        assert carry.file_digest(f,'sha256').hexdigest()==carry.ARCHIVE
    assert carry.subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==carry.COMMIT
    assert not carry.subprocess.check_output(['git','status','--porcelain','--','tools'],cwd=root)
    with ZipFile(archive) as z, patch.dict(irq['inventory'].__globals__,timer1_exclusion=intercept), \
         patch.dict(mask['inventory'].__globals__,analyze=via):
        assert carry.sha256(z.read(carry.BOARD+'/build/Repetier.ino.elf')).hexdigest()==carry.ELF
        irq['inventory'](z,carry.BOARD,constant_pwm=True)
        mask['inventory'](z,carry.BOARD,ctx['fg'],irq,price_eeprom=True)
    assert complete==['timer','fg']
    print('ADC_QUEUE',84515,2515,14,flush=True)

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
