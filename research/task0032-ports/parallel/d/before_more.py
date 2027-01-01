"""X44 #3000 V1. Read the verified JSON line of parallel.d.before on stdin."""
from hashlib import sha256
import json
from pathlib import Path
import sys

BEFORE = 'cf82a9fc8fadcc52914e1dc72a0d18f7e72565f1a5b883c3fe2309d0271f0ef0'
DOCS = {
    'solo_focus_admit.md': 'b0b4aa8ea989c521b29202f895993362282d5f399e8a67757d456c42b02c9cfd',
    'solo_focus_check.py': '7266c5326d4d9653a2fc9c9d5ab42c575c1e87c21ce69c78607dbdde0f768749',
    'solo_window_check.py': 'c8efdea6b4aecb0aec189542c0101a5af64762fb094fe65b02f00fb0142cf9c6',
    'solo_window.md': '869ae7b484e64b63bd2d95b651897f864d2df9f9425456ce96a5d91d9a1bfa08',
    'solo_restart_idle.md': 'ae9e84571ae64b25474e698b6dd322d611d396aab3f4453ed7c40d921f55cbdc',
}
FRAME, READ, ISR = 640, 33, 82


def prefix():
    """Old read times relative to the original queue-empty instant."""
    joint = Path(__file__).resolve().parents[2]/'joint'
    for name,pin in DOCS.items():
        assert sha256((joint/name).read_bytes()).hexdigest() == pin
    # A common N57 read, pause or aligned. Subtract first completion offset.
    stop = {124379000+delay+FRAME-offset for delay,offset in
            ((32000000,10353919), (31658019,10011938))}
    assert stop == {146025721}
    # In ack/gap, the full 'wait\r\n' follows ok 53 or ok 47. A conservative
    # bound also allows all of the observed RX delay after the old ok.
    waits = len(b'wait\r\n')*FRAME
    return dict(n57=124239670-stop.pop(), ack=752-waits, gap=747-waits)


def changed(x, latest, frame=FRAME, price=ISR):
    """If the first different selection must be no later than latest."""
    if latest < x or price < READ or x+frame <= latest+price:
        raise ValueError('No positive guaranteed gap with these bounds')
    return dict(selected=latest, read=latest+READ, age=latest+READ-x,
                reti=latest+price, gap=x+frame-(latest+price))


def check(raw):
    if not __debug__ or sha256(raw).hexdigest() != BEFORE:
        raise ValueError('Need assertions and the unmodified before result')
    data = json.loads(raw)
    bounds,own = data['bounds'],data['own']
    old = prefix()
    x = bounds['firstCompletion']
    assert max(old.values()) < bounds['firstStart'] == x-FRAME
    # Tie at A selection is resolved in favour of A. A UART interrupt
    # selected AT the retirement CLI in the unchanged prefix can move it.
    pulse = changed(x, bounds['lastOriginalFlag']-1)
    queue = changed(x, -own['to_zero'])
    assert queue['reti'] < pulse['reti'] < bounds['earliestSite']
    assert x+FRAME > bounds['lastOriginalFlag']+231
    return dict(oldReadsBy=old, ifQueueTimeChanges=queue, ifPulseTimeChanges=pulse,
                rx2From=x+FRAME, conditional=True, replayed=False, releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(sys.stdin.buffer.read()), sort_keys=True))
