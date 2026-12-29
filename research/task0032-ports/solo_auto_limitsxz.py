"""X44 #2997 and #1433, controller fields and bounded thermal reports.

Pass Arduino then Native. Check both original archives, retaining the
prior ABI, stack, lifetime and private-object ownership assumptions.
This check concerns byte addresses only.
"""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_auto_motionxz as prior
import solo_auto_finalxz as baseline
import solo_qual_report as report
from solo_auto_motionxz import (irq, mem, previous, region, sources, st, straight,
                                text, thermal, word, writers)


CONTROLLERS = [(0x2a1, 0x2be, 65), (0x358, 0x358, 65)]
# Frame owner, last SP write, end and byte budget. All report
# arguments use the first 65 bytes of their owning frame.
FRAMES = (
    (0x6870, 0x6884, 0x68cc, 65),
    (0xf282, 0xf298, 0xf3c4, 65),
    (0xf4ac, 0xf4dc, 0x1037c, 71),
    (0x17a88, 0x17ab0, 0x18e74, 78),
    (0x27430, 0x27458, 0x27732, 65),
    (0x2b740, 0x2b774, 0x2c7cc, 139),
    (0x3b5ac, 0x3b5c2, 0x3b624, 65),
)
# All forwarding helpers reachable backwards from ReportLine::character.
HELPERS = {0x67f2: 21, 0x6810: 10, 0x6830: 64, 0x68cc: 3, 0x3394a: 4, 0x2aa76: 1,
           0x2aca6: 3, 0x2ace6: 4, 0x2adf8: 1, 0x356b0: 3, 0x35770: 6}
BODIES = (
    (0x67f2, 0x6810, "37e654af97ce4bde6a73eb2eca634a34712ea66925e852ce626cfbfb7ae8e05e"),
    (0x6810, 0x6830, "5cf38e2dee3f6c772c55025fa785840398d8614f7449bb837e2bbd4519b7b630"),
    (0x6830, 0x6870, "1d2ae6f6b8210e0fb8876ef97b08e44172687a95ca369bb6cf89c3e03f652c89"),
    (0x6870, 0x68cc, "4b17dad290ef403602f490739cc73ce27e919d599fe4db76ebd1a2ad4708e7b8"),
    (0x68cc, 0x6950, "7b80cf1136e2b24c49703600631771c61464fa428ae9272d01290a65201de7d8"),
    (0x8d6c, 0x8f80, "65ce896e7c7616aa4d564e029abe2cd163cfe0b5d7348c2d0ba0f16cd978faea"),
    (0xaa58, 0xaa74, "2d7c58f3dd3dcfed2e05d5c9bfdf1634dba631ee083d610771bf5bb73b0e0593"),
    (0xaa74, 0xaaae, "e9c2ff3e10e8c52c7a4c5143dc8bb1d642c5fbe0cd416e576615d540c9f18c5a"),
    (0xf282, 0xf3c4, "bb06f25b408ee8c9b3db70c15e292078baaab1499037578eae2dc14324983cbf"),
    (0xf4ac, 0x1037c, "10fd91a67cda94af2cc4b4dcec3b4bf380292949e49fbd198dd1274c404cfc43"),
    (0x13c28, 0x148f2, "350e740d62cb769c5a68a949973aaf3a58497bfb5450ed9ad7f1d2feeaa94c30"),
    (0x17a88, 0x18e74, "ebaf868fdcdf4dfc0ce74ac065f0468e5699938789f67f8f4c9913c099661e9d"),
    (0x27430, 0x27732, "2a4d8a64b65e6811514d7af00578bb6514cb75c409a1c4a1ef2c25a01248b169"),
    (0x2aa76, 0x2aa9e, "624780b507786543356d62d765872936e688ee5bdfcfaeb5c7618e4deffc8248"),
    (0x2aca6, 0x2ace6, "8c0cee9efab032a849973bf9b4a4555d32c769cf6dc7bac7b75af415fa85a550"),
    (0x2ace6, 0x2adf8, "75e182e7a345a1d31b65144bceddafda974d14bf0fc581477b1c79832660939b"),
    (0x2aff0, 0x2b066, "a82af291e2a8e5fbf2d8c9851e2ff41ab57252579832898bc7c785b146c0de59"),
    (0x2b168, 0x2b314, "1d29bbe14612e089d79de11ce446b14ff668a3a274a690457fe0b1a234716638"),
    (0x2b5a0, 0x2b740, "c83c690b4290f8f020628db4cc228652e2c25f5af380b2e368f991b7c31ccbed"),
    (0x2b740, 0x2c7cc, "78d1f853d8f0a7edac489633ebfe34d40b27ae752cb2a63f4b0663d1da90a031"),
    (0x3394a, 0x3396a, "855536fce4fd1b065450299cf8b72a806a18a9a1a60abfd6a63018fd1072fd87"),
    (0x356b0, 0x35770, "92d8057d224702e2296db9b0a189a478d1635ba34a01a6279d29d2fdc0225633"),
    (0x35770, 0x357dc, "420021383510724be9f27931893e2def1a07bb911f4495382e259ef8911dc3c6"),
    (0x3b5ac, 0x3b624, "a636d8c87ef5d3f3802d12f6025af3de216c6ab0ce4b7785f21dd6f050f945dd"),
)
RECORD = "df71a514a4c202c2b40a201da791858e5f52bd852441a893f556bb01ddff4372"


def record(code, graph):
    # The record formatter dispatches through the AVR jump table.
    # Accept only these eleven veneers as extra entry edges.
    tables, edges, rev, _ = graph
    # Only the eleven encoded JMP addresses differ between the two
    # linkers. Decode each word and check the actual JMP separately.
    assert sha256(code[0x2adf8:0x2ae32]+code[0x2ae48:0x2aff0]).hexdigest() == RECORD
    veneers = tuple(2*word(code, p) for p in range(0x2ae32, 0x2ae48, 2))
    assert len(set(veneers)) == 11
    targets = (0x2ae9c, 0x2aec0, 0x2aeee, 0x2af08, 0x2af22, 0x2af3c,
               0x2af5a, 0x2af78, 0x2af96, 0x2afb4, 0x2afd2)
    assert tuple(tables[0x2ae2e]) == veneers and edges[0x2ae2e] == set(veneers)
    for stub, dest in zip(veneers, targets, strict=True):
        assert word(code, stub) == 0x940d and 0x20000+2*word(code, stub+2) == dest
        assert rev[stub] == {0x2ae2e} and edges[stub] == {dest}
        assert rev[dest] & set(veneers) == {stub}
    body = set(range(0x2adf8, 0x2aff0, 2)) | set(veneers)
    assert all(rev[p] <= body for p in (body & edges.keys()) - {0x2adf8})


def character(code, graph, out):
    _, edges, rev, calls = graph
    # Propagate the r25:r24 argument back to its frame. For each
    # owner, track Y including temporary rotations of large frames.
    frames = {}
    for owner, save, end, size in FRAMES:
        assert report.budget(code, rev, save) == size >= 65
        y, _ = thermal.offsets(code, graph, save+2, end)
        assert not frames.keys() & y.keys()
        frames.update({p: (owner, off) for p, off in y.items()})

    reached = set()

    def roots(root, path):
        assert root not in path and len(rev[root]) == HELPERS[root]
        reached.add(root)
        owners = set()
        for pc in rev[root]:
            assert calls.get(pc) == root or edges[pc] == {root}
            for p, reg, entry in sources(code, graph, pc, 24):
                assert reg == 24
                if entry:
                    owners.update(roots(p, path | {root}))
                else:
                    # Only a normal CALL may lend the current frame.
                    assert calls[pc] == root and p == pc-2 and rev[pc] == {p}
                    straight(code, rev, p-2, "ce010196")
                    owner, off = frames[p-2]
                    assert off == 0
                    owners.add(owner)
        assert owners
        return owners

    owners = roots(0x67f2, set())
    assert reached == HELPERS.keys() and owners == {owner for owner, *_ in FRAMES}
    # A corrupt length would also take the early return. The indexed
    # store uses the original byte, only if unsigned <63. Length and
    # status are separate bytes at Y+64 and Y+65.
    straight(code, rev, 0x67f2, "fc0187ad8f3320f0e05cff4f10820895")
    assert rev[0x6802] == {0x67f8} and edges[0x67f8] == {0x67fa, 0x6802}
    straight(code, rev, 0x6802, "91e0980f97afe80ff11d60830895")
    out.add(0x680c, [(-root, 1, 63) for root in owners], range(63))


def evidence(code, graph, uses, out):
    _, edges, rev, calls = graph
    # Three direct calls use the 33-byte scratch record at Y+66.
    # The remaining call forwards one of two records in the ledger.
    direct = {0x2c59a, 0x2c5e8, 0x2c6b6}
    thermal.incoming(graph, 0x2ace6, direct | {0x2aedc})
    thermal.incoming(graph, 0x2adf8, {0x2c416})
    y, _ = thermal.offsets(code, graph, 0x2b776, 0x2c7cc)
    assert y[0x2c52e] == 0 and 66+33-1 <= thermal.BUDGET[thermal.MANAGE]
    straight(code, rev, 0x2c52e, "7e0142e4e40ef11c81e2d701")
    mem.direct.zero(code, graph, 0x2c534)
    for p in direct:
        assert sources(code, graph, p, 22) == {(0x2c534, 14, False)}
    assert sources(code, graph, 0x2aedc, 22) == {(0x2adf8, 22, True)}
    assert sources(code, graph, 0x2c416, 22) == {(0x2c410, 22, False), (0x2c44a, 22, False)}
    straight(code, rev, 0x2c40e, "6ee978e0")
    straight(code, rev, 0x2c448, "61ec78e0")
    straight(code, rev, 0x2acfa, "fb01878d90a1")
    for p, q in ((0x2acfc, 31), (0x2acfe, 32)):
        assert uses[p] == {(0x2ace6, (-12, 0), q)}
    out.add(0x2acfc, [(-thermal.MANAGE, 66, 33), (0x89e, 0x89e, 33), (0x89e, 0x8c1, 33)], count=2)



def channels(code, graph, objects, interrupts, uses, data, out):
    _, edges, rev, calls = graph
    # Recheck the two controller IDs, table, bounded management
    # cursor, tuner argument and current+29 origins in both paths.
    assert len(data) == 0x2a8
    watched = {0x2be, 0x358, 0x4a4, 0x4a5, 0x4a6, 0x4a7, 0x89a, 0x89b}
    assert writers(code, graph, interrupts, watched) == {0x35e86, 0x35e8a}
    thermal.controllers(code, graph, data, interrupts, thermal.Targets(code, objects))
    straight(code, rev, 0x35e82, "81ea92e090939b0880939a08")
    # changeSetting creates a 16-bit boolean, then indexes the pointer
    # table by twice that value. Both arms meet before the shift.
    straight(code, rev, 0x141c2, "81e090e0ace3ca16a4e0da0611f0")
    straight(code, rev, 0x141d0, "90e080e0")
    assert rev[0x141d0] == {0x141ce} and rev[0x141d4] == {0x141ce, 0x141d2}
    straight(code, rev, 0x141d4, "880f991ffc01ec55fb4f00811181")
    straight(code, rev, 0x141f8, "c8010e943a55")

    # Work backwards over r25:r24 ('this') or r23:r22 (explicit
    # controller reference), including forwarded calls and tail JMP.
    checked = {(thermal.TUNE, 24)}
    origins = {(0x141e0, 16), (0x27bb6, 16), (0x3735a, 2), (0x2b7e2, 16)}
    expected = {(0xaa58, 24): 8, (0xaa74, 24): 12, (0x2b168, 24): 5,
                (0x2b5a0, 22): 4, (thermal.SAMPLE, 24): 4}

    def resolve(root, arg, path):
        key = root, arg
        assert key not in path
        if key in checked:
            return
        assert len(rev[root]) == expected[key]
        for pc in rev[root]:
            assert calls.get(pc) == root or edges[pc] == {root}
            for p, reg, entry in sources(code, graph, pc, arg):
                if entry:
                    resolve(p, reg, path | {key})
                elif (p, reg) not in origins:
                    assert reg == 24 and rev[p] == {p-2}
                    assert code[p-2:p+2].hex() in ("8eeb92e0", "88e593e0")
        checked.add(key)

    resolve(0xaa58, 24, set())
    assert checked == expected.keys() | {(thermal.TUNE, 24)}
    straight(code, rev, 0xaa58, "fc01828193812081")
    straight(code, rev, 0xaa74, "fc012081213049f082819381")
    for root, reads in ((0xaa58, ((0xaa5a, 2), (0xaa5c, 3), (0xaa5e, 0))),
                        (0xaa74, ((0xaa76, 0), (0xaa7c, 2), (0xaa7e, 3)))):
        for pc, offset in reads:
            assert uses[pc] == {(root, (-13, 0), offset)}
    out.add(0xaa5a, CONTROLLERS, count=3)
    out.add(0xaa76, CONTROLLERS)
    # Channel 1 takes the 0xaa8e branch, skipping the two loads.
    assert rev[0xaa7c] == {0xaa7a} and edges[0xaa7a] == {0xaa7c, 0xaa8e}
    out.add(0xaa7c, CONTROLLERS[:1], count=2)

    # The clear path tests the index before computing 0x4a4+2*i.
    straight(code, rev, 0x2b022, "e0912902e23068f4f0e0ee0fff1fec55fb4f80819181")
    out.add(0x2b034, thermal.array(0x4a4, 2), count=2)
    # Requested duty is addressed through the controller ID.
    assert sources(code, graph, 0x2b632, 16) == {(0x2b5a0, 22, True)}
    straight(code, rev, 0x2b632, "f80182859385a485b5858d879e87af87b88be081f0e0e451f84f8081")
    assert sources(code, graph, 0x8e12, 16) == {(0x8dd0, 16, False)}
    straight(code, rev, 0x8e12, "d8015d96ec91f0e0e451f84f6081")
    straight(code, rev, 0x8e98, "e0915803f0e0e451f84f6081")
    duty = thermal.array(0x7ec, 1)
    out.add(0x2b64c, duty)
    out.add(0x8e1e, duty[:1])
    out.add(0x8ea2, duty[1:])


def verify(code, graph, objects, interrupts, remaining, uses, data):
    for body in BODIES:
        text.block(code, graph, *body)
    out = previous.Targets(code, objects)
    record(code, graph)
    character(code, graph, out)
    evidence(code, graph, uses, out)
    channels(code, graph, objects, interrupts, uses, data, out)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (1, 13)
    return out.rows



def controls(code, graph, objects, interrupts, remaining, uses, data):
    def reject(c=code, obj=objects, cfg=graph, init=data):
        try:
            verify(c, cfg, obj, interrupts, remaining, uses, init)
        except AssertionError:
            return
        raise AssertionError("mutation accepted")

    # Widen lengths and indices, shift pointers and change the
    # forwarded evidence argument or the fixed controller.
    changes = ((0x67f6, 0x3480), (0x6808, 0x0fe9), (0x18670, 0x9602),
               (0x2ae32, word(code, 0x2ae34)), (graph[0][0x2ae2e][0]+2, 0x5760),
               (0x2acfa, 0x01fa), (0x2c530, 0xe443), (0x2c448, 0xec62),
               (0xaa7a, 0xf449), (0x141c2, 0xe082), (0xab16, 0xeb8f),
               (0x2b026, 0x30e3), (0x8e14, 0x965e), (0x2b648, 0x51e5))
    for p, op in changes:
        assert word(code, p) != op
        altered = bytearray(code)
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    for end in (0x8c1+32, 0x358+3, 0x7ed, 0x4a7):
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    for index in (0xbe, 0x158, 0x2a4):
        altered = bytearray(data)
        altered[index] ^= 1
        reject(init=altered)
    tables, edges, rev, calls = graph
    for target, bypass in ((0x6802, 0x67f4), (0x2aec0, tables[0x2ae2e][0]),
                           (0x2b02a, 0x2b026), (0xaa58, 0xaa94)):
        changed = rev.copy()
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    return len(changes)+11



def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = mem.axis.allocation(path)
        graph, _ = st.local.check(code)
        remaining = mem.previous(code, graph, objects)
        commands, _, interrupts = mem.verify(code, graph, objects, remaining)
        remaining -= commands.keys()
        remaining -= previous.outputs.verify(code, graph, objects, remaining).keys()
        remaining -= thermal.verify(code, graph, objects, thermal.initial(path), interrupts, remaining).keys()
        assert mem.counts(code, remaining) == (106, 857)
        uses, _ = st.collect(code, graph)
        remaining -= previous.verify(code, graph, objects, interrupts, remaining, uses).keys()
        assert mem.counts(code, remaining) == (88, 599)
        remaining -= baseline.rest.verify(code, graph, objects, interrupts, remaining, uses).keys()
        assert mem.counts(code, remaining) == (63, 330)
        args = code, graph, objects, interrupts, remaining, uses
        remaining -= baseline.verify(*args).keys()
        assert mem.counts(code, remaining) == (30, 247)
        data = thermal.initial(path)
        remaining -= prior.verify(*args, data).keys()
        assert mem.counts(code, remaining) == (30, 186)
        rows = verify(*args, data)
        tests = controls(*args, data)
        left = remaining-rows.keys()
        assert mem.counts(code, left) == (29, 173)
        results.append((rows, left))
        print("X44_LIMITSXZ", path.name, mem.counts(code, rows), "controls", tests,
              "remaining", mem.counts(code, left), flush=True)
    assert results[0] == results[1]
    print("X44_LIMITSXZ_BOTH writes=1 reads=13 releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
