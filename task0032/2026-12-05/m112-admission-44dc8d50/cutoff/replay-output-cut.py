"""Run each actual AVR M112 body to its watchdog park with live GPIO latches."""
import argparse
import json
import sys
import tempfile
import zipfile
from pathlib import Path

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")


def replay(directory, board, fixed):
    from linked_motion import CPU, Image

    with tempfile.TemporaryFile() as temp:
        with zipfile.ZipFile(temp, "w") as archive:
            for name in ("symbols.txt", "disassembly.txt", "build/Repetier.ino.hex"):
                archive.write(directory / board / name, board + "/" + name)
        img = Image(temp, board)
    name = "Commands::emergencyStop()"
    entry = img.symbols[name]
    parks = sorted(pc for pc, (_, op, args, _) in img.code.items() if
                   entry <= pc < entry + img.sizes[name] and op == "rjmp" and args == (".-2",))
    assert len(parks) == 2
    class ReachedWatchdog(Exception):
        pass

    class StopAtWatchdog(dict):
        def __getitem__(self, pc):
            if pc == parks[0]:
                raise ReachedWatchdog
            return super().__getitem__(pc)

    img.code = StopAtWatchdog(img.code)
    cpu = CPU(img)
    def ram_name(part):
        name, = [n for n in img.symbols if part in n and img.symbols[n] >= 0x800200]
        return name
    dual = board in ("RF2000", "RF2000v2")
    # ELF .data initializers (AVR layout) and CRT-cleared .bss.
    target_offset = 11  # pwmIndex/type/pin, cutoff, sensor raw, measured float
    tool_bytes = img.sizes["extruder"] // (2 if dual else 1)
    ctrl_bytes = img.sizes["heatedBedController"]
    assert (tool_bytes, ctrl_bytes) == (100, 71)
    target_values = [cpu.get(img.addr("extruder") + i * tool_bytes + tool_bytes - ctrl_bytes + target_offset, 4)
                     for i in range(2 if dual else 1)] + [cpu.get(img.addr("heatedBedController") + target_offset, 4)]
    assert not any(target_values)
    for q in (ram_name("commandQueue"), "PrintLine::queue"):
        address, size = img.addr(q), img.sizes[q]
        assert img.addr("__bss_start") <= address and address + size <= img.addr("__bss_end")
        assert not any(cpu.mem[address:address + size])
    guards = (ram_name("watchdogStarted"), ram_name("watchdogActive"))
    for n in guards:
        cpu.symput(n, 1)
    cpu.sreg = 0x80
    steps = [(0x31, 0), (0x31, 6), (0x10b if board == "RF1000" else 0x31, 3), (0x22, 4)]
    enables = [(0x2b, 7), (0x31, 2), (0x108, 0), (0x22, 2)]
    if dual:
        steps.append((0x28, 1))
        enables.append((0x28, 7))
    heat = [(0x25, 4)]
    if board != "RF2000-X44":
        heat.append((0x102, 5 if board == "RF1000" else 6))
    if board != "RF1000":
        heat.append((0x2e, 2))
    accessories = [(0x22, 5), (0x22, 3)]
    if board != "RF1000":
        accessories.extend([(0x102, 3), (0x102, 4), (0x102, 5), (0x2e, 5),
                            (0x28, 4), (0x31, 4)])
        if board != "RF2000-X44":
            accessories.append((0x28, 5))
        cpu.put(0xa0, 0xa8) # three Timer4 PWM connections active
    for port, bit in heat + steps + enables + accessories:
        cpu.mem[port] |= 1 << bit
    cpu.put(0x6e, 7)
    cpu.put(0x6f, 2)
    cpu.put(0x71, 2)
    try:
        cpu.run(entry, 200)
    except ReachedWatchdog:
        pass
    else:
        raise AssertionError((board, "runtime reset did not park"))
    def high(pins):
        return sum(bool(cpu.get(port) & (1 << bit)) for port, bit in pins)
    observed = dict(heatersHigh=high(heat), stepLatchesHigh=high(steps), driveEnablesHigh=high(enables),
                    accessoriesHigh=high(accessories), risingStepEdges=sum(value for _,value,_ in cpu.edges),
                    timer0Mask=cpu.get(0x6e),timer1Mask=cpu.get(0x6f),timer3Mask=cpu.get(0x71),
                    timer4PwmConnectedMask=cpu.get(0xa0) & 0xa8, toolAndBedTargetsAtBoot=target_values)
    assert not cpu.flag(7) and cpu.symget(guards[1]) == 0
    assert not observed["heatersHigh"] and not observed["risingStepEdges"] and not observed["timer3Mask"]
    assert observed["driveEnablesHigh"] == (0 if fixed else len(enables))
    assert observed["stepLatchesHigh"] == (0 if fixed else len(steps))
    assert observed["accessoriesHigh"] == (0 if fixed else len(accessories))
    assert observed["timer0Mask"] == (0 if fixed else 3)
    assert observed["timer1Mask"] == (0 if fixed else 2)
    assert observed["timer4PwmConnectedMask"] == (0 if fixed or board == "RF1000" else 0xa8)
    if board == "RF2000-X44":
        observed["dedicatedCoolerX44High"] = bool(cpu.get(0x28) & 32)
        assert observed["dedicatedCoolerX44High"] == fixed
    return observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    sys.path.insert(0,str(args.source / "tools/avr-motion-diagnostics"))
    print(json.dumps({board: {label: replay(path, board, fixed)
                     for label, path, fixed in (("baseline", args.baseline, False), ("candidate", args.candidate, True))}
                     for board in BOARDS}, indent=2))
