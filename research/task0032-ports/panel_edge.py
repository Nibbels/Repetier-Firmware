"""Linked X44 PWM key block. Input: corrected Arduino ZIP.

Enter after the conditional key branch, exit before the epilogue.
Use normal panel mode and separate jog transitions without live direct
motion. No claim about interrupt admission, wire timing or debounce in
the foreground. GPIO masks describe samples, not simultaneous edges.
"""
from pathlib import Path
import sys

from cold_boot import Done, boot_cpu
from startup_serial import candidate_image


# In firmware priority order. PG5 PB7 PL7 PB5 PH0 PJ2 PJ4 PJ5 PJ6 PH7 PH2.
PINS = (
    (0x32, 5), (0x23, 7), (0x109, 7), (0x23, 5), (0x100, 0),
    (0x103, 2), (0x103, 4), (0x103, 5), (0x103, 6), (0x100, 7), (0x100, 2),
)
ACTIONS = (1001, 1, 2, 1000, 1129, 514, 515, 517, 516, 1519, 1518)
NONE, LEAVING, WAIT, READY, PRESS, HOLD = range(6)
ENTRY, EXIT = 0x28C4C, 0x28D3C
JOG, KEY, START = 0xC10, 0xC27, 0xC29
NOW = 9


def priority(mask, active):
    if active and not mask >> 7 and mask.bit_count() > 1:
        return 10000
    return ACTIONS[mask.bit_length() - 1] if mask else 0


class Keys(boot_cpu()):
    def boundary(self, pc):
        if pc == EXIT:
            raise Done()
        assert pc != 0x28D36  # never stop a live direct move in this fixture
        return False

    def execute(self, mask, previous, state=NONE, age=20, pending=0):
        self.sreg = 0x35
        for bit, (pin, shift) in enumerate(PINS):
            self.mem[pin] |= 1 << shift
            if mask & (1 << bit):
                self.mem[pin] &= ~(1 << shift)
        self.put(JOG, state)
        self.put(JOG + 2, pending, 2)
        self.put(KEY, previous, 2)
        started = (NOW - age) & 0xFFFFFFFF
        self.put(START, started, 4)
        self.put(0x4A9, NOW, 4)
        try:
            self.run(ENTRY, 512)
        except Done:
            pass
        assert self.pc == EXIT and self.sreg == 0x35 and not self.return_stack
        action = priority(mask, state >= WAIT)
        edge = previous != action
        assert self.get(KEY, 2) == action
        assert self.get(START, 4) == (NOW if edge else started)
        assert self.get(JOG + 1) == int(state == HOLD and edge)
        want, tap = state, pending
        if edge:
            if state == LEAVING and not action:
                want = NONE
            if state >= WAIT:
                if not action:
                    want = READY
                    if state == PRESS and not pending and 10 < age < 250:
                        tap = previous
                elif state == READY and not previous:
                    want = PRESS
                else:
                    want, tap = WAIT, 0
        assert self.get(JOG) == want and self.get(JOG + 2, 2) == tap
        return self.cy


def check(img):
    assert img.addr("uid") == 0xBCE and img.sizes["uid"] == 149
    assert img.code[ENTRY][1] == "in" and img.code[EXIT - 2][1] == "out"
    assert img.code[0x28CF4][3].endswith("<millis>")
    assert img.code[0x23686][2][1] == "0x04A9"
    hist = {}
    for previous in (0, *ACTIONS):
        for mask in range(2048):
            action = priority(mask, False)
            kind = ("same" if action == previous else
                    "change" if previous and action else "release" if previous else "press")
            count = min(2, mask.bit_count())
            cost = Keys(img).execute(mask, previous)
            hist.setdefault((kind, count), []).append(cost)
    # Entries are (sample count, min, max). Count 2 means two or more
    # low contacts. The optional block costs one less clock measured as
    # a delta from the earlier SBRS/RJMP no-scan branch.
    assert {k: (len(v), min(v), max(v)) for k, v in hist.items()} == {
        ("same", 0): (1, 70, 70),
        ("same", 1): (11, 71, 73),
        ("same", 2): (2036, 72, 93),
        ("release", 0): (11, 114, 114),
        ("press", 1): (11, 115, 117),
        ("press", 2): (2036, 116, 137),
        ("change", 1): (110, 115, 117),
        ("change", 2): (20360, 116, 137),
    }
    for k, v in sorted(hist.items()):
        print("PANEL_EDGE", k, len(v), min(v), max(v), flush=True)
    samples = ((READY, 0, 70, 155), (LEAVING, 1, 72, 136), (WAIT, 1, 72, 158),
               (PRESS, 1, 72, 163), (HOLD, 1, 72, 181))
    for state, previous, low, high in samples:
        times = [Keys(img).execute(mask, previous, state) for mask in range(2048)]
        assert (min(times), max(times)) == (low, high)
        print("PANEL_JOG", state, min(times), max(times), flush=True)
    for age in (0, 1, 9, 10, 11, 249, 250, 251, 0xFFFFFFFF):
        for pending in (0, 514):
            Keys(img).execute(0, 1, PRESS, age, pending)
    print("PANEL_EDGE 34834 cases PASS releaseProof=False", flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply the corrected Arduino ZIP with assertions enabled")
    check(candidate_image(Path(sys.argv[1])))
