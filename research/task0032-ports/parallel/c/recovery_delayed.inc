// Two delayed PTY windows, followed by one line of a synchronized replay.
static_assert(UsbSerial::receiveCapacity==255 && UsbSerial::receiveVisitLimit==127 &&
              UsbSerial::hostReceiveCredit==127,"different transport");
static void recoveryWindow(const std::string& test) {
    const std::vector<std::string> windows[] = {PACKETS};
    const auto& w=windows[test[0]-'0'];
    const bool lost=test[1]=='L', poll=test[2]=='P';
    const auto keep=std::stoul(test.substr(3));
    auto frame=[&](unsigned n){ return w[n-47]; };
    auto join=[&](unsigned n,unsigned last){
        std::string result;
        for (;n<=last;++n) result+=frame(n);
        return result;
    };
    auto accept=[&](unsigned n){
        readReply("ok "+std::to_string(n)+"\r\n");
        auto* p=GCodeInput::peekCurrentCommand();
        assert(p && p->hasN() && p->N==n && !p->isV2());
        if (frame(n)[4]==105) assert(p->hasM() && p->M==105);
        else assert(p->hasG() && p->G==1);
        GCodeInput::popCurrentCommand();
        assert(recovery.phase()==ReplayPhase::Healthy && serialReceive.lastLineNumber==n);
    };
    rxFeed("N46 M110\n");
    readReply("ok\r\n");
    rxFeed(frame(47));
    accept(47);
    assert(checkedStream==ReplayMode::Binary);
    for (unsigned i=0;i<2;++i) {
        clockMs+=1001;
        readReply("wait\r\n");
    }
    auto trigger=frame(lost ? 49 : 48);
    if (!lost) trigger.back()^=1;
    const auto stale=join(lost ? 50 : 49,59);
    assert(keep<=stale.size());
    rxFeed(trigger);
    visitAt(clockMs+1);
    assert(replies==(lost ? "" : "Error:Wrong checksum\r\n"));
    replies.clear();
    assert(recovery.phase()==ReplayPhase::Sending && recovery.expected()==48);
    const std::string prefix="\r\nResend:48\r\n";
    for (unsigned i=0;i<prefix.size();++i) {
        assert(UsbSerial::resyncPending());
        if (i+1==prefix.size()) {
            rxFeed(stale.substr(0,stale.size()-keep));
            assert(!UsbSerial::available());
        }
        USART0_UDRE_vect();
        assert(UDR0==uint8_t(prefix[i]));
    }
    assert(!UsbSerial::resyncPending() && txDrain()=="ok\r\n");
    rxFeed(stale.substr(stale.size()-keep));
    assert(UsbSerial::snapshotReceive().size==keep);
    auto visit=[&](){
        readReply("");
        assert(recovery.phase()==ReplayPhase::Waiting && recovery.requests()==1);
        assert(!GCodeInput::peekCurrentCommand() && serialReceive.lastLineNumber==47);
    };
    if (poll) {
        assert(keep>172);
        visit();
        assert(UsbSerial::snapshotReceive().size==keep-127);
    }
    const auto base=keep-(poll ? 127 : 0);
    const auto retry=std::string(64,'\0')+frame(48);
    assert(retry.size()==83);
    for (unsigned i=0;i<retry.size();++i) {
        rxByte(retry[i]);
        assert(UsbSerial::lossFlags()==(base+i+1>255 ? 1 : 0));
    }
    if (base+retry.size()>255) {
        assert(!lost && !poll && test[0]=='0' && keep>172);
        assert(UsbSerial::snapshotReceive().size==255);
        RecoveryReplay::stoppedAt(47);
        return;
    }
    auto size=base+retry.size();
    while (size>127) {
        visit();
        size-=127;
        assert(UsbSerial::snapshotReceive().size==size);
    }
    accept(48);
    assert(!UsbSerial::available());
    // Fit each remaining group under the advertised byte credit.
    rxFeed(join(49,54));
    for (unsigned n=49;n<=59;++n) {
        accept(n);
        if (n==54) rxFeed(join(55,59));
    }
    assert(!UsbSerial::available() && !GCodeInput::peekCurrentCommand());
    assert(!GCodeInput::transportFailed() && !UsbSerial::lossFlags());
}
