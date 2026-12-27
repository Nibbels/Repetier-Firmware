"""RF2000-X44. Observe every Timer1 epoch with the original warm Solo workload."""

from contextlib import contextmanager
from math import lcm
import sys
from unittest.mock import patch

import replay
import solo_stream
from timer3_prefix import CANDIDATE, IMAGES

NAME = "ZMotion::physicalClock_"
# First B due at TOV3+q, extended to the same numerical counter epoch.
# At the warm origin (TCNT0=0) its next visible flag is 65 ticks away.
RECOVERY, CALIBRATED = 15296, 14528
LAP = 1 << 24
KNOTS = (8, 17, 18, 19, 20, 45, 47)


def projection(prior, q):
    # This is a congruence, not a claim about a long physical uptime.
    # Joint recurrence of heater/cooler, ADC batches, compensation,
    # scan and temperature counters, assuming all B calls consumed ADC.
    period = lcm(256, 96, 125, 39, 391)
    residues = {period * k % 4096 for k in range(16)}
    assert period == 487968000 and residues == set(range(0, 4096, 256))
    assert prior in residues
    # 15040 is the uncalibrated phase of the relinked three-opening build.
    # #2995 with the calibrated bank and with the original saved bank.
    assert q in (RECOVERY, CALIBRATED, 15040, 14784, 15552)
    return (q - 65 * 64 + prior * 4096) % LAP


@contextmanager
def observe():
    from nested_e_linked import NestedE
    original = NestedE.run
    data = []

    def timer(clock, vector, entry, t1_elapsed=0, **kw):
        if vector != 17:
            return original(clock, vector, entry, t1_elapsed, **kw)
        c = clock.c
        before = c.symget(NAME, 4, signed=True), c.symget(NAME, 1, 4)
        top = c.get(0x88, 2)
        epoch = entry - t1_elapsed
        done = original(clock, vector, entry, t1_elapsed, **kw)
        after = c.symget(NAME, 4, signed=True), c.symget(NAME, 1, 4)
        x = sum(pin == "X" and value for pin, value, _ in c.edges)
        z = sum(pin == "Z" and value for pin, value, _ in c.edges)
        data.append((epoch, entry, done, top, c.get(0x88, 2), *before, *after, x, z))
        return done

    with patch.object(NestedE, 'run', timer):
        yield data


def align_compensation(tools, edit, phase):
    # Find a simultaneous residue for unchanged 39, 391, PWM, channel,
    # and Timer3 phases. This proves modular compatibility only.
    history = {29: 1, 91: 29}[phase] * 39 * 391 * 4096
    assert history % 125 == phase and (history + 4096) % 125 in (0, 62)
    assert all(history % n == 0 for n in (256, 96, 391, 39, 4096))
    per = tools / "task0032/peripheral_fixture.py"
    start = "        self.t0 = NormalTimer(8, 64, timer_phase % 64, ocr=(0, 64), old_equality=e_old_equality)"
    edit(per, start, f"""        assert c.symget('__vector_22::compensationCountdown') == 62
        assert not c.symget('__vector_22::longCompensationPeriod')
        c.symput('__vector_22::compensationCountdown', {(125 if phase>=62 else 62)-phase}, 1)
        c.symput('__vector_22::longCompensationPeriod', {int(phase>=62)}, 1)
{start}""")
    # Keep the initial WDI level of the prepared fixture. Check every
    # subsequent ping against its own 62/63-tick schedule.
    edit(per, "        assert len(wdi) == (pwm // 125)*2 + int(pwm % 125 >= 62)",
         f"""        pings = [i for i in range(1, pwm+1) if (i+{phase})%125 in (0,62)]
        assert 4096 in pings and len(pings) == len(wdi)
        for i,(stamp,_) in zip(pings,wdi):
            svc = self.services[22][i-1]
            assert svc['start'] < stamp < svc['end']""")


def run(knot, prior, q, phase=0, sweep=False, *, local_packet=None, local_poll=None):
    if local_poll is not None:
        assert (sweep, knot, prior, q, phase, local_packet, local_poll) == (
            "local-sweep", 17, None, None, 0, 123, 14154560)
    if local_packet is not None:
        assert sweep == "local-sweep" and not phase and 5 <= local_packet < 256
    if sweep == "terminal" and (knot, prior, q, phase) != (19, 0, CALIBRATED, 0):
        raise ValueError("The terminal witness requires knot 19, residue 0, q 14528 and phase 0")
    configure = replay.add_fixture
    origin = projection(prior, q) if prior is not None else 0
    completed = []

    def inspect(row, policy):
        from solo_adc import check
        assert policy == "batch"
        check(row, f"batch-knot-{knot}-t3-{origin}", origin=origin)
        completed.append(knot)

    def observed(loader, *args):
        configure(loader, *args)
        prepare = loader["specialize"]
        edit = loader["edit"]

        def with_joint(path, old, new, *rest):
            if "print('JOINT',board,mode,feed," in new:
                new = new.replace("            print('JOINT',board,mode,feed,",
                    f"""            from joint_analyze import analyze
            z_result = analyze(row, epochs, {knot}, slots, {origin}, {phase})
            joint_result = joint['analyze'](row, slots, frame_spacing=True)
            assert joint_result['creditSlack'] == 1280 - z_result['rx'][0] > 0
            assert not z_result['violations']
            print('JOINT',board,mode,feed,""")
                assert new.count("joint['analyze'](row,slots)") == 1
                new = new.replace("joint['analyze'](row,slots)", "joint_result")
            return edit(path, old, new, *rest)

        loader["replay"].__globals__["edit"] = with_joint

        def instrument(*paths):
            tools = prepare(*paths)
            if knot != 8:
                edit(tools / "task0032/slope_load.py", "xs=(8, 10, 12)",
                     f"xs={(knot, knot+2, knot+4)}")
            if origin:
                counter, divider = divmod(origin, 256)
                edit(tools / "task0032/peripheral_fixture.py",
                     "timer_phase=0, adc_phase=0, timer3_counter=0, adc_start_tie=",
                     f"timer_phase={divider}, adc_phase=0, timer3_counter={counter}, adc_start_tie=")
            if phase:
                assert prior == 0 and q == CALIBRATED
                align_compensation(tools, edit, phase)
            feed = tools / "task0032-feed-margin.py"
            edit(feed, "        def sample(*args,**kwargs):", """        from joint_z import observe
        def sample(*args,**kwargs):
            epochs.clear()""")
            edit(feed, "patch.object(stream,'trial',sample):", "observe() as epochs, patch.object(stream,'trial',sample):")
            if sweep in ("local-sweep", "local-whole", "local-stop"):
                if sweep == "local-stop":
                    import joint_trip
                    joint_trip.adapt(tools, edit)
                edit(feed, "            epochs.clear()", """            epochs.clear()
            from joint_extra import replace_inputs
            args = replace_inputs(*args)""")
            elif sweep and not phase:
                if sweep == "terminal":
                    import joint_terminal
                    joint_terminal.adapt(tools, edit)
                module = {"fault": "joint_fault", "local-cut": "joint_extra",
                          "terminal": "joint_terminal"}.get(sweep, "joint_loss")
                edit(feed, "        from packet_phase import protect",
                     f"        from {module} import install\n        install()\n        from packet_phase import protect")
            return tools

        loader["specialize"] = instrument
        loader["replay"].__globals__["specialize"] = instrument

    main = replay.main

    def options():
        if sweep and sweep != 'local-whole':
            assert knot == 19 or local_packet is not None
            # One extra ACK poll. The observed selection in the unshifted
            # phase-0 run implies a frame floor of 17280475 for byte 3388.
            # With compensation, center byte 3292 on the B4096 service.
            packet, poll = (149, 16767616) if phase else (154, 17279857)
            if local_packet is not None:
                packet = local_packet
            plain = sweep in ("fault", "terminal", "local-sweep", "local-cut", "local-stop")
            if local_poll is not None:
                assert origin == 0
                poll, plain = local_poll, False
            print("JOINT_SWEEP" if sweep not in ("local-sweep", "local-cut", "local-stop") else "LOCAL_EXPERIMENT",
                  knot, origin, phase, packet, None if plain else poll, flush=True)
            sys.argv.extend(["--packet", str(packet)])
            if not plain:
                sys.argv.extend(["--poll", str(poll)])
            else:
                assert not phase and origin == 10368
        main()

    with patch.object(replay, "add_fixture", observed), patch.object(
            solo_stream, "inspect_stream", inspect), patch.object(replay, "main", options):
        solo_stream.run("batch")
    assert completed == ([knot] if not sweep or sweep == "local-whole" else [])


if __name__ == "__main__":
    sweep = {"--fault": "fault", "--sweep": True, "--terminal": "terminal"}.get(sys.argv[-1], False)
    if sweep:
        sys.argv.pop()
    if (not __debug__ or len(sys.argv) not in (6, 8, 9) or IMAGES.get(sys.argv[4]) is not CANDIDATE
            or int(sys.argv[5]) not in KNOTS):
        raise SystemExit("Supply firmware, observer, archive, SHA-256, first knot [prior B residue and q [compensation phase]] [--sweep | --fault | --terminal]")
    run(int(sys.argv[5]), *(map(int, sys.argv[6:]) if len(sys.argv) >= 8 else (None, None)), sweep=sweep)
