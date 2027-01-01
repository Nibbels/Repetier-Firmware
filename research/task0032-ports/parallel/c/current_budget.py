"""What still had to run when N55 ceased to be editable? Same trajectory only."""

from .current_join import cost


def segment(d,at,plan,win):
    i=plan['selected']
    _,_,end,admit,ack,_,lf,call,pop=win['ack59']
    first=plan['first']
    cut=plan['second'] or first
    pub=plan['published']
    stamps=dict(start=d['start'],wire=end,udr=win['udr59'],ring=win['head59'],
                consumed=win['tail59'],admitted=admit,ack=ack,call=call,
                first=first,decision=cut,published=pub,pop=pop)
    assert list(stamps.values())==sorted(stamps.values())
    before=[k for k,t in stamps.items() if t<i]
    label=before[-1] if before else 'noStart'
    stages={}
    old=d['rows']
    # Select only the same clock interval for the finer partitions.
    lo,hi=d['start'],pop
    local=dict(rows={k:[r for r in v if lo<r[-1] and r[1]<hi] for k,v in old.items()})
    last=lo
    for name,t in stamps.items():
        if t!=last:
            stages[name]=cost(local,last,t)
            last=t
    result=dict(lastBeforeSelection=label,lfBefore=lf<i,stages=stages,
                uartAtFirst=at(first),uartAtDecision=at(cut),uartAtSelection=at(i))
    if plan['second']:
        before_second=stages['decision']
        assert before_second[0]>=584
        if plan['decision']=='second':
            pre,post=cost(local,first,i),cost(local,i,cut)
            assert pre[0]+post[0]==before_second[0] and post[0]==-plan['foregroundDelta']
            result.update(before=pre,after=post)
    if d['start']==144006319:
        assert plan['decision']=='pair' and plan['stepGap']==4873
        assert before_second=={0:8989,22:597} and plan['foregroundDelta']==3420
    if d['start']==144010319:
        assert label=='first' and end<lf<first<i<cut
        assert (first,i,cut,pub)==(144105533,144114913,144120519,144120753)
        assert not any(v in before_second for v in (25,26))
        assert before_second[0]==8989
        assert result['before']=={0:8714,22:666}
        assert result['after']=={0:275,17:4611,21:376,22:264,23:80}
        assert len(at(first)['rx'])==190 and at(first)==at(i)==at(cut)
        assert plan['depth57']==31 and plan['stepGap']==49900
    return result
