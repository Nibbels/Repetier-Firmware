"""Finite RF2000 Solo stream with a common initial phase for heater and ADC.

Use the four pinned inputs of timer3_prefix.py followed by fixed, batch or
relaxed. Start the existing powered X44 Auto fixture at PWM zero, with
no previously granted heat. Keep its sensor values and calibrated demand.
No boot, cold object, live device, reset or global deadline claim.
"""

import sys
from unittest.mock import patch

import replay
from timer3_prefix import CANDIDATE, IMAGES


def run(policy):
    configure = replay.add_fixture

    def observed(loader, *args):
        configure(loader, *args)
        prepare = loader["specialize"]
        edit = loader["edit"]

        def instrument(*paths):
            tools = prepare(*paths)
            power = tools / "task0032/mesh_powered.py"
            edit(power, "c.mem[self.pwm]=204", "c.mem[self.pwm]=0")
            edit(power, "initialHeaterPwmPhase=204", "initialHeaterPwmPhase=0")
            per = tools / "task0032/peripheral_fixture.py"
            # Capture only the simulator's access stamps. No extra reads,
            # event changes or unmodeled instructions on the target.
            edit(per, "            return self.adc.read(addr, now, end)", """
            if addr == 0x7a:
                self.current.setdefault('adcControlReads', []).append((now, end))
            return self.adc.read(addr, now, end)""")
            edit(per, "            self.adc.write(addr, value, now)", """
            if addr == 0x7a:
                self.current.setdefault('adcControlWrites', []).append((now, value))
            self.adc.write(addr, value, now)""")
            feed = tools / "task0032-feed-margin.py"
            link = ("            from low_supply import analyze" if policy == "relaxed"
                    else "            from ack_phase import report")
            edit(feed, link, f"""            from solo_stream import inspect_stream
            inspect_stream(row, {policy!r})
{link}""")
            return tools

        loader["specialize"] = instrument
        loader["replay"].__globals__["specialize"] = instrument

    opts = ["--refill", "relaxed"] if policy == "relaxed" else ["--ack", policy]
    sys.argv[5:] = ["stream", "--port", "X44", "--speed", "98", *opts]
    # The unthrottled batch trace at PWM phase zero credits packet 224
    # at 24480000 (ACK 219). The seed-204 reference uses 24608000.
    # Pin the zero-phase origin without changing the 32-slot check,
    # 275 ms transmission hold or the subsequent host policy.
    ports = {"X44": (222, 24509473, 24480001)} if policy == "relaxed" else {}
    with patch.dict(replay.low_supply.PORTS, ports), patch.multiple(
        replay, QUALIFICATION=CANDIDATE.source, FIRMWARE=CANDIDATE.source,
        ELF=CANDIDATE.elf, HEX=CANDIDATE.hex_file, LISTING_BODY=CANDIDATE.listing,
        add_fixture=observed,
    ):
        replay.main()


def inspect_stream(row, policy):
    from solo_adc import check
    check(row, policy)


if __name__ == "__main__":
    if (not __debug__ or len(sys.argv) != 6 or IMAGES.get(sys.argv[4]) is not CANDIDATE
            or sys.argv[5] not in ("fixed", "batch", "relaxed")):
        raise SystemExit("Supply firmware, observer, archive, SHA-256, fixed/batch/relaxed")
    run(sys.argv[5])
