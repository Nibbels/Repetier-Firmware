// Each process starts with empty queues, fresh UART and reset policy clocks.
// The simulated host owns the original byte string. A valid checksum and
// sequence alone cannot establish that a real host returned the same bytes.
namespace RecoveryReplay {
std::string move(const std::string& mode, unsigned line) {
    if (mode == "ascii")
        return numbered("N" + std::to_string(line) + " G1 X" + std::to_string(line));
    const auto lo = uint8_t(line), hi = uint8_t(line >> 8);
    if (mode == "v1")
        return binary({0x85, 0, lo, hi, 1});
    assert(mode == "v2");
    return binary({0x85, 0x10, 0, 0, lo, hi, 1, 0});
}

void stoppedAt(unsigned line) {
    assert(GCodeInput::transportFailed() && serialReceive.lastLineNumber == line);
    Commands::commandLoop();
    Commands::commandLoop();
    assert(transportLocked && transportStops == 1);
    assertQuiet();
}

// A parser fault cannot defer dispatch while it still needs that dispatch
// to release storage for its own reply. Never force a policy transition.
void storage(bool text) {
    const unsigned pending = text ? 1 : 2;
    rxFeed(text ? numbered("N1 M117 retained message") : move("ascii", 1) + move("ascii", 2));
    for (unsigned i = 1; i <= pending; ++i) {
        visitAt(0);
        assert(txDrain() == "ok " + std::to_string(i) + "\r\n");
    }
    const auto original = move("ascii", pending + 1);
    auto damaged = original;
    damaged[damaged.size() - 2] ^= 1;
    rxFeed(damaged);
    visitAt(201);
    assert(!receiveReady() && !GCodeInput::dispatchDeferred() && UsbSerial::available());
    assert(!recovery.requests() && txDrain().empty());
    if (text) assert(GCodeInput::peekCurrentCommand()->text == std::string("retained message"));
    else assert(commandQueue.full());
    Commands::commandLoop();
    assert(dispatchedCommands == 1 && receiveReady());
    Commands::commandLoop();
    assert(dispatchedCommands == 1 && GCodeInput::dispatchDeferred());
    assert(txDrain() == "\r\nResend:" + std::to_string(pending + 1) + "\r\nok\r\n");
    rxFeed(original);
    Commands::commandLoop();
    assert(txDrain() == "ok " + std::to_string(pending + 1) + "\r\n");
    Commands::commandLoop();
    assert(dispatchedCommands == pending + 1 && !GCodeInput::peekCurrentCommand() && !transportStops);
}

// Waiting started at 2 ms. Neither a partial reply nor a visit just
// before expiry can restart the response window or the request budget.
void repeatPartial(const std::string& sync, const std::string& original, unsigned cut, bool retry) {
    for (unsigned attempt = 1; attempt <= 3; ++attempt) {
        const auto deadline = 2 + 2000 * attempt;
        visitAt(deadline - 1);
        assert(recovery.phase() == ReplayPhase::Waiting && recovery.requests() == attempt);
        assert(frame.length == cut && txDrain().empty() && !GCodeInput::peekCurrentCommand());
        visitAt(deadline);
        if (attempt == 3) {
            assert(recovery.cause() == ResendPolicy::Cause::Exhausted);
            stoppedAt(1);
            return;
        }
        assert(txDrain() == resend2 && recovery.requests() == attempt + 1);
        visitAt(deadline);
        assert(recovery.phase() == ReplayPhase::Waiting && !frame.length);
        rxFeed(sync + (retry ? original : original.substr(0, cut)));
        visitAt(deadline + 1);
        if (retry) return;
    }
}

// The response interval starts at the observed UDR handoff. A slowly
// retiring request must still finish its prefix within the sending budget.
void handoff(const std::string& mode, uint32_t start, uint32_t delay, bool buffered, bool stalled) {
    rxFeed(move(mode, 1));
    visitAt(start - 1);
    assert(txDrain() == "ok 1\r\n" && replies.empty());
    expectN(1);
    const auto original = move(mode, 2);
    auto damaged = original;
    damaged[damaged.size() - (mode == "ascii" ? 2 : 1)] ^= 1;
    rxFeed(damaged);
    visitAt(start);
    assert(replies == (mode == "ascii" ? "" : "Error:Wrong checksum\r\n"));
    replies.clear();
    assert(recovery.phase() == ReplayPhase::Sending && recovery.requests() == 1);
    const auto prefix = resend2.size() - 4;
    for (unsigned i = 0; i + 1 < prefix; ++i) {
        clockMs = start + (i + 1) * 150;
        USART0_UDRE_vect();
        assert(UDR0 == uint8_t(resend2[i]) && UsbSerial::resyncPending());
        visitAt(clockMs);
        assert(recovery.phase() == ReplayPhase::Sending);
    }
    visitAt(start + 1993);
    assert(recovery.phase() == ReplayPhase::Sending && UsbSerial::resyncPending());
    if (stalled) {
        visitAt(start + delay);
        assert(recovery.cause() == ResendPolicy::Cause::TxStall);
        assert(txDrain() == resend2.substr(prefix - 1));
        stoppedAt(1);
        return;
    }
    // A buffered answer can already be in the ring at the first poll.
    // The marker itself carries no timestamp of its interrupt.
    clockMs = start + delay - (buffered ? 5 : 0);
    USART0_UDRE_vect();
    assert(UDR0 == '\n' && !UsbSerial::resyncPending());
    assert(txDrain() == "ok\r\n");
    const auto answer = (mode == "ascii" ? std::string() : std::string(31, '\0')) + original;
    if (buffered) {
        rxFeed(answer);
        visitAt(start + delay);
    } else {
        visitAt(start + delay);
        if (delay < 2000) assert(recovery.phase() == ReplayPhase::Waiting);
        rxFeed(answer);
        visitAt(start + delay + 5);
    }
    if (delay >= 2000) {
        assert(recovery.cause() == ResendPolicy::Cause::TxStall && "late handoff must time out");
        assert(recovery.requests() == 1 && !GCodeInput::peekCurrentCommand());
        stoppedAt(1);
        return;
    }
    assert(txDrain() == "ok 2\r\n" && recovery.phase() == ReplayPhase::Healthy);
    Commands::commandLoop();
    assert(dispatchedCommands == 1 && !transportStops && !GCodeInput::peekCurrentCommand());
}

// Real numbered V2 G1 commands and a credit-limited host burst. The first
// dispatch waits for a move slot with both command slots already occupied.
void fullMotion(const std::string& test) {
    auto packet = [](unsigned n) {
        std::string payload;
        for (auto v : {0x11cdu, 0u, n, 1u}) appendU16(payload, v);
        for (float v : {float(n), float(n)/16, 6000.0f}) appendFloat(payload, v);
        return withBinaryChecksum(payload);
    };
    rxFeed(packet(1) + packet(2));
    canonicalRead();
    canonicalRead();
    assert(commandQueue.full() && replies == "ok 1\r\nok 2\r\n");
    replies.clear();
    std::string burst;
    for (unsigned n=3; n<=7; ++n) burst += packet(n);
    assert(burst.size()==110 && burst.size()<=UsbSerial::hostReceiveCredit);
    assert(burst.size()+22>UsbSerial::hostReceiveCredit);
    arrivingDuringWait = burst;
    if (test=="resend") arrivingDuringWait[21] ^= 1;
    if (test=="emergency") arrivingDuringWait = packet(3) + binary({0x83,0x10,0,0,4,0,112,0});
    queueWaitDOR = test=="loss";
    clockMs = 1998;
    replayWaitState = Processing;
    replayBlockingWait = MotionWaitReplay::active = true;
    try {
        canonicalLoop();
    } catch (const EmergencyReached&) {
        assert(test=="emergency" && blockingWaitVisits==1 && commandQueue.full());
        assert(!dispatchedCommands && replies.empty());
        return;
    }
    replayBlockingWait = MotionWaitReplay::active = false;
    assert(test!="emergency" && serialReceive.lastLineNumber==2);
    if (queueWaitDOR) {
        assert(transportStops==1 && transportLocked && !dispatchedCommands);
        assert(MotionWaitReplay::queue.visits==1 && UsbSerial::lossFlags()==_BV(DOR0));
        canonicalLoop();
        assertQuiet();
        return;
    }
    assert(blockingWaitVisits==4 && replies=="busy: processing\r\n");
    assert(dispatchedCommands==1 && GCodeInput::peekCurrentCommand()->N==2);
    assert(GCodeInput::peekCurrentCommand()->X==2 && !GCodeInput::dispatchDeferred());
    assert(UsbSerial::snapshotReceive().size==burst.size());
    replies.clear();
    if (test=="resend") {
        canonicalLoop();
        assert(replies=="Error:Wrong checksum\r\n\r\nResend:3\r\nok\r\n");
        assert(dispatchedCommands==1 && GCodeInput::dispatchDeferred());
        assert(!UsbSerial::available() && serialReceive.lastLineNumber==2);
        replies.clear();
        // Synchronization grants no ACK or dispatch. Replay the burst
        // separately so neither group exceeds advertised host credit.
        rxFeed(std::string(31, '\0'));
        canonicalLoop();
        assert(replies.empty() && dispatchedCommands==1 && GCodeInput::dispatchDeferred());
        rxFeed(burst);
    }
    for (unsigned n=3; n<=7; ++n) {
        canonicalLoop();
        assert(replies=="ok "+std::to_string(n)+"\r\n");
        replies.clear();
        auto* next=GCodeInput::peekCurrentCommand();
        assert(dispatchedCommands==n-1 && next && next->N==n && next->X==n);
        assert(next->hasE() && next->E==float(n)/16);
    }
    canonicalLoop();
    assert(dispatchedCommands==7 && extrusionRequests==7 && !GCodeInput::peekCurrentCommand());
    assert(!UsbSerial::available() && !GCodeInput::transportFailed() && replies.empty());
}

// A real host retains the unacknowledged originals across the 16-bit wrap.
// The unnumbered ok after Resend does not release a slot in that window.
void wrapWindow(bool v2, unsigned split) {
    auto packet = [v2](uint16_t line) {
        std::string bytes;
        appendU16(bytes, v2 ? 0x11cd : 0x01cd);
        if (v2) appendU16(bytes, 0);
        appendU16(bytes, line);
        bytes += '\1';
        if (v2) bytes += '\0';
        for (float v : {float(line), float(line)/16, 3600.0f}) appendFloat(bytes, v);
        return withBinaryChecksum(bytes);
    };
    rxFeed("N65534 M110\n");
    readReply("ok\r\n");
    rxFeed(packet(65535));
    readReply("ok 65535\r\n");
    expectN(65535);
    const unsigned size = v2 ? 22 : 19;
    std::string original;
    for (unsigned n = 0; n < 5; ++n) original += packet(n);
    assert(original.size() == 5 * size && original.size() <= UsbSerial::hostReceiveCredit);
    auto damaged = original;
    damaged[size - 1] ^= 1;
    rxFeed(damaged);
    readReply("Error:Wrong checksum\r\n\r\nResend:65536\r\nok\r\n");
    assert(recovery.phase() == ReplayPhase::Sending && recovery.expected() == 65536);
    assert(!UsbSerial::available() && !GCodeInput::peekCurrentCommand());
    readReply("");
    const std::string sync(64, '\0');
    for (unsigned wrong : {65535u, 1u}) {
        rxFeed(sync + packet(wrong));
        readReply("");
        assert(recovery.phase() == ReplayPhase::Waiting && recovery.requests() == 1);
        assert(serialReceive.lastLineNumber == 65535 && !GCodeInput::peekCurrentCommand());
    }
    // Split the sync and all five original commands at every byte boundary.
    // The test clock is fixed. These are service boundaries, not baud claims.
    const auto replay = sync + original;
    assert(split <= replay.size());
    unsigned accepted = 0;
    unsigned begin = 0;
    for (unsigned end : {split, unsigned(replay.size())}) {
        rxFeed(replay.substr(begin, end - begin));
        begin = end;
        while (UsbSerial::available()) {
            const auto before = UsbSerial::snapshotReceive().size;
            canonicalRead();
            assert(UsbSerial::snapshotReceive().size < before);
            auto* command = GCodeInput::peekCurrentCommand();
            if (!command) {
                assert(replies.empty());
                continue;
            }
            assert(accepted < 5 && command->hasN() && command->N == accepted);
            assert(command->hasG() && command->G == 1 && command->isV2() == v2);
            assert(command->hasX() && command->X == accepted);
            assert(command->hasE() && command->E == float(accepted)/16);
            assert(command->hasF() && command->F == 3600.0f);
            assert(replies == "ok " + std::to_string(accepted) + "\r\n");
            replies.clear();
            Commands::executeGCode(command);
            GCodeInput::popCurrentCommand();
            ++accepted;
        }
        assert(accepted == (end > sync.size() ? (end - sync.size()) / size : 0));
    }
    assert(accepted == 5 && dispatchedCommands == 5 && extrusionRequests == 5);
    assert(recovery.phase() == ReplayPhase::Healthy && !GCodeInput::transportFailed());
}

void run(const std::string& scenario) {
    if (scenario.compare(0,5,"move-")==0) return fullMotion(scenario.substr(5));
    if (scenario == "text" || scenario == "full") return storage(scenario == "text");
    const auto split = scenario.find('-'), end = scenario.rfind('-');
    const auto mode = scenario.substr(0, split);
    const auto test = scenario.substr(split + 1, end - split - 1);
    const unsigned cut = std::stoul(scenario.substr(end + 1));
    if (test == "window") return wrapWindow(mode == "v2", cut);
    if (test == "handoff" || test == "rollover" || test == "buffered" || test == "stalled") {
        handoff(mode, test == "rollover" ? 0xfffffc00u : 10u, cut, test == "buffered", test == "stalled");
        return;
    }
    const bool ascii = mode == "ascii", wrap = test == "wrap", delayed = test == "ordered";
    const unsigned first = wrap ? 65535 : 1;
    const unsigned last = wrap && !ascii ? 0 : first + 1;
    const auto sync = ascii ? std::string() : std::string(31, '\0');
    const auto original = move(mode, first + 1);
    if (!wrap) assert(original.size() == (ascii ? 12 : mode == "v1" ? 7 : 10));
    const auto request = "\r\nResend:" + std::to_string(first + 1) + "\r\nok\r\n";
    const auto ack = "ok " + std::to_string(first) + "\r\n";
    if (wrap) {
        rxFeed("N65534 M110\n");
        canonicalRead();
        assert(replies == "ok\r\n");
        replies.clear();
    }
    if (delayed)
        for (unsigned n = 0; n < 63; ++n) assert(UsbSerial::tryWrite('q'));
    rxFeed(move(mode, first));
    visitAt(0);
    assert(serialReceive.lastLineNumber == first && !dispatchedCommands);
    assert(checkedStream == (ascii ? ReplayMode::Ascii : ReplayMode::Binary));
    if (!delayed) {
        assert(txDrain() == ack && replies.empty());
        expectN(first);
    }
    const bool ordinary = test == "idle" || test == "rest" || test == "wire" || test == "ring";
    if (!ordinary) {
        auto damaged = original;
        damaged[damaged.size() - (ascii ? 2 : 1)] ^= 1;
        rxFeed(damaged);
        if (delayed) {
            visitAt(1);
            assert(pendingAck.pending && GCodeInput::dispatchDeferred());
            assert(recovery.phase() == ReplayPhase::Healthy && txDrain() == std::string(63, 'q'));
        }
        visitAt(2);
        // Com diagnostics drain the actual TX bytes into the same transcript.
        drainCanonicalTx();
        const auto diagnostic = ascii ? "" : "Error:Wrong checksum\r\n";
        assert(replies == (delayed ? ack : std::string()) + diagnostic + request);
        replies.clear();
        assert(recovery.phase() == ReplayPhase::Sending && recovery.requests() == 1);
        assert(recovery.expected() == first + 1 && serialReceive.lastLineNumber == first);
        if (delayed) expectN(first);
        visitAt(2);
        assert(recovery.phase() == ReplayPhase::Waiting && !GCodeInput::peekCurrentCommand());
    }
    if (test == "wire" || test == "replaywire") {
        const uint8_t flags[] = {_BV(FE0), _BV(DOR0), _BV(UPE0)};
        const auto pos = cut / 3;
        assert(pos < original.size());
        rxFeed((ordinary ? std::string() : sync) + original.substr(0, pos));
        visitAt(3);
        rxByte(original[pos], flags[cut % 3]);
        rxFeed(original.substr(pos + 1) + sync + original);
        assert(UsbSerial::lossFlags() == flags[cut % 3]);
        stoppedAt(first);
        return;
    }
    if (test == "ring" || test == "replayring") {
        rxFeed(std::string(UsbSerial::receiveCapacity, 'q'));
        assert(!UsbSerial::lossFlags());
        rxFeed(original);
        assert(UsbSerial::lossFlags() == 1);
        stoppedAt(first);
        return;
    }
    if (cut) {
        assert(cut < original.size());
        rxFeed((ordinary ? std::string() : sync) + original.substr(0, cut));
        visitAt(3);
        visitAt(203);
        assert(!GCodeInput::transportFailed() && frame.length == cut);
        assert(serialReceive.lastLineNumber == first && !GCodeInput::peekCurrentCommand() && txDrain().empty());
        if (test == "idle") {
            visitAt(204);
            assert(!recovery.requests() && recovery.cause() == ResendPolicy::Cause::Unreplayable);
            stoppedAt(first);
            return;
        }
        if (test == "rest") {
            rxFeed(original.substr(cut));
            visitAt(204);
        } else {
            assert(test == "retry" || test == "exhaust");
            repeatPartial(sync, original, cut, test == "retry");
            if (test == "exhaust") return;
        }
    } else {
        assert(wrap || delayed || test == "before" || test == "after");
        injectBefore = test == "before";
        injectAfter = test == "after";
        rxFeed(sync + original);
        visitAt(3);
        if (test == "before" || test == "after") {
            assert(UsbSerial::lossFlags() == _BV(DOR0));
            assert(bool(GCodeInput::peekCurrentCommand()) == (test == "after"));
            stoppedAt(test == "after" ? last : first);
            return;
        }
    }
    assert(recovery.phase() == ReplayPhase::Healthy && !recovery.requests());
    assert(serialReceive.lastLineNumber == last && txDrain() == "ok " + std::to_string(last) + "\r\n");
    auto* code = GCodeInput::peekCurrentCommand();
    assert(code && code->N == uint16_t(last) && code->hasG() && code->G == 1);
    if (ascii) assert(code->hasX() && code->X == last);
    Commands::commandLoop();
    // Simulate an ACK lost beyond the UART. Identical retransmission must
    // elicit only a duplicate reply and no second dispatch.
    rxFeed(original);
    canonicalLoop();
    assert(replies == "skip " + std::to_string(last) + "\r\nok\r\n");
    assert(dispatchedCommands == 1 && !GCodeInput::peekCurrentCommand() && !transportStops);
}
} // namespace RecoveryReplay
