"""Reconstruct the X44 UART0 stream, including the final empty TX interrupt."""
from bisect import bisect_right

HEAD,TAIL,CTRL,DATA=0x66a,0x66b,0xc1,0xc6
REGULATE,GRANT=0x2b740,0xe438
# Store observations have the PC after STS. Boundary observations use the PC at entry.
PCS={HEAD:(0x2a02e,0x2a0a2),TAIL:(0x29f48,),CTRL:(0x2a044,0x2a0cc,0x29f1c),
     DATA:(0x29f40,),REGULATE:(REGULATE,),GRANT:(GRANT,)}


def trace(events,start,offset,raw,interrupts):
    """Match every UDR write and disable to one interrupt, then reconstruct LF times."""
    head=tail=offset%64
    ctrl=0x98
    pending=False
    last=start
    peak=end=0
    publications,finished,stops,controls,grants=[],[],[],[],[]
    irqs=iter(interrupts)
    for t,pc,tag,v,h,b,w,q,en,c in events:
        assert t>last and pc in PCS[tag] and (head,tail,ctrl)==(h,b,w)
        assert 0<=q<=40 and en in (5,7) and 7<=c<=225
        last=t
        used=(head-tail)%64
        if pending:
            assert tag==TAIL and v==(tail+1)%64
            tail=v
            pending=False
        elif tag==HEAD:
            count=(v-h)%64
            assert 0<=v<64 and count>0 and used+count<=63
            if pc==0x2a0a2:
                assert count==1
            peak=max(peak,used+count)
            publications.extend([(t,q,c)]*count)
            head=v
        elif tag==CTRL and v==0xb8:
            assert ctrl==0x98 and used and pc!=0x29f1c
            ctrl=v
        elif tag in (CTRL,DATA):
            assert ctrl==0xb8
            _,begin,done=next(irqs)
            assert begin<t<done
            if tag==CTRL:
                assert not used and v==0x98 and pc==0x29f1c
                stops.append(done)
                ctrl=v
            else:
                assert used and v==raw[len(finished)] and t>=end-640
                end=max(end,t)+640
                finished.append(end)
                pending=True
        else:
            assert tag in (REGULATE,GRANT) and v==0
            if tag==REGULATE:
                controls.append([t,used])
            else:
                # An empty ring alone would still allow the empty TX interrupt.
                assert not used and not ctrl&32
                grants.append([t,used,6,q,en])
    assert not pending and head==tail and ctrl==0x98 and next(irqs,None) is None
    assert len(publications)==len(finished)==len(raw)
    return publications,finished,stops,controls,grants,peak


def audit(d,first):
    start=first['at']
    raw=d['tx'][first['tx']:].encode('latin1')
    irqs=[r for r in d['rows']['26'] if r[1]>start]
    pubs,ends,stops,ctrl,cli,peak=trace(d['txevents'],start,first['tx'],raw,irqs)
    assert ctrl==[row for row in d['controllers'] if row[0]>start]
    assert cli==[row for row in d['temperatures'] if row[0]>start]
    assert ends[-1]<d['states'][-1]['at']
    assert raw.endswith(b'\r\n') and raw==b''.join(line+b'\r\n' for line in raw.splitlines())
    pos=0
    acks=[]
    for line in raw.splitlines(keepends=True):
        pos+=len(line)
        if line.startswith(b'ok '):
            acks.append([int(line[3:]),ends[pos-1]])
        elif line==b'ok\r\n':
            assert ends[pos-1]==d['retry'][0]
    assert acks==d['acks']
    times=[t for t,q,c in pubs]
    gap=empty=old=0
    for t,_,_,q,en in cli:
        u,before,_=pubs[bisect_right(times,t)-1]
        assert u<t
        if before-q>=9:
            old+=1
        if not q:
            empty+=1
            if before<9:
                assert before==0 and not en&2
                off=stops[bisect_right(stops,t)-1]
                assert u<off<t
                gap=min(gap or t-off,t-off)
    stats=dict(sent=len(raw),peakTx=peak,jobCli=len(cli),jobEmpty=empty,
               nine=old,afterIdleTx=gap,jobControllers=len(ctrl))
    if b'wait\r\n' in raw:
        i=raw.index(b'wait\r\n')
        assert [x[1:] for x in pubs[i:i+6]]==[(12,50)]*6
        stats['waitHead']=times[i+5]
    if b'Error:' in raw:
        i=raw.index(b'Error:')
        assert [x[1:] for x in pubs[i:i+39]]==[(40,83)]*39
        stats['errorHead']=times[i]
    return stats
