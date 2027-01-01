// Extra source cases for V1 status and the numbered ASCII M400 boundary.
static void recoveryWindow(const std::string& test) {
    const std::vector<std::string> windows[] = {PACKETS};
    const auto& w = windows[0];
    const std::string sync(64, '\0'), diagnostic = "Error:Wrong checksum\r\n";
    auto request=[](unsigned n){ return "\r\nResend:"+std::to_string(n)+"\r\nok\r\n"; };
    auto damaged=[](std::string p){ p.back() ^= 1; return p; };
    auto accept=[](unsigned n){
        readReply("ok "+std::to_string(n)+"\r\n");
        expectN(n);
        assert(serialReceive.lastLineNumber==n && recovery.phase()==ReplayPhase::Healthy);
    };
    auto start=[&](unsigned n, const std::string& p){
        rxFeed("N"+std::to_string(n-1)+" M110\n");
        readReply("ok\r\n");
        rxFeed(p);
        accept(n);
        assert(checkedStream==ReplayMode::Binary);
    };
    auto stop=[&](unsigned n, ResendPolicy::Cause cause){
        assert(recovery.cause()==cause && !UsbSerial::lossFlags());
        RecoveryReplay::stoppedAt(n);
        assert(!statusCommands);
    };
    if (test=="missing-motion" || test=="bad-m400" || test=="bad-after" ||
        test=="missing-m400" || test=="good-closeout") {
        start(227,w[3]);
        if (test=="missing-motion") {
            rxFeed(w[5]);
            readReply("");
            return stop(227,ResendPolicy::Cause::Unreplayable);
        }
        rxFeed(w[4]);
        accept(228);
        if (test=="bad-m400") {
            auto bad = w[5];
            bad[bad.size()-2] ^= 1;
            rxFeed(bad);
            readReply("");
            return stop(228,ResendPolicy::Cause::Unreplayable);
        }
        if (test=="missing-m400") {
            rxFeed(w[6]); // The checked binary N230 proves a gap.
            readReply(request(229));
            for (unsigned i=1; i<=3; ++i) {
                readReply("");
                assert(recovery.phase()==ReplayPhase::Waiting && recovery.requests()==i);
                rxFeed(sync+w[5]); // Even a full synchronized, original ASCII N229.
                readReply("");
                assert(serialReceive.lastLineNumber==228 && !GCodeInput::peekCurrentCommand());
                clockMs+=2000;
                readReply(i==3 ? "" : request(229));
            }
            return stop(228,ResendPolicy::Cause::Exhausted);
        }
        rxFeed(w[5]);
        accept(229);
        assert(checkedStream==ReplayMode::Ascii);
        if (test=="bad-after") {
            rxFeed(damaged(w[6]));
            readReply(diagnostic);
            return stop(229,ResendPolicy::Cause::Unreplayable);
        }
        rxFeed(w[6]+w[7]);
        accept(230);
        accept(231);
        assert(checkedStream==ReplayMode::Binary);
        return;
    }
    start(57,w[0]);
    if (test=="missing-status") {
        rxFeed(w[2]);
        readReply(request(58));
        rxFeed(sync+w[1]+w[2]);
        accept(58);
        accept(59);
        return;
    }
    if (test=="bad-number") {
        auto wrong=w[1];
        wrong[2]^=1;
        rxFeed(wrong);
        readReply(diagnostic);
        return stop(57,ResendPolicy::Cause::Unreplayable);
    }
    if (test.find("wire-")==0) {
        const auto pos=test.rfind('-');
        const auto phase=test.substr(5,pos-5), error=test.substr(pos+1);
        if (phase!="healthy") {
            rxFeed(damaged(w[1]));
            visitAt(1);
            assert(replies==diagnostic && UsbSerial::resyncPending());
            replies.clear();
            if (phase=="open") assert(txDrain()==request(58));
        }
        const auto& events=w[error=="dor" ? 9 : 8];
        for (unsigned i=0; i<events.size(); i+=2) {
            uint8_t status=events[i+1];
            if (i==4 && error=="fe") status=_BV(FE0);
            if (i==4 && error=="upe") status=_BV(UPE0);
            rxByte(events[i],status);
        }
        if (phase=="locked") assert(txDrain()==request(58));
        assert(!UsbSerial::resyncPending());
        if (error!="normal") {
            const unsigned loss=error=="dor" ? _BV(DOR0) : error=="fe" ? _BV(FE0) : _BV(UPE0);
            assert(UsbSerial::lossFlags()==loss);
            assert(UsbSerial::snapshotReceive().size==(phase=="locked" ? 0 : 2));
            rxFeed(sync+w[1]+w[2]);
            RecoveryReplay::stoppedAt(57);
            assert(UsbSerial::lossFlags()==loss && !statusCommands);
            return;
        }
        rxFeed(phase=="healthy" ? w[1].substr(4) : sync+w[1]);
        accept(58);
        return;
    }
    rxFeed(damaged(w[1]));
    readReply(diagnostic+request(58));
    readReply(""); // Observe UDR handoff now.
    assert(recovery.phase()==ReplayPhase::Waiting);
    if (test.find("age-")==0) {
        const unsigned tail=std::stoul(test.substr(4)), age=std::stoul(test.substr(7));
        const auto old=w[2]+w[2]+w[2]; // 57 stale bytes, none can trigger synchronization.
        rxFeed(old.substr(old.size()-tail)+sync+w[1]);
        clockMs+=age;
        if (tail==56) accept(58);
        else if (age<2000) {
            readReply("");
            assert(UsbSerial::snapshotReceive().size==1);
            ++clockMs;
            accept(58);
        } else {
            readReply(request(58));
            assert(recovery.requests()==2 && !UsbSerial::available());
            rxFeed(sync+w[1]);
            accept(58);
        }
        return;
    }
    for (unsigned i=1; i<=3; ++i) {
        assert(recovery.phase()==ReplayPhase::Waiting && recovery.requests()==i);
        clockMs+=1999;
        if (i==3 && test=="retry-ok") {
            rxFeed(sync+w[1]);
            return accept(58);
        }
        rxFeed(sync+(i==1 ? w[2] : damaged(w[1])));
        readReply("");
        assert(serialReceive.lastLineNumber==57 && !GCodeInput::peekCurrentCommand());
        ++clockMs;
        readReply(i==3 ? "" : request(58));
        if (i<3) readReply("");
    }
    stop(57,ResendPolicy::Cause::Exhausted);
}
