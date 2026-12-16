#!/usr/bin/env python3
"""Supplemental foreground/ISR interleavings. Run with the checkout root as argument.

Uses the checkout's existing serial-protocol.py fixture, including its generated
firmware sections, test hooks and compiler options. Never edits the checkout.
The host owns the original checked packets. RX sizes above 127 deliberately
exceed normal host credit. Observing UDR handoff is not a wire timing proof.
"""
import argparse
from itertools import product
from pathlib import Path
import resource
import signal
import subprocess

PROBE = r"""
namespace Pressure {
std::string emergency(const std::string& mode, uint8_t line) {
    if (mode == "ascii") return numbered("N" + std::to_string(line) + " M112");
    if (mode == "v1") return binary({0x83,0,line,0,112});
    return binary({0x83,0x10,0,0,line,0,112,0});
}

void retire(const std::string& bytes) {
    for (unsigned char c : bytes) {
        assert(UsbSerial::transmitFree() != UsbSerial::transmitCapacity);
        USART0_UDRE_vect();
        assert(UDR0 == c);
    }
}

void fill(unsigned count) {
    while (count--) assert(UsbSerial::tryWrite('q'));
}

// Keep N1 resident. Verify it and N2 leave the real two-slot FIFO in order,
// or both remain undispatched when a terminal fault is detected.
void run(const std::string& mode, unsigned attempt, bool wrap, const std::string& test,
         unsigned delay) {
    using namespace RecoveryReplay;
    const bool ascii = mode == "ascii";
    const auto sync = ascii ? std::string() : std::string(31, '\0');
    const auto original = move(mode, 2);
    auto damaged = original;
    damaged[damaged.size() - (ascii ? 2 : 1)] ^= 1;
    const unsigned pendingDelay = test == "pending" ? delay : 1999;
    // Force 32-bit rollover inside the phase under test.
    uint32_t now = wrap ? 0u - 1000 - 2000 * (attempt - 1)
        - (test == "pending" ? 0 : pendingDelay) - (test == "ack" ? 1999 : 0) : 10u;
    rxFeed(move(mode, 1));
    visitAt(now - 1);
    assert(txDrain() == "ok 1\r\n" && replies.empty());
    rxFeed(damaged);
    visitAt(now);
    assert(replies == (ascii ? "" : "Error:Wrong checksum\r\n"));
    replies.clear();
    for (unsigned request = 1; request < attempt; ++request) {
        assert(recovery.phase() == ReplayPhase::Sending && recovery.requests() == request);
        assert(txDrain() == resend2);
        visitAt(now);
        // Neither the wrong sequence nor a special command can replace G1.
        rxFeed(sync + move(mode, 3));
        visitAt(now + 500);
        rxFeed(sync + emergency(mode, 2));
        visitAt(now + 1000);
        rxFeed(sync + damaged);
        visitAt(now + 1500);
        assert(replies.empty());
        visitAt(now + 1999);
        assert(recovery.phase() == ReplayPhase::Waiting && recovery.requests() == request);
        assert(GCodeInput::dispatchDeferred() && !dispatchedCommands);
        assert(serialReceive.lastLineNumber == 1 && !commandQueue.full() && txDrain().empty());
        now += 2000;
        if (request + 1 == attempt) fill(39); // 24 free, publication needs 25
        visitAt(now);
    }
    assert(recovery.phase() == ReplayPhase::Pending && recovery.requests() == attempt - 1);
    rxFeed(sync + original); // stale reply before the new request
    visitAt(now + 1998);
    assert(UsbSerial::available() && GCodeInput::dispatchDeferred());
    retire("q");
    now += pendingDelay;
    visitAt(now);
    if (pendingDelay >= 2000) {
        assert(recovery.cause() == ResendPolicy::Cause::TxStall && "late publication");
        assert(txDrain() == std::string(38, 'q'));
        return stoppedAt(1);
    }
    assert(recovery.phase() == ReplayPhase::Sending && recovery.requests() == attempt);
    assert(UsbSerial::resyncPending() && !UsbSerial::available());
    const unsigned prefix = resend2.size() - 4;
    retire(std::string(38, 'q') + resend2.substr(0, prefix - 1));
    visitAt(now + 1000);  // real TX progress, no resetting the handoff limit
    assert(UsbSerial::resyncPending());
    rxFeed(sync + original);
    assert(!UsbSerial::available() && !UsbSerial::lossFlags());
    clockMs = now + 1993;
    if (test == "wire") rxByte('x', delay == 0 ? _BV(FE0) : delay == 1 ? _BV(DOR0) : _BV(UPE0));
    if (test != "stuck") {
        retire("\n");
        assert(!UsbSerial::resyncPending());
    }
    const unsigned observe = test == "handoff" || test == "stuck" ? delay : 1999;
    std::string answer = sync + original;
    if (test == "rx") answer.resize(delay, '\n');
    if (test == "m112") answer += emergency(mode, 3);
    if (test == "split") {
        const auto stop = emergency(mode, 3);
        answer += stop.substr(0, stop.size() - 1);
    }
    fill(UsbSerial::transmitFree());  // keep control ok and any subsequent ACK ordered
    rxFeed(answer);
    now += observe;
    visitAt(now);
    auto expected = test == "stuck" ? "\nok\r\n" + std::string(58, 'q')
                                          : "ok\r\n" + std::string(59, 'q');
    if (test == "wire" || (test == "rx" && delay > 255)) {
        assert(UsbSerial::lossFlags() && txDrain() == expected);
        return stoppedAt(1);
    }
    if (observe >= 2000) {
        assert(recovery.cause() == ResendPolicy::Cause::TxStall && "late repeated handoff");
        assert(recovery.requests() == attempt && txDrain() == expected);
        return stoppedAt(1);
    }
    assert(recovery.phase() == ReplayPhase::Healthy && !recovery.requests());
    assert(serialReceive.lastLineNumber == 2 && commandQueue.full() && pendingAck.pending);
    assert(GCodeInput::peekCurrentCommand()->N == 1 && GCodeInput::dispatchDeferred());
    if (test == "m112" || test == "split") {
        if (test == "split") {
            Commands::commandLoop();
            assert(!dispatchedCommands && pendingAck.pending);
            rxByte(emergency(mode, 3).back());
        }
        bool reset = false;
        try { Commands::commandLoop(); } catch (const EmergencyReached&) { reset = true; }
        assert(reset && !dispatchedCommands && !transportStops && "M112 behind pending replay ACK");
        assert(txDrain() == expected);
        return;
    }
    if (test == "ack") {
        // One retired byte proves progress but does not fit the atomic ACK.
        retire("o");
        expected.erase(0, 1);
        visitAt(now + 1000);
        assert(pendingAck.pending);
        visitAt(now + delay);
        if (delay >= 2000) {
            assert(recovery.cause() == ResendPolicy::Cause::TxStall && "late ACK");
            assert(txDrain() == expected);
            return stoppedAt(2);
        }
    }
    Commands::commandLoop();
    assert(!dispatchedCommands && pendingAck.pending && txDrain() == expected);
    Commands::commandLoop();
    drainCanonicalTx(); // Com may drain the already-queued ACK before printing busy.
    const auto wire = replies; replies.clear();
    assert((wire == "ok 2\r\n" || wire == "ok 2\r\nbusy: processing\r\n") && !pendingAck.pending && dispatchedCommands == 1);
    assert(GCodeInput::peekCurrentCommand() && GCodeInput::peekCurrentCommand()->N == 2);
    Commands::commandLoop();
    assert(!GCodeInput::peekCurrentCommand() && dispatchedCommands == 2);
    assert(!transportStops && !GCodeInput::transportFailed() && txDrain().empty() && replies.empty());
}
} // namespace Pressure
"""

CASES = {
    "pending": (1999, 2000, 2001), "handoff": (1999, 2000, 2001),
    "stuck": (2000,), "rx": (127, 255, 256), "wire": (0, 1, 2),
    "m112": (0,), "split": (0,), "ack": (1999, 2000, 2001),
}


def negative_controls(compiler, tests, build, cpp, program):
    """Compile against one faulty private header at a time, require a specific failure."""
    header = (tests.parent / "Repetier" / "ResendPolicy.h").read_text()
    variants = (
        ("!checkHandoffDeadline(now)) return;",
         "(requests_ == 1 && !checkHandoffDeadline(now))) return;",
         "handoff", "late repeated handoff"),
        ("if (elapsed_ >= txStallMs)", "if (elapsed_ > txStallMs)",
         "pending", "late publication"),
        ("return pending && uint32_t(now - since_) >= ResendPolicy::txStallMs;",
         "return pending && uint32_t(now - since_) > ResendPolicy::txStallMs;",
         "ack", "late ACK"),
    )
    for old, new, case, message in variants:
        if header.count(old) != 1:
            raise RuntimeError(f"Mutation target changed: {old}")
        (build / "ResendPolicy.h").write_text(header.replace(old, new))
        subprocess.run(compiler + ["-I", tests, cpp, "-o", program], check=True)
        result = subprocess.run([program, "v2", "3", "1", case, "2000"],
                                capture_output=True, text=True, timeout=5)
        if result.returncode != -signal.SIGABRT or message not in result.stderr:
            raise RuntimeError(f"Unexpected result for {case}: {result.stderr}")
        print(f"PASS rejected mutant: {case}")


def probe(compiler, tests, build):
    source = (tests / "serial-protocol.cpp").read_text()
    start = "int main(int argc, char** argv) {"
    assert source.count(start) == 1
    entry = """
    if (argc == 6) {
        UsbSerial::begin();
        Pressure::run(argv[1], std::stoul(argv[2]), std::stoul(argv[3]), argv[4], std::stoul(argv[5]));
        return 0;
    }
"""
    cpp, program = build / "pressure.cpp", build / "pressure"
    cpp.write_text(source.replace(start, PROBE + start + entry))
    subprocess.run(compiler + ["-I", tests, cpp, "-o", program], check=True)
    total = 0
    for mode, attempt, wrap, case in product(("ascii", "v1", "v2"), (2, 3), (0, 1), CASES):
        for delay in CASES[case]:
            subprocess.run([program, mode, str(attempt), str(wrap), case, str(delay)],
                           check=True, timeout=5)
            total += 1
    print(f"PASS {total} repeated Resend cases (ASCII, v1, v2 / second, third / normal, wrap)")
    if args.mutants:
        negative_controls(compiler, tests, build, cpp, program)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument("--mutants", action="store_true", help="also test three deliberately faulty copies")
    args = parser.parse_args()
    fixture = args.checkout.resolve() / "tests" / "serial-protocol.py"
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    source = fixture.read_text()
    seam = '        subprocess.run(compiler + [str(tests / "serial-protocol.cpp"), "-o", str(replay)], check=True)'
    if source.count(seam) != 1:
        raise RuntimeError("Review updated serial-protocol.py fixture before reusing its setup")
    prefix = source.split(seam)[0]
    exec(compile(prefix + "        probe(compiler, tests, build)\nmain()\n", str(fixture), "exec"),
         {"__file__": str(fixture), "probe": probe})
