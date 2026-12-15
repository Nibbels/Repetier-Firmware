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
        rxFeed(std::string(255 - comment.size(), '\n'));
        canonicalRead();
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
        rxFeed(std::string(250, '\n'));
        canonicalRead();
        canonicalRead();
        assert(!UsbSerial::available() && UsbSerial::snapshotReceive().tail == 250);
        rxFeed(emergency.substr(0, 4));
        canonicalRead();
        assert(frame.length == 4 && frame.binary && frame.expectedLength == 8);
        assert(std::memcmp(frame.bytes, emergency.data(), 4) == 0);
        assert(!UsbSerial::available() && UsbSerial::snapshotReceive().tail == 254);
        assert(!GCodeInput::peekCurrentCommand() && replies.empty() && !dispatchedCommands);

        // These three bytes cross 254 -> 255 -> 0. The final checksum byte
        // arrives at index 1 only after the production snapshot was taken.
        rxFeed(emergency.substr(4, 3));
        const auto before = UsbSerial::snapshotReceive();
        assert(before.tail == 254 && before.size == 3);
        prefixReplayAppend = emergency.substr(7);
        prefixReplayExpectQuiet();
        const auto after = UsbSerial::snapshotReceive();
        assert(prefixReplayAppend.empty() && after.tail == 254 && after.size == 4);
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
    } else if (scenario == "prefix-full-refill") {
        rxFeed(std::string(255, '\n'));
        prefixReplayExpectQuiet();
        canonicalRead();
        assert(UsbSerial::snapshotReceive().size == 128);
        rxFeed(std::string(122, '\n') + "M112\n");
        assert(UsbSerial::snapshotReceive().size == 255);
        prefixReplayExpectReset();
    } else if (scenario == "prefix-aba") {
        rxFeed(std::string(10, '\n'));
        prefixReplayExpectQuiet();
        const auto before = UsbSerial::snapshotReceive();
        canonicalRead();
        rxFeed(std::string(246, '\n'));
        canonicalRead();
        canonicalRead(); // exactly 256 canonical byte reads in total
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

// Choose physical end cursor and unread count independently. Block the real
// parser with either a full FIFO or a borrowed display string. Every service
// up to the final byte must be quiet, including embedded M112 lookalikes.
void emergencyBacklog(unsigned count, unsigned head, unsigned mode, bool text) {
    const std::string queued = text ? "M117 keep this\n" : "G1 X1\nG1 X2\n";
    const auto tail = uint8_t(head - count);
    rxFeed(std::string(uint8_t(tail - queued.size()), '\n'));
    while (UsbSerial::available()) canonicalRead();
    rxFeed(queued);
    canonicalRead();
    if (!text) canonicalRead();
    const auto* front = GCodeInput::peekCurrentCommand();
    assert(front && (text ? frame.borrowedText : commandQueue.full()));
    assert(replies == (text ? "ok 0\r\n" : "ok 0\r\nok 0\r\n"));
    replies.clear();

    const auto v1 = binary({0x82, 0, 112});
    const auto v2 = binary({0x82, 16, 0, 0, 112, 0});
    const auto emergency = mode == 0 ? std::string("M112\n") : mode == 1 ? v1 : v2;
    const auto lookalikes = withBinaryChecksum(std::string("\x82\x90\0\0\x05\x75\0", 7) + v1)
        + "M117 M112\n;M112\n";
    const auto prefix = std::string(count - lookalikes.size() - emergency.size(), '\n') + lookalikes;
    rxFeed(prefix);
    prefixReplayExpectQuiet();
    for (unsigned i = 0; i + 1 < emergency.size(); ++i) {
        rxByte(emergency[i]);
        prefixReplayExpectQuiet();
    }
    rxByte(emergency.back());
    canonicalRead();
    const auto before = UsbSerial::snapshotReceive();
    assert(before.tail == tail && before.size == count && uint8_t(before.tail + before.size) == head);
    prefixReplayExpectReset();
    const auto after = UsbSerial::snapshotReceive();
    assert(after.tail == tail && after.size == count && !GCodeInput::transportFailed());
    assert(GCodeInput::peekCurrentCommand() == front && !dispatchedCommands && replies.empty() && txDrain().empty());
    if (text) assert(front->text == std::string("keep this"));
}
