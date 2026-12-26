"""Five open G1 commands after the 32-command prefix of the verified V1 capture.

Only external wire events change. The observers distinguish the skipped frame,
the ring clear on resend, the control reply and later normal ACK publication.
The two terminal cases follow live masked execution through both output clears.
"""

from contextlib import nullcontext
import json
from pathlib import Path
import runpy
import struct
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from validate import check, controls

BOARD = "RF2000-X44"
payload = struct.pack("<HHB", 0x83, 53, 112)
M112 = payload + bytes([sum(payload) % 255, sum((len(payload) - i) * x for i, x in enumerate(payload)) % 255])


class Reached(Exception):
    pass


def damaged(packet):
    assert len(packet) == 19
    return packet[:-1] + bytes([packet[-1] ^ 1])


def observers(tools):
    # The healthy fixture expects one complete frame and one response
    # per command. Account for the rejected frame and control bytes
    # separately. Keep the CPU and the simulated wire clock unchanged.
    root = tools / "task0032"
    cmd = root / "command_foreground.py"
    edit(
        root / "foreground_fixture.py",
        "        row = self.pending_rx_read",
        """        row = self.pending_rx_read
        if pc == 0x14c7c:
            # Authenticated shared image. Recovery discards only the unadmitted suffix.
            assert row is None and not self.c.flag(7)
            assert self.rx_base == 0x526 and self.rx_size == 256
            assert value == self.c.mem[0x626] and self.c.mem[0x627] == len(self.rx_reads)%256
            assert len(self.rx_reads)==33*19 and not hasattr(self,'rearm_at')
            assert len(self.clock.rx.reads)==33*19+(value-self.c.mem[0x627])%256
            self.discarded=bytes(self.c.mem[self.rx_base+(i%256)] for i in range(len(self.rx_reads),len(self.clock.rx.reads)))
            print('REARM',cycle,len(self.discarded),flush=True)
            self.rearm_at = cycle
            return""",
    )
    edit(
        cmd,
        "        self.frame_rejection=None",
        f"""        self.frame_rejection=None
        self.control=b''
        self.expected_control={REPLY!r}
        self.rejected=[]""",
    )
    if STALE:
        edit(
            cmd,
            "        assert raw==(expected",
            """        if len(self.frames)==32 and len(self.rejected) in (1,2):
            assert raw==self.input_frames[31 if len(self.rejected)==1 else 33]
            assert self.c.get(self.session,4)==47 and self.pending==0
            return dict(rejected=True,rawFrameHex=raw.hex(),address=ptr)
        assert raw==(expected""",
        )
    edit(
        cmd,
        "        assert raw==(expected",
        """        if len(self.frames)==32 and not self.rejected:
            assert raw==("""
        + ("self.input_frames[33]" if LOSS else "expected[:-1]+bytes([expected[-1]^1])")
        + """) and len(self.admitted)==32
            assert self.c.get(self.session,4)==47 and self.pending==0
            return dict(rejected=True,rawFrameHex=raw.hex(),address=ptr)
        assert raw==(expected""",
    )
    edit(
        cmd,
        "    def check_frame_publication(self,d):",
        """    def check_frame_publication(self,d):
        if d.get('rejected'):
            assert self.c.get(self.session,4)==47 and self.pending==0
            assert len(self.admitted)==len(self.staged)==len(self.published)==32
            self.rejected.append(self.clock.now())
            return""",
    )
    edit(
        cmd,
        "            self.frames.append(witness)",
        """            if not witness.get('rejected'):
                self.frames.append(witness)""",
    )
    edit(
        cmd,
        "            self.frames.append(dict(start=row['start'],end=row['end'],**d))",
        """            if not d.get('rejected'):
                self.frames.append(dict(start=row['start'],end=row['end'],**d))""",
    )
    edit(
        cmd,
        "        elif kind=='span':\n            count=c.r[22];ptr=c.pair(24)",
        """        elif kind=='span':
            count=c.r[22];ptr=c.pair(24)
            if not self.pending:
                assert len(self.admitted)==32 and count
                data.update(kind='control',before=len(self.control),amount=count)
                return""",
    )
    edit(
        cmd,
        "        elif kind=='span':\n            assert self.c.r[24]",
        """        elif kind=='control':
            assert self.c.r[24]==1 and len(self.control)==d['before']+d['amount']
        elif kind=='span':
            assert self.c.r[24]""",
    )
    edit(
        cmd,
        "            assert count and self.pending",
        """            if not self.pending:
                assert count and len(self.admitted)==32
                self.control+=bytes(c.mem[self.tx+((self.head+i)&63)] for i in range(count))
                assert self.expected_control.startswith(self.control),self.control
                self.head=value
                return
            assert count and self.pending""",
    )
    edit(
        cmd,
        "            assert c.symget('UsbSerial::txPublished_',2)==total",
        """            total+=len(self.control)
            assert c.symget('UsbSerial::txPublished_',2)==total""",
    )
    edit(
        cmd,
        "        assert tx_report['wireBytes']==list(acknowledgements(self.lines))",
        f"""        assert len(self.rejected)=={3 if STALE else 1} and self.control==self.expected_control
        assert bytes(tx_report['wireBytes'])==acknowledgements(self.lines[:32])+self.control+acknowledgements(self.lines[32:])""",
    )
    edit(
        cmd,
        "            frames=tx_report['completedFrames'][cursor:cursor+count]",
        """            if published['line']==48:cursor+=len(self.control)
            frames=tx_report['completedFrames'][cursor:cursor+count]""",
    )
    edit(
        root / "mesh_host_credit.py",
        "sum(r['bytes'] for r in self.scheduled)==len(self.rx.frames)",
        f"sum(r['bytes'] for r in self.scheduled)+{64+(4 if LOSS else 5)*19+166*STALE}==len(self.rx.frames)",
    )
    edit(
        root / "g1_stream_linked.py",
        "    wire=b''.join(manifest.frames)",
        """    wire=host.wire()
    assert commands['inputHex']==b''.join(manifest.frames).hex()
    commands['rejectedAt']=fg.commands.rejected[0]
    commands['rearmAt']=fg.rearm_at
    commands['discarded']=fg.discarded.hex()
    commands['rejections']=fg.commands.rejected""",
    )


def setup(tools):
    observers(tools)
    edit(
        tools / "task0032/peripheral_fixture.py",
        "            assert addr in allowed, ('foreground changed another MMIO owner',hex(addr))",
        """            if addr==0x6e and pc==0x1ec6e:
                assert self.terminal_witness and not self.c.flag(7) and self.current is None
                assert value==5==(self.c.mem[addr]&0xfd)
                assert self.c.img.code[pc][:3]==(4,'sts',('0x006E','r18'))
                allowed.add(addr)
            assert addr in allowed, ('foreground changed another MMIO owner',hex(addr))""",
    )
    v = tools / "task0032-v1-bridge.py"
    edit(v, "MASK,14+i", "MASK,15+i")
    edit(v, "FIRST=15+OFFSET", "FIRST=16+OFFSET")
    edit(
        v,
        "'9d072a33053b7c2fe8f17deab1badb2fe18c2944cf847e1f47ecc596a6f81fd2'",
        "'eb2d4a3eecee390230768c2202edbfa71621fba8801f79ba8332acffc47e66ec'",
    )
    edit(
        v,
        "assert sha256(b''.join(wire)).hexdigest()==DIGEST",
        "assert wire==tuple(frame(i) for i in range(1,49))",
    )
    root = tools / "task0032"
    edit(
        root / "mesh_host_credit.py",
        "            for value in frame:",
        """            for value in (() if line==33 and """
        + repr(LOSS)
        + """ else frame):
""".rstrip(),
    )
    edit(
        root / "nested_e_linked.py",
        "        if self.rx_active is not None:assert addr in self.rx_writes",
        """        if self.rx_active is not None and addr==self.foreground.rx_base+self.foreground.rx_size:
            fg=self.foreground
            if not hasattr(fg,'accepted_ids'): fg.accepted_ids=[]
            assert value==(len(fg.accepted_ids)+1)%fg.rx_size
            assert self.c.mem[fg.rx_base+(len(fg.accepted_ids)%fg.rx_size)]==self.rx.reads[-1]['value']
            fg.accepted_ids.append(self.rx.reads[-1]['id'])
        if self.rx_active is not None:assert addr in self.rx_writes""",
    )
    edit(
        root / "nested_e_linked.py",
        "        expected=[r['value'] for r in rx.reads]",
        """        accepted=fg.accepted_ids
        assert accepted==sorted(set(accepted))
        suppressed=sorted(set(range(len(rx.reads)))-set(accepted))
        cut=len(fg.discarded)
        boundary=33*19
        assert suppressed==list(range(boundary+cut,boundary+cut+len(suppressed)))
        assert all(fg.rearm_at<rx.reads[i]['readComplete'] for i in suppressed)
        assert fg.discarded==bytes(x['value'] for x in rx.reads[boundary:boundary+cut])
        assert cut+len(suppressed)<=CUTOFF-boundary
        out.update(suppressed=suppressed,discarded=cut)
        pos=list(range(boundary))+list(range(boundary+cut,len(accepted)))
        consumed=[rx.reads[accepted[i]] for i in pos]
        expected=[r['value'] for r in consumed]""".replace(
            "CUTOFF", str(CUTOFF)
        ),
    )
    for a, b in (
        ("==[i%size for i in range(len(expected))]", "==[i%size for i in pos]"),
        ("==[(i+1)%size for i in range(len(expected))]", "==[(i+1)%size for i in pos]"),
        ("zip(rx.reads,fg.rx_reads)", "zip(consumed,fg.rx_reads)"),
        ("==len(expected)%size", "==len(accepted)%size"),
        (
            "firmwareLossFlags=0,softwareRingNewBytes=len(expected)",
            "firmwareLossFlags=0,softwareRingNewBytes=len(accepted)",
        ),
    ):
        edit(root / "nested_e_linked.py", a, b)
    edit(
        root / "g1_stream_linked.py",
        "    assert bytes(row['value'] for row in fg.rx_reads)==wire",
        """    assert bytes(row['value'] for row in rx.reads)==wire""",
    )
    edit(
        root / "g1_stream_linked.py",
        "rx_report['udrReads']==rx_report['softwareRingConsumedBytes']==len(wire)",
        "rx_report['udrReads']==rx_report['softwareRingConsumedBytes']+len(rx_report['suppressed'])+rx_report['discarded']==len(wire)",
    )
    sys.path.insert(0, str(tools / "task0032-planner"))
    with patch.object(sys, "argv", [str(v), "first"]):
        return runpy.run_path(str(v))


def host(base):
    class Replay(base):
        extra_at = None

        def _fill(self, now):
            original = self.frames
            try:
                self.frames = original[:32]
                if len(self.received) == 32 or len(self.scheduled) > 32:
                    # No new credit for a bare control OK. Release the rest after ACK 52.
                    if len(self.received) >= 37:
                        self.frames = original[:37] + (M112,) if STOP else original
                    else:
                        self.frames = (
                            original[:37]
                            if LOSS
                            else original[:32] + (damaged(original[32]),) + original[33:37]
                        )
                super()._fill(now)
            finally:
                self.frames = original

        def __init__(self, *args, **kw):
            super().__init__(*args, **kw)
            assert self.ack_frames[32] == b"ok 48\r\n"
            self.ack_frames = self.ack_frames[:32] + (REPLY + self.ack_frames[32],) + self.ack_frames[33:]

        def observe(self, now, tx):
            super().observe(now, tx)
            if self.ack_line == 32 and self.ack_byte == len(REPLY) and self.extra_at is None:
                assert self.outstanding == 95 and len(self.received) == 32 and len(self.rx.frames) == CUTOFF
                end = tx.completed[self.tx_index - 1]["complete"]
                at = self.extra_at = max(now + 1, end + 640, self.rx.frames[-1]["start"] + 640, RESTART)
                assert at == max(end + 640, self.rx.frames[-1]["start"] + 640, RESTART)
                print("RETRY", end, at, flush=True)
                for value in self.retry():
                    i = len(self.rx.frames)
                    assert at > self.rx.last_cycle and self.rx.frames[-1]["start"] + 640 <= at
                    self.rx.frames.append(
                        dict(id=i, start=at, complete=at + 616, value=value, status=16 if FE else 0)
                    )
                    self.rx.events.extend(((at, "start", i), (at + 616, "complete", i)))
                    at += 640

        def retry(self):
            if FE:
                return bytes(1)
            return (
                (bytes(64) + self.frames[31] + bytes(64) + self.frames[33] if STALE else b"")
                + bytes(64)
                + b"".join(self.frames[32:37])
            )

        def wire(self):
            assert self.extra_at
            return (
                b"".join(self.frames[:32])
                + (b"" if LOSS else damaged(self.frames[32]))
                + b"".join(self.frames[33:37])
                + self.retry()
                + b"".join(self.frames[37:])
            )

    return Replay


def credit_floor(row):
    """Minimum wire completion times for the declared V1 retry host.

    Six 19-byte requests fit initially. The five-frame group starts after
    N47. Its credit stays charged across the retry, including the bare ok.
    Recalculate the earliest successful N48..N52 separately from the
    damaged or missing originals. Only full replies can release credit.
    """
    host = row["hostCredit"]
    sent, acks = host["commands"], host["acknowledgements"]
    rx, tx = row["actualRx"]["byteReads"], row["actualTx"]["completedFrames"]
    assert host["limit"] == 127 and len(sent) == len(acks) == 48
    retry_bytes = len(rx) - CUTOFF - 11 * 19
    assert retry_bytes == 64 + 5 * 19 + (166 if STALE else 0)
    # The validator checks the complete wire content, including Resend.
    gates = []
    pos = 0

    def append(release, size):
        first = max(release + 616, gates[-1] + 640 if gates else 0)
        gates.extend(first + 640 * k for k in range(size))

    for i, (cmd, ack) in enumerate(zip(sent, acks)):
        assert cmd["line"] == ack["line"] == i + 1
        assert cmd["bytes"] == ack["bytes"] == 19
        if i == 32:
            # One complete group, all charged before any bytes of the retry.
            assert len(gates) == 32 * 19 and all(c["queued"] >= acks[31]["receivedAt"] for c in sent[32:37])
            append(acks[31]["wireComplete"], CUTOFF - len(gates))
            assert bytes(x["value"] for x in tx[pos : pos + len(REPLY)]) == REPLY
            pos += len(REPLY)
            append(tx[pos - 1]["complete"], retry_bytes)
        if i < 32 or i >= 37:
            release = acks[i - 6]["wireComplete"] if i >= 6 else 0
            if i >= 37:
                release = max(release, acks[36]["wireComplete"])
            assert release <= cmd["queued"] <= cmd["wireStart"] == rx[len(gates)]["start"]
            append(release, 19)
            last = len(gates) - 1
            assert cmd["lastFrameComplete"] == rx[last]["complete"]
        else:
            last = len(gates) - 1 - (36 - i) * 19
        reply = b"ok %d\r\n" % (i + 16)
        assert bytes(x["value"] for x in tx[pos : pos + len(reply)]) == reply
        pos += len(reply)
        assert rx[last]["complete"] < ack["wireComplete"] == tx[pos - 1]["complete"] < ack["receivedAt"]
    assert pos == len(tx) and len(gates) == len(rx)
    return gates


def joint_observer():
    path = Path(__file__).resolve().parents[2] / "tools/task0032-single-joint.py"
    source = path.read_text()
    # Account for the explicit foreground flush. The original observation
    # requires consumption of every byte. Here reads + discarded = UDRs.
    before = "== row['inputBytes'] == rx['softwareRingConsumedBytes']"
    assert source.count(before) == 1
    source = source.replace(before, before + " + rx['discarded']")
    module = dict(__name__="retry_joint", __file__=str(path))
    exec(compile(source, str(path), "exec"), module)
    module["credit_floor"] = credit_floor
    return module


def run(a, evidence, load, setting):
    global edit, MODE, LOSS, CUTOFF, RESTART, STALE, STOP, FE, REPLY
    edit = load["edit"]
    harness = a.harness
    MODE = a.case
    LOSS = MODE != "bad"
    CUTOFF = (36 if LOSS else 37) * 19
    RESTART = 12800000 if MODE == "idle" else 0
    STALE = MODE == "stale"
    STOP = MODE == "stop"
    FE = MODE == "fe"
    REPLY = (b"" if LOSS else b"Error:Wrong checksum\r\n") + b"\r\nResend:48\r\nok\r\n"

    archive = evidence.with_suffix(".zip")
    with TemporaryDirectory() as work:
        tools = load["specialize"](Path(work), harness, archive)
        v = setup(tools)
        from hashlib import sha256
        from warmup_observer import observe_warmups

        assert sha256(b"".join(v["frame"](i) for i in range(1, 257))).hexdigest() == v["TRACE"]
        stream = v["stream"]
        mod, img, summary, irq, transport, _ = stream.load_inputs(evidence, archive, BOARD)
        name = "server-xef"
        if STOP or FE:
            import foreground_fixture as ff
            from mesh_live_linked import transport_terminal_owner

            old_boundary = ff.Foreground.boundary
            cls = v["V1Commands"]
            old_store = cls.store
            old_capture = cls.capture_frame
            terminal = img.addr("Printer::printJob") + 5
            reset = img.symbols["Commands::emergencyStop()"]
            loss = img.addr("UsbSerial::lossFlags_")

            def admission(fg, pc):
                c = fg.c
                clock = fg.clock
                assert not c.flag(7) and clock.vector is None
                cmd = fg.commands
                reads = clock.rx.reads
                assert len(reads) == len(clock.rx.frames) and not clock.rx.dropped
                assert all(
                    x["id"] == i and x["value"] == clock.rx.frames[i]["value"] and x["status"] == 0
                    for i, x in enumerate(reads[:-1])
                )
                assert c.mem[terminal] == (0 if STOP else 3) and c.mem[loss] == (16 if FE else 0)
                assert reads[-1]["status"] == (16 if FE else 0)
                assert bytes(x["value"] for x in reads[-7:]) == M112 if STOP else len(reads) == CUTOFF + 1
                assert [x["line"] for x in cmd.admitted] == list(range(16, 53 if STOP else 48))
                assert [x["line"] for x in cmd.retired] == [x["line"] for x in cmd.admitted]
                expected = v["acknowledgements"](range(16, 48)) + REPLY
                if STOP:
                    expected += v["acknowledgements"](range(48, 53))
                assert bytes(x["value"] for x in clock.tx.completed) == expected
                power = fg.peripherals.power
                assert (
                    c.mem[power.duty] == 255 and c.mem[0x25] & 16 and c.mem[0x71] == 2 and power.min_left > 0
                )
                assert not c.mem[0x2E] & 32
                assert c.mem[0x31] & 16
                assert c.mem[0x22] & 8 if fg.peripherals.accessory == "X19 On" else c.mem[0x28] & 32
                assert fg.planner.count > 0
                assert reads[-1]["complete"] < reads[-1]["readComplete"] < clock.now()
                owner = "M112" if STOP else transport_terminal_owner(c, pc)
                assert not hasattr(fg, "admitted_stop")
                assert c.mem[0x25] & 16 and c.mem[0x2E] & 4 == 0
                assert c.mem[0x24] & 16 and c.mem[0x2D] & 4
                fg.admitted_stop = dict(
                    mode=MODE,
                    setting=fg.peripherals.accessory,
                    owner=owner,
                    endpoint=hex(pc),
                    lines=len(cmd.admitted),
                    retired=len(cmd.retired),
                    queue=fg.planner.count,
                    rx=len(reads),
                    tx=len(expected),
                    heaterPinHigh=True,
                    lease=power.min_left,
                    terminal=clock.now(),
                    fromWire=clock.now() - reads[-1]["complete"],
                    fromRead=clock.now() - reads[-1]["readComplete"],
                    releaseProof=False,
                )
                fg.peripherals.terminal_witness = not STOP
                fg.low_seen = []
                fg.mask_stores = []

                def observe_mask(value, now, pc):
                    assert clock.vector is None and not c.flag(7) and value == 0
                    assert pc == (0x12158 if STOP else 0x1225A)
                    fg.mask_stores.append((c.mem[0x71], value))
                    c.mem[0x71] = value

                power.mask_write = observe_mask

            def boundary(fg, pc):
                if STOP and pc == reset:
                    admission(fg, pc)
                if hasattr(fg, "admitted_stop"):
                    assert not fg.c.flag(7) and fg.clock.vector is None
                    now = fg.clock.now()
                    c = fg.c
                    assert not c.mem[0x2E] & 4 and now - fg.admitted_stop["terminal"] < 1000
                    if pc in ((0x1214E, 0x12150) if STOP else (0x12286, 0x1228A)):
                        assert not c.mem[0x25] & 16
                        assert img.code[pc - 2][:3] == (
                            2,
                            "cbi",
                            ("0x0e", "2") if fg.low_seen else ("0x05", "4"),
                        )
                        fg.low_seen.append(now)
                    if pc == (0x1215C if STOP else 0x1229E):
                        assert len(fg.low_seen) == 2 and fg.low_seen[0] < fg.low_seen[1] < now
                        assert fg.mask_stores == ([(2, 0)] if STOP else [(2, 0), (0, 0)])
                        assert not c.mem[0x25] & 16 and not c.mem[0x2E] & 4 and not c.mem[0x71]
                        assert (
                            not c.get(fg.peripherals.power.duty, 2) and not c.mem[fg.peripherals.power.grant]
                        )
                        stop = fg.admitted_stop
                        stop.update(
                            pinLowOffsets=[u - stop["terminal"] for u in fg.low_seen],
                            offMaskAndDutiesAt=now,
                            wireToBothLow=stop["fromWire"] + fg.low_seen[-1] - stop["terminal"],
                        )
                        raise Reached(stop)
                return old_boundary(fg, pc)

            def store(cmd, addr, value):
                old_store(cmd, addr, value)
                if not STOP and addr == terminal and value:
                    admission(cmd.fg, cmd.clock.instruction_pc)

            def capture(cmd, ptr):
                if STOP and len(cmd.frames) == 37:
                    assert bytes(cmd.c.mem[cmd.frame + 5 : cmd.frame + 5 + cmd.c.get(cmd.frame)]) == M112
                    return dict(address=ptr, rawFrameHex=M112.hex(), binary=True, admissionsBefore=37)
                return old_capture(cmd, ptr)

            ff.Foreground.boundary = boundary
            cls.store = store
            cls.capture_frame = capture

        grants = 8 if not RESTART else 11
        stream.CASES[name] = dict(
            count=48,
            eQuantum=1,
            prefixSlots=144,
            start=85 * 16000,
            finishMs=100 * grants + 50,
            scopeMs=100 * grants + 90,
            thermalPasses=grants,
        )

        joint = joint_observer() if not (STOP or FE) else None

        def trial(tx):
            with observe_warmups(resume_at=48) if RESTART else nullcontext(), (
                joint["observe"](fade=False) if joint else nullcontext()
            ) as slots:
                try:
                    row = stream.trial(mod, img, irq, transport, name, tx, slope=v["Slope"](9, grants))
                except Reached as ok:
                    print("STOP", json.dumps(ok.args[0]), flush=True)
                    return ok.args[0]
                assert not STOP and not FE
                args = a.port, LOSS, STALE, RESTART
                summary = check(row, *args)
                timing = joint["analyze"](row, slots)
                print("TIMING", MODE, setting, timing, flush=True)
                mutations = controls(row, args)
                assert mutations == 12
                print("V1", MODE, setting, summary, "negative controls", mutations, flush=True)
                return summary

        with patch.multiple(
            stream,
            CreditHost=host(v["V1Host"]),
            ManifestCommandForeground=v["V1Commands"],
            initialize_planner=v["seed"],
            make_manifest=v["manifest"],
        ):
            v["replay_store_orders"](trial)
