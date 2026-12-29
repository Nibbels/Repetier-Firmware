"""X44 #2995. Disjoint lifetimes of reserved ADC samples.

Called after solo_auto_sample has checked the object and interrupt owners.
The cost reconstruction uses the original foreground graph, including both
overflow tests, lost continuity, failed leases and stale samples.
"""
import solo_auto_thermal as thermal

# First sample in the manager, first and repeated samples during PID tuning.
# Stop at a release of that same stack object or a revoke of its channel.
STOPS = {
    0x2b84e: (thermal.MANAGE, 0x2c7cc, {0x2b948}),
    0x3921a: (thermal.TUNE, 0x3b27a, {0x393f2, 0x3979e}),
    0x39714: (thermal.TUNE, 0x3b27a, {0x39784, 0x398d8, 0x399a0, 0x3b162, 0x3a7b0}),
}
ENTRY = {0xe432:(2,3),0xe434:(1,2),0xe436:(1,),0xe438:(),
         0x1f40e:(2,3),0x1f412:(1,),0x1f414:()}


def reachable(graph, start, stops):
    # Overapproximate both the body and the continuation of every call.
    _, edges, _, calls = graph
    todo, seen = [start], set()
    while todo:
        pc = todo.pop()
        if pc in seen or pc in stops:
            continue
        seen.add(pc)
        todo.extend(edges[pc])
        if pc in calls:
            todo.append(calls[pc])
    return seen


def revoke(code, graph):
    """Follow finishAutotune to the bit clear, including nested calls."""
    _, edges, rev, calls = graph
    assert calls[0x387be]==0x2b314 and calls[0x2b31a]==0x2aff0
    assert calls[0x2b04c]==0xe3de and calls[0xe40e]==0xdc1e
    assert thermal.sources(code,graph,0x3a7b0,24)=={(thermal.TUNE,24,True)}
    assert thermal.sources(code,graph,0x2b31a,24)=={(0x2b314,24,True)}
    assert thermal.sources(code,graph,0x2b04a,28)=={(0x2aff0,24,True)}
    # The original controller has channel 0 or 1. Its clear path
    # passes zero duty. These two gates must admit the revoke call.
    assert thermal.sources(code,graph,0x2b04c,22)=={(0x2b048,22,False)}
    assert thermal.sources(code,graph,0xe3fc,24)=={(0xe3de,24,True)}
    assert thermal.sources(code,graph,0xe406,22)=={(0xe3de,22,True)}
    assert thermal.sources(code,graph,0xe40e,24)=={(0xe3de,24,True)}
    assert edges[0xe3fe]=={0xe400,0xe414} and edges[0xe406]=={0xe408,0xe40a}
    gates={0xe3fe:0xe400,0xe406:0xe40a}
    for start,last in ((0x2b314,0x2b31a),(0x2aff0,0x2b04c),
                       (0xe3de,0xe40e),(0xdc1e,0xdc5c)):
        # Inspect even the unselected arms for nested sampling.
        active=reachable(graph,start,{last})
        assert not active & {thermal.SAMPLE,0x1f414,0x1f546}
        # No local return before the next link or the final clear.
        pending,seen=[start],set()
        while pending:
            p=pending.pop()
            if p==last or p in seen:
                continue
            assert edges[p]
            seen.add(p)
            pending.extend((gates[p],) if p in gates else edges[p])
        assert rev[last] & seen and all(rev[p]<=seen for p in (seen|{last})-{start})
        if start==0xe3de:
            assert gates.keys() <= seen


def lifetimes(code, graph, stops=STOPS):
    _, edges, rev, calls = graph
    assert rev[thermal.SAMPLE]==set(STOPS)|{0x38f84}
    lengths=[]
    for pc,(lo,hi,kill) in stops.items():
        assert calls[pc]==thermal.SAMPLE and edges[pc]=={pc+4}
        assert all(calls[k]==(0x387be if k==0x3a7b0 else 0xdcb0) for k in kill)
        active = reachable(graph,pc+4,kill)
        assert not active & (set(STOPS)|{thermal.SAMPLE,0x1f546})
        assert all(edges[k] for k in active if lo<=k<hi)
        lengths.append(len(active))
    assert tuple(lengths)==(3161,1839,5421)

    # No re-entry or second snapshot between the reservation and return.
    assert not reachable(graph,0x1f548,set()) & {0x1f414,0x1f546,thermal.SAMPLE}
    assert not reachable(graph,thermal.SAMPLE+2,set()) & {thermal.SAMPLE}
    # Without the clearTargetTemperature call immediately before storing
    # PID results, the EEPROM wait could reach the manager with a live sample.
    active=reachable(graph,0x39718,stops[0x39714][2]-{0x3a7b0})
    assert {0x3aaae,0x2b84e}<=active

    # Channel index in r11 and the original sample pointer in r9:r8.
    assert thermal.mem.axis.origins(code,graph,0x1f566,11)=={0x1f3f2}
    assert thermal.sources(code,graph,0x1f566,8)=={(thermal.SAMPLE,22,True)}
    assert not reachable(graph,0xdcb0,{0xdcc6}) & {thermal.SAMPLE,0x1f414,0x1f546}
    revoke(code,graph)


def anchors(code):
    for pc,s in (
        (0x1f3f0,'f801b080'),
        (0x1f546,'8083808185ff03c0808180648083ec85fd85ea57f74f80819181f40192838183b0829ccf'),
        (0xdcb0,'dc018fb7f894ec91ef3f41f0f0e0e457f74f9081937290839fef9c938fbf0895'),
        (0x387be,'0f948a59'),(0x2b314,'cf93df93ec010f94f857'),
        (0x2b044,'50e040e060e088810e94ef71'),(0xe3fc,'823050f47a01b62e182f611113c00fb7f8940e940f6e'),
        (0xdc1e,'0f931f93cf93df93d82fc2e0882321f0c0e0813009f4c4e00c2f10e0159507950e94dd6d'),
        (0xdc42,'8d2f90e0fc01e457f74f208124ff03c020812d7f20832081277a2083'),
        (0xd1ac,'80918c0885ff25c08c7c86ff26c0877a80938c0880918d0885ff23c08c7c86ff24c0877a80938d08'),
        (0xd22e,'80918c08847080938c0880918d08847080938d0880918e08847080938e08'),
        (0xd1e8,'8091d80481112ec08091d7048093d80481e088bb0895'),
        (0xd1fe,'80ffdacf8062d8cf83ffd9cf8064d7cf80ffdccf8062dacf83ffdbcf8064d9cf'),
        (0xd21e,'80ffdecf8062dccf83ffddcf8064dbcf'),(0xd24c,'1092d704cfcf'),
        (0xe0c8,'1092d804'),(0x35f1e,'1092d804')):
        assert code[pc:pc+len(s)//2]==bytes.fromhex(s),hex(pc)


def invariant(code,graph,interrupts):
    # Only the ADC publication can add SampleValid outside SYNC. It
    # resets BatchPrevious before returning, without enabling interrupts.
    assert not interrupts & {thermal.SAMPLE,0x1f414,0x1f546,0x1f566,0xdcb0}
    stores={p:thermal.word(code,p+2) for p in set(graph[1])|interrupts
            if thermal.word(code,p)&0xfe0f==0x9200}
    for addr,expected in ((0x4d8,{0x35f1e,0xd1f4,0xe0c8}),(0x88c,{0xd1bc,0xd234}),
                          (0x88d,{0xd1d0,0xd23e}),(0x88e,{0xd1e4,0xd248})):
        assert {p for p,a in stores.items() if a==addr}==expected
    def previous(x):
        return not x&1 or bool(x&32)
    for x in range(256):
        after = x&0xcc if x&32 else (x|32 if x&1 else x)
        assert previous(after) and previous(x&4)
        if previous(x):
            assert all(previous(y) for y in (x&0x23,x&0x4c,x&0xfd,x&0xa7,x|0x1c,x|64))
    # The second sync in a single snapshot is bounded separately.
    assert not previous(3)


def verify(code,graph,interrupts):
    anchors(code)
    y,_=thermal.frames(code,graph)
    thermal.frame_args(code,graph,y)
    lifetimes(code,graph)
    invariant(code,graph,interrupts)
    for pc in (0x1f566,0xdcc4,0x387be,0x2b048,0xe406,0xdc5a,0xd206,0xd216,0xd1ec,0xe0c8):
        changed=bytearray(code)
        changed[pc]^=1
        try:
            anchors(changed)
        except AssertionError:
            continue
        raise AssertionError(('accepted ticket change',hex(pc)))


def cap(pc):
    prefix=ENTRY[pc]
    if pc<0x1f40e:
        return prefix+tuple(537+max(prefix,default=0)+2*i for i in range(7-len(prefix)))
    return prefix+tuple(311+max(prefix,default=0)+i for i in (0,1,2,3,8,10,12)[:7-len(prefix)])


def recompute(solve,merge,common,one,failed,dual):
    sensor,grant=[dual],[dual,failed]
    empty=({0xd206:0xd208},{0xd216:0xd218})
    for snapshot in ({0xde54:0xde5a},{0xde66:0xde6a}):
        for state in ({0xd1ec:0xd1f0},
                      {0xd1ec:0xd1ee,0xd1fe:0xd200,0xd20e:0xd210,0xd21e:0xd220}):
            gates=snapshot|state|{0xd226:0xd228}
            sensor.append(solve(common|gates|empty[0]|empty[1],True))
            for free in empty:
                for age in ({0xe4c4:0xe454},{0xe50e:0xe4a6}):
                    grant.append(solve(one|gates|free|age|{0xd17c:0xd17e},False))
    a,b=merge(sensor),merge(grant)
    for p in ENTRY:
        actual=(a if p>=0x1f40e else b)[p]
        assert actual==cap(p),(hex(p),actual,cap(p))
    assert 84+625+cap(0xe438)[0]+33==1279
