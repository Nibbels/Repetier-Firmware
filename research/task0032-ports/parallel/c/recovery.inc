// Extra cases for the temporary serial-protocol.cpp fixture only.
static_assert(UsbSerial::receiveCapacity == 255 && UsbSerial::receiveVisitLimit == 127 &&
              UsbSerial::hostReceiveCredit == 127, "different transport");
static void recoveryWindow(const std::string& scenario) {
    const std::vector<std::string> windows[] = {PACKETS};
    const auto& w = windows[std::stoul(scenario)];
    const auto pos = scenario.rfind(':');
    const auto mode = scenario.substr(2, pos-2);
    const auto keep = std::stoul(scenario.substr(pos+1));
    const bool v2 = uint8_t(w[1][1]) & 16;
    const unsigned start = uint8_t(w[1][v2 ? 4 : 2]);
    auto ack = [](unsigned n){ return "ok "+std::to_string(n)+"\r\n"; };
    rxFeed("N"+std::to_string(start-2)+" M110\n");
    readReply("ok\r\n");
    rxFeed(w[0]);
    readReply(ack(start-1));
    expectN(start-1);
    assert(checkedStream==ReplayMode::Binary);
    std::string burst;
    for (unsigned i=1; i<w.size(); ++i) burst += w[i];
    const auto stale = burst.substr(w[1].size());
    const std::string sync(64, '\0');
    assert(keep<=stale.size() && burst.size()<=UsbSerial::hostReceiveCredit);
    auto damaged = w[1];
    damaged.back() ^= 1;
    rxFeed(damaged);
    visitAt(1);
    assert(replies=="Error:Wrong checksum\r\n");
    replies.clear();
    assert(recovery.phase()==ReplayPhase::Sending && recovery.expected()==start);
    assert(GCodeInput::dispatchDeferred() && !UsbSerial::available());
    const auto request = "\r\nResend:"+std::to_string(start)+"\r\n";
    for (unsigned i=0; i<request.size(); ++i) {
        assert(UsbSerial::resyncPending());
        // Split the old suffix on the last write of the resend prefix to UDR.
        if (i+1==request.size()) {
            rxFeed(stale.substr(0,stale.size()-keep));
            assert(!UsbSerial::available());
        }
        USART0_UDRE_vect();
        assert(UDR0==uint8_t(request[i]));
    }
    assert(!UsbSerial::resyncPending());
    rxFeed(stale.substr(stale.size()-keep));
    assert(UsbSerial::snapshotReceive().size==keep && txDrain()=="ok\r\n");
    assert(serialReceive.lastLineNumber==start-1 && !GCodeInput::peekCurrentCommand());
    if (mode=="poll") {
        readReply("");
        assert(!UsbSerial::available() && recovery.phase()==ReplayPhase::Waiting);
    }
    const auto replay = sync + (mode=="one" ? w[1] : burst);
    const auto demand = replay.size() + (mode=="poll" ? 0 : keep);
    for (unsigned i=0; i<replay.size(); ++i) {
        rxByte(replay[i]);
        assert(UsbSerial::lossFlags()==(i+1+demand-replay.size()>255 ? 1 : 0));
    }
    if (demand>255) {
        assert(UsbSerial::snapshotReceive().size==255 && recovery.requests()==1);
        RecoveryReplay::stoppedAt(start-1);
        assert(!statusCommands);
        return;
    }
    assert(UsbSerial::snapshotReceive().size==demand);
    unsigned moves=0, status=0, extruding=0;
    for (unsigned i=1; i<w.size(); ++i) {
        const auto n = start+i-1;
        if (i==1 && demand-replay.size()+sync.size()+w[1].size()>127) {
            readReply("");
            assert(UsbSerial::snapshotReceive().size==demand-127);
            assert(recovery.phase()==ReplayPhase::Waiting && recovery.requests()==1);
            assert(!GCodeInput::peekCurrentCommand() && serialReceive.lastLineNumber==start-1);
        }
        readReply(ack(n));
        auto* p = GCodeInput::peekCurrentCommand();
        assert(p && p->hasN() && p->N==n && bool(p->isV2())==v2);
        if (w[i][v2 ? 6 : 4]==105) { assert(p->hasM() && p->M==105); ++status; }
        else { assert(p->hasG() && p->G==1); ++moves; extruding += bool(uint8_t(w[i][0])&64); }
        assert(recovery.phase()==ReplayPhase::Healthy && !GCodeInput::dispatchDeferred());
        Commands::executeGCode(p);
        GCodeInput::popCurrentCommand();
        if (mode=="one" && i==1) rxFeed(stale);
    }
    assert(moves==dispatchedCommands && status==statusCommands && extruding==extrusionRequests);
    assert(!UsbSerial::available() && !GCodeInput::peekCurrentCommand() && !GCodeInput::transportFailed());
    const auto last = start+w.size()-2;
    assert(serialReceive.lastLineNumber==last);
    rxFeed(w[1]); // Valid duplicate after recovery must not redispatch.
    readReply("skip "+std::to_string(start)+"\r\nok\r\n");
    assert(serialReceive.lastLineNumber==last && !GCodeInput::peekCurrentCommand());
}
