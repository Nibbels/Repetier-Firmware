// Extra entry point for the frozen tests/serial-protocol.cpp fixture only.
// The normal serial suite runs separately on the integrated revision.
namespace ServerReplay {
std::string bytes(const std::string& hex) {
    std::string data;
    assert(hex.size() % 2 == 0);
    for(size_t i=0; i<hex.size(); i+=2) {
        unsigned b;
        assert(std::sscanf(hex.c_str()+i, "%02x", &b)==1);
        data += char(b);
    }
    return data;
}

void check(char** argv) {
    const unsigned n = std::stoul(argv[1]);
    const auto previous = bytes(argv[2]);
    const auto outstanding = bytes(argv[3]);
    const unsigned zeros = std::stoul(argv[4]);
    const unsigned count = std::stoul(argv[5]);
    const bool gap = count > 1;
    const std::string mode(argv[7]);
    const bool stale = mode.size()==38; // alternate response from the earlier cycle
    const auto answer = stale ? bytes(mode) : outstanding;
    const unsigned ack = uint16_t(n);
    assert(n>=2 && n+count<=65537 && zeros>=31 && zeros+outstanding.size()<=255);
    assert(count && !outstanding.empty() && outstanding.size()<=127);
    const auto first = outstanding.substr(0, BinaryFrame::size(
        reinterpret_cast<const uint8_t*>(outstanding.data())));
    // Establish the observed predecessor and a clean, trusted binary stream.
    rxFeed("N"+std::to_string(n-2)+" M110\n");
    canonicalRead();
    assert(replies=="ok\r\n");
    replies.clear();
    rxFeed(previous);
    visitAt(0);
    assert(txDrain()=="ok "+std::to_string(n-1)+"\r\n" && replies.empty());
    expectN(n-1);
    assert(checkedStream==ReplayMode::Binary);
    unsigned elapsed = 0;
    if(std::stoul(argv[6])) {
        assert(gap);
        visitAt(1000);
        assert(txDrain().empty() && replies.empty());
        elapsed = 1100;
        visitAt(elapsed);
        drainCanonicalTx();
        assert(replies=="wait\r\n");
        replies.clear();
    }
    // Either a wrong checksum or the complete disappearance of a line,
    // with its valid successor already present. No physical loss flag.
    if(gap) {
        rxFeed(outstanding.substr(first.size()));
    } else {
        auto damaged = first;
        damaged.back() ^= 1;
        rxFeed(damaged);
    }
    visitAt(elapsed+1);
    drainCanonicalTx();
    const auto prefix = gap ? "" : "Error:Wrong checksum\r\n";
    assert(replies==std::string(prefix)+"\r\nResend:"+std::to_string(n)+"\r\nok\r\n");
    replies.clear();
    assert(recovery.phase()==ReplayPhase::Sending && recovery.requests()==1);
    assert(!GCodeInput::peekCurrentCommand() && !dispatchedCommands && !UsbSerial::available());
    visitAt(elapsed+2);
    assert(recovery.phase()==ReplayPhase::Waiting);
    // Worst batching for this observed resend: queue zeros and the whole
    // previously outstanding window at once, then inspect each admission.
    rxFeed(std::string(zeros, '\0')+answer);
    for(unsigned i=0; i<count; ++i) {
        visitAt(elapsed+100+i);
        assert(recovery.phase()==ReplayPhase::Healthy && !recovery.requests());
        assert(serialReceive.lastLineNumber==ack+i && txDrain()=="ok "+std::to_string(ack+i)+"\r\n");
        auto* code = GCodeInput::peekCurrentCommand();
        assert(code && code->N==ack+i);
        if(stale || mode=="wrap" || mode=="reuse") {
            assert(code->hasG() && code->G==1 && code->hasX() && code->hasE() && code->hasF());
            assert(code->X==(mode=="reuse"?.5f:.25f) && code->E==0.f && code->F==3600.f);
            if(stale) {
                std::printf("COUNTEREXAMPLE prior N15 X0.25 accepted instead of X0.5 under replay of stale data\n");
                return; // observation of queue admission only
            }
        } else if(mode=="damaged" || gap) {
            assert(code->hasG() && code->G==1 && code->hasX() && code->hasE() && code->hasF());
            assert(code->X==(33+i)/4.f && code->E==(33+i)/64.f && code->F==3600.f);
        } else {
            assert(code->hasM() && code->M==221 && code->hasS() && code->S==100);
        }
        // Keep this a direct test of the RX/ACK and dispatch entry paths.
        Commands::executeGCode(GCodeInput::peekCurrentCommand());
        GCodeInput::popCurrentCommand();
        assert(dispatchedCommands==i+1 && !transportStops);
    }
    assert(!UsbSerial::available() && !GCodeInput::peekCurrentCommand());
    rxFeed(first);
    canonicalLoop();
    assert(replies=="skip "+std::to_string(ack)+"\r\nok\r\n");
    assert(dispatchedCommands==count && !GCodeInput::peekCurrentCommand() && !transportStops);
    std::printf("PASS firmware replay N%u, %u admissions and dispatches, duplicate skipped\n", n, count);
}
}
