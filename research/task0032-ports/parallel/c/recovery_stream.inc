// Functional source test. No GPIO model or assumptions on the Pi's resend behaviour.
static void recoveryWindow(std::string test) {
    const std::vector<std::string> windows[] = {PACKETS};
    auto packets=windows[0];
    const bool other=test.find("v2-")==0;
    if(other){
        packets.at(229-15)=windows[1].at(0);
        test.erase(0,3);
    }
    const bool gap=test.find("missing-")==0;
    const bool duplicate=test=="duplicates";
    const bool noNext=test=="end";
    const auto target=duplicate || noNext ? 0u : unsigned(std::stoul(test.substr(test.find('-')+1)));
    const std::string sync(64,'\0');
    auto accept=[&](unsigned n) {
        readReply("ok "+std::to_string(n)+"\r\n");
        auto* p=GCodeInput::peekCurrentCommand();
        assert(p && p->hasN() && serialReceive.lastLineNumber==n);
        if(n==229)assert(p->hasM() && p->M==400 && p->isV2()==other);
        expectN(n);
        assert(!GCodeInput::peekCurrentCommand() && !GCodeInput::transportFailed());
        assert(recovery.phase()==ReplayPhase::Healthy && !UsbSerial::lossFlags());
    };
    rxFeed("N14 M110*22\n");
    readReply("ok\r\n");
    assert(checkedStream==ReplayMode::None);
    for(unsigned n=15;n<=232;++n) {
        auto packet=packets.at(n-15);
        if(noNext && n==232) {
            // No new evidence of the missing command reaches the receiver.
            readReply("");
            assert(serialReceive.lastLineNumber==231 && recovery.phase()==ReplayPhase::Healthy);
            assert(!GCodeInput::peekCurrentCommand());
            return;
        }
        if(n!=target) {
            rxFeed(packet);
            accept(n);
            if(duplicate) {
                rxFeed(packet);
                readReply("skip "+std::to_string(n)+"\r\nok\r\n");
                assert(!GCodeInput::peekCurrentCommand() && serialReceive.lastLineNumber==n);
                assert(!GCodeInput::transportFailed() && recovery.phase()==ReplayPhase::Healthy);
            }
            continue;
        }
        const bool ascii=n==229 && !other;
        const bool stop=n==15 || (!other && (n==230 || (gap ? n==228 : n==229)));
        if(gap)rxFeed(packets.at(n-14));
        else {
            auto bad=packet;
            bad.at(packet.size()-(ascii?2:1))^=1;
            rxFeed(bad);
        }
        std::string message;
        if(!gap && !ascii)message="Error:Wrong checksum\r\n";
        if(!stop)message+="\r\nResend:"+std::to_string(n)+"\r\nok\r\n";
        readReply(message);
        assert(serialReceive.lastLineNumber==n-1 && !GCodeInput::peekCurrentCommand());
        assert(!UsbSerial::lossFlags());
        if(stop){
            assert(recovery.cause()==ResendPolicy::Cause::Unreplayable);
            return RecoveryReplay::stoppedAt(n-1);
        }
        assert(recovery.expected()==n && recovery.requests()==1);
        rxFeed(sync+packet);
        if(gap && ascii) {
            readReply("");
            assert(recovery.phase()==ReplayPhase::Waiting && serialReceive.lastLineNumber==228);
            assert(!GCodeInput::peekCurrentCommand()); // Exhaustion covered by recovery_fault.
            return;
        }
        accept(n);
    }
    assert(serialReceive.lastLineNumber==232 && !GCodeInput::transportFailed());
}
