"""Read the published A inputs and combine their measured limits with next_ack.

Supply research/task0032-ports at A_REV. No raw trace replay.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from parallel.d import next_ack as ack, v2_cut

A_REV = 'fd2a440b35046fb747cb38e318a848c4638519a1'
PINS = {
    'parallel/a/grant_prefix.py':'f3ae0bb368d08491caf820689043c95fb2e4dffd3077f29fa8ae2dfc55cd2d6c',
    'parallel/a/reloc_grant.md':'da3fc6f92d42333b9bec27980ba7edc00f9b8a0208e58e6bb93ee867625e6acb',
    'joint_start.py':'62e749a896fd553afe502a267d3a09a636a48d23f1ec7b76bc1a7bd1299dbf87',
    'joint/solo_host_avr.py':'558e8f50f3aac0f7860b0594f5c93423e8076251fae4f74b02707a759ba89d10',
    'joint/solo_host_frames.py':'3a85edca62daed77e56140a2a21e14e7e560b3aed91b554ea244165e6b9e048e',
    'joint/solo_focus.py':'6e8c162d235e5bc7f6e789ef25e3efc617791246b23f57e561c00706889091e3',
}
for path in ('solo_endpoint_binary.py','solo_endpoint_pause.py','joint/solo_credit.py',
             'parallel/a/reloc_v2.md','parallel/a/reloc_v2_check.py'):
    PINS[path] = v2_cut.FILES[path]


def aligned():
    entry, hot, bed, head = 156066079, 156077443, 156087409, 156102107
    ends = [entry+39+i*ack.FRAME for i in range(4)]
    assert ends[-1] == entry+1959 < entry+6704 < hot < bed < head
    # grant_prefix.after checks N64 begins at least seven frames after
    # this head, and exactly one frame after LF59. Do not assign this
    # head to a particular response or infer a longer ACK transmission.
    start = head+7*ack.FRAME
    first = start+ack.FRAME
    return dict(lastN63=ends[-1], startN64AtLeast=start, firstN64AtLeast=first,
                fromLast=first-ends[-1], fromHot=first-hot, fromBed=first-bed)


def full_window(retirement_offset):
    """Minimum lead to N+6's first end given s minus first free slot."""
    if type(retirement_offset) is not int:
        raise ValueError('integer cycles required')
    return 70476+ack.FRAME-retirement_offset


def current_lf(old, read_age, pauses=0):
    """Apply the independent age test only when the current TX writes LF."""
    if type(read_age) is not int or read_age < 0:
        raise ValueError('invalid upper limit')
    cap = ack.age_limit(old, ack.first_end(42), 84, 82-33, pauses)
    return cap+1-read_age


def verify(root):
    for name,pin in PINS.items():
        if sha256((root/name).read_bytes()).hexdigest() != pin:
            raise ValueError('unexpected A input '+name)
    assert v2_cut.MAX_READ == 898
    margins = [current_lf(m,v2_cut.MAX_READ) for m in (1,2)]
    # The origin for N+6 is packet N's first subsequent free slot.
    # This minimum concerns the 68 calls inside full windows only.
    slack = full_window(0)-4084
    return dict(revision=A_REV, v1=aligned(), v2=dict(fullCalls=68,
                readyFive=43, firstEndAtLeast=full_window(0), slack=slack,
                lastOffset=slack-1, ageMargin=margins),
                traceReplay=False, releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True))
