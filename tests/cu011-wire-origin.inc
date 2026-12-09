// Separate CU011 cases inserted into the canonical serial test translation unit.
// Input bits and ACK oracles are independent literals, not production masks.
namespace {
std::string cu011Packet(uint16_t line, bool v2, bool marked, bool stop,
                        bool withX=false, uint16_t g=1) {
    std::string bytes;
    const uint16_t primary=uint16_t((stop ? 0x0083 : 0x0085) |
        (v2 ? 0x1000 : 0) | (marked ? 0x4000 : 0) | (withX ? 8 : 0));
    appendU16(bytes,primary);
    if(v2)appendU16(bytes,0);
    appendU16(bytes,line);
    if(v2)appendU16(bytes,stop?112:g);
    else bytes+=char(stop?112:g);
    if(withX)appendFloat(bytes,float(line)+0.25f);
    return withBinaryChecksum(bytes);
}
void cu011Wire(const std::string& mode) {
    const bool v2=mode.size()>=2 && mode.substr(mode.size()-2)=="v2";
    const bool marked=mode.find("marked")!=std::string::npos;
    if(mode=="ascii" || mode=="v1" || mode=="v2" ||
       mode=="marked-v1" || mode=="marked-v2") {
        GCode* first=nullptr;
        for(uint16_t n=1;n<=8;++n) {
            const uint16_t g=n&1;
            // Deliberately poison ONLY the vacant slot before actual decoding.
            // Neither ASCII nor Binary may inherit stale origin on publication.
            auto& vacant=commandQueue.writeSlot();
#if CU011_BASELINE_ORIGIN
            vacant.internalCommand=true;
#endif
            const auto packet=mode=="ascii"
                ? numbered("N"+std::to_string(n)+" G"+std::to_string(g)+" X"+std::to_string(n)+".25")
                : cu011Packet(n,v2,marked,false,true,g);
            rxFeed(packet);
            GCodeInput::readFromSerial();
            assert(txDrain()=="ok "+std::to_string(n)+"\r\n" && replies.empty());
            auto* command=GCodeInput::peekCurrentCommand();
            assert(command==&vacant && command->hasN() && command->N==n);
            assert(command->hasG() && command->G==g && !command->hasM());
            assert(command->hasX() && command->X==float(n)+0.25f);
            assert(command->isV2()==v2);
#if CU011_BASELINE_ORIGIN
            assert(!command->internalCommand);
#endif
            if(n==1)first=command;
            assert((command==first)==bool((n-1)%GCODE_BUFFER_SIZE==0));
            // Reserved bit accepted by the permissive healthy decoder does
            // NOT establish a verified replay stream or an internal command.
            const auto expected=marked ? ReplayMode::None :
                mode=="ascii" ? ReplayMode::Ascii : ReplayMode::Binary;
            assert(checkedStream==expected && recovery.phase()==ReplayPhase::Healthy);
            canonicalLoop();
            assert(dispatchedCommands==n && !GCodeInput::peekCurrentCommand());
            assert(replies.empty() && !transportStops && !GCodeInput::transportFailed());
        }
    } else if(mode=="resend-v1" || mode=="resend-v2") {
        startResend(true);
        // Same expected sequence, valid Fletcher, unsupported primary bit.
        rejectCandidate(std::string(31,'\0')+cu011Packet(2,v2,true,false));
        // A clean retransmission of that sequence is still accepted.
        rxFeed(std::string(31,'\0')+cu011Packet(2,v2,false,false));
        GCodeInput::readFromSerial();
        assert(txDrain()=="ok 2\r\n" && replies.empty());
        auto* command=GCodeInput::peekCurrentCommand();
        assert(command && command->N==2 && command->G==1);
        assert(recovery.phase()==ReplayPhase::Healthy && checkedStream==ReplayMode::Binary);
        canonicalLoop();
        assert(dispatchedCommands==1 && !GCodeInput::peekCurrentCommand() && !transportStops);
    } else if(mode.compare(0,5,"full-")==0) {
        for(uint16_t n=1;n<=GCODE_BUFFER_SIZE;++n) {
            rxFeed(cu011Packet(n,v2,false,false));
            GCodeInput::readFromSerial();
            assert(txDrain()=="ok "+std::to_string(n)+"\r\n");
        }
        auto* front=GCodeInput::peekCurrentCommand();
        assert(front && commandQueue.full());
        rxFeed(cu011Packet(GCODE_BUFFER_SIZE+1,v2,marked,true));
        bool reset=false;
        try { GCodeInput::serviceEmergencyInput(); }
        catch(const EmergencyReached&) { reset=true; }
        assert(reset==!marked);
        assert(commandQueue.full() && GCodeInput::peekCurrentCommand()==front);
        assert(serialReceive.lastLineNumber==GCODE_BUFFER_SIZE);
        assert(!dispatchedCommands && !transportStops && txDrain().empty() && replies.empty());
    } else {
        assert(mode=="free-marked-stop-v1" || mode=="free-marked-stop-v2");
        rxFeed(cu011Packet(1,v2,true,true));
        // The free-FIFO canonical special-command path must also reject the
        // unsupported marker, not execute M112 or publish it as ordinary work.
        GCodeInput::serviceEmergencyInput();
        GCodeInput::readFromSerial();
        assert(GCodeInput::transportFailed() && !GCodeInput::peekCurrentCommand());
        assert(!dispatchedCommands && txDrain().empty() && replies.empty());
        canonicalLoop();
        assert(transportStops==1 && !dispatchedCommands);
    }
    std::printf("CU011 wire origin %s PASS\n",mode.c_str());
}
}
