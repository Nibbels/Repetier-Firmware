"""Finite ATmega2560 USART transmit-buffer/shift-register chronology.

DS40002211A 22.6.1/3/5 and 22.10.1/2 define the separate buffer,
level UDRE and sticky TXC. The idle buffer-to-shifter transfer at the
next declared 64-clock bit edge is an explicit diagnostic hypothesis,
not an established silicon pipeline bound. MMIO/event ties reject.
Only UDR writes supply bytes; this owner never changes firmware RAM.
"""


class UsartTx:
    def __init__(self, *, bit_phase=0, initial_txc=False):
        assert type(bit_phase) is int and 0 <= bit_phase < 64
        assert type(initial_txc) is bool
        self.bit_phase = bit_phase
        self.initial_txc = self.txc = initial_txc
        self.buffer = self.shift = None
        self.load_due = None
        self.last_cycle = 0
        self.last_event = None
        self.accepted = []
        self.started = []
        self.completed = []
        self.clears = []

    @property
    def udre(self):
        return self.buffer is None

    @property
    def unfinished(self):
        return self.buffer is not None or self.shift is not None

    @property
    def next_event(self):
        return self.shift['complete'] if self.shift is not None else self.load_due

    def load(self, cycle):
        assert self.shift is None and self.buffer is not None
        self.shift = dict(self.buffer, start=cycle, complete=cycle + 640)
        self.buffer = None
        self.load_due = None
        self.started.append(dict(self.shift))

    def advance(self, cycle):
        assert type(cycle) is int and cycle >= self.last_cycle
        while self.next_event is not None and self.next_event <= cycle:
            at = self.next_event
            if self.shift is not None:
                self.completed.append(dict(self.shift))
                self.shift = None
                if self.buffer is None:
                    self.txc = True
                else:
                    self.load(at)
            else:
                self.load(at)
            self.last_event = at
        self.last_cycle = cycle

    def access(self, cycle, end):
        """Reject unknown CPU/peripheral ordering at either MMIO endpoint."""
        assert cycle <= end
        self.advance(cycle)
        assert self.last_event != cycle, 'TX event overlaps MMIO'
        assert self.next_event is None or self.next_event > end, 'TX event overlaps MMIO'

    def flags(self, cycle, end=None):
        self.access(cycle, cycle if end is None else end)
        return (0x20 if self.udre else 0) | (0x40 if self.txc else 0)

    def write(self, cycle, value):
        self.access(cycle, cycle)
        assert type(value) is int and 0 <= value <= 255
        # Silicon ignores writes with UDRE=0. Such a software violation is
        # outside this strict loss-free path; never silently drop its byte.
        assert self.udre, 'UDR write while transmit buffer full'
        self.buffer = dict(id=len(self.accepted), value=value, accepted=cycle)
        self.accepted.append(dict(self.buffer))
        if self.shift is None:
            self.load_due = ((cycle - self.bit_phase) // 64 + 1) * 64 + self.bit_phase
            assert cycle < self.load_due <= cycle + 64
        # A normal UDR write does not clear an already set TXC.

    def clear_txc(self, cycle):
        self.access(cycle, cycle)
        self.txc = False
        self.clears.append(cycle)

    def report(self):
        assert not self.unfinished and self.load_due is None
        ids = list(range(len(self.accepted)))
        assert [r['id'] for r in self.started] == [r['id'] for r in self.completed] == ids
        assert [r['value'] for r in self.accepted] == [r['value'] for r in self.completed]
        assert all(r['complete'] - r['start'] == 640 for r in self.completed)
        assert all(a['complete'] <= b['start'] for a, b in zip(self.completed, self.completed[1:]))
        return dict(bitPeriodCycles=64, frameCycles=640, bitPhase=self.bit_phase,
            idleLoadOrder='strictly next declared bit edge after UDR store; diagnostic hypothesis',
            mmioEventTies='rejected', initialTxc=self.initial_txc, finalTxc=self.txc,
            udrWrites=self.accepted, startedFrames=self.started, completedFrames=self.completed,
            txcClears=self.clears, wireBytes=[r['value'] for r in self.completed],
            releaseProof=False)
