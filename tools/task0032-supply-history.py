"""Align refill estimates with actual publication and activation, RF2000.

Use the same arguments as task0032-junction-flow.py. The previous
publication supplies the rate available to the next foreground planner.
Return the depth just before publication, not at the earlier planner
snapshot. During that gap, only the consumer can reduce the depth.
"""
from pathlib import Path
import runpy
from unittest.mock import patch


def history(row,snapshots):
    planner=row['actualPlanner']
    records={n:(rate,count) for n,rate,count in snapshots}
    rates={v['generation']:v['maximumRate'] for v in planner['activations']}
    pub=planner['publications']
    assert [r['generation'] for r in pub]==list(range(15,271))
    table=[]
    for r in pub:
        n=r['generation']
        # Repeat publication consumes a G1 but no additional physical slot.
        if 'repeatOf' in r:
            assert r['repeatOf']==n-1 and r['countAfter']==r['countBefore']
        else:
            assert r['countAfter']==r['countBefore']+1
        if n==15:
            continue
        rate,count=records[n-1]
        new_rate,new_count=records[n]
        table.append([n,r['cycle'],r['countBefore'],r['remaining'],rate,count,
                      rates[n],new_rate,new_count,r['maximumRate'],r.get('repeatOf')])
    return table


if __name__=='__main__':
    run=runpy.run_path(str(Path(__file__).with_name('task0032-junction-flow.py')))['run']
    flow=run.__globals__['FLOW']
    original=flow['measure']

    def measure(row,mode,snapshots):
        reports=list(original(row,mode,snapshots))
        reports[-1]['supplyTimeline']=history(row,snapshots)
        return reports

    with patch.dict(flow,measure=measure):
        run()
