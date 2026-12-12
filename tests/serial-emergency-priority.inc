// All test bytes enter through the production USART RX interrupt. A thrown
// EmergencyReached records the existing reset boundary without resetting the host.
void emergencyPriority(const std::string& mode) {
    const std::string ascii=numbered("N3 M112");
    const std::string v2=binary({0x83,0x10,0,0,3,0,112,0});

    if (mode=="alias-free" || mode=="mixed-free" || mode=="panel-free" || mode=="false-xor-free") {
        const std::string packet=mode=="alias-free" ? numbered("N1 M65648") :
            mode=="mixed-free" ? binary({0x87,0x10,0,0,1,0,112,0,1,0}) :
            mode=="panel-free" ? numbered("N1 M117 says M112") : std::string("N1 M112*0\n");
        rxFeed(packet);
        canonicalLoop(); // any reset escapes the fixture and fails the process
        assert(dispatchedCommands == unsigned(mode=="panel-free"));
        return;
    }
    if (mode=="resend" || mode=="terminal") {
        if (mode=="resend") startResend();
        else thermalLocked=true;
        rxFeed(numbered("N2 M112"));
        replayBlockingWait=true;
        replayWaitState=WaitHeater;
        Commands::checkForPeriodicalActions(WaitHeater);
        canonicalLoop();
        assert(mode=="resend" ? recovery.phase()==ReplayPhase::Waiting : thermalLocked);
        assert(!dispatchedCommands && !GCodeInput::peekCurrentCommand());
        return;
    }

    if (mode=="partial") {
        // The ordinary parser owns a partial frame when the blocking wait begins.
        rxFeed("M1");
        canonicalRead();
        assert(frame.length==2 && !GCodeInput::peekCurrentCommand());
        rxFeed("12");
        replayBlockingWait=true;replayWaitState=Processing;
        Commands::checkForPeriodicalActions(Processing);
        rxByte('\n');
        try {
            for (unsigned visit=0;visit<UsbSerial::receiveCapacity;++visit)
                Commands::checkForPeriodicalActions(Processing);
        } catch (const EmergencyReached&) {
            assert(!dispatchedCommands && replies.empty());
            return;
        }
        assert(false && "completed split M112 was missed during a blocking wait");
    }

    if (mode=="dwell" || mode=="heater") {
        const bool dwell=mode=="dwell";
        rxFeed(numbered(dwell ? "N1 G4 P10000" : "N1 M116")+numbered("N2 G1 X2"));
        canonicalRead(); canonicalRead();
        assert(commandQueue.full() && replies=="ok 1\r\nok 2\r\n");
        replayBlockingWait=true;
        replayWaitState=dwell ? Processing : WaitHeater;
        // Issue M112 only after dispatch is inside the production wait loop.
        arrivingDuringWait=dwell ? ascii : v2;
        try {
            canonicalLoop();
        } catch (const EmergencyReached&) {
            assert(blockingWaitVisits && !dispatchedCommands && commandQueue.full());
            assert(!Printer::inactivity.waitActive()); // actual RAII wait unwound
            return;
        }
        assert(false && "M112 returned to outer dispatch from a blocking wait");
    }

    const bool borrowed=mode=="borrowed";
    const std::string start="M3900\n";
    const std::string queued=borrowed ? numbered("N1 M117 keep this M112 text") :
        numbered("N1 G1 X1")+numbered("N2 G1 X2");
    // The next incoming packet begins at byte index 126 and wraps the RX ring.
    const unsigned padding=(126+128-(start.size()+queued.size())%128)%128;
    rxFeed(std::string(padding,'\n'));
    canonicalRead();
    assert(!UsbSerial::available() && replies.empty());
    rxFeed(start); canonicalLoop();
    assert(hostZOffsetScan && scanStarts==1);
    rxFeed(queued);
    canonicalLoop();
    if (!borrowed) canonicalLoop();
    const auto* front=GCodeInput::peekCurrentCommand();
    assert(front && front->N==1 && (borrowed ? frame.borrowedText : commandQueue.full()));
    if (borrowed) assert(front->text==std::string("keep this M112 text"));
    const std::string initialReplies=borrowed ? "ok 0\r\nok 1\r\n":"ok 0\r\nok 1\r\nok 2\r\n";
    assert(replies==initialReplies && !dispatchedCommands);

    if (mode=="scan-ascii" || mode=="scan-v2" || borrowed) {
        const std::string emergency=mode=="scan-v2" ? v2 : borrowed ? numbered("N2 M112") : ascii;
        rxFeed(emergency.substr(0,emergency.size()-1));
        canonicalLoop();
        assert(!dispatchedCommands && replies==initialReplies);
        rxByte(emergency.back());
        try {
            for (unsigned visit=0;visit<UsbSerial::receiveCapacity;++visit) canonicalLoop();
        } catch (const EmergencyReached&) {
            assert(hostZOffsetScan && !dispatchedCommands && replies==initialReplies);
            assert(GCodeInput::peekCurrentCommand()==front);
            if (borrowed) assert(front->text==std::string("keep this M112 text"));
            return;
        }
        assert(false && "scan blocked a complete serial M112");
    }

    if (mode=="prior-g-alias" || mode=="prior-t-alias" || mode=="prior-t-param-alias"
        || mode=="prior-panel-domain-text" || mode=="prior-ignored-primary"
        || mode=="prior-g1" || mode=="prior-panel" || mode=="prior-binary" || mode=="prior-extensions" || mode=="bare-extension" || mode=="prior-v1"
        || mode=="prior-unchecked-binary-switch" || mode=="prior-checked-binary-switch"
        || mode=="prior-repeat-n" || mode=="prior-mixed-untagged" || mode=="prior-m206" || mode=="prior-m3009" || mode=="prior-m3902" || mode=="prior-m3904"
        || mode=="prior-m206-alias" || mode=="prior-m112-alias" || mode=="reset-line-mode" || mode=="reset-alias-mode" || mode=="negative-reset-alias-mode" || mode=="duplicate-mode" || mode=="gap-before-stop"
        || mode=="marked-bad-prior" || mode=="binary-high-ext" || mode=="alias-full" || mode=="mixed-full" || mode=="ordinary-m112-text-prefix") {
        const std::string m117=numbered("N3 M117 ordinary M112 text");
        const std::string binaryG1=binary({0x85,0x10,0,0,3,0,1,0});
        bool wanted=true;
        std::string packet;
        if (mode=="prior-g1") packet=numbered("N3 G1 X3")+numbered("N4 M112");
        else if (mode=="prior-panel") packet=m117+numbered("N4 M112");
        else if (mode=="prior-panel-domain-text") packet=numbered("N3 M117 T256 G65537 M65648")+numbered("N4 M112");
        else if (mode=="prior-ignored-primary") packet=numbered("N3 G1 M65536")+numbered("N4 M112");
        else if (mode=="prior-binary") packet=binaryG1+numbered("N4 M112");
        else if (mode=="prior-extensions")
            // J's float bytes intentionally spell M112; only the real
            // subsequent complete command may trigger the reset.
            packet=binary({0x85,0x10,2,0,3,0,1,0,'M','1','1','2'})+numbered("N4 M112");
        else if (mode=="bare-extension") {
            wanted=false;
            packet=binary({0x83,0x10,2,0,3,0,112,0,0,0,0,0});
        }
        else if (mode=="prior-v1") packet=binary({0x85,0,3,0,1})+binary({0x83,0,4,0,112});
        else if (mode=="prior-checked-binary-switch") packet=binaryG1+numbered("N4 G1 X1")+"M112\n";
        else if (mode=="ordinary-m112-text-prefix") packet=m117+binaryG1+numbered("N4 M112");
        else if (mode=="prior-m3904") {
            // Z used to fail M3904's command-specific field rule. The retired
            // command is now an ordinary unknown M frame ahead of N4 M112.
            for (const char c : numbered("N3 M3904 Z1")) {
                rxByte(c);
                canonicalLoop(); // A reset from this frame alone fails the test.
            }
            assert(!dispatchedCommands && replies==initialReplies && commandQueue.full());
            packet=numbered("N4 M112");
        }
        else {
            wanted=false;
            if (mode=="prior-g-alias") packet=numbered("N3 G65537")+numbered("N4 M112");
            else if (mode=="prior-t-alias") packet=numbered("N3 T256")+numbered("N4 M112");
            else if (mode=="prior-t-param-alias") packet=numbered("N3 M104 S180 T256")+numbered("N4 M112");
            else if (mode=="prior-repeat-n") packet=numbered("N3 T0 N7")+numbered("N4 M112");
            else if (mode=="prior-mixed-untagged") packet=numbered("N3 F200 M206 Z1")+numbered("N4 M112");
            else if (mode=="prior-m206" || mode=="prior-m206-alias" || mode=="prior-m3009" || mode=="prior-m3902" || mode=="prior-m112-alias") {
                const std::string m = mode=="prior-m206" ? "206" : mode=="prior-m3009" ? "3009" :
                    mode=="prior-m3902" ? "3902" :
                    mode=="prior-m206-alias" ? "65742" : "65648";
                packet=numbered("N3 M"+m+" Z1")+numbered("N4 M112");
            } else if (mode=="reset-line-mode") packet=binaryG1+numbered("N4 M110")+"M112\n";
            else if (mode=="reset-alias-mode") packet=binaryG1+numbered("N4 M65646")+"M112\n";
            else if (mode=="negative-reset-alias-mode") packet=binaryG1+numbered("N4 M-65426")+"M112\n";
            else if (mode=="duplicate-mode") packet=binaryG1+numbered("N3 G1 X4")+"M112\n";
            else if (mode=="gap-before-stop") packet=numbered("N7 G1 X7")+numbered("N8 M112");
            else if (mode=="marked-bad-prior") packet=numbered("N+3 M117 t")+numbered("N4 M112");
            else if (mode=="binary-high-ext") packet=binary({0x84,0x10,0,0x80,1,0,0,0,0,0})+numbered("N4 M112");
            else if (mode=="prior-unchecked-binary-switch") packet=binaryG1+"M112\n";
            else if (mode=="alias-full") packet=numbered("N3 M65648");
            else packet=binary({0x87,0x10,0,0,3,0,112,0,1,0});
        }
        for (auto c:packet) {
            rxByte(c);
            try { canonicalLoop(); }
            catch (const EmergencyReached&) {
                assert(wanted && !dispatchedCommands && replies==initialReplies && commandQueue.full());
                return;
            }
        }
        assert(!wanted && !dispatchedCommands);
        return;
    }
    std::string ordinary;
    if (mode=="wrong-xor") {
        ordinary=ascii;
        ordinary[ordinary.find('*')+1]^=1;
    } else if (mode=="wrong-fletcher") {
        ordinary=v2;ordinary.back()^=1;
    } else if (mode=="ascii-text") ordinary=numbered("N3 M117 M112");
    else if (mode=="binary-text") {
        std::string payload=panelPacket(6,6);
        payload.resize(payload.size()-2);
        payload.replace(7,6,"M112\r\n");
        ordinary=withBinaryChecksum(payload);
    } else if (mode=="comment") ordinary=";M112\n";
    else if (mode=="corrupt-prefix") ordinary=damagedPacket(3,false)+numbered("N4 M112");
    else { assert(mode=="normal");ordinary=numbered("N3 G1 X3"); }
    rxFeed(ordinary);
    for (unsigned visit=0;visit<16;++visit) canonicalLoop();
    assert(hostZOffsetScan && !dispatchedCommands && replies==initialReplies);
    assert(commandQueue.full() && GCodeInput::peekCurrentCommand()==front);
    if (mode=="normal") {
        hostZOffsetScan=false;
        for (unsigned n=1;n<=3;++n) {
            if (n==3) canonicalRead();
            GCode* next=GCodeInput::peekCurrentCommand();
            assert(next && next->N==n && next->hasG() && next->G==1 && next->X==float(n));
            canonicalLoop();
            assert(dispatchedCommands==n);
        }
        assert(!GCodeInput::peekCurrentCommand() && replies==initialReplies+"ok 3\r\n");
    }
}
