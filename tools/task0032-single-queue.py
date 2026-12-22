"""Follow the possible PrintLine* values back from the linked IRQ writers.

Called after the exact code/listing checks and local Y/offset proof in
task0032-single-stores.py. Assumptions: C++ object lifetimes, initialized
storage and valid ABI (including calls and interrupt returns), Timer1
self-mask, no unaccounted alias into queue metadata or saved registers.
No assumption that count or the host stream makes a slot ready. This
proves an address range under those assumptions, not overall ownership.
"""


def verify(ops, graph, name, queue, direct, roots, reverse, local, starts, stable_y, through):
    front, ready, init, retire, finish, segment, move, publish, clear = roots
    active = queue + 2600
    assert 0x200 <= queue and active+5 <= 0x2200
    assert 0x200 <= direct and direct+65 <= 0x2200
    assert direct+65 <= queue or active+5 <= direct

    seen_writes = set()

    def seq(pc, *items):
        for item in items:
            op, operands = ops[pc]
            assert ' '.join((op, ', '.join(operands))).strip() == item, (hex(pc), ops[pc], item)
            if op == 'sts':
                seen_writes.add(pc)
            pc += 4 if op in ('lds', 'sts', 'call', 'jmp') else 2
        return pc

    def fixed(pc, end):
        # No possible branch into the middle of this slice.
        while pc < end:
            child = pc + (4 if ops[pc][0] in ('lds', 'sts', 'call', 'jmp') else 2)
            assert reverse[child] == {pc}, (hex(child), reverse[child])
            pc = child
        assert pc == end

    def paths(root, exclude=()):
        todo, seen = [root], set()
        while todo:
            pc = todo.pop()
            if pc in seen or name(pc) != name(root):
                continue
            seen.add(pc)
            todo.extend(x for x in local[pc] if (pc, x) not in exclude)
        return seen

    def dominates(edge, site):
        a, b = edge
        assert b in graph[a] and site in paths(b) and site not in paths(a, (edge,))
        # Also exclude incoming paths that bypass the test itself.
        through(a, site)

    a, h, read, write, count = [f'0x{x:04X}' for x in range(active, active+5)]

    def store(addr, r):
        return f'sts {addr}, r{r}'

    def load(r, addr):
        return f'lds r{r}, {addr}'

    # Inventory across the entire listing, including pre-main and foreground.
    # No other direct writer may invalidate the induction on the two indices.
    writes = {pc for pc, (op, args) in ops.items()
              if op == 'sts' and active <= int(args[0], 16) < active+5}
    ctor, = [pc for pc in writes if name(pc).startswith('global constructors keyed to ')
             and ops[pc][1][0] == h]
    seq(ctor, *(store(addr, 1) for addr in (h, a, read, write, count)))
    seq(clear, 'in r24, 0x3f', 'cli', 'in r25, 0x3f', 'cli', store(count, 1),
        load(18, write), store(read, 18), store(h, 1), store(a, 1), 'out 0x3f, r25')

    # All three increments use unsigned threshold 39 and wrap to zero.
    def increment(pc, r, addr, skip):
        end = seq(pc, load(r, addr), f'cpi r{r}, 0x27', f'brcc .+{skip}', f'subi r{r}, 0xFF')
        wrap = end-2+skip
        seq(wrap, f'ldi r{r}, 0x00', f'rjmp .-{wrap+4-end}')
        if addr == read:
            fixed(pc, end-4)
            assert reverse[wrap] == {end-4} and reverse[wrap+2] == {wrap}
            assert reverse[end-2] == {end-4}
            assert graph[end-4] == {wrap, end-2} and reverse[end] == {end-2, wrap+2}
        return end

    # CLI through the index and count stores. The failure path skips
    # both. This foreground fragment is pinned by the listing hash.
    seq(publish, 'in r18, 0x3f', 'cli')
    assert ops[publish+4][0] == 'lds' and ops[publish+4][1][0] == 'r25'
    seq(publish+8, 'cpse r25, r1', 'rjmp .+40')
    pc = increment(publish+12, 25, write, 28)
    seq(pc, store(write, 25), load(25, count), 'subi r25, 0xFF', store(count, 25))
    seq(retire, 'cli')
    assert reverse[retire+2] == {retire}
    pc = increment(retire+2, 24, read, 40)
    end = seq(pc, store(read, 24), load(30, a), load(31, h), 'subi r30, 0xC0', 'sbci r31, 0xFF',
              'st Z, r1', store(h, 1), store(a, 1), load(24, count), 'subi r24, 0x01',
              store(count, 24), 'ret')
    fixed(pc, end-2)

    # Exact formation of queue + 65*index, with unsigned MUL, both
    # bytes of the displacement and restoration of the zero register.
    def address(pc, dest, factor):
        return seq(pc, f'ldi r{factor}, 0x41', f'mul r{dest}, r{factor}',
                   f'movw r{dest}, r0', 'eor r1, r1', f'subi r{dest}, 0x{-queue & 255:02X}',
                   f'sbci r{dest+1}, 0x{(-queue >> 8) & 255:02X}')

    def activate(pc, dest, factor):
        end = address(seq(pc, load(dest, read)), dest, factor)
        after = seq(end, store(h, dest+1), store(a, dest))
        fixed(pc, after-4)
        return after

    # An already active pointer is non-null on the first branch. On
    # the empty side only the freshly formed Y may reach a writer.
    test = seq(front, 'push r28', 'push r29', load(28, a), load(29, h), 'sbiw r28, 0x00')
    seq(test, 'breq .+2', 'rjmp .+180', load(24, count), 'cpse r24, r1', 'rjmp .+16')
    fixed(front, test)
    installed = activate(front+42, 28, 24)
    release = front+92
    seq(release, store(h, 1), store(a, 1))
    fixed(release, release+4)
    assert graph[test] == {test+2, test+4}
    existing = (test, test+2)
    fresh = (installed-8, installed-4)
    branch = test+2
    assert graph[branch] == {front+198}

    # A successor is either null or the next slot. Two BREQ edges
    # can also return zero directly from the preceding SBIW test.
    base = increment(ready+20, 24, read, 106)
    done = address(base, 24, 18)
    zero = ready+128
    seq(zero, 'ldi r25, 0x00', 'ldi r24, 0x00', 'ret')
    assert [pc for pc in paths(ready) if ops[pc][0] == 'ret'] == [zero+4]
    seq(ready, load(24, a), load(25, h), 'sbiw r24, 0x00', 'breq .+120')
    seq(done, 'sbiw r24, 0x00', 'breq .+86')
    fixed(ready, ready+10)
    fixed(base, done+2)
    assert reverse[zero+4] == {zero+2, zero-2, ready+10, done+2}
    assert reverse[zero+2] == {zero}
    for pc in through(done, zero-2):
        op, args = ops[pc]
        assert op not in ('call', 'rcall', 'ret', 'pop')
        if args and args[0] in ('r24', 'r25'):
            assert op in ('sbiw', 'cp', 'cpc', 'cpi', 'cpse')
            if op == 'sbiw':
                assert args[1] == '0x00'

    # Only the true (queued) argument may lead to retireFront.
    take = starts[name(finish)]
    edge = seq(take, 'movw r28, r24', 'ldd r24, Y+3', 'andi r24, 0x0F', 'std Y+3, r24')
    seq(edge, 'cpse r22, r1', 'rjmp .+206')
    fixed(take, edge)
    retire_call, = [pc for pc in reverse[retire] if name(pc) == name(finish)]
    dominates((edge, edge+2), retire_call)
    assert graph[edge+2] == {retire_call}

    # Exhaust all entries, including tail jumps. Preserve r14:r15
    # between the nonzero successor branch and initialization after retire.
    successor, = [pc for pc in reverse[ready] if name(pc) == name(segment)]
    fork = seq(successor+4, 'movw r14, r24', 'or r24, r25')
    seq(fork, 'brne .+14')
    fixed(successor, fork)
    next_init, = [pc for pc in reverse[init] if ops[pc-2] == ('movw', ['r24', 'r14'])]
    dominates((fork, fork+16), next_init)
    for pc in through(successor+4, next_init):
        op, args = ops[pc]
        if args and args[0] in ('r14', 'r15'):
            assert op in ('cp', 'cpc', 'push')
    assert activate(next_init-28, 24, 31) == next_init-4
    seq(next_init-4, 'sei', 'movw r24, r14')
    fixed(next_init-8, next_init)
    assert next_init-32 in reverse[finish]
    fixed(next_init-32, next_init-28)
    assert writes == seen_writes and len(writes) == 21

    assert len(reverse[front]) == 1 and name(next(iter(reverse[front]))) == '__vector_17'
    calls = set()
    for target, n in ((finish, 6), (init, 3), (retire, 5), (segment, 2), (move, 1)):
        assert len(reverse[target]) == n
        calls.update(reverse[target])
        for pc in reverse[target]:
            caller = name(pc)
            if pc in (next_init, retire_call):
                continue
            if caller == '__vector_17' or caller.startswith('long StepExecutor::performMove<(unsigned char)0>'):
                assert target == finish
                seq(pc-6, 'ldi r22, 0x00', f'ldi r24, 0x{direct & 255:02X}',
                    f'ldi r25, 0x{direct >> 8:02X}')
                fixed(pc-6, pc)
                continue
            assert caller in (name(front), name(segment), name(move))
            arg = pc
            if target == retire:
                assert caller == name(front)
            else:
                while ops[arg-2][0] == 'pop':
                    arg -= 2
                    assert ops[arg][1][0] not in ('r24', 'r25')
                arg -= 2
                seq(arg, 'movw r24, r28')
                if target == finish:
                    seq(arg-2, 'ldi r22, 0x01')
                fixed(arg-2 if target == finish else arg, pc)
            if caller == name(front):
                if target in (move, segment):
                    dominates(existing, pc)
                    stable_y(test, arg)
                else:
                    dominates(fresh, pc)
                    stable_y(installed-4, arg)
            else:
                stable_y(starts[caller], arg)

    # No second release, activation or queued retirement can intervene
    # before the worker that consumes a pointer. Calls to finishMove
    # with a true argument consume the current active slot.
    for root in (front, segment, move):
        uses = calls & paths(root)
        for pc in (uses & (reverse[retire] | reverse[finish])) | ({release} if root == front else set()):
            after = set().union(*(paths(child) for child in local[pc]))
            assert not (after & uses) - {next_init} and pc not in after
    assert len(calls) == 17
    return len(writes), len(calls)
