"""Passive ownership of activity stores nested in a finite G1 queue wait.

The firmware alone samples time and writes activity. This witness recognizes
the linked active branch of handleStartStandby in servicePrintFeatures and
keeps its real call/store evidence separate from the command's own write.
"""
from printline_layout import QUEUE_CAPACITY


def standby_layout(img, inactivity):
    def symbol(token):
        found = [(name, pc) for name, pc in img.symbols.items()
                 if pc < 0x40000 and img.sizes[name] and token in name]
        assert len(found) == 1, (token, found)
        return found[0]

    names = {}
    result = {}
    for role, token in (('owner', 'servicePrintFeatures()'), ('clock', 'millis'),
                        ('active', 'handleStartStandby(unsigned long)::{lambda()#1}'),
                        ('wait', 'PrintLine::waitForFreeLine('),
                        ('periodic', 'Commands::checkForPeriodicalActions('),
                        ('features', 'loopFeatures()')):
        names[role], result[role] = symbol(token)
    owner = result['owner']
    pcs = sorted(pc for pc in img.code if owner <= pc < owner + img.sizes[names['owner']])
    matches = []
    for i in range(7, len(pcs) - 3):
        block = [img.code[pc] for pc in pcs[i:i + 4]]
        if not all(ins[1] == 'sts' and int(ins[2][0], 0) == inactivity + offset
                   for offset, ins in enumerate(block)):
            continue
        before = [img.code[pc] for pc in pcs[i - 7:i]]
        assert [ins[1] for ins in before] == ['call', 'movw', 'movw', 'call', 'and', 'brne', 'rjmp']
        assert int(before[0][2][0], 0) == result['clock']
        assert int(before[3][2][0], 0) == result['active']
        low, high = before[1][2][0], before[2][2][0]
        assert before[1][2][1] == 'r22' and before[2][2][1] == 'r24'
        assert int(high[1:]) == int(low[1:]) + 2
        assert [ins[2][1] for ins in block] == [f'r{int(low[1:]) + j}' for j in range(4)]
        assert before[4][2] == ('r24', 'r24')
        branch = pcs[i - 2]
        assert branch + before[5][0] + int(before[5][2][-1][1:]) == pcs[i]
        assert all(a + img.code[a][0] == b for a, b in zip(pcs[i - 7:i + 3], pcs[i - 6:i + 4]))
        matches.append(dict(clockReturn=pcs[i - 6], storePcs=pcs[i:i + 4]))
    assert len(matches) == 1, matches
    return dict(result, names=names, **matches[0])


def check_activity_partition(row, layout):
    """Validate all raw writes; only a fully proved nested quartet is excluded."""
    d = row['command']
    raw = d['activityStores']
    calls = d['standbyActivityCalls']
    nested = set()
    previous_end = row['start']
    last_activity = d['startActivityMs']
    for index, context in enumerate(calls):
        parent = dict(start=row['start'], end=row['end'], depth=-1)
        for role in ('wait', 'periodic', 'features', 'owner', 'clock'):
            call = context[role]
            assert call['pc'] == layout[role], (role, call)
            assert parent['start'] < call['start'] < call['end'] < parent['end'], (role, call)
            assert call['depth'] > parent['depth'], (role, call)
            parent = call
        assert context['wait']['countAtEntry'] == QUEUE_CAPACITY
        assert context['clock']['returnPc'] == layout['clockReturn']
        assert previous_end < context['owner']['start']
        previous_end = context['owner']['end']
        stamp = context['clock']['stamp']
        assert type(stamp) is int and 0 <= stamp <= 0xffffffff
        indices = context['storeIndices']
        assert len(indices) == 4 and indices == list(range(indices[0], indices[0] + 4))
        assert all(0 <= i < len(raw) and i not in nested for i in indices)
        nested.update(indices)
        previous_cycle = context['clock']['end']
        for offset, raw_index in enumerate(indices):
            store = raw[raw_index]
            assert store['owner'] == 'standby' and store['standbyCall'] == index
            assert store['pc'] == layout['storePcs'][offset] and store['offset'] == offset
            assert store['value'] == ((stamp >> (8 * offset)) & 255)
            assert 0 < store['queueCount'] == store['memoryQueueCount'] <= QUEUE_CAPACITY
            assert previous_cycle < store['cycle'] < context['owner']['end']
            previous_cycle = store['cycle']
        last_activity = stamp
    direct = [store for i, store in enumerate(raw) if i not in nested]
    assert all(store['owner'] == 'command' and store['pc'] not in layout['storePcs'] for store in direct)
    if direct:
        assert [store['offset'] for store in direct] == [0, 1, 2, 3]
        cycles = [store['cycle'] for store in direct]
        assert cycles == sorted(set(cycles))
        assert row['start'] < cycles[0] <= cycles[-1] < row['end']
        assert all(context['wait']['end'] < cycles[0] for context in calls)
        last_activity = sum(store['value'] << (8 * i) for i, store in enumerate(direct))
    assert d['lastActivityMs'] == last_activity, (d['lastActivityMs'], last_activity)
    return direct, last_activity


class G1ActivityWitness:
    def __init__(self, commands):
        self.commands = commands
        self.fg = commands.fg
        self.layout = standby_layout(commands.c.img, commands.inactivity)
        self.pending = {}
        for role in ('owner', 'clock'):
            pc = self.layout[role]
            self.fg.calls.setdefault(pc, dict(name=self.layout['names'][role], completed=[]))

    def executing(self):
        return next((r for r in reversed(self.fg.active)
                     if r.get('command', {}).get('kind') == 'execute'), None)

    def enter(self, row):
        command = self.executing()
        if command is None:
            return
        pc = row['function']
        if row is command:
            self.pending[id(command)] = []
            command['command']['standbyActivityCalls'] = []
        elif pc == self.layout['wait']:
            row['queueCountAtEntry'] = self.fg.planner.count
            assert row['queueCountAtEntry'] == self.commands.c.get(self.fg.planner.queue + 4)
        elif pc == self.layout['owner']:
            chain = {}
            position = self.fg.active.index(command)
            for role in ('wait', 'periodic', 'features', 'owner'):
                found = [(i, r) for i, r in enumerate(self.fg.active)
                         if i > position and r['function'] == self.layout[role]]
                assert len(found) == 1, (role, found)
                position, chain[role] = found[0]
            assert chain['owner'] is row and chain['wait']['queueCountAtEntry'] == QUEUE_CAPACITY
            contexts = self.pending[id(command)]
            context = dict(chain=chain, index=len(contexts), storeIndices=[], command=command)
            contexts.append(context)
            row['_standbyContext'] = context
        elif pc == self.layout['clock'] and row['returnPc'] == self.layout['clockReturn']:
            owner = self.fg.active[-2]
            assert owner['function'] == self.layout['owner'] and '_standbyContext' in owner
            context = owner['_standbyContext']
            assert 'clock' not in context['chain']
            context['chain']['clock'] = row
            row['_standbyClock'] = context

    def returned(self, row):
        if '_standbyClock' in row:
            context = row.pop('_standbyClock')
            assert context['chain']['clock'] is row
            row['stamp'] = int.from_bytes(self.commands.c.r[22:26], 'little')
        if '_standbyContext' in row:
            context = row.pop('_standbyContext')
            assert len(context['storeIndices']) == 4 and 'clock' in context['chain']

    def store(self, addr, value):
        command = self.executing()
        if command is None or not self.commands.inactivity <= addr < self.commands.inactivity + 4:
            return
        raw = command['command']['activityStores']
        store = raw[-1]
        assert store == dict(cycle=self.commands.clock.now(), offset=addr-self.commands.inactivity, value=value)
        pc = self.commands.clock.instruction_pc
        store.update(pc=pc, owner='command')
        active = self.fg.active[self.fg.active.index(command) + 1:]
        if pc not in self.layout['storePcs']:
            assert not any(r['function'] in (self.layout['wait'], self.layout['periodic'],
                                           self.layout['features'], self.layout['owner']) for r in active), store
            return
        owner, = [r for r in active if r['function'] == self.layout['owner']]
        context = owner['_standbyContext']
        assert context['command'] is command and 'stamp' in context['chain']['clock']
        count = self.fg.planner.count
        memory_count = self.commands.c.get(self.fg.planner.queue + 4)
        assert 0 < count == memory_count <= QUEUE_CAPACITY
        offset = len(context['storeIndices'])
        assert offset < 4 and store['offset'] == offset and pc == self.layout['storePcs'][offset]
        assert value == ((context['chain']['clock']['stamp'] >> (8 * offset)) & 255)
        store.update(owner='standby', standbyCall=context['index'],
                     queueCount=count, memoryQueueCount=memory_count)
        context['storeIndices'].append(len(raw) - 1)

    def finish(self, row):
        calls = row['command']['standbyActivityCalls']
        for context in self.pending.pop(id(row)):
            item = dict(storeIndices=context['storeIndices'])
            for role, source in context['chain'].items():
                item[role] = {key: source[key] for key in ('start', 'end', 'returnPc', 'depth')}
                item[role]['pc'] = self.layout[role]
            item['wait']['countAtEntry'] = context['chain']['wait']['queueCountAtEntry']
            item['clock']['stamp'] = context['chain']['clock']['stamp']
            calls.append(item)
        direct, final_activity = check_activity_partition(row, self.layout)
        row['command']['commandActivityStores'] = direct
        return direct, final_activity
