"""Additional bounded EEPROM X/Z accesses for the X44 inventory.

Run via solo_auto_inventory.py. The enclosing pass checks both image
identities and supplies the earlier object, thermal and UI invariants.
"""

from hashlib import sha256
from zipfile import ZipFile
import re

from solo_auto_finalxz import (caller_window, irq, mem, previous, region, rest,
                               stable, straight, text, thermal, word)


# Each manual path argument below is bound to the reviewed linked code.
BODIES = (
    (0x5554, 0x5568, "d1e26d3b5522f8a20f95cef70e21b457646f6d569c769dea7b936fc477692178"),
    (0x5568, 0x557e, "17f59217ecca676a0022735626895cfbad501d5b4041013d439ef19f52b72e2f"),
    (0x568e, 0x56a2, "11dee37558f90df376cae7b8ba3b68ce78ae60e8d2778fc8246bdf6c25486134"),
    (0x56a2, 0x56d6, "0150436d02d4d8071613ab11d6049a54cafea0b27856f4a677952e485fa72110"),
    (0x570e, 0x5732, "6cd5a61f647c0bc8bcd359ec7443deb484e6a812bb1a69ea8625e971ab2b976e"),
    (0x5732, 0x5744, "97249aa17e3fcf71c5e95d7b45d6abcc1d6aea32004c045ca74ac7eb1947f5e5"),
    (0x5744, 0x57ba, "459bcaaa4fcd4087918210185d94ec7bc7bf2de078f32fc190dea9eb7b6da453"),
    (0x57ba, 0x57d8, "252aab7bb8e2d4642c1860fc3452ede953b010d1e75b1f3d7e6e5be32e4f8cad"),
    (0x57d8, 0x57f0, "1e731893be3815953153bb234ac19d899d0d6a1de9288ef0c4ab8f9478b5aeb9"),
    (0x57f0, 0x5804, "45f2905b349409cdfb0192636d052cbeb4d480494c39bad08d11473b9f7af95c"),
    (0x5804, 0x59b0, "f9c337d579d3a37859c705394c18280078f944339ed1df13fd9ee9c772046cdd"),
    (0x59b0, 0x5aa8, "fd68f8991b5a7fc5a433bbe8d68fa6a6484f8626a7c875b91eca93ccec5e77da"),
    (0x5aa8, 0x5ad6, "d29eb67eb537508b6a1b73fd8b452ed6eea4d43c21da486d77d005e565e37977"),
    (0x5ad6, 0x5afc, "64da5b3647769f8cb1efd023037086ecb09b3f57addb96eba6dcf89b96530544"),
    (0x5afc, 0x5b1c, "5b78862237c609b7bf92938cf4c36bb00da1f2308123597f970a7ddac809e58b"),
    (0x5cae, 0x6656, "ede4313541f6c77c15bd6765b1637362345b88acda3b78825e03a64d52680a67"),
    (0x66da, 0x67ce, "916e67100442458ffd1456d50c6f98a7d2113aac6b1915a83edab30a267dbaf5"),
    (0xaf78, 0xd13e, "0036dedb3f733c00312471948c365a540e9e6c725d94bea9cc751025ea9a3699"),
    (0x106d8, 0x10718, "f3023b7d64f2b8c206855ba73766138ee6adf86b7b74fedde932ff436fe88324"),
    (0x10718, 0x107bc, "71753f9093f1ac32ebbd7ddcab67fdb9cc595ff4a76f203cf3da6bc381d0f69d"),
    (0x107bc, 0x107dc, "f89b181fce0820c43e0570d99eecef6adec26aaa696dd5b90b6422c6bca771d5"),
    (0x107dc, 0x10816, "0fea750cb4af2e54b21776d2a52cd480998f145904e4b6d6bf1c55f7afabfeed"),
    (0x10858, 0x108ba, "592de99b34a051949390f7ba2d8ede3ec91e0b7d5591e8f83f8a1cb7477d8d76"),
    (0x108ba, 0x10908, "a3fb61eb0a2202843bfc18f7db9cd6d38724683243126da29f71f801e3ffcc60"),
    (0x10974, 0x10a6c, "05662f1ad38ed8d06678a6686e2c5eed83c3bad5dec0d03f9a475f1cdd7a2c81"),
    (0x10a6c, 0x10aa4, "dd027adb0bc659551ea9763c499b682ec51f5e1ee7452247257e503a89a6e312"),
    (0x10aa4, 0x10b06, "24e7ad72423ad6df0da7de10efb543ce7384606d361e9ad6125b475ed6906f0e"),
    (0x10b06, 0x10b3c, "29c03bcf11f6e5b9ba635be5684a7e42e66cf9193e17db756946f491a6902994"),
    (0x10b3c, 0x10b94, "5e6d4aebc38f8ca2a44caae5e8976cc8d161a115cf5032bf1a79a9e4b4d8aa1c"),
    (0x10b94, 0x10bf0, "0c652675b569365b046a1266054b49af39c9e663a0293868e70a01755156d2b2"),
    (0x10bf0, 0x10c2e, "f04045185e45e4b205de064acff3bee2728811271b980625f0227eae53b939b3"),
    (0x10c2e, 0x10c66, "9c6dd9f1e98fde64f28b4ccde9b8e5ac0acc5ed590d9080c62f74f355de2f2a9"),
    (0x10c66, 0x10d22, "ab53e9ab13401dc60f32a85d98d0172746d7fa16a2b4f815802ca7cc75e15e07"),
    (0x10d22, 0x10d52, "f8468cff45912236c4e7257de07b83c7c74992ea0ebd2ed2a2df9127525c49d4"),
    (0x10d52, 0x10df0, "5ad2f2d8bf76d6dd228926f75faea51980a523940f5715adace030dc17ba93e4"),
    (0x10df0, 0x10e76, "c1310efe0e7771f02e9ef5f3179ab09d04429bb35a215326785f4843b3aaaece"),
    (0x10e76, 0x10ee2, "4f5404e8b53a733d4fdace8ea29d5f4b0c9ba0a508896c55abd0c876f198eab7"),
    (0x10ee2, 0x10fcc, "8439e3b0c33fffa8e0da8963e4f7ff35961a360c4ee9121355b165040b2eae79"),
    (0x10fcc, 0x110b8, "a6a33af7d9b80d1b4404737b64770a22d05e8734ee4c29abce54b3602bd0a6de"),
    (0x110b8, 0x1118a, "a2c15897439c2f5a245fd73e3b06e260c8d674b38fe5bd71ad7b11cc6a55a6c6"),
    (0x1118a, 0x11252, "c3ad13083a09268ccff472887bd5eca6abb355f8f2ddf3eaac7ba14549d0609a"),
    (0x11252, 0x11366, "57b9d0520438c0db6f1493a445a7cb02ec8f3ea50e0163f7da55143bbdcabf45"),
    (0x11366, 0x114de, "e93ee327e5ee6d57bd23afa2aeb6fadbc225cd6e910608f4ce1e64b2db7dfc66"),
    (0x11674, 0x11710, "0430c5ed5ad23d57786bfb4fcdfd08c53a8d25f951f83ca542bdbafc8105538c"),
    (0x11942, 0x11b1e, "d5a7df3a897f86db17dd98a49e1e0b04c1fe0d5a065b2995c048a9304d7a50c9"),
    (0x11b1e, 0x11bc8, "3af982145d25e370c8619395ac808937732b79bfa4de06b1cf452bb3ee846a46"),
    (0x11bc8, 0x11c7e, "3be93111302f886ebb8f22845243f429075f1849c75ceabf2938c107810c2aaa"),
    (0x11c7e, 0x11d34, "d3ed09d97f3291d1cd9c91541c3fa1f2705ef22f750d1c93e5352a70662c88f1"),
    (0x11d34, 0x11d84, "e728998738bc7711699a785f0771ce01dc60e4d1d22f9fdd172c787d8c15d503"),
    (0x11d84, 0x11e12, "e2fa4eafd884267ca57bd588c1c4b0c63af878d9895b5225cad2fc5a3091c513"),
    (0x11e12, 0x11e76, "f5cf6ca0fa49913d4c8b64423ee58cc8e0239051c8b9de6e76db75f0f889ef1e"),
    (0x11e76, 0x1211a, "4e7ad93e8acb5d934d20fa23a72284b4a1bfbe031bed7398a3791bcf8c86159f"),
    (0x1211a, 0x12ad4, "927e4dbe77b9ca180b551aa0859c78d1d424e1c2b2057fb4f990bebc163f4b98"),
    (0x12ad4, 0x12dd2, "8f72c852d6f3aef92f68204f1f3c01c5704e56b3887038fe1009e7dbf57baec2"),
    (0x12dd2, 0x134c6, "2a957f5fccb895863d97be5c016835e0e94d8a122249dc84b47599dcc0b078fb"),
    (0x13568, 0x1371e, "c4a166977cb707d7c43a2121ddfc8fb13aa023e5519f703936dc34c3a8b8ac89"),
    (0x1371e, 0x13a3e, "ae9f25fd7f6c8cb264435ba5665e585a837d98104062821ed1590f094538098c"),
    (0x13c28, 0x148f2, "350e740d62cb769c5a68a949973aaf3a58497bfb5450ed9ad7f1d2feeaa94c30"),
    (0x14bbc, 0x15700, "c9aa20592931f4c1b6dbc24b030eb1abbe4e456c73747dc0fed280d5d70be6a5"),
    (0x16c24, 0x16eec, "108a163790dae9dbab6a91eab38c022ec9de64c1164ce6447c4ad43ae097d379"),
    (0x1a188, 0x1a3dc, "073e62a3d2f49835031113f451e42b50b49cd1d3a8a84ab7cdb7b23ea4f8517a"),
    (0x1a3dc, 0x1a7e0, "f0e5087a5b914df9717e53462925d2718fd7163e4736f55282f58e3ee585684d"),
    (0x1a7e0, 0x1ab68, "52f2b00986d3f88777a62761974f27353877ba7c9ae958f012ef9d6fc8b1f87c"),
    (0x1ab68, 0x1ac9c, "05e2c42ce94a20ad9a7034db3735965d334a59e50f925317d1992a136975eb7b"),
    (0x1c286, 0x1c37e, "e7689f77672dd298a5ca1a665f743163c83320fb5717c51d2c48697569bd5019"),
    (0x1c37e, 0x1c73e, "5240097e78ef6f7155957520ee538f443b9031cbd11a6adb0dd9a01eb3cf2188"),
    (0x1db26, 0x1e102, "3fd3db6adf33b94d69b8ec7380cf18fdddebb3da69150ed33d4b30b488faa50b"),
    (0x34d80, 0x34ea6, "1cd4a5bef48a5637084c2f6d91a4c25be0e1c26bb6918e9d840bb81f13776ce4"),
    (0x34fe0, 0x356b0, "f2cba746336e4bf100699d9593cbb069c8f340eec8e71451bd40b7148093b982"),
    (0x37476, 0x374a0, "326ffba32ab5e2fd7bf3d8bacaecab219a391febdfae6e350a961c08ccb58163"),
    (0x374a0, 0x37502, "1bbebaacee071a2e5993d62057e3aada64eac3d200c81e9db205316553e5c464"),
    (0x37502, 0x375c8, "83dc31423318ed78cea93192a47878919967f3c080e396a65bbeb17ec1fbeb1a"),
    (0x38806, 0x38c24, "170d124bc8a6f14dad174a87a10e759ec828327e8ad4adfaca473931c341b524"),
    (0x38c24, 0x38e14, "a87b25f7f1c46194e7288ebf5c93f8f3299c7aefc202b63ace102db352abb042"),
)

# Sites sharing an argument join are listed separately. Every entry is
# (CALL, caller, direct offset, alternate RJMP sites and their Y offsets).
PERSIST = (
    (0xd090, 0xaf78, 1, ()), (0x11dfa, 0x11d84, 1, ()),
    (0x11e60, 0x11e12, 1, ()), (0x14156, 0x13c28, 65, ()),
    (0x145f6, 0x13c28, 58, ((0x13fda, 51), (0x14666, 44), (0x146c0, 37), (0x1471a, 30))),
    (0x14788, 0x13c28, 1, ()), (0x154b8, 0x14bbc, 1, ()),
    (0x1a2ae, 0x1a188, 8, ((0x1a322, 1),)),
    (0x1a694, 0x1a3dc, 15, ()), (0x1a788, 0x1a3dc, 1, ()),
    (0x1aa2e, 0x1a7e0, 22, ((0x1a960, 1), (0x1aaaa, 15), (0x1ab08, 8))),
)

# Caller, mask call(s), save call, offset of edits, count bound,
# offset of PatchProvider, offset of ReadyByteIO.
SAVES = (
    (0x11c7e, (0x11cba,), 0x11d00, None, None, 1, 13),
    (0x1211a, (0x124cc, 0x1276e), 0x127ac, 59, 2, 78, 95),
    (0x13c28, (0x143ba,), 0x143ec, 30, 1, 44, 65),
    (0x1c37e, (0x1c58a,), 0x1c5be, 30, 1, 50, 63),
    (0x1db26, (0x1dee4,), 0x1df10, 30, 2, 59, 72),
)


RECOVERY = (0x49f, 5, "RecoveryPlan (linker .rodata)")


def with_recovery(path, objects):
    """Add the unnamed .rodata input only for this pass on this ELF."""
    with ZipFile(path) as archive:
        linked = archive.read(irq.BOARD+"/build/firmware.map").decode()
    fragments = re.findall(r"^ +\.rodata +0x0*80049f +(0x[0-9a-f]+) +\S+\.o$", linked, re.M)
    assert fragments == ["0x5"]
    payload = thermal.initial(path)[0x29f:0x2a4]
    # RecoveryKind::Reset followed by the little-endian Active mask.
    assert payload == bytes([2])+sum(1 << i for i in range(1, 22)).to_bytes(4, "little")
    assert objects[0x49e][:2] == (0x49c, 3) and objects[0x4a4][:2] == (0x4a4, 4)
    extra = objects.copy()
    for a in range(0x49f, 0x4a4):
        assert a not in extra
        extra[a] = RECOVERY
    return extra


def layout(code):
    """Check all the field and host entries as decoded by the linked image."""
    lengths = code[0x21f3:0x2209]
    assert len(lengths) == 22 and lengths[0] == 0
    assert min(lengths[1:]) > 0 and max(lengths) <= 29
    # blockOf rejects old slot 19 and maps physical 23 to logical 19.
    # address performs the inverse. The selector excludes slot zero.
    starts = {0x800+32*(23 if i == 19 else i)+3: i for i in range(1, 22)}
    widths = {a: 1 for a in range(0x8a3, 0x8a8)}
    last = 0
    for p in range(0x1e8a, 0x1f3a, 2):
        v = word(code, p)
        pos, width = 0x800+(v & 1023), v >> 10
        assert last < pos and pos not in widths and 1 <= width <= 4
        last = pos
        widths[pos] = width
    fields = {}
    for pos, width in widths.items():
        first = (pos & ~31)+3
        assert first in starts
        i = starts[first]
        offset = (pos-3-(first-3)) & 255
        assert first <= pos and pos+width <= first+lengths[i] < 65536
        assert offset == pos-first and offset+width <= lengths[i]
        fields[pos] = i, offset, width

    # hostAccess uses ten position bits and two wire bits. Its matching
    # field controls the first read/modify loop even before patchMask.
    host, writable = {}, set()
    for p in range(0x2044, 0x20c6, 2):
        v = word(code, p)
        pos, wire = 0x800+(v & 1023), v >> 10 & 3
        assert pos in fields and fields[pos][2] == (1, 2, 4, 4)[wire]
        host[pos] = fields[pos]
        if v & 0x1000:
            writable.add(pos)
    assert len(host) == 65 and len(fields) == 93
    return fields, host, writable


def window(code, graph, pc, root, offset, size):
    assert any(a == root and a <= pc < b for a, b, _ in BODIES)
    caller_window(code, graph, pc, offset, size)
    return -root, offset, size


def semantic(code, graph, out):
    # Inspection is 16 bytes. semanticInvalid reads two masks through
    # the argument preserved at Y+31..32. The local payload ends at Y+29.
    _, _, rev, _ = graph
    sites = ((0x12f16, 0x12dd2, 46), (0x1301c, 0x12dd2, 46),
             (0x1329e, 0x12dd2, 46), (0x388f2, 0x38806, 46), (0x38ce8, 0x38c24, 1))
    thermal.incoming(graph, 0x11252, {p for p, _, _ in sites})
    slots = [window(code, graph, p, a, n, 16) for p, a, n in sites]
    assert rev[0x112ae] == {0x112ac, 0x1131a}
    stable(code, graph, 0x11298, 0x112c2, 31, 2)
    out.add(0x112c6, slots, count=8)


def patches(code, graph, out, fields):
    _, edges, rev, _ = graph
    thermal.incoming(graph, 0x11d34, {p for p, *_ in PERSIST})
    thermal.incoming(graph, 0x11c7e, {0x11d6a, 0x120ce})
    thermal.incoming(graph, 0x11942, {p for _, sites, *_ in SAVES for p in sites})
    thermal.incoming(graph, 0x16c24, {s[2] for s in SAVES})
    thermal.incoming(graph, 0x110b8, {0x16d20, 0x16e0c, 0x16ecc})

    # GCode builds one or two consecutive edits. Other persist sites
    # put a literal one into r22, including every extra joining jump.
    assert rev[0xd05a] == {0xd058, 0xd138} and rev[0xd08c] == {0xd08a, 0xd13c}
    edits = set()
    for site, root, pos, jumps in PERSIST:
        assert rev[site] == {site-2} | {p for p, _ in jumps}
        for pc, offset in ((site, pos), *jumps):
            if pc != site:
                assert edges[pc] == {site} and rev[pc] == {pc-2}
            if pc != 0xd090:
                start = pc-6 if offset < 64 else pc-8
                assert word(code, start) == 0xe061
                assert all(rev[k] == {k-2} for k in range(start+2, pc, 2))
            edits.add(window(code, graph, pc, root, offset, 14 if pc == 0xd090 else 7))
    # Pressure has two independent optional fields. r20 starts at 0,
    # becomes 1 for the first and increments at most once for the second.
    assert rev[0x11ff8] == {0x11fe0, 0x11ff6} and rev[0x12094] == {0x12078, 0x12092}
    assert rev[0x120c4] == {0x11ffc, 0x12096, 0x120c2}
    edits.add(window(code, graph, 0x120ce, 0x11e76, 30, 14))

    # From the guard through save, the exact same edit pointer and
    # count are passed first to patchMask and then to PatchProvider.
    # update has two checks and the count is spilled at Y+102.
    assert rev[0x124bc] == {0x124ba, 0x12518, 0x12522}
    stable(code, graph, 0x124bc, 0x12798, 102, 1)
    for reg, init in ((14, 0x124c0), (15, 0x124c2)):
        assert mem.axis.origins(code, graph, 0x127aa, reg) == {init}
    assert mem.axis.origins(code, graph, 0x143de, 14) == {0x14358}
    assert mem.axis.origins(code, graph, 0x1c588, 10) == {0x1c4f2}
    providers, devices = [], []
    for root, checks, save, pos, count, provider, io in SAVES:
        region(graph, checks[-1], save)
        if pos is not None:
            for site in checks:
                edits.add(window(code, graph, site, root, pos, 7*count))
            stable(code, graph, checks[-1], save, pos, 7*count)
        providers.append(window(code, graph, save, root, provider, 5))
        devices.append(window(code, graph, save, root, io, 3))

    # Seven-byte edits. i<count and j<i bound both cursors. The inner
    # comparison can only use (i,j)=(1,0) in a two-entry list.
    assert rev[0x1198e] == {0x1198c, 0x11ae2} and rev[0x11a70] == {0x11a6e, 0x11aa2}
    stable(code, graph, 0x1197c, 0x11a92, 1, 4, (0x11ada, 0x11adc))
    records = [(a, b+k, 7) for a, b, n in edits for k in range(0, n, 7)]
    pairs = [(a, b, 7) for a, b, n in edits if n == 14]
    seconds = [(a, b+7, 7) for a, b, n in edits if n == 14]
    out.add(0x11992, records, count=2)
    out.add(0x119b4, records)
    out.four(0x11a56, records)
    out.add(0x11a78, seconds, count=2)
    out.add(0x11a7e, pairs, count=3)
    out.add(0x11a92, seconds, (2,))

    # saveChecked stores two references at Y+63 and Y+66. All three
    # invocations use Y+63. The read buffers are distinct and below it.
    for site, pos in ((0x16d20, 30), (0x16e0c, 1), (0x16ecc, 1)):
        stable(code, graph, 0x16c60, site, 63, 2)
        assert caller_window(code, graph, site, pos, 29) == (pos, 71, 29)
    for pc in (0x16d30, 0x16d58):
        stable(code, graph, 0x16cce, pc, 66, 2)
        out.add(pc, devices)
    assert rev[0x110f0] == {0x110ee, 0x1114e} and rev[0x11130] == {0x1112e, 0x1114a}
    for reg, init in ((12, 0x110d6), (13, 0x110d8)):
        assert mem.axis.origins(code, graph, 0x110f2, reg) == {init}
    for reg in (14, 15):
        assert mem.axis.origins(code, graph, 0x1113e, reg) == {0x110d0}
    out.add(0x110dc, providers, count=2)
    out.add(0x110f2, providers)
    out.add(0x110f8, providers, count=2)
    out.add(0x11106, records)
    out.add(0x1110a, records)
    out.four(0x11120, records)
    out.add(0x11132, records)
    # A nonzero mask implies validation of every entry. Only the matching
    # logical block enters the byte loop, which has displacement offset+b.
    offsets = {k for i, d, n in fields.values() if i != 11 for k in range(d, d+n)}
    out.add(0x1113e, [(-0x16c24, pos, 29) for pos in (1, 30)], offsets)


def update(code, graph, out, host, writable):
    _, _, rev, _ = graph
    assert rev[0x1229e] == {0x1229c, 0x123c2} and rev[0x12390] == {0x1238e, 0x123b4}
    region(graph, 0x122ac, 0x123a0)
    stable(code, graph, 0x12320, 0x123a0, 59, 3)
    offsets = {k for _, d, n in host.values() for k in range(d, d+n)}
    payload = [window(code, graph, 0x123a0, 0x1211a, 30, 29)]
    out.add(0x123a0, payload, offsets)
    out.add(0x123b0, payload, offsets)
    # r13 derives from the block-bit cursor. Its bit must be present
    # in the checked patch mask. The optional second edit can only be
    # a PID identity in block 8 or 10. For block 19 the first edit
    # therefore fixes the port. Slot 23 uses a special first port.
    assert rev[0x12ac2] == {0x12a40, 0x12ac0}
    assert mem.axis.origins(code, graph, 0x12aac, 13) == {0x127bc}
    stable(code, graph, 0x12320, 0x12ab2, 59, 2)
    # The read-only field 0xae6 cannot pass the write flag at 0x12440.
    region(graph, 0x12440, 0x12acc)
    ports = {0 if a == 0xae7 else (a-0xe1) & 255 for a in writable if host[a][0] == 19}
    assert ports == {0, 2, 3, 4}
    out.add(0x12acc, previous.obj(0x7fa, 5), ports)


def defaults(code, graph, out):
    _, _, rev, _ = graph
    thermal.incoming(graph, 0x12ad4, {0x131ee, 0x1ac24})
    thermal.incoming(graph, 0x1ab68, {0x12f36})
    # loadFull constructs FactoryDefaults at Y+67 and stores its
    # reference at Y+82. initialize forwards this reference in r12.
    for p in (0x12f36, 0x131ee):
        stable(code, graph, 0x12e90, p, 82, 2)
        assert caller_window(code, graph, p, 67, 5) == (67, 99, 5)
    for r in (12, 13):
        assert mem.axis.origins(code, graph, 0x1ac24, r) == {0x1ab8e}
        for p in (0x12d64, 0x12d74, 0x12d84):
            assert mem.axis.origins(code, graph, p, r) == {0x12b20+2*(r-12)}
    factory = [(-0x12dd2, 67, 5)]
    out.add(0x12d64, factory)
    out.add(0x12d74, factory)
    out.four(0x12d84, factory)
    assert rev[0x12c32] == {0x12c30, 0x12c3c}
    out.add(0x12c34, [window(code, graph, 0x12c34, 0x12ad4, 10, 5)], repeat=5)
    sources = ((0x5ac4, 0x5aa8, 1, 4), (0x5aee, 0x5ad6, 1, 2),
               (0x5b10, 0x5afc, 1, 1), (0x679e, 0x66da, 1, 3), (0x12c48, 0x12ad4, 10, 5))
    thermal.incoming(graph, 0x59b0, {p for p, *_ in sources})
    assert rev[0x5a6e] == {0x5a6c, 0x5a8a}
    slots = [window(code, graph, *s) for s in sources]
    out.add(0x5a7e, [(a, b+j, 1) for a, b, n in slots for j in range(n)])


def prior_invariants(code, graph, out):
    # Rest.menus bounds the nonzero menu index by five. The thermal
    # pass bounds the two controller IDs and their readings table.
    out.add(0x116e2, rest.UID, range(2, 12, 2), 2)
    thermal.incoming(graph, 0x34d80, {0x35352, 0x353a8})
    straight(code, graph[2], 0x3534a, "6eeb72e0ce0107960f94c0a6")
    straight(code, graph[2], 0x353a0, "68e573e0ce0107960f94c0a6")
    out.add(0x34dd6, previous.obj(0x890, 10), (0, 5))


# Root, guard construction, release, completed Storage setup,
# then Y-relative offsets of guard, Storage and ReadyByteIO.
GUARDS = (
    (0x11b1e, 0x11b56, 0x11b9c, 0x11b84, 5, 1, 8),
    (0x11bc8, 0x11bfa, 0x11c12, 0x11c66, 5, 1, 8),
    (0x11c7e, 0x11cac, 0x11d0a, 0x11ce8, 10, 6, 13),
    (0x1211a, 0x12250, 0x1259a, 0x1231e, 98, 91, 95),
    (0x12dd2, 0x12e50, 0x12ec6, 0x12e88, 79, 72, 76),
    (0x12dd2, 0x13234, 0x132ba, 0x1326c, 79, 72, 76),
    (0x1371e, 0x1376c, 0x137c0, 0x137a4, 70, 63, 67),
    (0x13c28, 0x1437a, 0x144ec, 0x143ae, 72, 58, 65),
    (0x1c37e, 0x1c552, 0x1c6bc, 0x1c584, 66, 59, 63),
    (0x1db26, 0x1de98, 0x1e054, 0x1ded8, 75, 68, 72),
    (0x38806, 0x38896, 0x38906, 0x388d6, 79, 72, 76),
    (0x38c24, 0x38ca6, 0x38cf8, 0x38cce, 30, 23, 27),
)

# Session construction, six-byte object, uses of the same ownership
# pointer. Session::read, checkToolClock and patch each make a guard.
SESSIONS = (
    (0xaf78, 0xca6e, 32, (0xca96,)),
    (0x11d34, 0x11d54, 1, (0x11d6a,)),
    (0x11e76, 0x11ee4, 44, (0x11f14, 0x120ce)),
    (0x1c37e, 0x1c442, 39, (0x1c478, 0x1c658, 0x1c552)),
    (0x1db26, 0x1dcb2, 53, (0x1dcec, 0x1dfde, 0x1de98)),
    (0x38806, 0x38872, 62, (0x3893a,)),
    (0x38c24, 0x38c68, 17, (0x38d2e,)),
)


def owner(pc):
    a, = [a for a, b, _ in BODIES if a <= pc < b]
    return a


def storage(code, graph, out, uses):
    # The initial two bytes of each Session carry settingsOwned. Five
    # constructors read that pair, the other seven pass it literally.
    _, edges, rev, calls = graph
    thermal.incoming(graph, 0x11b1e, {0x1c658, 0x1dfde})
    thermal.incoming(graph, 0x11bc8, {0xca96, 0x11f14, 0x1c478, 0x1dcec, 0x3893a, 0x38d2e})
    thermal.incoming(graph, 0x5568, {s[1] for s in GUARDS})
    thermal.incoming(graph, 0x5554, {s[2] for s in GUARDS})
    for root, init, pos, sites in SESSIONS:
        window(code, graph, sites[0], root, pos, 6)
        for pc in sites:
            stable(code, graph, init, pc, pos, 2)
    assert out.objects.get(0x7c4, ())[:2] == (0x7c4, 1)
    for pc in (0x5570, 0x557a, 0x5564):
        out.add(pc, previous.obj(0x7c4, 1))

    # Propagate the caller's storage instance through the reviewed
    # session and storage code. Preserve association of the Storage,
    # its identity at +2 and the ReadyByteIO referenced by its first
    # two bytes. Reject any other way into the 30 linked bodies.
    family = {a for a, _, _ in BODIES if 0x10718 <= a <= 0x11366 or
              a in (0x16c24, 0x1ab68, 0x1c286, 0x37476, 0x374a0, 0x37502)}
    assert len(family) == 30
    instances = {a: set() for a in family}
    internal, entries = set(), set()
    for dest in family:
        for pc in rev[dest]:
            if pc in calls:
                assert calls[pc] == dest
            else:
                assert edges[pc] == {dest}
            src = owner(pc)
            if src in family:
                internal.add((pc, src, dest))
            else:
                assert pc in calls
                entries.add(pc)
    assert (len(internal), len(entries)) == (90, 56)
    for root, acquire, release, init, guard, store, io in GUARDS:
        low, high = min(guard, store, io), max(guard+3, store+4, io+3)
        window(code, graph, acquire, root, low, high-low)
        active = stable(code, graph, acquire, release, guard, 2)
        assert init in active
        sites = entries & active.keys()
        assert sites
        for pc in sites:
            assert owner(pc) == root
            stable(code, graph, init, pc, store, 4)
            instances[calls[pc]].add((-root, store, io))
        entries -= sites
    assert not entries
    while True:
        before = sum(map(len, instances.values()))
        for _, src, dst in internal:
            instances[dst].update(instances[src])
        if sum(map(len, instances.values())) == before:
            break
    assert all(instances.values())
    for pc in (0x10730, 0x10754):
        assert uses[pc] == {(0x10718, (-13, 0), 2)}
        out.add(pc, [(a, i, 3) for a, _, i in instances[0x10718]])
    # get16, state, masterCrc, get32 and headerValid load the IO
    # reference. All five callers of identity pass Storage+2.
    for pc in (0x107ec, 0x107fe, 0x10c3c, 0x10c4c, 0x10cc8, 0x10ce6,
               0x10d72, 0x10d8a, 0x10d9c, 0x10dc2, 0x10e96, 0x108b4):
        root = owner(pc)
        for j in (0, 1):
            assert uses[pc+2*j] == {(root, (-13, 0), j)}
        off = 2 if root == 0x10858 else 0
        out.add(pc, [(a, s+off, 2) for a, s, _ in instances[root]], count=2)


def data_slots(code, graph, sites):
    return {window(code, graph, p, owner(p), pos, n) for p, pos, n in sites}


def bytes_of(slots):
    return [(root, base+j, 1) for root, base, n in slots for j in range(n)]


def payloads(code, graph, out):
    # The 29-byte payload capacity is checked in each active caller.
    # A single-byte bed cutoff may use a smaller local. The true size
    # before each copy is length(id) (validPayload or readBlock).
    _, _, rev, _ = graph
    thermal.incoming(graph, 0x10974, {0x13962, 0x16e28, 0x38ab8})
    thermal.incoming(graph, 0x10fcc, {0x13210, 0x13a30, 0x16ee2, 0x1ac42, 0x38bb2})
    thermal.incoming(graph, 0x10ee2,
                     {0x110e0, 0x11244, 0x11302, 0x113c4, 0x13394, 0x1340c, 0x38b54}, {0x110b4})
    thermal.incoming(graph, 0x1118a, {0x11c72, 0x12354, 0x12838, 0x1447c, 0x1c2ee, 0x1c6a2, 0x1e03a})
    assert rev[0x109ec] == {0x109ea, 0x10a34} and rev[0x1101a] == {0x11018, 0x11034}
    assert rev[0x10f54] == {0x10f52, 0x10f98}
    compared = data_slots(code, graph, ((0x13962, 1, 29), (0x16e28, 1, 29), (0x38ab8, 1, 1)))
    written = data_slots(code, graph, ((0x13210, 1, 29), (0x13a30, 1, 29),
                                       (0x16ee2, 1, 29), (0x1ac42, 1, 29), (0x38bb2, 1, 1)))
    out.add(0x10a20, bytes_of(compared))
    out.add(0x11022, bytes_of(written))
    # inspect and the tail of writeBlock pass null to readBlock.
    # All other call paths supply either their own or a forwarded buffer.
    assert rev[0x10f70] == {0x10f6e}
    received = data_slots(code, graph, (
        (0xca96, 1, 29), (0x11f14, 1, 29), (0x1c478, 1, 29), (0x1dcec, 1, 29),
        (0x3893a, 30, 1), (0x38d2e, 23, 1), (0x12354, 30, 29), (0x12838, 1, 29),
        (0x1447c, 1, 29), (0x1c2ee, 1, 29), (0x1c6a2, 1, 29), (0x1e03a, 1, 29),
        (0x16d20, 30, 29), (0x16e0c, 1, 29), (0x16ecc, 1, 29),
        (0x11302, 1, 29), (0x13394, 1, 29), (0x1340c, 1, 29), (0x38b54, 1, 1)))
    out.add(0x10f72, bytes_of(received))
    return received


def decoder_offset(code, rev, pc):
    # MOVW r24,Y followed by ADIW or SUBI/SBCI for Y+73.
    assert rev[pc] == {pc-2} and rev[pc-2] == {pc-4}
    x = word(code, pc-2)
    if x & 0xff30 == 0x9600:
        assert word(code, pc-4) == 0x01ce
        return (x & 15) | ((x >> 2) & 48)
    assert rev[pc-4] == {pc-6} and code[pc-6:pc] == bytes.fromhex("ce01875b9f4f")
    return 73


def decoding(code, graph, out, received):
    # All validBlock inputs are reads, local data for an update, or
    # defaults/live payloads. Include both stages of each provider.
    _, _, rev, calls = graph
    thermal.incoming(graph, 0x13568, {0x13856, 0x13944, 0x13a18})
    thermal.incoming(graph, 0x5cae, {0x111d6, 0x1135c, 0x124e4, 0x128a0, 0x12a4c,
                                   0x12cdc, 0x13426, 0x1344a, 0x136aa, 0x1c520, 0x1de60}, {0x1116c})
    thermal.incoming(graph, 0x34fe0, {0x12a72, 0x13468})
    for pc, reg, origin in ((0x111d6, 12, 0x111ac), (0x12cdc, 14, 0x12b1a),
                            (0x136aa, 4, 0x13594), (0x11150, 14, 0x110d0)):
        for i in (reg, reg+1):
            assert mem.axis.origins(code, graph, pc, i) == {origin}
    valid = received | data_slots(code, graph, (
        (0x131ee, 1, 29), (0x1ac24, 1, 29), (0x13856, 30, 29), (0x13944, 1, 29),
        (0x13a18, 1, 29), (0x124e4, 30, 29), (0x128a0, 1, 29), (0x12a4c, 1, 29),
        (0x13426, 1, 29), (0x1344a, 1, 29), (0x1c520, 1, 29), (0x1de60, 1, 29)))
    # The two explicit reserved-block loops test the byte cursor
    # against length(18) and length(9) before any load.
    for pc, top, block in ((0x613e, 0x6134, 18), (0x6250, 0x6246, 9)):
        assert rev[top] == {top-2, pc+10}
        for reg, init in ((12, 0x5d2e), (16, 0x5d26), (17, 0x5d26)):
            assert mem.axis.origins(code, graph, pc, reg) == {init}
        n = code[0x21f3+block]
        assert n == 20
        out.add(pc, [s for s in valid if s[2] >= n], repeat=n)

    # Constructor validates length and ID. checkedBytes recomputes
    # blockOf(field), checks both ends, and returns null on failure.
    # No field in a valid slot can wrap on adding 1, 2 or 4.
    thermal.incoming(graph, 0x5744, {0x57bc, 0x57da, 0x57f2})
    thermal.incoming(graph, 0x5804, {0x6290})
    sites = {0x5d3e, 0xcada, 0x11f34, 0x1255e, 0x1292a, 0x129be, 0x133be, 0x144a6,
             0x1c30a, 0x1c6d2, 0x1dd12, 0x1e072, 0x3501a}
    thermal.incoming(graph, 0x56a2, sites)
    # The two wrappers forward their caller's decoder. Every other
    # accessor receives a local whose constructor dominates the call.
    constructors = {}
    for p in sites:
        pos = decoder_offset(code, rev, p)
        window(code, graph, p, owner(p), pos, 5)
        constructors[p] = (owner(p), pos)
    for target, count in ((0x57ba, 54), (0x57d8, 25), (0x57f0, 55), (0x5804, 1), (0x34d80, 2)):
        assert len(rev[target]) == count
        for pc in rev[target]:
            assert calls[pc] == target
            root = owner(pc)
            if root in (0x5804, 0x34d80):
                reg, init = (2, 0x5834) if root == 0x5804 else (4, 0x34daa)
                for r in (reg, reg+1):
                    assert mem.axis.origins(code, graph, pc, r) == {init}
                continue
            pos = decoder_offset(code, rev, pc)
            start = max(p for p, slot in constructors.items() if slot == (root, pos) and p < pc)
            stable(code, graph, start, pc, pos, 4)
    for p in sites-{0x5d3e, 0x3501a}:
        pos = 30 if p == 0x1255e else 1
        assert window(code, graph, p, owner(p), pos, 29) in valid
    # Conservative union for every displacement allowed by checkedBytes.
    limit = max(code[0x21f3:0x2209])
    for pc, width in ((0x57c6, 4), (0x57e4, 2), (0x57fc, 1)):
        slots = [(a, b+j, width) for a, b, n in valid for j in range(min(limit, n)-width+1)]
        out.add(pc, slots, count=width)


def verify(code, graph, objects, interrupts, remaining, uses):
    for body in BODIES:
        if body[0] == 0x34fe0:
            # applyBlock dispatches via long-jump trampolines below
            # 0x400. Each must be entered only from the same switch.
            a, b, digest = body
            assert sha256(code[a:0x35036]+code[0x35060:b]).hexdigest() == digest
            _, edges, rev, _ = graph
            pads = {(p, q) for q in range(a+2, b, 2) if q in edges for p in rev[q] if not a <= p < b}
            targets = (0x35060, 0x35122, 0x35174, 0x351ae, 0x35200, 0x35226, 0x35592,
                       0x35310, 0x35310, 0x3536c, 0x353ae, 0x353c6, 0x350f2, 0x35410,
                       0x354a2, 0x35552, 0x3527c, 0x3527c, 0x355e6, 0x35638, 0x3566a)
            jumps = [2*word(code, p) for p in range(0x35036, 0x35060, 2)]
            assert set(jumps) == edges[0x35032]
            assert pads == set(zip(jumps, targets, strict=True))
            for p, q in pads:
                assert rev[p] == {0x35032} and edges[p] == {q}
                assert word(code, p) == 0x940d and 0x20000+2*word(code, p+2) == q
        else:
            text.block(code, graph, *body)
    out = previous.Targets(code, objects)
    assert objects.get(0x49f) == RECOVERY
    assert graph[2][0x12fb4] == {0x12fb2, 0x12fba}
    out.add(0x12fb4, previous.obj(0x49f, 5), repeat=5)
    fields, host, writable = layout(code)
    semantic(code, graph, out)
    patches(code, graph, out, fields)
    update(code, graph, out, host, writable)
    defaults(code, graph, out)
    prior_invariants(code, graph, out)
    storage(code, graph, out, uses)
    received = payloads(code, graph, out)
    decoding(code, graph, out, received)
    assert out.rows.keys() <= remaining
    assert mem.counts(code, out.rows) == (9, 83)
    return out.rows


def controls(code, graph, objects, interrupts, remaining, uses):
    def reject(c=code, obj=objects, cfg=graph):
        try:
            verify(c, cfg, obj, interrupts, remaining, uses)
        except AssertionError:
            return
        raise AssertionError("accepted changed EEPROM proof input")

    # Instruction changes test the bindings of the hand-reviewed
    # arguments to the linked bodies, including the shared UI branch.
    changes = ((0x11ad8, 0x9638), (0x11aa0, 0x9638), (0x11136, 0xf050),
               (0x14664, 0x96cf), (0x11296, 0xa368), (0x16d1e, 0x96ce),
               (0x1dee0, 0xe063), (0x12c2e, 0x961f), (0x12e22, 0xe434),
               (0x5a88, 0x152e), (0x3534a, 0xeb6f), (0x12aac, 0xe1b4),
               (0x11ee0, 0xe098), (0x10754, 0x8213), (0x10f5a, 0xf0f8),
               (0x10a20, 0x9180), (0x11022, 0x9140), (0x613a, 0xf408),
               (0x5792, 0xf050), (0x12928, 0x4f9e))
    # These three data edits have no code digest. Reject a field
    # crossing its block, an oversized payload and the read-only
    # fifth index becoming writable (the states table ends at four).
    data = ((0x1e94, 0x1037), (0x21f4, 0x181e), (0x20b8, 0x12e6))
    for p, op in changes+data:
        assert word(code, p) != op
        altered = bytearray(code)
        altered[p:p+2] = op.to_bytes(2, "little")
        reject(c=altered)
    remove = (0x7fe, 0x899, 0x7c4, 0x4a3)
    for end in remove:
        shortened = objects.copy()
        del shortened[end]
        reject(obj=shortened)
    tables, edges, rev, calls = graph
    extra = ((0x112ae, 0x11294), (0x145f6, 0x145ec), (0x11942, 0x127aa),
             (0x10718, 0x11d00), (0x35060, 0x272))
    for target, bypass in extra:
        changed = rev.copy()
        assert bypass not in rev[target]
        changed[target] = rev[target] | {bypass}
        reject(cfg=(tables, edges, changed, calls))
    return len(changes)+len(data)+len(remove)+len(extra)
