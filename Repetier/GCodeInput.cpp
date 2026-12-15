/*
    This file is part of the Repetier-Firmware for RF devices from Conrad Electronic SE.

    Repetier-Firmware is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    Repetier-Firmware is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Repetier-Firmware.  If not, see <http://www.gnu.org/licenses/>.
*/

// Serial framing, command decoding, receive queue and acknowledgments; not machine command execution.

#include "Repetier.h"
#include "GCodeInput.h"
#include "GCodeCommands.h"
#include "UsbSerial.h"
#include "DecimalDigits.h"
#include "ResendPolicy.h"
#include "ResendEnvelope.h"
#include "DiagnosticHistory.h"
#include "ThermalEmergencyReport.h"

namespace {
class CommandQueue {
public:
    bool empty() const { return count_ == 0; }
    bool full() const { return count_ >= GCODE_BUFFER_SIZE; }
    GCode& writeSlot() { return slots_[write_]; }
    GCode* front() { return empty() ? nullptr : &slots_[read_]; }

    void publish() {
        if (++write_ == GCODE_BUFFER_SIZE)
            write_ = 0;
        ++count_;
    }

    void retireFront() {
        if (++read_ == GCODE_BUFFER_SIZE)
            read_ = 0;
        --count_;
    }

private:
    GCode slots_[GCODE_BUFFER_SIZE];
    uint8_t read_ = 0;
    uint8_t write_ = 0;
    volatile uint8_t count_ = 0;
};

CommandQueue commandQueue;

struct ReceiveFrame {
    uint8_t length;
    uint8_t expectedLength;
    bool binary;
    bool comment;
    bool borrowedText;
    uint8_t bytes[GCodeFields::maxReceiveFrameBytes];
    static bool asciiEnd(uint8_t byte) {
        return !byte || byte == '\r' || byte == '\n';
    }

    // One wire framer serves canonical parsing and read-only emergency preview.
    bool append(uint8_t byte, bool asciiOnly) {
        if (!length && !comment) {
            binary = !asciiOnly && (byte & GCodeFields::lowByteMask(GCodeFields::binaryMarker));
            expectedLength = 0;
        }
        if (binary) {
            bytes[length++] = byte;
            if (!expectedLength && length >= 4 && (length >= 5 || (bytes[1] & GCodeFields::highByteMask(GCodeFields::version2 | GCodeFields::textField)) != GCodeFields::highByteMask(GCodeFields::version2 | GCodeFields::textField)))
                expectedLength = BinaryFrame::size(bytes);
            return length == expectedLength;
        }
        if (asciiEnd(byte)) {
            comment = false;
            if (length) {
                bytes[length++] = 0;
                return true;
            }
        } else if (byte == ';') {
            comment = true;
        } else if (!comment) {
            bytes[length++] = byte;
        }
        return false;
    }
} frame;
// Between foreground reads the unread count only grows. Zero means no
// preview. All nonzero byte values (including 254/255) are valid lengths.
uint8_t previewedSize = 0;
bool admittingFrame = false;
// Unread prefix already proved free of possible emergency command starts.
// Foreground reads shrink the prefix; discard clears it before any tail reset.
// The RX ISR only appends, so it preserves this fact about unread bytes.
uint8_t markerFreePrefix = 0;

// Embedded flash commands use the same parser state as incoming serial commands.
struct ReceiveSession {
    uint32_t lastLineNumber = 0;
    uint32_t currentLineNumber = 0;
    millis_t timeOfLastDataPacket = 0;
    millis_t lastBusySignal = 0;
    int8_t waitingForResend = -1;
    bool lastCommandWasBinary = false;
} serialReceive;

// Reuse the normal framing and checksum code, but all emergency replies
// are short atomic spans. The receive service reserves an EMPTY TX ring
// before reading, so the sole foreground producer cannot be blocked.
static void emergencyReply(ThermalEmergency::ReportLine& line) {
    if(line.finish())UsbSerial::tryWriteSpan(line.data(),line.size());
}
static void emergencyOk(bool numbered) {
    ThermalEmergency::ReportLine line;
    line.text(PSTR("ok"));
    if(numbered){line.character(' ');line.number(serialReceive.currentLineNumber);}
    emergencyReply(line);
}

inline float parseFloatValue(char* s) {
    char* endPtr;
    while (*s == 32)
        s++; // skip spaces
    float f = (strtod(s, &endPtr));
    if (s == endPtr)
        f = 0.0; // treat empty string "x " as "x0"
    return f;
}
// Isolated candidate: exact AVR signed-long value semantics for radix 10.
// No pointer consumption, errno observation or stricter G-code grammar.
// The caller retains its original outer character scan.
#include <stdint.h>
static inline int32_t parseDecimal32(const char* p) {
    uint8_t c=uint8_t(*p);
    while(c==' ' || (c>=9 && c<=13)) c=uint8_t(*++p);
    const bool negative=c=='-';
    if(c=='+' || c=='-') c=uint8_t(*++p);
    // Leading zeros cannot affect the value or overflow state. Avoid
    // a 32-bit multiply and cutoff test for every zero in a padded token.
    while(c=='0') c=uint8_t(*++p);
    uint32_t value=0;
    for(;;) {
        const uint8_t digit=uint8_t(c-'0');
        if(digit>9) break;
        // Test the threshold before multiplying. For negative values the
        // final allowed digit is eight, otherwise seven. Once saturated,
        // consuming the remaining digits cannot change the returned value.
        // Most digits are below the cutoff. Compare once on that path;
        // resolve the equality/last-digit case only at the boundary.
        if(value>=214748364UL) {
            if(value!=214748364UL || digit>uint8_t(negative?8:7))
                return negative?INT32_MIN:INT32_MAX;
        }
        value=value*10u+digit;
        c=uint8_t(*++p);
    }
    if(!negative) return int32_t(value);
    return value==2147483648UL?INT32_MIN:-int32_t(value);
}

inline long parseLongValue(char* s) { return parseDecimal32(s); }

// Settings and mesh transactions must not alias empty or narrowed ASCII arguments.
// Recheck its original ASCII spelling before narrowed T/M or empty numeric
// tokens can alias a different setting. Binary T is already exactly one byte.
static bool eepromDigit(char c){return c>='0'&&c<='9';}
static void eepromSpace(const char*& p){while(*p==' '||*p=='\t')++p;}
static bool eepromInteger(const char*& p,int32_t& result) {
    eepromSpace(p);
    const bool negative=*p=='-';
    if(*p=='+'||*p=='-')++p;
    if(!eepromDigit(*p))return false;
    uint32_t value=0;
    do{
        const uint8_t digit=uint8_t(*p++-'0');
        if (value >= 214748364UL &&
            (value != 214748364UL || digit > uint8_t(negative ? 8 : 7)))
            return false;
        value=value*10+digit;
    }while(eepromDigit(*p));
    result=negative?(value==2147483648UL?INT32_MIN:-int32_t(value)):int32_t(value);
    return true;
}
static bool eepromFloatSpelling(const char*& p) {
    eepromSpace(p);
    if(*p=='+'||*p=='-')++p;
    bool digit=false;
    while(eepromDigit(*p)){digit=true;++p;}
    if(*p=='.'){++p;while(eepromDigit(*p)){digit=true;++p;}}
    if(!digit)return false;
    if(*p=='e'||*p=='E'){
        ++p;if(*p=='+'||*p=='-')++p;
        if(!eepromDigit(*p))return false;
        while(eepromDigit(*p))++p;
    }
    return true;
}
static bool validEepromAscii(const char* p, uint16_t command = 206) {
    enum : uint8_t {M=1,P=2,T=4,S=8,X=16,N=32,Z=64};
    uint8_t seen=0,type=255;
    for(;;){
        eepromSpace(p);
        if(!*p||*p=='('||*p=='%'||*p==';')break;
        if(*p=='*'){
            ++p;int32_t checksum=0;
            if(!eepromInteger(p,checksum)||checksum<0||checksum>255)return false;
            eepromSpace(p);
            if(*p&&*p!='('&&*p!='%'&&*p!=';')return false;
            break;
        }
        char key=*p++;
        if(key>='a'&&key<='z')key=char(key-'a'+'A');
        uint8_t bit=0;
        if(key=='M')bit=M;else if(key=='P')bit=P;else if(key=='T')bit=T;
        else if(key=='S')bit=S;else if(key=='X')bit=X;else if(key=='N')bit=N;
        else if(key=='Z'&&command==3902)bit=Z;
        else return false;
        if(seen&bit)return false;
        if(bit==N&&(seen&M))return false;
        seen|=bit;
        if(bit==X || bit==Z) {
            const char* digits=p;
            if(!eepromFloatSpelling(p)) return false;
            // A nonzero decimal can underflow binary32. A fold accepts an
            // explicitly spelled zero only (its exponent cannot change zero).
            if(bit==Z)
                while(digits!=p && *digits!='e' && *digits!='E') {
                    if(*digits>='1' && *digits<='9') return false;
                    ++digits;
                }
            continue;
        }
        int32_t value;
        if(!eepromInteger(p,value))return false;
        if(bit==M&&value!=command)return false;
        if(bit==P&&command==206&&(value<2048||value>=3072))return false;
        if(bit==T){if(value<0||value>3)return false;type=uint8_t(value);}
    }
    if(command==3902) return (seen&(M|Z))==(M|Z) && !(seen&~(M|N|Z|S));
    if(command==3009) return (seen&M) && !(seen&~(M|N|S));
    return (seen&(M|P|T))==(M|P|T)&&(seen&(S|X))==(type==3?X:S);
}

static bool validSettingsCommand(const char* line, uint16_t m) {
    return (m != 206 && m != 3009 && m != 3902) || validEepromAscii(line, m);
}


// One foreground writer. An ACK is an intent, not a second transmit queue.
// A caller may stage once after trusted admission, then retry without
// regenerating command effects. Emergency policy is deliberately outside.
struct PendingAck {
    uint32_t line = 0;
    bool pending = false;
    bool stage(uint32_t n) {
        if(pending)return false;
        line=n;pending=true;return true;
    }
    bool service() {
        if(!pending)return true;
        char reply[15]; // "ok " + 10 decimal digits + CRLF, no NUL
        reply[0]='o'; reply[1]='k'; reply[2]=' ';
        char* end=DecimalDigits::append(reply+3,reply+sizeof(reply)-2,line);
        *end++='\r'; *end++='\n';
        if(!UsbSerial::tryWriteSpan(reply,uint8_t(end-reply)))return false;
        pending=false;return true;
    }
};

using ReplayMode=ResendEnvelope::Mode;
using ReplayPhase=ResendPolicy::Phase;
ResendPolicy recovery;
ReplayMode checkedStream=ReplayMode::None;
uint8_t binarySyncZeros=0;
PendingAck pendingAck;
AckPublicationDeadline ackDeadline;
TxRetirementDeadline txDeadline;

enum class LineOrder : uint8_t { Expected, Duplicate, Gap };

// Binary and unchecked ASCII carry a 16-bit sequence. Checked ASCII uses
// the complete line number. Both receive paths use the same replay window.
static LineOrder lineOrder(uint32_t previous, uint32_t current, bool full) {
    if (full) {
        if (current == previous + 1)
            return LineOrder::Expected;
        if (current <= previous && previous - current < 40)
            return LineOrder::Duplicate;
    } else {
        const uint16_t behind = uint16_t(previous - current);
        if (behind == UINT16_MAX)
            return LineOrder::Expected;
        if (behind < 40)
            return LineOrder::Duplicate;
    }
    return LineOrder::Gap;
}

enum class WireCommand : uint8_t { Invalid, Ordinary, Emergency };

// Only this temporary protocol cursor advances while looking past framed
// commands. Machine admission, command slots, recovery and ACKs stay untouched.
struct PreviewSession {
    uint32_t lastLine;
    uint32_t currentLine;
    bool lastBinary;

    WireCommand classify(const ReceiveFrame& packet);
};

WireCommand PreviewSession::classify(const ReceiveFrame& packet) {
    const uint8_t* b = packet.bytes;
    int32_t m = -1;
    bool bare = false;
    bool numbered;
    bool fullNumber = false;
    if (packet.binary) {
        const bool v2 = b[1] & GCodeFields::highByteMask(GCodeFields::version2);
        const bool text = b[1] & GCodeFields::highByteMask(GCodeFields::textField);
        if ((b[1] & GCodeFields::highByteMask(GCodeFields::reservedPrimaryFields))
            || !(b[0] & GCodeFields::lowByteMask(GCodeFields::commandFields)
                 || b[1] & GCodeFields::highByteMask(GCodeFields::commandFields))
            || (b[0] & GCodeFields::lowByteMask(GCodeFields::MField | GCodeFields::GField))
                == GCodeFields::lowByteMask(GCodeFields::MField | GCodeFields::GField)
            || (v2 && ((b[3] & GCodeFields::highByteMask(GCodeFields::reservedExtensionFields))
                       || (text && b[4] >= BinaryFrame::textCapacity)))
            || !BinaryFrame::validChecksum(b, packet.length))
            return WireCommand::Invalid;
        numbered = b[0] & GCodeFields::lowByteMask(GCodeFields::NField);
        uint8_t at = v2 ? 4 + text : 2;
        if (numbered) {
            currentLine = b[at] | (uint16_t(b[at + 1]) << 8);
            at += 2;
        }
        if (b[0] & GCodeFields::lowByteMask(GCodeFields::MField)) {
            m = b[at];
            if (v2)
                m |= uint16_t(b[at + 1]) << 8;
        }
        bare = (b[0] & ~GCodeFields::lowByteMask(GCodeFields::NField))
                == GCodeFields::lowByteMask(GCodeFields::binaryMarker | GCodeFields::MField)
            && b[1] == (v2 ? GCodeFields::highByteMask(GCodeFields::version2) : 0)
            && (!v2 || !(b[2] | b[3]));
    } else {
        const char* line = reinterpret_cast<const char*>(b);
        const char* p = line;
        eepromSpace(p);
        numbered = (*p | 32) == 'n';
        if (numbered) {
            int32_t number;
            ++p;
            if (!eepromInteger(p, number) || number < 0)
                return WireCommand::Invalid;
            currentLine = number;
            eepromSpace(p);
        }
        if (!ResendEnvelope::command(*p) && *p && *p != '(' && *p != '%')
            return WireCommand::Invalid;
        // A leading G must fit the decoded G field, just like M below.
        if ((*p | 32) == 'g' && uint32_t(parseDecimal32(p + 1)) > UINT16_MAX)
            return WireCommand::Invalid;
        // T/F do not lock out a later N/G/M in the legacy ASCII parser.
        // Only a single, unambiguous command may advance the preview.
        if ((*p | 32) == 't' || (*p | 32) == 'f') {
            for (const char* q = p + 1; *q && *q != '*' && *q != '(' && *q != '%'; ++q) {
                const char key = *q | 32;
                if (key == 'n' || key == 'g' || key == 'm')
                    return WireCommand::Invalid;
            }
        }
        if ((*p | 32) == 'm') {
            ++p;
            if (!eepromInteger(p, m) || uint32_t(m) > UINT16_MAX)
                return WireCommand::Invalid;
            eepromSpace(p);
            bare = !*p || *p == '*' || *p == '(' || *p == '%';
        }
        // A malformed raw settings command enters recovery in the ordinary
        // decoder. Both paths reject out-of-range command IDs before narrowing.
        if (!validSettingsCommand(line, uint16_t(m)))
            return WireCommand::Invalid;
        uint8_t sum = 0;
        bool comment = false;
        for (p = line; *p && *p != '*'; ++p) {
            if (uint8_t(*p) >= 127 || (*p < ' ' && *p != '\t'))
                return WireCommand::Invalid;
            if (*p == '(' || *p == '%')
                comment = true;
            // Every effective T field is decoded even after G/M. Panel text
            // is opaque and neither comment nor text letters are fields.
            if (!comment && m != GCodeCommands::PanelMessage && (*p | 32) == 't'
                && uint32_t(parseDecimal32(p + 1)) > UINT8_MAX)
                return WireCommand::Invalid;
            sum ^= *p;
        }
        if (*p) {
            if (numbered) {
                // Match strict raw N/checksum syntax before the permissive
                // ASCII decoder can narrow a field or terminate panel text.
                if (!ResendEnvelope::ascii(b, packet.length - 1).verified)
                    return WireCommand::Invalid;
            } else {
                ++p;
                int32_t given;
                if (!eepromInteger(p, given) || given != sum)
                    return WireCommand::Invalid;
                eepromSpace(p);
                if (*p)
                    return WireCommand::Invalid;
            }
            // The canonical ASCII parser ignores stars following '(' or '%'.
            // M117 carries opaque panel text and has its own mode-switch exemption.
            if (comment && lastBinary && m != GCodeCommands::PanelMessage)
                return WireCommand::Invalid;
            fullNumber = true;
        } else if (lastBinary && m != GCodeCommands::PanelMessage) {
            return WireCommand::Invalid;
        }
    }
    if (m == GCodeCommands::EmergencyReset)
        return bare ? WireCommand::Emergency : WireCommand::Invalid;
    if (m == GCodeCommands::ResetLineNumber) {
        lastLine = currentLine;
        return WireCommand::Ordinary; // M110 does not switch wire mode.
    }
    if (numbered) {
        const LineOrder order = lineOrder(lastLine, currentLine, fullNumber);
        if (order != LineOrder::Expected)
            return order == LineOrder::Duplicate ? WireCommand::Ordinary : WireCommand::Invalid;
        lastLine = currentLine;
    }
    lastBinary = packet.binary;
    return WireCommand::Ordinary;
}

static PreviewSession previewSession() {
    return {serialReceive.lastLineNumber, serialReceive.currentLineNumber, serialReceive.lastCommandWasBinary};
}

static void resetFromSerial() {
    // Only the final sticky loss observation and the existing atomic reset
    // admission share this mask. All wire validation runs with IRQs enabled.
    InterruptProtectedBlock lock;
    if (!GCodeInput::transportFailed())
        Commands::emergencyStop();
}

static bool receiveReady() {
    return !commandQueue.full() && !(frame.borrowedText && !commandQueue.empty());
}
static void discardUnadmittedFrame() {
    markerFreePrefix = 0;
    previewedSize = 0;
    frame.length=frame.expectedLength=0;
    frame.comment=frame.borrowedText=false;
}
static void stageAck(uint32_t line) {
    if(!pendingAck.stage(line)){recovery.failTx();return;}
    ackDeadline.staged(HAL::timeInMilliseconds());
}
struct ResyncTxSerial {
    static bool tryWriteSpan(const char* bytes,uint8_t count) {
        return UsbSerial::tryWriteResendSpan(bytes,count,uint8_t(count-4));
    }
};
static bool requestReplay(uint32_t expected) {
    if(UsbSerial::transmitFree()<25 || GCodeInput::transportFailed())return false;
    // The policy only invokes this when receive storage is ready.
    // The old borrowed frame, if any, has already retired.
    discardUnadmittedFrame();
    binarySyncZeros=0;
    return publishResend<ResyncTxSerial>(expected);
}

} // namespace

/** \page Repetier-protocol

\section Introduction

The repetier-protocol was developed, to overcome some shortcommings in the standard
RepRap communication method, while remaining backward compatible. To use the improved
features of this protocal, you need a host which speaks it. On Windows the recommended
host software is Repetier-Host. It is developed in parallel to this firmware and supports
all implemented features.

\subsection Improvements

- With higher speeds, the serial connection is more likely to produce communication failures.
  The standard method is to transfer a checksum at the end of the line. This checksum is the
  XORd value of all characters send. The value is limited to a range between 0 and 127. It can
  not detect two identical missing characters or a wrong order. Therefore the new protocol
  uses Fletchers checksum, which overcomes these shortcommings.
- The new protocol send data in binary format. This reduces the data size to less then 50% and
  it speeds up decoding the command. No slow conversion from string to floats are needed.

*/

// Wire field definitions are shared in GCodeFields.h.
void GCodeInput::keepAlive(enum FirmwareState state) {
    if(pendingAck.pending || recovery.phase()!=ReplayPhase::Healthy)return;
    if(Printer::printJob.emergencyLocked())return;
    millis_t now = HAL::timeInMilliseconds();

    if (state != NotBusy) {
        if ((now - serialReceive.lastBusySignal) < keepAliveIntervalMs) {
            return;
        }
        if (state == Paused) {
            Com::printFLN(PSTR("busy: paused for user interaction"));
        } else if (state == WaitHeater) {
            Com::printFLN(PSTR("busy: heating"));
        } else if (state == Calibrating) {
            Com::printFLN(PSTR("busy: calibration"));
        } else {
            // processing and uncaught cases
            Com::printFLN(PSTR("busy: processing"));
        }
    }
    serialReceive.lastBusySignal = now;

    return;
} // keepAlive

void GCodeInput::requestResend(bool replayable) {
    if(Printer::printJob.nonThermalEmergency() ||
       (GCodeInput::transportFailed()))return;
    if(Printer::printJob.emergencyLocked()) {
        frame.length=0;
        serialReceive.waitingForResend=frame.binary?30:14;
        ThermalEmergency::ReportLine line;
        line.text(PSTR("\r\nResend:"));
        line.number(serialReceive.lastLineNumber+1);
        line.text(PSTR("\r\nok"));
        emergencyReply(line);
        return;
    }
    if(recovery.phase()==ReplayPhase::Healthy)
        recovery.fault(serialReceive.lastLineNumber+1,replayable,HAL::timeInMilliseconds());
    // While waiting, malformed/stale packets do not reset the retry age.
    // A physical error is independently terminal through transportFailed.
    discardUnadmittedFrame();
    if(checkedStream==ReplayMode::Binary)binarySyncZeros=0;
} // requestResend

/**
Check if result is plausible. If it is, an ok is send and the command is stored in queue.
If not, a resend and ok is send.
*/
void GCodeInput::checkAndPushCommand(GCode& command,const ResendEnvelope& evidence) {
    if(Printer::printJob.nonThermalEmergency() ||
       (GCodeInput::transportFailed()))return;
    if(Printer::printJob.emergencyLocked()) {
        // No machine command ever reaches the queue from this state, even
        // M112/M999 or a script-like command. Preserve protocol sequencing.
        if(command.hasM() && command.M==GCodeCommands::ResetLineNumber) {
            serialReceive.lastLineNumber=serialReceive.currentLineNumber;
            serialReceive.waitingForResend=-1;
            emergencyOk(false);
            return;
        }
        if(command.hasN() && uint16_t(serialReceive.lastLineNumber+1)!=uint16_t(serialReceive.currentLineNumber)) {
            if(uint16_t(serialReceive.lastLineNumber-serialReceive.currentLineNumber)<40 ||
               serialReceive.waitingForResend>=0) {
                if(serialReceive.waitingForResend>=0)--serialReceive.waitingForResend;
                ThermalEmergency::ReportLine line;
                line.text(PSTR("skip "));
                line.number(serialReceive.currentLineNumber);
                line.text(PSTR("\r\nok"));
                emergencyReply(line);
            }else requestResend();
            return;
        }
        if(command.hasN())serialReceive.lastLineNumber=serialReceive.currentLineNumber;
        serialReceive.lastCommandWasBinary=frame.binary;
        serialReceive.waitingForResend=-1;
        if(!command.hasG() && command.hasM() && command.M==105) {
            ThermalEmergency::requestLiveReport();
            emergencyOk(true);
        }else if(!command.hasG() && command.hasM() && command.M==115) {
            // Request retained evidence on reconnect; not a normal
            // firmware capability reply in the terminal state.
            ThermalEmergency::requestDiagnosticReplay();
            emergencyOk(true);
        }else if(!command.hasG() && command.hasM() && command.M==DiagnosticHistory::ReadCommand) {
            // Read-only history must not enter the machine command queue.
            DiagnosticHistory::request();
            emergencyOk(true);
        }else {
            ThermalEmergency::ReportLine line;
            line.text(PSTR("Error: THERMAL EMERGENCY\r\nok "));
            line.number(serialReceive.currentLineNumber);
            emergencyReply(line);
        }
        return;
    }

    if(recovery.phase()==ReplayPhase::Waiting) {
        // The raw envelope was captured before parseAscii/parseBinary could
        // mutate the borrowed text or narrow a field. Special commands cannot
        // bypass recovery, even when their checksums and sequence match.
        if(!evidence.mayAdmit(checkedStream,recovery.expected()) ||
           !command.hasN() ||
           serialReceive.currentLineNumber!=evidence.line ||
           Printer::printJob.hostCommandsBlocked() ||
           (command.hasM() && (command.M==GCodeCommands::ResetLineNumber ||
                              command.M==GCodeCommands::EmergencyReset)))return;
        if(GCodeCommands::rejectLegacySimulation(&command)){
            recovery.fault(recovery.expected(),false,HAL::timeInMilliseconds());
            return;
        }
        // Single-byte sticky loss observation linearizes trust in the
        // completed frame. No ISR publishes commands or mutates the session.
        // A later loss belongs to the next input, not this accepted frame.
        if(transportFailed())return;
        serialReceive.lastLineNumber=serialReceive.currentLineNumber;
        commandQueue.publish();
        serialReceive.lastCommandWasBinary=frame.binary;
        serialReceive.waitingForResend=-1;
        recovery.committedExpected();
        stageAck(serialReceive.currentLineNumber);
        keepAlive(NotBusy);
        return;
    }
    if (command.hasM()) {
        if (command.M == GCodeCommands::ResetLineNumber)
        {
            checkedStream=ReplayMode::None;
            serialReceive.lastLineNumber = serialReceive.currentLineNumber;
            Com::printFLN(Com::tOk);
            serialReceive.waitingForResend = -1;
            return;
        }
        if (command.M == GCodeCommands::EmergencyReset)
        {
            // The same wire command must qualify with a free or blocked FIFO.
            if (previewSession().classify(frame) != WireCommand::Emergency) {
                requestResend(false);
                return;
            }
            resetFromSerial();
            return;
        }
    }
    if(command.hasN()) {
        const uint32_t expected=serialReceive.lastLineNumber+1;
        const bool fullAscii=evidence.mode==ReplayMode::Ascii && evidence.verified;
        const LineOrder order = lineOrder(serialReceive.lastLineNumber, serialReceive.currentLineNumber, fullAscii);
        if (order != LineOrder::Expected) {
            if (order == LineOrder::Duplicate) {
                frame.length=0;frame.borrowedText=false;
                Com::printFLN(Com::tSkip,serialReceive.currentLineNumber);
                Com::printFLN(Com::tOk);
            }else requestResend(evidence.mayRequest(checkedStream,expected));
            return;
        }
    }
    const bool admitted=!GCodeCommands::rejectLegacySimulation(&command) &&
        !Printer::printJob.hostCommandsBlocked();
    if(transportFailed())return;
    if(command.hasN())serialReceive.lastLineNumber=serialReceive.currentLineNumber;
    if(admitted)commandQueue.publish();
    else frame.borrowedText=false;
    // Healthy blocked/rejected commands retain the previous host-draining
    // semantics but cannot establish a trusted checked stream.
    checkedStream=admitted && command.hasN() && evidence.verified &&
        serialReceive.currentLineNumber==evidence.line ? evidence.mode : ReplayMode::None;
    stageAck(serialReceive.currentLineNumber);
    serialReceive.lastCommandWasBinary=frame.binary;
    keepAlive(NotBusy);
    serialReceive.waitingForResend = -1; // everything is ok.
} // checkAndPushCommand

/**
\brief Get the next buffered command. Returns 0 if no more commands are buffered. For each
returned command, the popCurrentCommand() function must be called.
*/
GCode* GCodeInput::peekCurrentCommand() {
    return commandQueue.front();
} // peekCurrentCommand

/** \brief Removes the last returned command from cache. */
void GCodeInput::popCurrentCommand() {
    GCode* command = commandQueue.front();
    if (!command)
        return;
    commandQueue.retireFront();
}

// Receive one complete command from the USB serial port per call.
void GCodeInput::readFrame() {
    if(Printer::printJob.nonThermalEmergency() ||
       (GCodeInput::transportFailed()))return;
    // A reply fits in 63 bytes. No other foreground sender can run
    // during this bounded visit; RX/TX ISRs do not publish TX head.
    if(Printer::printJob.emergencyLocked() && UsbSerial::transmitFree()!=UsbSerial::transmitCapacity)return;
    if (commandQueue.full() || (frame.borrowedText && !commandQueue.empty())) {
        keepAlive(Processing);
        return;
    }
    frame.borrowedText = false;
    const millis_t now = HAL::timeInMilliseconds();

    if (!HAL::serialByteAvailable() && recovery.phase()==ReplayPhase::Healthy) {
        const millis_t idleTime = now - serialReceive.timeOfLastDataPacket;
        if ((serialReceive.waitingForResend >= 0 || frame.length > 0) && idleTime > 200) {
            requestResend();
            serialReceive.timeOfLastDataPacket = now;
            if(Printer::printJob.emergencyLocked())return;
        } else if (commandQueue.empty() && idleTime > 1000) {
            // Unblock the host if an acknowledgement was lost.
            if(Printer::printJob.emergencyLocked()) {
                ThermalEmergency::ReportLine line;
                line.text(PSTR("wait"));
                emergencyReply(line);
                serialReceive.timeOfLastDataPacket=now;
                return;
            }
            Com::printFLN(Com::tWait);
            serialReceive.timeOfLastDataPacket = now;
        }
    }

    if(GCodeInput::transportFailed())return;
    // Keep each foreground visit bounded independently of physical RX storage.
    // Comments, blank lines and binary resynchronization can otherwise keep
    // frame.length small indefinitely while the UART continues receiving.
    if (frame.length >= GCodeFields::maxReceiveFrameBytes || !HAL::serialByteAvailable())
        return;
    serialReceive.timeOfLastDataPacket = now;
    previewedSize = 0;
    // Recovery is foreground-owned. Only requestResend below can change
    // it in this loop, and it checks the full failure predicate on return.
    const bool waiting = recovery.phase() == ReplayPhase::Waiting;
    const bool asciiOnly = waiting && checkedStream == ReplayMode::Ascii;
    uint8_t budget = UsbSerial::receiveVisitLimit;
    do {
        // Keep both asynchronous fences: sticky loss, and a terminal
        // transition during replay. Healthy reads still have the final
        // admission fence before publishing a command or accepting M112.
        // Only a foreground writer can fail TX. Entry and requestResend
        // already check it, and no other writer runs between these reads.
        if (UsbSerial::lossFlags() || (waiting && Printer::printJob.emergencyLocked()))
            return;
        // Preserve the empty result across the HAL. The ring reader checks
        // availability itself, so no second head/tail snapshot is needed.
        const int received = HAL::serialReadByte();
        if (received < 0)
            return;
        const uint8_t byte = uint8_t(received);
        if (markerFreePrefix)
            --markerFreePrefix;
        // Until an ASCII terminator, append would leave every field intact.
        // Consume one byte and one unit of budget, including across ring wrap.
        if (frame.comment) {
            if (!ReceiveFrame::asciiEnd(byte))
                continue;
            if (!frame.length) {
                frame.comment = false;
                continue;
            }
        }
        if (!frame.length && !frame.comment) {
            if(waiting && checkedStream==ReplayMode::Binary && binarySyncZeros<31){
                if(byte)binarySyncZeros=0;else ++binarySyncZeros;
                continue;
            }
            if (serialReceive.waitingForResend >= 0 && serialReceive.lastCommandWasBinary) {
                if (!byte)
                    --serialReceive.waitingForResend;
                else
                    serialReceive.waitingForResend = 30;
                continue;
            }
            // At a true frame boundary ';' always starts an empty ASCII
            // comment, including after a binary frame. Preserve append's
            // header reset and account for this byte in the same visit.
            if (byte == ';') {
                frame.binary = false;
                frame.expectedLength = 0;
                frame.comment = true;
                continue;
            }
        }
        if (frame.append(byte, asciiOnly)) {
            admittingFrame = true; // not a partial frame while its owner is admitting it
            processFrame(commandQueue.writeSlot());
            frame.length = 0;
            admittingFrame = false;
            return;
        }
        if (frame.length == GCodeFields::maxReceiveFrameBytes) {
            requestResend();
            // Only append can fill the frame. All other loop edges keep
            // the entry bound, including comment and resynchronization bytes.
            if (Printer::printJob.emergencyLocked() || GCodeInput::transportFailed()
                || frame.length >= GCodeFields::maxReceiveFrameBytes)
                return;
        }
    } while (--budget);
} // readFromSerial

void GCodeInput::processFrame(GCode& command) {
    const bool waiting=recovery.phase()==ReplayPhase::Waiting;
    const uint32_t oldLine=serialReceive.currentLineNumber;
    ResendEnvelope evidence=frame.binary ?
        ResendEnvelope::binary(frame.bytes,frame.expectedLength) :
        ResendEnvelope::ascii(frame.bytes,uint8_t(frame.length-1));
    bool hasChecksumMarker=false;
    if(!frame.binary)
        for(uint8_t n=0;n+1<frame.length;++n)
            if(frame.bytes[n]=='*'){hasChecksumMarker=true;break;}
    if(waiting && (evidence.mode!=checkedStream || !evidence.exact(recovery.expected()))) {
        discardUnadmittedFrame();
        if(checkedStream==ReplayMode::Binary)binarySyncZeros=0;
        return;
    }
    // A strict ASCII envelope with bad checksum must not reach the
    // permissive text parser, which can overwrite the '*' before checking.
    if(!Printer::printJob.emergencyLocked() &&
       evidence.mode==ReplayMode::Ascii && !evidence.verified) {
        requestResend(evidence.mayRequest(checkedStream,serialReceive.lastLineNumber+1));
        return;
    }
    const bool parsed=frame.binary ?
        parseBinary(command,frame.bytes,frame.expectedLength) :
        parseAscii(command,(char*)frame.bytes);
    evidence.binaryParsed(parsed);
    if(parsed) {
        if(!Printer::printJob.emergencyLocked() &&
           ((evidence.verified && (!command.hasN() ||
             serialReceive.currentLineNumber!=evidence.line)) ||
            (!frame.binary && command.hasN() && hasChecksumMarker &&
             evidence.mode==ReplayMode::None)))
            requestResend(false);
        else checkAndPushCommand(command,evidence);
    }else if(!waiting) {
        requestResend(evidence.mayRequest(checkedStream,serialReceive.lastLineNumber+1));
    }
    if(waiting && recovery.phase()!=ReplayPhase::Healthy) {
        // Failed candidates cannot alter committed sequence or retain a
        // text pointer. This is safe because the storage guard ran first.
        serialReceive.currentLineNumber=oldLine;
        discardUnadmittedFrame();
        if(checkedStream==ReplayMode::Binary)binarySyncZeros=0;
    }else if(!parsed)frame.borrowedText=false;
}

bool GCodeInput::transportFailed() {
    // A thermal fault during an unfinished replay cannot turn stale
    // input into the otherwise permitted read-only thermal diagnostics.
    return UsbSerial::transportFailed() || recovery.phase()==ReplayPhase::Fatal ||
        (Printer::printJob.emergencyLocked() && recovery.phase()!=ReplayPhase::Healthy);
}

bool GCodeInput::dispatchDeferred() {
    // Recovery can only start after receiveReady() admitted a parse visit,
    // and no new slot is published until the verified expected frame
    // returns the phase to Healthy. Existing queued work need not start a
    // blocking command while the host is resending. The already planned
    // motion and thermal/periodic service continue independently.
    const auto phase=recovery.phase();
    return pendingAck.pending || (phase!=ReplayPhase::Healthy && phase!=ReplayPhase::Fatal);
}

static __attribute__((noinline)) void serviceActiveTransportTx() {
    // Keep ACK formatting and its stack frame off the empty TX path.
    const uint32_t now=HAL::timeInMilliseconds();
    pendingAck.service();
    if(ackDeadline.expired(pendingAck.pending,now) ||
       txDeadline.poll(UsbSerial::transmitRetired(),UsbSerial::transmitFree()!=UsbSerial::transmitCapacity,now))
        recovery.failTx();
}

void GCodeInput::serviceTransportTx() {
    if(transportFailed() || Printer::printJob.emergencyLocked())return;
    // The periodic scheduler calls this at several admission boundaries.
    // Avoid a timebase snapshot (and its IRQ mask) on the empty idle path.
    if(!pendingAck.pending && UsbSerial::transmitFree()==UsbSerial::transmitCapacity){
        txDeadline.poll(0,false,0);
        return;
    }
    serviceActiveTransportTx();
}

// Copy only the partial unretired frame. The live bytes may include borrowed
// panel text, which remains exclusively owned by the ordinary receiver.
__attribute__((noinline)) static bool pendingEmergency(UsbSerial::ReceiveSnapshot rx) {
    ReceiveFrame packet;
    packet.length = frame.length;
    packet.binary = frame.binary;
    packet.comment = frame.comment;
    packet.expectedLength = frame.expectedLength;
    memcpy(packet.bytes, frame.bytes, packet.length);
    auto session = previewSession();
    constexpr uint8_t frameLimit = GCodeFields::maxReceiveFrameBytes;
    for (uint8_t i = 0; i < rx.size && packet.length < frameLimit;) {
        bool complete;
        // Only known payload can bypass the framer. Ordinary leaves stale
        // binary/expectedLength fields behind until the next header starts.
        if (packet.binary && packet.length && packet.expectedLength > packet.length) {
            uint8_t count = packet.expectedLength - packet.length;
            if (count > rx.size - i)
                count = rx.size - i;
            if (count > frameLimit - packet.length)
                count = frameLimit - packet.length;
            const uint8_t end = i + count;
            while (i < end)
                packet.bytes[packet.length++] = rx[i++];
            complete = packet.length == packet.expectedLength;
        } else {
            complete = packet.append(rx[i++], false);
        }
        // A complete frame at the capacity limit is still classified.
        if (complete) {
            const auto kind = session.classify(packet);
            if (kind != WireCommand::Ordinary)
                return kind == WireCommand::Emergency;
            packet.length = 0;
        }
    }
    return false;
}

void GCodeInput::serviceEmergencyInput() {
    const auto rx = UsbSerial::snapshotReceive();
    if (!rx.size || rx.size == previewedSize || admittingFrame
        || recovery.phase() != ReplayPhase::Healthy
        || Printer::printJob.emergencyLocked() || transportFailed())
        return;
    previewedSize = rx.size;
    // With no retained frame, every bare binary M112 starts with
    // M and optional N, then only the version bit. ASCII M/m must
    // be followed by whitespace, a sign or a digit (eepromInteger).
    // Remember only impossible starts. Never cache a split marker
    // or skip validating any preceding frames on a possible match.
    if (!frame.length) {
        constexpr uint8_t binaryM = GCodeFields::lowByteMask(GCodeFields::binaryMarker | GCodeFields::MField);
        uint8_t i = markerFreePrefix;
        for (; i < rx.size; ++i) {
            const uint8_t b = rx[i];
            const bool ascii = (b | 32) == 'm';
            if (!ascii && (b & ~GCodeFields::NField) != binaryM)
                continue;
            if (i + 1 == rx.size)
                break;
            const uint8_t next = rx[i + 1];
            if (ascii ? (next == ' ' || next == '\t' || next == '+' || next == '-' || eepromDigit(next))
                      : (next == 0 || next == GCodeFields::highByteMask(GCodeFields::version2)))
                break;
        }
        markerFreePrefix = i;
        if (i == rx.size)
            return;
    }
    if (pendingEmergency(rx))
        resetFromSerial();
}

void GCodeInput::readFromSerial() {
    if(transportFailed())return;
    if(Printer::printJob.emergencyLocked()){
        readFrame(); // unchanged thermal-only diagnostics if transport healthy
        return;
    }
    serviceTransportTx();
    if(transportFailed())return;
    if(recovery.phase()==ReplayPhase::Sending && !UsbSerial::resyncPending())
        recovery.observeHandoff(HAL::timeInMilliseconds(),receiveReady());
    if(!pendingAck.pending &&
       (recovery.phase()==ReplayPhase::Healthy || recovery.phase()==ReplayPhase::Waiting))
        readFrame();
    if(transportFailed() || Printer::printJob.emergencyLocked())return;
    serviceTransportTx();
    if(transportFailed())return;
    if(recovery.phase()!=ReplayPhase::Healthy){
        recovery.service(HAL::timeInMilliseconds(),receiveReady(),!pendingAck.pending,
            requestReplay,true);
        serviceTransportTx();
    }
}


/** \brief Converts a binary uint8_tfield containing one GCode line into a GCode structure.
    Returns true if checksum was correct. */

bool GCodeInput::parseBinary(GCode& command, uint8_t* buffer, int8_t length) {
    if (!BinaryFrame::validChecksum(buffer, length)) {
        if(!Printer::printJob.emergencyLocked() && recovery.phase()==ReplayPhase::Healthy)
            Com::printErrorFLN(Com::tWrongChecksum);
        return false;
    }

    uint8_t* p = buffer;
    command.params = *(uint16_t*)p;
    p += 2;
    uint8_t textlen = 16;
    if (command.isV2()) {
        command.params2 = *(uint16_t*)p;
        p += 2;
        if (command.params2 & GCodeFields::reservedExtensionFields)
            return false;
        if (command.hasString()) {
            textlen = *p++;
            // The frame size is capped including the length byte. A clipped
            // frame may have a valid checksum but not the declared text.
            if (textlen >= BinaryFrame::textCapacity)
                return false;
        }
    } else
        command.params2 = 0;

    if (command.hasN()) {
        serialReceive.currentLineNumber = command.N = *(uint16_t*)p;
        p += 2;
    }
    if (command.isV2()) // Read G,M as 16 bit value
    {
        if (command.hasM()) {
            command.M = *(uint16_t*)p;
            p += 2;
        }
        if (command.hasG()) {
            command.G = *(uint16_t*)p;
            p += 2;
        }
    } else {
        if (command.hasM()) {
            command.M = *p++;
        }
        if (command.hasG()) {
            command.G = *p++;
        }
    }

    // Special behaviour for text Gcodes for RFx000, they have no additional switches - just text.
    if (command.hasM() && GCodeCommands::takesPanelText(command.M)) {
        if (command.hasString()) // set text pointer to string
        {
            command.text = (char*)p;
            command.text[textlen] = 0;                    // Terminate string overwriting checksum
            frame.borrowedText = true; // Don't destroy string until executed
        }
        return true;
    }

    if (command.hasX()) {
        command.X = *(float*)p;
        p += 4;
    }
    if (command.hasY()) {
        command.Y = *(float*)p;
        p += 4;
    }
    if (command.hasZ()) {
        command.Z = *(float*)p;
        p += 4;
    }
    if (command.hasE()) {
        command.E = *(float*)p;
        p += 4;
    }
    if (command.hasF()) {
        command.F = *(float*)p;
        p += 4;
    }
    if (command.hasT()) {
        command.T = *p++;
    }
    if (command.hasS()) {
        command.S = *(int32_t*)p;
        p += 4;
    }
    if (command.hasP()) {
        command.P = *(int32_t*)p;
        p += 4;
    }
    if (command.params2) {
        uint16_t mask = command.extensionMask();
        // I is the first extension field on the wire. The other values
        // are not consumed by commands, but each still occupies four
        // bytes and must be skipped before a following text payload.
        if (mask & GCodeFields::IField)
            memcpy(&command.i_, p, sizeof(float));
        while (mask) {
            p += sizeof(float);
            mask &= mask - 1;
        }
    }
    if (command.hasString()) // set text pointer to string
    {
        command.text = (char*)p;
        command.text[textlen] = 0;                    // Terminate string overwriting checksum
        frame.borrowedText = true; // Don't destroy string until executed
    }
    return true;
} // parseBinary

/**
  Converts a ASCII GCode line into a GCode structure.
*/
#if defined(__AVR__)
// GCC7's inline switch table contains 16-bit WORD destinations used
// with EIND=0. Keep the entire parser below byte 0x20000 in the recovery
// linker. The linked audit must prove all table destinations.
__attribute__((noinline, section(".text.rf_near_parser")))
#endif
bool GCodeInput::parseAscii(GCode& command, char* line) {
    const char* originalLine=line;
    char* pos = line;
    command.params = 0;
    command.params2 = 0;
    bool hasChecksum = false;
    char c;
    while ((c = *(pos++))) {
        if (c == '(' || c == '%')
            break; // alternative comment or program block
        switch (c) {
        case 'N':
        case 'n': {
            if (command.hasG() || command.hasM())
                break;
            serialReceive.currentLineNumber = parseLongValue(pos);
            command.params |= GCodeFields::NField;
            command.N = serialReceive.currentLineNumber;
            break;
        }
        case 'G':
        case 'g': {
            // A line contains one G or M command. Later letters may be arguments.
            if (command.hasG() || command.hasM())
                break;
            const uint32_t value = uint32_t(parseDecimal32(pos));
            if (value > UINT16_MAX) return false;
            command.G = uint16_t(value);
            command.params |= GCodeFields::GField;
            break;
        }
        case 'M':
        case 'm': {
            if (command.hasG() || command.hasM())
                break;
            const uint32_t value = uint32_t(parseDecimal32(pos));
            if (value > UINT16_MAX) return false;
            command.M = uint16_t(value);
            command.params |= GCodeFields::MField;
            // handle non standard text arguments that some M codes have
            if (GCodeCommands::takesPanelText(command.M)) {
                char digit;
                while ((digit = *pos)) {
                    if (digit < '0' || digit > '9')
                        break;
                    pos++;
                }
                while ((digit = *pos)) {
                    if (digit != ' ')
                        break;
                    pos++;
                    // skip leading white spaces (may be no white space)
                }
                command.text = pos;
                while (*pos && *pos != '*')
                    pos++;
                *pos = 0;
                frame.borrowedText = true; // don't risk string be deleted
                command.params |= GCodeFields::textField;
            }
            break;
        }
        case 'X':
        case 'x': {
            command.X = parseFloatValue(pos);
            command.params |= GCodeFields::XField;
            break;
        }
        case 'Y':
        case 'y': {
            command.Y = parseFloatValue(pos);
            command.params |= GCodeFields::YField;
            break;
        }
        case 'Z':
        case 'z': {
            command.Z = parseFloatValue(pos);
            command.params |= GCodeFields::ZField;
            break;
        }
        case 'E':
        case 'e': {
            command.E = parseFloatValue(pos);
            command.params |= GCodeFields::EField;
            break;
        }
        case 'F':
        case 'f': {
            command.F = parseFloatValue(pos);
            command.params |= GCodeFields::FField;
            break;
        }
        case 'T':
        case 't': {
            const uint32_t value = uint32_t(parseDecimal32(pos));
            if (value > UINT8_MAX) return false;
            command.T = uint8_t(value);
            command.params |= GCodeFields::TField;
            break;
        }
        case 'S':
        case 's': {
            command.S = parseLongValue(pos);
            command.params |= GCodeFields::SField;
            break;
        }
        case 'P':
        case 'p': {
            command.P = parseLongValue(pos);
            command.params |= GCodeFields::PField;
            break;
        }
        case 'I': case 'i':
        case 'J': case 'j':
        case 'R': case 'r':
        case 'D': case 'd':
        case 'C': case 'c':
        case 'H': case 'h':
        case 'A': case 'a':
        case 'B': case 'b':
        case 'K': case 'k':
        case 'L': case 'l':
        case 'O': case 'o':
            for (uint8_t index = 0; index < GCodeFields::extensionCount; ++index) {
                if (GCode::extensionLetter(index) == (c & ~0x20)) {
                    if (index == GCodeFields::IIndex)
                        command.i_ = parseFloatValue(pos);
                    command.params2 |= uint16_t(1) << index;
                    break;
                }
            }
            break;
        case '*': //checksum
        {
            uint8_t checksum_given = parseLongValue(pos);
            uint8_t checksum = 0;
            while (line != (pos - 1))
                checksum ^= *line++;
            if (checksum != checksum_given) {
                if(!Printer::printJob.emergencyLocked() && recovery.phase()==ReplayPhase::Healthy) {
                    Com::printErrorFLN(Com::tWrongChecksum);
                    reportCorruptCommand();
                }
                return false; // mismatch
            }
            hasChecksum = true;
            break;
        }
        default:
            break;
        } // end switch
    }     // end while
    if(command.hasM() && !validSettingsCommand(originalLine,command.M)) {
        if(!Printer::printJob.emergencyLocked() && recovery.phase()==ReplayPhase::Healthy)
            Com::printErrorFLN(command.M==206 ? PSTR("Invalid M206 syntax") : PSTR("Invalid mesh syntax"));
        return false;
    }
    if (serialReceive.lastCommandWasBinary && !hasChecksum && !frame.borrowedText) {
        if(!Printer::printJob.emergencyLocked() && recovery.phase()==ReplayPhase::Healthy)
        Com::printErrorFLN(PSTR("Checksum required when switching back to ASCII protocol."));
        return false;
    }
    return true;
}


void GCodeInput::reportCorruptCommand() {
    Com::printF(PSTR("Corrupted: "));
    Com::print((char*)frame.bytes);
    Com::println();
} // outputGCommand
