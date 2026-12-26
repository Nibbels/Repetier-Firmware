"""Ordered host receipt after real TX completion. No changes inside the AVR."""

from bisect import bisect_left
import json

POLICIES = ("fixed", "0", "256", "512", "batch")


def install(tools, edit, policy, poll=None):
    assert policy in POLICIES
    h = tools / "task0032/mesh_host_credit.py"
    b = tools / "task0032-xef-burst.py"
    f = tools / "task0032-feed-margin.py"
    if policy == "batch":
        expr = "(byte['complete']//16000+1)*16000"
        check = "a['receivedAt']//16000==a['wireComplete']//16000+1 and a['receivedAt']%16000==0"
        if poll is not None:
            # One additional poll, for every whole ACK already on the wire.
            expr = f"min({expr}, {poll}) if byte['complete'] < {poll} else {expr}"
            check = (
                f"a['receivedAt']==min((a['wireComplete']//16000+1)*16000,"
                f"{poll} if a['wireComplete']<{poll} else 2**64)"
            )
    elif policy != "fixed":
        expr = f"byte['complete']+1+((line-1+{policy})*257%self.ack_delay)"
        check = f"a['receivedAt']==a['wireComplete']+1+(257*(j+{policy})%640)"
    if policy != "fixed":
        edit(h, "byte['complete']+self.ack_delay", expr)
        edit(h, "hostReceiveDelayCycles=self.ack_delay", "nominalByteCycles=self.ack_delay")
        edit(b, "host['hostReceiveDelayCycles']==640", "host['nominalByteCycles']==640")
        edit(b, "a['wireComplete']==a['receivedAt']-640", "a['wireComplete'] and " + check)
    # This point is after the complete simulator trial. slots comes from
    # the existing joint observer and cannot affect scheduling.
    marker = (
        "            assert bytes.fromhex(row['actualCommands']['inputHex'])==frames(mode,feed)"
    )
    edit(
        f,
        marker,
        marker
        + f"""
            from ack_phase import report
            report(row,slots,{policy!r})""",
    )


def track(e):
    events = [(v["cycle"], v["kind"], v["delta"]) for v in e["publications"]]
    events += [(v["cycle"], "pulse", v["sign"]) for v in e["pulses"]]
    assert len(set(t for t, _, _ in events)) == len(events)
    net = lead = phys = low = high = single = dense = start = running = peak = 0
    for t, kind, v in sorted(events):
        before = net + lead - phys
        if kind == "pulse":
            assert abs(v) == 1 and v * before > 0
            phys += v
        elif kind == "lead":
            lead += v
        else:
            assert kind in ("base", "ecmp")
            net += v
        p = net + lead - phys
        assert lead >= 0
        if p != before:
            if abs(before) == 1:
                single = max(single, t - start)
            start = t
        if abs(before) >= 2 and (abs(p) < 2 or before * p < 0):
            dense = max(dense, t - running)
        if abs(p) >= 2 and (abs(before) < 2 or before * p < 0):
            running = t
        low = min(low, phys - net)
        high = max(high, phys - net)
        peak = max(peak, abs(p))
    assert lead == 0 and net == phys == e["nominalSteps"] == e["signedPhysicalSteps"]
    assert peak == e["maximumObservedPending"]
    return dict(peak=peak, physicalMinusBase=[low, high], singleton=single, multiple=dense)


def limits(reads, prior, tx):
    """Relax host waits to zero, preserve wire credit and RX selections.

    For byte i the previous idle slot must be missed. If the preceding
    slot selected byte i-1, forbid only overlapping arrivals. For an
    uninterrupted packet, all 22 start constraints apply to one time.
    This is conditional on the trace. Do not extrapolate to new slots.
    """
    assert len(reads) == len(prior) == 22 * len(tx) == 5632
    byte, packet = [], []
    for i, (arrival, read) in enumerate(reads):
        j, k = divmod(i, 22)
        p = prior[i]
        last = reads[i - 1][1] - 33 if i else -1
        assert last <= p < read - 33
        release = tx[j - 5] if j >= 5 else 0
        floor = max(release + 616 + 640 * k, p + 1 if p != last else 0)
        byte.append(max(floor, byte[-1] + 640 if i else 0))
        if k == 0:
            start = packet[-1] + 640 if packet else 0
        start = max(start, floor - 640 * k)
        if k == 21:
            packet.extend(start + 640 * l for l in range(22))
    assert all(x <= y <= a <= r - 33 for x, y, (a, r) in zip(byte, packet, reads, strict=True))

    def margin(arrivals):
        return min(a + 1280 - r for a, (_, r) in zip(arrivals, reads, strict=True))

    return dict(byte=margin(byte), packet=margin(packet), actual=margin([a for a, r in reads]))


def report(row, slots, policy):
    host = row["hostCredit"]
    a = host["acknowledgements"]
    d = [x["receivedAt"] - x["wireComplete"] for x in a]
    assert len(d) == 256 and 1 <= min(d) <= max(d) <= 16000
    assert all(x["receivedAt"] <= y["receivedAt"] for x, y in zip(a, a[1:]))
    assert all(q["queued"] >= x["receivedAt"] for q, x in zip(host["commands"][5:], a))
    if policy in ("0", "256", "512"):
        assert max(d) <= 640 and len(set(d)) == 256
    reads = [[q["complete"], q["readComplete"]] for q in row["actualRx"]["byteReads"]]
    indices = [bisect_left(slots, r - 33) for _, r in reads]
    assert all(slots[i] + 33 == r for i, (_, r) in zip(indices, reads))
    prior = [slots[i - 1] if i else -1 for i in indices]
    rx = limits(reads, prior, [x["wireComplete"] for x in a])
    assert rx["actual"] > 0
    import packet_phase

    packet_phase.confirm(reads)
    print(
        "ACKPHASE",
        json.dumps(
            dict(
                policy=policy,
                delays=len(set(d)),
                rx=rx,
                e=track(row["extrusion"]),
                releaseProof=False,
            )
        ),
        flush=True,
    )
