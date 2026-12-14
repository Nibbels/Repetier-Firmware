// Actual-source emergency-prefix regression cases. All expected outcomes
// also hold without the optimization; no assertion or setup reads its counter.
void prefixReplayAfterSnapshot() {
    if (!prefixReplayAppend.empty()) {
        const auto bytes = prefixReplayAppend;
        prefixReplayAppend.clear();
        rxFeed(bytes); // actual RX ISR, after the production snapshot was taken
    }
}

void prefixReplayAfterClassification() {
    if (prefixReplayLoss) {
        prefixReplayLoss = false;
        rxByte(0, _BV(DOR0)); // actual RX ISR, before resetFromSerial's loss fence
    }
}

void prefixReplayExpectReset() {
    bool reset = false;
    try {
        GCodeInput::serviceEmergencyInput();
    } catch (const EmergencyReached&) {
        reset = true;
    }
    assert(reset && "completed emergency must be detected at this service visit");
}

void prefixReplayExpectQuiet() {
    bool reset = false;
    try {
        GCodeInput::serviceEmergencyInput();
    } catch (const EmergencyReached&) {
        reset = true;
    }
    assert(!reset && "untrusted preceding frame must prevent emergency admission");
}

void emergencyPrefixReplay(const std::string& scenario) {
    if (scenario.compare(0, 13, "prefix-split-") == 0) {
        const std::string kind = scenario.substr(13);
        std::string command;
        if (kind == "v1") command = binary({0x82, 0, 112});
        else if (kind == "nv1") command = binary({0x83, 0, 6, 9, 112});
        else if (kind == "v2") command = binary({0x82, 16, 0, 0, 112, 0});
        else if (kind == "nv2") command = binary({0x83, 16, 0, 0, 6, 9, 112, 0});
        else if (kind == "tab") command = "m\t+00112\n";
        else if (kind == "space") command = "M 112\r";
        else if (kind == "sign") command = "m+112\n";
        else if (kind == "zero") command = "M0112\n";
        else assert(false);
        // Wrap directly between the two inspected bytes. False markers in
        // a comment must neither trigger a reset nor hide the real frame.
        const std::string comment = ";mQ\x82\x90\n";
        rxFeed(std::string(127 - comment.size(), '\n'));
        canonicalRead();
        rxFeed(comment);
        prefixReplayExpectQuiet();
        for (size_t i = 0; i + 1 < command.size(); ++i) {
            rxByte(command[i]);
            prefixReplayExpectQuiet();
        }
        rxByte(command.back());
        prefixReplayExpectReset();
    } else if (scenario == "prefix-preview-partial") {
        rxFeed("M1");
        prefixReplayExpectQuiet();
        assert(!frame.length && !GCodeInput::peekCurrentCommand() && replies.empty());
        rxFeed("12\n");
        prefixReplayExpectReset();
    } else if (scenario == "prefix-binary-snapshot") {
        // Independent V2 M112 wire oracle: Fletcher over the six payload
        // bytes is 03/40. Canonical parsing already owns the known header.
        const std::string emergency("\x82\x10\x00\x00\x70\x00\x03\x40", 8);
        rxFeed(std::string(122, '\n'));
        canonicalRead();
        assert(!UsbSerial::available() && UsbSerial::snapshotReceive().tail == 122);
        rxFeed(emergency.substr(0, 4));
        canonicalRead();
        assert(frame.length == 4 && frame.binary && frame.expectedLength == 8);
        assert(std::memcmp(frame.bytes, emergency.data(), 4) == 0);
        assert(!UsbSerial::available() && UsbSerial::snapshotReceive().tail == 126);
        assert(!GCodeInput::peekCurrentCommand() && replies.empty() && !dispatchedCommands);

        // These three bytes cross 126 -> 127 -> 0. The final checksum byte
        // arrives at index 1 only after the production snapshot was taken.
        rxFeed(emergency.substr(4, 3));
        const auto before = UsbSerial::snapshotReceive();
        assert(before.tail == 126 && before.size == 3);
        prefixReplayAppend = emergency.substr(7);
        prefixReplayExpectQuiet();
        const auto after = UsbSerial::snapshotReceive();
        assert(prefixReplayAppend.empty() && after.tail == 126 && after.size == 4);
        assert(frame.length == 4 && frame.binary && frame.expectedLength == 8);
        assert(std::memcmp(frame.bytes, emergency.data(), 4) == 0);
        assert(!GCodeInput::peekCurrentCommand() && replies.empty() && !dispatchedCommands);
        prefixReplayExpectReset(); // the next fixed snapshot includes byte eight
    } else if (scenario == "prefix-consume-refill") {
        rxFeed("G1 X1\nG1 X2\n");
        prefixReplayExpectQuiet();
        canonicalRead(); // consume the first six bytes only
        rxFeed("M112\nG1X3\n");
        prefixReplayExpectReset();
    } else if (scenario == "prefix-aba") {
        rxFeed(std::string(10, '\n'));
        prefixReplayExpectQuiet();
        const auto before = UsbSerial::snapshotReceive();
        canonicalRead();
        rxFeed(std::string(118, '\n'));
        canonicalRead(); // exactly 128 canonical byte reads in total
        assert(!UsbSerial::available());
        rxFeed("M112\n" + std::string(5, '\n'));
        const auto after = UsbSerial::snapshotReceive();
        assert(before.tail == after.tail && before.size == after.size);
        prefixReplayExpectReset();
    } else if (scenario == "prefix-resync") {
        startChecked();
        // The prefix scan sees the malformed frame AND 50 stale raw bytes.
        rxFeed(damagedPacket(2, false) + std::string(50, '\n'));
        prefixReplayExpectQuiet();
        visitAt(1);
        assert(recovery.phase() == ReplayPhase::Sending && UsbSerial::resyncPending());
        assert(!UsbSerial::available());
        rxFeed("M112\n"); // quarantine must drop these bytes
        assert(!UsbSerial::available());
        assert(txDrain() == resend2);
        visitAt(1);
        assert(recovery.phase() == ReplayPhase::Waiting);

        // A stale count without the discard reset equals the fresh remaining
        // snapshot after the expected frame is read. It would skip this M112.
        const auto expected = checkedPacket(2, false);
        const auto emergency = numbered("N3 M112");
        assert(expected.size() + emergency.size() < 50);
        rxFeed(expected + emergency +
               std::string(50 - expected.size() - emergency.size(), '\n'));
        visitAt(2);
        assert(recovery.phase() == ReplayPhase::Healthy);
        assert(txDrain() == "ok 2\r\n");
        prefixReplayExpectReset();
    } else if (scenario == "prefix-append") {
        rxFeed("G1 X1\n");
        prefixReplayAppend = "M112\n";
        prefixReplayExpectQuiet(); // the sampled prefix predates the append
        assert(prefixReplayAppend.empty() && UsbSerial::snapshotReceive().size == 11);
        prefixReplayExpectReset();
    } else if (scenario == "prefix-loss") {
        rxFeed(std::string(12, '\n'));
        prefixReplayExpectQuiet();
        rxFeed("M112\n");
        prefixReplayLoss = true;
        prefixReplayExpectQuiet();
        assert(!prefixReplayLoss); // require the late injection to have run
        assert(UsbSerial::lossFlags() == _BV(DOR0) && GCodeInput::transportFailed());
    } else if (scenario == "prefix-no-read") {
        assert(UsbSerial::read() == -1);
        canonicalRead();
        rxFeed("G1 X1\nG1 X2\n");
        canonicalRead();
        canonicalRead();
        assert(commandQueue.full());
        rxFeed("G1 X3\n");
        prefixReplayExpectQuiet();
        const auto before = UsbSerial::snapshotReceive();
        canonicalRead(); // FIFO guard must leave the RX bytes in place
        const auto after = UsbSerial::snapshotReceive();
        assert(before.tail == after.tail && before.size == after.size);
        rxFeed("M112\n");
        prefixReplayExpectReset();
    } else if (scenario == "prefix-hostile-prefix") {
        // Bare M112 makes suffix-only classification observably wrong. A
        // numbered/checksummed M112 would lose its N field when cropped and
        // might be rejected merely because its checksum no longer matches.
        rxFeed(damagedPacket(1, false) + "M112\n");
        prefixReplayExpectQuiet();
        assert(!GCodeInput::peekCurrentCommand() && replies.empty());
    } else {
        assert(false && "unknown emergency-prefix replay case");
    }
}
