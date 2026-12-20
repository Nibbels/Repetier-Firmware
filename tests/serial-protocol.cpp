#define TASK0032_REJECT_UNSUPPORTED 1
#include <algorithm>
#include <cmath>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <initializer_list>
#include <string>
#include <vector>

using millis_t = uint32_t;
using fast8_t = int8_t;
using PGM_P = const char*;
#define FSTRINGPARAM(name) const char* name
#define PSTR(text) text
#define PROGMEM
#include "gcode-settings.inc"
#include "GCodeInput.h"
#include "UsbSerial.h"
#include "DiagnosticHistory.h"
#include "MachineInactivity.h"

namespace {
std::deque<uint8_t> incoming;
std::string prefixReplayAppend;
std::string scanArrival;
bool scanReplay = false;
bool prefixReplayLoss = false;
void prefixReplayAfterSnapshot();
void prefixReplayAfterClassification();
std::string replies;
millis_t clockMs = 0;
bool stopped = false;
bool thermalLocked=false,transportLocked=false,heatWaitLocked=false;
unsigned transportStops=0;
unsigned heatWaitCalls=0,heatWaitStops=0;
unsigned liveRequests=0,replayRequests=0,historyRequests=0;
unsigned flushes = 0;
unsigned dispatchedCommands = 0, statusCommands = 0, stopRequests = 0;
bool legacyRejected = false, settingsBlocked = false;
bool hostZOffsetScan = false;
bool maintenanceOpen = false, jogMoving = false, printPaused = false, pauseSettled = false;
bool idlePanelExtruding = false, checkPanelDuringHost = false;
unsigned hostTakeovers = 0;
unsigned scanStarts = 0, calibratingVisits = 0;
bool completing=false, postStopPresenting=false, completionSerialProbe=false;
unsigned heaterRequests = 0, extrusionRequests = 0;
unsigned periodicVisits = 0, pendingOutputVisits = 0;
struct EmergencyReached {};
bool replayBlockingWait = false;
bool queueWaitDOR = false;
bool heatWaitParticipantLoss = false;
void dropBlockingHeater();
bool primeSerialProbe = false;
std::vector<uint32_t> primeDispatched;
void primeReceiveWhileExecuting(GCode* code);
FirmwareState replayWaitState = NotBusy;
std::string arrivingDuringWait;
unsigned blockingWaitVisits = 0;
void rxFeed(const std::string& data);

}

namespace ThermalEmergency {
void requestLiveReport(){++liveRequests;}
void requestDiagnosticReplay(){++replayRequests;}
}
namespace DiagnosticHistory {
void request(){++historyRequests;}
// This receiver/ACK fixture does not admit a diagnostic media unit.
// Actual media/terminal admission has its own CU062/CU066 and CU034 replays.
bool activeUnit(){return false;}
void continueActive(){assert(false);}
bool takeStorageFault(){return false;}
void service(bool) {}
}

#define F_CPU 16000000UL
#define _BV(bit) (1U << (bit))
#define ISR(vector) void vector()
enum { U2X0 = 1, UPE0 = 2, DOR0 = 3, FE0 = 4,
       UCSZ00=1, UCSZ01=2, TXEN0 = 3, RXEN0 = 4, UDRIE0 = 5, RXCIE0 = 7 };
volatile uint8_t UCSR0A, UCSR0B, UCSR0C, UBRR0H, UBRR0L, UDR0;
volatile uint8_t SREG=0x95;
void cli(){SREG&=0x7f;}
class InterruptProtectedBlock {
    uint8_t saved_;
public:
    InterruptProtectedBlock() : saved_(SREG) { cli(); }
    ~InterruptProtectedBlock() { SREG=saved_; }
};
#include "usb-serial-firmware.inc"

bool injectBefore=false,injectAfter=false;
void researchBeforeCommit(){
    if(injectBefore){injectBefore=false;UCSR0A=_BV(DOR0);UDR0=0;USART0_RX_vect();}
}
void researchAfterCommit(){
    if(injectAfter){injectAfter=false;UCSR0A=_BV(DOR0);UDR0=0;USART0_RX_vect();}
}
namespace HAL {
char readFlashByte(const char* address) { return *address; }
millis_t timeInMilliseconds() { return clockMs; }
bool takeScanTick();
bool takeCompensationTick() { assert(scanReplay); return false; }
bool temperatureTickPending() { assert(scanReplay); return false; }
bool serialByteAvailable() {
    if(!UsbSerial::available() && !incoming.empty()){
        UCSR0A=0;UDR0=incoming.front();incoming.pop_front();USART0_RX_vect();
    }
    return UsbSerial::available();
}
int serialReadByte() {
    // The simulated wire delivers one character per availability probe.
    // The ring reader now performs that probe itself in production.
    serialByteAvailable();
    return UsbSerial::read();
}
void serialFlush() {
    assert(!thermalLocked && !heatWaitLocked);
    ++flushes;UsbSerial::flush();
}
}

#include "serial-wait-owner.inc"

enum { X_AXIS, Y_AXIS, Z_AXIS, E_AXIS };
struct {
    bool needsFastKeyService(millis_t) { assert(false); return false; }
    void slowAction() { assert(false); }
    void refreshEmergencyPage() { assert(false); }
    bool maintenanceOpen() const { return ::maintenanceOpen; }
    void leaveMaintenanceForHost() { ::maintenanceOpen = false; ++hostTakeovers; }
} uid;
namespace Printer {
MachineInactivity inactivity;
bool injectedFault=false;
bool panelJogActive() { return jogMoving; }
void servicePanelJog() { assert(false); }
bool debugErrors() { return true; }
bool legacySimulationRejected() { return legacyRejected; }
bool heatingInhibited() { return settingsBlocked || legacyRejected
    || thermalLocked || transportLocked || heatWaitLocked
    ; }
void latchOutputInhibit(bool thermalFault) { assert(!thermalFault); legacyRejected = true; }
void stopPrint() { ++stopRequests; }
void finishMotionFault(){assert(false);}
void stopForTransportFault(){assert(!thermalLocked&&!transportLocked);transportLocked=true;++transportStops;}
void stopForDiagnosticStorageFault(){assert(false);}
void stopForHeatWaitFault();
void setFeedrate(float) { ++dispatchedCommands; }
struct {
    void servicePendingOutput(millis_t) {
        assert(!GCodeInput::peekCurrentCommand());
        assert(!thermalLocked && !transportLocked && !heatWaitLocked);
        ++pendingOutputVisits;
    }
    bool commandsBlocked() const { return stopped
        ||thermalLocked || transportLocked || heatWaitLocked
        ; }
    // The real phase predicates are independently exercised in
    // cu051-completion-owner; this is the UART-facing owner seam.
    bool hostCommandsBlocked() const {return commandsBlocked()||postStopPresenting;}
    bool externalChangesBlocked() const {return commandsBlocked()||completing||postStopPresenting;}
    bool completionActive() const {return completing||postStopPresenting;}
    bool outputRequested() const {return false;}
    bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked() const {return thermalLocked||transportLocked||heatWaitLocked;}
    bool transportEmergency() const {return transportLocked;}
    bool heatWaitEmergency() const {return heatWaitLocked;}
    bool nonThermalEmergency() const {return transportLocked||heatWaitLocked;}
    bool motionEmergencyPending() const {return false;}
    bool thermalEmergency() const {return thermalLocked;}
} printJob;
void stopForHeatWaitFault() {
    // UART-facing owner seam only. Actual PrintJob, physical cut and host
    // cancellation cursor are independently replayed from production source.
    ++heatWaitCalls;
    if (injectedFault || printJob.commandsBlocked() || heatingInhibited()) return;
    heatWaitLocked = true;
    injectedFault = true;
    ++heatWaitStops;
}
struct {
    bool isPaused() const { return printPaused; }
    bool blocksCalibration() const { return printPaused || idlePanelExtruding; }
    bool isSettled() const { return pauseSettled; }
} pause;
struct { bool running=false; bool active() const { return running; } } startLine;
}

static void recalculateZCompensation() { assert(false); }
static bool serviceTransportFailure();
static void serviceThermalEmergency() { assert(Printer::printJob.emergencyLocked()); }
namespace Commands {
enum class MotionWait { QueueAndZ };
enum class PauseWait { Resume };
bool waitForMotion(MotionWait, PauseWait) { return true; } // start dwell after a settled queue
void commandLoop();
bool serviceTemperatureTick() { assert(scanReplay && scanArrival.empty()); return false; }
void printTemperatures() { assert(false); }
void serviceStrainGauge() { assert(false); }
bool panelJogEntryAllowed();
void emergencyStop() { throw EmergencyReached{}; }
void executeGCode(GCode* code);
void checkForPeriodicalActions(FirmwareState state) {
    ++periodicVisits;
    if (scanReplay) {
        assert(state == NotBusy);
        // Actual scheduler through its post-RX transport fence, before DMS.
#include "serial-periodic-scan.inc"
        return;
    }
    if (replayBlockingWait && state == replayWaitState) {
        // Dwell and heater scenarios call the actual blocking wait bodies.
        // Prime, Stop and split-frame cases intentionally model the owner.
        if (auto* code=GCodeInput::peekCurrentCommand()) {
            if ((code->hasG() && code->G==4) || (code->hasM() && code->M==116))
                assert(Printer::inactivity.waitActive());
        }
        ++clockMs;
        assert(++blockingWaitVisits <= 127);
        if (!arrivingDuringWait.empty()) {
            if (queueWaitDOR) {
                UCSR0A = _BV(DOR0);
                UDR0 = 0;
                USART0_RX_vect();
            }
            rxFeed(arrivingDuringWait);
            arrivingDuringWait.clear();
        }
        // Run the same transport and admission checks as the real periodic
        // scheduler. Timed hardware service after this prefix is out of scope.
#include "serial-periodic-prefix.inc"
        if (heatWaitParticipantLoss && state == WaitHeater && blockingWaitVisits == 1)
            dropBlockingHeater();
    }
    if (state == Calibrating) ++calibratingVisits;

}
}

namespace RMath {
int min(int a, int b) { return std::min(a, b); }
}

namespace { void drainCanonicalTx(); void canonicalRead(); void canonicalLoop(); }
namespace Com {
#include "gcode-replies.inc"
void print(char value) {
    assert(!thermalLocked);
    drainCanonicalTx();replies += value;
}
void print(const char* text) {
    assert(!thermalLocked);
    drainCanonicalTx();replies += text;
}
void print(char* text) { print(static_cast<const char*>(text)); }
template <class Number>
void print(Number value) { drainCanonicalTx();replies += std::to_string(value); }
void println() { drainCanonicalTx();replies += "\r\n"; }
void printF(const char* text) { print(text); }
template <class Number>
void printF(const char* prefix, Number value) { print(prefix); print(value); }
void printFloat(float value, int decimals) {
    char field[64];
    std::snprintf(field, sizeof(field), "%.*f", decimals, static_cast<double>(value));
    print(field);
}
void printF(const char* prefix, float value, int decimals) { print(prefix); printFloat(value, decimals); }
void printFLN(const char* text) { print(text); println(); }
template <class Number>
void printFLN(const char* prefix, Number value) { printF(prefix, value); println(); }
void printErrorFLN(const char* text) { print(tError); printFLN(text); }
}

// Real receiver, M111 handler and dispatch entry; downstream command effects
// are represented by counters, not physical hardware.
// Keep the real MoveQueue wait and periodic service prefix. Timer1's
// retirement is a fixture event after three visits, not a timing claim.
namespace MotionWaitReplay {
bool active = false;
struct MoveQueue {
#include "serial-queue-capacity.inc"
    unsigned visits = 0;
    uint8_t count() {
        assert(visits == blockingWaitVisits && visits <= 3);
        return capacity - (visits++ == 3);
    }
} queue;
struct PrintLine { static bool waitForFreeLine(); };
#include "serial-queue-wait.inc"
}
namespace GCodeCommands {
namespace BlockingWait {
struct TemperatureController {
    enum class WaitResult : uint8_t { Reached, Cancelled, Unmet };
    float targetTemperatureC, currentTemperatureC;
    bool readingFresh(millis_t = 0) const { return true; }
#include "serial-heater-policy.inc"
};
TemperatureController coldHeater{80, 20};
TemperatureController* tempController[]={&coldHeater};
constexpr unsigned NUM_TEMPERATURE_LOOPS=1;
#include "serial-blocking-waits.inc"
}
void dispatchMotion(GCode* code) {
    if (checkPanelDuringHost) {
        assert(GCodeInput::peekCurrentCommand() == code);
        assert(!Commands::panelJogEntryAllowed());
    }
    if (MotionWaitReplay::active) {
        assert(code->G == 1 && code->N == 1 && code->hasX() && code->X == 1);
        if (!MotionWaitReplay::PrintLine::waitForFreeLine()) return;
    }
    if (replayBlockingWait && code->G == 4) { BlockingWait::dwell(code); return; }
    ++dispatchedCommands;
    // Decoded motion always dispatches from the actual admitted host FIFO.
    assert(code==GCodeInput::peekCurrentCommand());
    if (primeSerialProbe || completionSerialProbe) {
        assert(code->hasN() && code->G==1);
        assert(code->N==2 || code->N==3);
        assert(code->X==(code->N==2?80.0f:90.0f));
        assert(code->Y==60.0f && code->hasE());
        assert(code->E==(code->N==2?11.0078125f:12.0f));
        primeDispatched.push_back(code->N);
    }
    if (code->hasE()) ++extrusionRequests;
}
void dispatchMachine(GCode* code) {
    if ((primeSerialProbe && code->M==3912) || (completionSerialProbe && code->M==3079)) {
        primeReceiveWhileExecuting(code);
        return;
    }
    if (replayBlockingWait && code->M == 116) { BlockingWait::waitForTemperatures(); return; }
    if (code->M == 111) return; // retired command, no state
    if (code->M == 105 || code->M == 114 || code->M == 115) { ++statusCommands; return; }
    if (code->M == 3900) {
        if (code->hasR()) return;
        assert(!hostZOffsetScan && !settingsBlocked);
        hostZOffsetScan = true;
        ++scanStarts;
        return;
    }
    ++dispatchedCommands;
    if (code->M == 104 || code->M == 109 || code->M == 140 || code->M == 190 || code->M == 303)
        ++heaterRequests;
    if (code->M == 223 || code->M == 3912)
        ++extrusionRequests;
}
}
namespace Extruder { void selectExtruderById(uint8_t, bool) { ++dispatchedCommands; } }
namespace EEPROM { bool settingsReady(){return !settingsBlocked;} }
namespace Calibration {
bool zOffsetHostCommandPending() { return hostZOffsetScan; }
}
#include "legacy-dispatch.inc"
#include "gcode-receiver.inc"

bool HAL::takeScanTick() {
    // At the scheduler cut the first 127-byte visit has ended just
    // before LF at index 255. N1 still follows it at index zero.
    const auto rx = UsbSerial::snapshotReceive();
    assert(scanReplay && !scanArrival.empty() && rx.size == scanArrival.size());
    assert(rx.tail == 255 && rx[0] == '\n' && frame.comment && !frame.length);
    assert(!GCodeInput::peekCurrentCommand() && !pendingAck.pending);
    rxFeed(scanArrival);
    scanArrival.clear();
    return true;
}

namespace {

void dropBlockingHeater() {
    // A real cooperative M116 service pass observes this operator change.
    // Its result adapter, not this fixture hook, must latch the abort owner.
    GCodeCommands::BlockingWait::coldHeater.targetTemperatureC = 0;
}

void feed(const std::string& bytes) {
    incoming.insert(incoming.end(), bytes.begin(), bytes.end());
}

std::string numbered(const std::string& line) {
    uint8_t checksum = 0;
    for (unsigned char byte : line)
        checksum ^= byte;
    return line + "*" + std::to_string(checksum) + "\n";
}

std::string withBinaryChecksum(std::string bytes) {
    unsigned first = 0, second = 0;
    for (unsigned char byte : bytes) {
        first = (first + byte) % 255;
        second = (second + first) % 255;
    }
    bytes += static_cast<char>(first);
    bytes += static_cast<char>(second);
    return bytes;
}

std::string binary(std::initializer_list<uint8_t> payload) {
    return withBinaryChecksum(std::string(payload.begin(), payload.end()));
}

std::string panelPacket(uint8_t declaredLength, unsigned transmittedLength) {
    std::string payload("\x82\x90\x00\x00", 4); // Binary V2, M and text.
    payload += static_cast<char>(declaredLength);
    payload += '\x75'; // M117, little-endian.
    payload += '\0';
    payload.append(transmittedLength, 'Q');
    return withBinaryChecksum(payload);
}

void readReply(const std::string& expected) {
    canonicalRead();
    if (replies != expected)
        std::fprintf(stderr, "Expected [%s], received [%s]\n", expected.c_str(), replies.c_str());
    assert(replies == expected);
    replies.clear();
}

void popM(unsigned number) {
    GCode* code = GCodeInput::peekCurrentCommand();
    assert(code && code->hasM() && code->M == number);
    GCodeInput::popCurrentCommand();
}


void appendU16(std::string& packet, uint16_t value) {
    packet += static_cast<char>(value & 255);
    packet += static_cast<char>(value >> 8);
}
void appendFloat(std::string& packet, float value) {
    static_assert(sizeof(float) == 4, "binary wire uses float32");
    uint32_t bits;
    std::memcpy(&bits, &value, sizeof(bits));
    for (unsigned shift = 0; shift < 32; shift += 8)
        packet += static_cast<char>((bits >> shift) & 255);
}
void extensionFieldGroups() {
    const std::string letters = "IJRDCHABKLO";
    for (unsigned mask = 0; mask < (1u << letters.size()); ++mask) {
        for (unsigned binaryMode = 0; binaryMode <= 1; ++binaryMode) {
            const unsigned line = 1 + mask * 2 + binaryMode;
            std::string input;
            std::string expected = "N" + std::to_string(line) + " G1 ";
            if (binaryMode) {
                appendU16(input, 0x9085);  // V2, N, G, text following all floats.
                appendU16(input, mask);
                input += char(3);
                appendU16(input, line);
                appendU16(input, 1);
            } else {
                input = "N" + std::to_string(line) + " G1";
            }
            for (unsigned i = 0; i < letters.size(); ++i) {
                if (!(mask & (1u << i))) continue;
                expected += " ";
                expected += letters[i];
                // The wire bits and I value are retained; only the
                // diagnostic rendering of discarded numeric values changes.
                expected += i == 0 ? "-1.250" : "[ignored]";
                if (binaryMode) {
                    appendFloat(input, -float(i + 1) - 0.25f);
                } else {
                    input += ' ';
                    input += char(letters[i] | ((mask & (1u << ((i + 1) % letters.size()))) ? 32 : 0));
                    input += "-" + std::to_string(i + 1) + ".25";
                }
            }
            if (binaryMode) {
                expected += "end";
                input = withBinaryChecksum(input + "end");
            } else {
                input = numbered(input);
            }
            feed(input);
            readReply("ok " + std::to_string(line) + "\r\n");
            GCode* command = GCodeInput::peekCurrentCommand();
            assert(command && command->hasG() && command->G == 1);
            assert(command->extensionMask() == mask);
            assert(command->hasI() == bool(mask & 1) &&
                   command->hasR() == bool(mask & 4));
            if (mask & 1) assert(command->getI() == -1.25f);
            if (binaryMode) assert(command->hasString() && std::strcmp(command->text, "end") == 0);
            else assert(!command->hasString());
            command->printCommand();
            if (replies != expected + "\r\n")
                std::fprintf(stderr, "mask %u mode %u got [%s] expected [%s]\n", mask, binaryMode, replies.c_str(), expected.c_str());
            assert(replies == expected + "\r\n");
            replies.clear();
            GCodeInput::popCurrentCommand();
        }
    }
    // Both FIFO slots remain independent, including repeated I and R=0.
    // Previously occupied slots must not advertise stale I or R.
    feed(numbered("N4097 M3912 I1 I2 J0 R0")+numbered("N4098 M3912 J0"));
    readReply("ok 4097\r\n");
    readReply("ok 4098\r\n");
    GCode* first=GCodeInput::peekCurrentCommand();
    assert(first && first->M==3912 && first->extensionMask()==7 &&
           first->getI()==2.0f && first->hasR());
    GCodeInput::popCurrentCommand();
    GCode* second=GCodeInput::peekCurrentCommand();
    assert(second && second!=first && second->M==3912 &&
           second->extensionMask()==2 && !second->hasI() && !second->hasR());
    GCodeInput::popCurrentCommand();
    feed(numbered("N4099 M3900 R0"));
    readReply("ok 4099\r\n");
    GCode* scan=GCodeInput::peekCurrentCommand();
    assert(scan==first && scan->hasR() && !scan->hasI() &&
           scan->extensionMask()==4 && !scan->hasOnlyMFields(0));
    GCodeInput::popCurrentCommand();
    feed(numbered("N4100 M3900"));
    readReply("ok 4100\r\n");
    scan=GCodeInput::peekCurrentCommand();
    assert(scan==second && !scan->hasR() && scan->extensionMask()==0 &&
           scan->hasOnlyMFields(0));
    GCodeInput::popCurrentCommand();
}

void wireMoves(const std::string& scenario) {
    const bool ascii = scenario == "wire-ascii";
    const bool mixed = scenario == "wire-mixed";
    const unsigned start = 12345, count = 600;
    unsigned wireBytes = 0, ackBytes = 0, minBytes = 1000, maxBytes = 0;
    unsigned fragmented = 0;
    feed("N12344 M110\n");
    readReply("ok\r\n");
    for (unsigned i = 0; i < count; ++i) {
        const bool v2 = scenario == "wire-binary-v2" || (mixed && i % 2 == 1);
        const unsigned n = start + i;
        char xText[24], yText[24], eText[24];
        std::snprintf(xText, sizeof(xText), "%.4f", 100.0 + .1 * (i + 1));
        std::snprintf(yText, sizeof(yText), "%.4f", 95.456);
        std::snprintf(eText, sizeof(eText), "%.5f", .004 * (i + 1));
        const float x = std::strtof(xText, nullptr), y = std::strtof(yText, nullptr);
        const float e = std::strtof(eText, nullptr);
        const bool hasF = i == 0;
        std::string frameBytes;
        if (ascii) {
            frameBytes = numbered("N" + std::to_string(n) + " G1 X" + xText + " Y" + yText + " E" + eText + (hasF ? " F3600" : ""));
            frameBytes.insert(frameBytes.size() - 1, 1, '\r');
        } else {
            const uint16_t flags = 0x00dd | (hasF ? 256 : 0) | (v2 ? 4096 : 0);
            appendU16(frameBytes, flags);
            if (v2) appendU16(frameBytes, 0);
            appendU16(frameBytes, static_cast<uint16_t>(n));
            frameBytes += '\1';
            if (v2) frameBytes += '\0';
            appendFloat(frameBytes, x);
            appendFloat(frameBytes, y);
            appendFloat(frameBytes, e);
            if (hasF) appendFloat(frameBytes, 3600.0f);
            frameBytes = withBinaryChecksum(frameBytes);
            assert(frameBytes.size() == (v2 ? 22u : 19u) + (hasF ? 4u : 0u));
        }
        wireBytes += frameBytes.size();
        minBytes = std::min(minBytes, static_cast<unsigned>(frameBytes.size()));
        maxBytes = std::max(maxBytes, static_cast<unsigned>(frameBytes.size()));
        if (i % 3 == 0) {
            const auto half = frameBytes.size() / 2;
            feed(frameBytes.substr(0, half));
            readReply("");
            assert(!GCodeInput::peekCurrentCommand() && dispatchedCommands == i);
            feed(frameBytes.substr(half));
            ++fragmented;
        } else {
            feed(frameBytes);
        }
        canonicalRead();
        assert(replies == "ok " + std::to_string(n) + "\r\n");
        ackBytes += replies.size();
        replies.clear();
        GCode* cmd = GCodeInput::peekCurrentCommand();
        assert(cmd && cmd->hasN() && cmd->N == n && cmd->hasG() && cmd->G == 1);
        assert(cmd->hasX() && cmd->hasY() && cmd->hasE());
        assert(cmd->X == x && cmd->Y == y && cmd->E == e);
        assert(cmd->hasF() == hasF);
        if (hasF) assert(cmd->F == 3600.0f);
        // ACK already emitted before normal dispatch or retirement.
        assert(dispatchedCommands == i);
        Commands::executeGCode(cmd);
        GCodeInput::popCurrentCommand();
        assert(dispatchedCommands == i + 1);
    }
    readReply(""); // consume last CRLF's LF if present
    assert(incoming.empty() && !GCodeInput::peekCurrentCommand());
    assert(flushes == 0 && ackBytes == 10 * count);
    if (mixed) assert(wireBytes == 300u * 19 + 300u * 22 + 4);
    std::printf("TASK0032_WIRE {\"scenario\":\"%s\",\"moves\":%u,\"rxBytes\":%u,\"ackBytes\":%u,\"minFrame\":%u,\"maxFrame\":%u,\"fragmented\":%u}\n",
                scenario.c_str(), count, wireBytes, ackBytes, minBytes, maxBytes, fragmented);
}
void unsupportedExtensionBaseline(unsigned bit) {
#if TASK0032_REJECT_UNSUPPORTED
    // Each unsupported second-word flag must fail before command admission.
    // These are correctly sized/checksummed packets, not random corrupt bytes.
    assert(bit>=11 && bit<=15);
    {
        std::string bytes;
        appendU16(bytes,0x108d);
        appendU16(bytes,static_cast<uint16_t>(1u<<bit));
        appendU16(bytes,1);
        appendU16(bytes,1);
        appendFloat(bytes,10.0f);
        appendFloat(bytes,5.0f);
        feed(withBinaryChecksum(bytes));
        readReply("");
        assert(GCodeInput::transportFailed() && !GCodeInput::peekCurrentCommand() && !dispatchedCommands);
    }
    canonicalLoop();
    assert(flushes==0 && transportStops==1);
    std::puts("TASK0032_UNSUPPORTED_REJECT extension rejected, zero admission and terminal");
#else
    // Characterization only: a protocol-4 U parameter is not supported
    // by this RF protocol-3 parser. It currently accepts the G1 and
    // ignores the unsupported field, which must not become a new contract.
    std::string frameBytes;
    appendU16(frameBytes, 0x108d); // V2 + N,G,X,binary
    appendU16(frameBytes, 0x0800); // U (protocol 4)
    appendU16(frameBytes, 1);
    appendU16(frameBytes, 1);
    appendFloat(frameBytes, 10.0f);
    appendFloat(frameBytes, 5.0f);
    feed(withBinaryChecksum(frameBytes));
    readReply("ok 1\r\n");
    auto* cmd = GCodeInput::peekCurrentCommand();
    assert(cmd && cmd->hasG() && cmd->G == 1 && cmd->hasX() && cmd->X == 10.0f);
    assert(cmd->isV2()); // public API; params2 itself is private
    // Do not execute this packet, even in the stub.
    GCodeInput::popCurrentCommand();
    std::puts("TASK0032_UNSUPPORTED_EXTENSION baseline accepts unsupported U field; future positive rejection required");
#endif
}


void integerWire() {
    struct Sample {const char* token;int32_t expected;};
    const Sample cases[]={
        {"0",0},{"",0},{"+",0},{"-",0},{"  +42",42},{"\t-42",-42},
        {"2147483647",INT32_MAX},{"2147483648",INT32_MAX},
        {"4294967295",INT32_MAX},{"-2147483648",INT32_MIN},
        {"-2147483649",INT32_MIN},{"00000000000000123",123},
        {"99999999999999999999",INT32_MAX},
        {"-99999999999999999999",INT32_MIN},
        {"65535",65535},{"65536",65536},{"-65536",-65536},
        {"255",255},{"256",256},{"-256",-256},
        {"12.5",12},{"0x12",0},{"- 42",0}
    };
    for(const auto& item:cases) {
        const std::string token=item.token;
        feed("N0 M110\n");readReply("ok\r\n");
        // S/P retain every original signed-long spelling oracle. Only the
        // admitted G/M/T domain changes; invalid IDs have dedicated tests.
        const bool toolFits=item.expected>=0 && uint32_t(item.expected)<=UINT8_MAX;
        const auto packet=numbered("M105 S"+token+" P"+token+(toolFits?" T"+token:""));
        assert(packet.size()<=96);
        feed(packet);
        readReply("ok 0\r\n");
        auto* c=GCodeInput::peekCurrentCommand();
        assert(c&&c->hasM()&&c->M==105&&c->hasS()&&c->S==item.expected&&
               c->hasP()&&c->P==item.expected&&c->hasT()==toolFits);
        if(toolFits)assert(c->T==uint8_t(item.expected));
        GCodeInput::popCurrentCommand();
        if(item.expected>=0 && uint32_t(item.expected)<=UINT16_MAX) {
            // Known and unknown in-range IDs are decoded, not dispatched here.
            feed(numbered("G"+token));
            readReply("ok 0\r\n");
            c=GCodeInput::peekCurrentCommand();
            assert(c&&c->hasG()&&c->G==uint16_t(item.expected));
            GCodeInput::popCurrentCommand();
            feed(numbered("M"+token));
            readReply("ok 0\r\n");
            c=GCodeInput::peekCurrentCommand();
            assert(c&&c->hasM()&&c->M==uint16_t(item.expected));
            GCodeInput::popCurrentCommand();
        }
        // N with M110 is parsed as full 32-bit and admitted as a line
        // reset, not a queued machine command. Check following numbered ACK.
        feed("N"+token+" M110\n"); // numeric parsing, not checked-envelope policy
        readReply("ok\r\n");
        assert(!GCodeInput::peekCurrentCommand());
        assert(serialReceive.lastLineNumber==uint32_t(item.expected));
    }
    // Ensure the next test starts from a known line after M110.
    feed("N0 M110\n");readReply("ok\r\n");
    // Checked numbered checksum aliases must no longer narrow modulo 256.
    std::string body="N1 M105";
    uint8_t sum=0;for(unsigned char ch:body)sum^=ch;
    feed(body+"*"+std::to_string(unsigned(sum)+256)+"\n");
    readReply("");
    assert(GCodeInput::transportFailed() && incoming.empty() && !GCodeInput::peekCurrentCommand());
    canonicalLoop();assert(transportStops==1);
    puts("decimal32 wire: signed S/P/N, valid G/M/T and strict checksum rejection PASS");
}


void rxByte(uint8_t byte,uint8_t status=0) {
    UCSR0A=status;UDR0=byte;USART0_RX_vect();
}
void rxFeed(const std::string& data) {
    for(unsigned char byte:data)rxByte(byte);
}
std::string txDrain() {
    std::string wire;
    while(UsbSerial::transmitFree()!=63){
        USART0_UDRE_vect();wire+=char(UDR0);
    }
    USART0_UDRE_vect();
    return wire;
}
void drainCanonicalTx(){replies+=txDrain();}
void canonicalRead(){GCodeInput::readFromSerial();drainCanonicalTx();}
void canonicalLoop(){Commands::commandLoop();drainCanonicalTx();}
// A real commandLoop, both receiver visits and the real UART rings.
// No UDRE progress is allowed until after the second visit.
void scanReceiveBoundary(bool emergency) {
    rxFeed(std::string(128, '\n'));
    canonicalRead();
    canonicalRead();
    assert(!UsbSerial::available() && UsbSerial::snapshotReceive().tail == 128);
    for (unsigned i = 0; i < 63; ++i) assert(UsbSerial::tryWrite('U'));

    const auto first = "\n" + numbered("N1 G1 X1");
    const auto next = numbered(emergency ? "N2 M112" : "N2 G1 X2");
    assert(next.size() <= first.size());
    // After N1, exactly as many bytes remain as in the earlier preview.
    // Reusing the cached length would hide the reset behind a pending ACK.
    const auto held = std::string(first.size() - next.size(), '\n') + next;
    rxFeed(";" + std::string(126, 'x') + first);
    scanArrival = held;
    scanReplay = true;
    bool reset = false;
    try { Commands::commandLoop(); }
    catch (const EmergencyReached&) { reset = true; }
    scanReplay = false;
    assert(scanArrival.empty() && periodicVisits == 1 && !frame.comment && !frame.length);
    const auto* n1 = GCodeInput::peekCurrentCommand();
    assert(n1 && n1->N == 1 && n1->G == 1 && n1->X == 1 && !commandQueue.full());
    assert(pendingAck.pending && pendingAck.line == 1 && !UsbSerial::transmitFree());
    assert(reset == emergency && "scan preview must detect M112 behind a pending ACK");
    if (!emergency) Commands::commandLoop(); // full TX still blocks N1 dispatch
    const auto rx = UsbSerial::snapshotReceive();
    assert(rx.tail == first.size() - 1 && rx.size == held.size());
    for (uint8_t i = 0; i < rx.size; ++i) assert(rx[i] == uint8_t(held[i]));
    assert(!dispatchedCommands && !GCodeInput::transportFailed() && replies.empty());
    assert(GCodeInput::peekCurrentCommand() == n1 && pendingAck.pending);
    assert(txDrain() == std::string(63, 'U'));
    if (emergency) return;

    Commands::commandLoop();
    assert(txDrain() == "ok 1\r\nok 2\r\n" && !pendingAck.pending && !UsbSerial::available());
    const auto* n2 = GCodeInput::peekCurrentCommand();
    assert(dispatchedCommands == 1 && n2 && n2->N == 2 && n2->G == 1 && n2->X == 2);
    Commands::commandLoop();
    assert(dispatchedCommands == 2 && !GCodeInput::peekCurrentCommand() && txDrain().empty());
}
void assertQuiet() {
    assert(replies.empty() && !GCodeInput::peekCurrentCommand());
    assert(!dispatchedCommands && !heaterRequests && !extrusionRequests);
    assert(txDrain().empty());
}
void promotedQuarantine() {
    // Model actual PrintJob's one-way transport->thermal promotion.
    assert(transportLocked && transportStops==1 && GCodeInput::transportFailed());
    transportLocked=false;thermalLocked=true;
    const auto live=liveRequests,replay=replayRequests;
    rxFeed(numbered("N3 M105")+numbered("N4 M115")+numbered("N5 M110")+"M112\n");
    for(unsigned n=0;n<8;++n){
        GCodeInput::readFromSerial();
        Commands::commandLoop();
    }
    assertQuiet();
    assert(transportStops==1 && liveRequests==live && replayRequests==replay);
}
void stageLoss(const std::string& mode) {
    if(mode=="stage-ring"){
        rxFeed(std::string(255,'q'));rxByte('9');
        assert(UsbSerial::lossFlags()&1);
    }else{
        rxFeed("G1 X");GCodeInput::readFromSerial();
        assert(!GCodeInput::peekCurrentCommand() && replies.empty());
        const uint8_t flag=mode=="stage-fe"?_BV(FE0):mode=="stage-dor"?_BV(DOR0):_BV(UPE0);
        rxByte('9',flag);rxByte('\n');
        assert(UsbSerial::lossFlags()==flag);
    }
    Commands::commandLoop();
    assert(transportLocked && transportStops==1);
    assertQuiet();promotedQuarantine();
}
void stageBoundary(const std::string& mode) {
    const bool after=mode=="stage-after";
    rxFeed(numbered(mode=="stage-m110"?"N1 M110":mode=="stage-m112"?"N1 M112":"N1 G1 X1"));
    injectBefore=!after;injectAfter=after;
    // Direct receiver call exercises the real final admission boundary;
    // outer dispatch must then retire, not execute, the accepted frame.
    GCodeInput::readFromSerial();
    assert(UsbSerial::lossFlags()==_BV(DOR0));
    if(after){
        assert(GCodeInput::peekCurrentCommand() && serialReceive.lastLineNumber==1);
        assert(replies.empty() && txDrain().empty());
    }else{
        assert(!GCodeInput::peekCurrentCommand() && serialReceive.lastLineNumber==0);
        assert(replies.empty());
    }
    Commands::commandLoop();
    assert(transportLocked && transportStops==1);
    assertQuiet();promotedQuarantine();
}
void stageBorrowed(bool full) {
    rxFeed("M117 retained message\n");GCodeInput::readFromSerial();
    auto* msg=GCodeInput::peekCurrentCommand();
    assert(msg && msg->text==std::string("retained message"));
    assert(replies.empty() && txDrain()=="ok 0\r\n");
    if(full){
        // Use two ordinary commands in a fresh scenario instead of
        // corrupting the borrowed frame: borrowed text prevents filling.
        GCodeInput::popCurrentCommand();
        rxFeed(numbered("N1 G1 X1"));GCodeInput::readFromSerial();
        rxFeed(numbered("N2 G1 X2"));GCodeInput::readFromSerial();
        assert(commandQueue.full() && txDrain()=="ok 1\r\nok 2\r\n");replies.clear();
    }
    rxByte('x',_BV(FE0));rxFeed("M112\n");
    GCodeInput::readFromSerial();
    assert(replies.empty());
    if(!full)assert(msg->text==std::string("retained message"));
    Commands::commandLoop();Commands::commandLoop();
    assert(transportLocked && transportStops==1);
    assertQuiet();promotedQuarantine();
}
void stageTx() {
    for(unsigned n=0;n<63;++n)assert(UsbSerial::tryWrite(uint8_t(n)));
    SREG=0x15;
    UsbSerial::write(0x99); // real full-ring masked failure
    assert(SREG==0x15 && UsbSerial::blockingTxFailed());
    SREG=0x95;
    rxFeed(numbered("N1 G1 X1")+"M112\n");
    Commands::commandLoop();
    assert(transportLocked && transportStops==1);
    const auto wire=txDrain();assert(wire.size()==63);
    for(unsigned n=0;n<63;++n)assert(uint8_t(wire[n])==n);
    assertQuiet();promotedQuarantine();
}
void stageThermalFirst() {
    thermalLocked=true;
    rxFeed(numbered("N1 M105"));GCodeInput::readFromSerial();
    assert(liveRequests==1 && txDrain()=="ok 1\r\n");
    rxByte('x',_BV(FE0));rxFeed(numbered("N2 M105")+numbered("N3 M115"));
    for(unsigned n=0;n<4;++n)Commands::commandLoop();
    assertQuiet();
    assert(thermalLocked && !transportStops && liveRequests==1 && !replayRequests);
}


const std::string resend2="\r\nResend:2\r\nok\r\n";
std::string checkedPacket(unsigned line,bool binaryMode) {
    if(binaryMode)
        return line==2 ? binary({0x85,0x10,0,0,uint8_t(line),uint8_t(line>>8),1,0}) :
                         binary({0x85,0,uint8_t(line),uint8_t(line>>8),1});
    return numbered("N"+std::to_string(line)+" G1 X"+std::to_string(line));
}
std::string damagedPacket(unsigned line,bool binaryMode) {
    auto packet=checkedPacket(line,binaryMode);
    if(binaryMode)packet.back()^=1;
    else packet[packet.find('X')+1]='9';
    return packet;
}
void expectN(unsigned line) {
    const auto* code=GCodeInput::peekCurrentCommand();
    assert(code && code->N==uint16_t(line));
    GCodeInput::popCurrentCommand();
}
void startChecked(bool binaryMode=false) {
    rxFeed(checkedPacket(1,binaryMode));
    GCodeInput::readFromSerial();
    assert(txDrain()=="ok 1\r\n" && replies.empty());
    expectN(1);
    assert(checkedStream==(binaryMode?ReplayMode::Binary:ReplayMode::Ascii));
}
void visitAt(uint32_t now) {
    clockMs=now;
    GCodeInput::readFromSerial();
}
void startResend(bool binaryMode=false,bool gap=false) {
    startChecked(binaryMode);
    rxFeed(gap?checkedPacket(3,binaryMode):damagedPacket(2,binaryMode));
    visitAt(1);
    assert(!GCodeInput::peekCurrentCommand() && !transportStops);
    assert(recovery.phase()==ReplayPhase::Sending && recovery.requests()==1);
    assert(txDrain()==resend2);
    assert(replies.find("ok")==std::string::npos);replies.clear();
    visitAt(1);
    assert(recovery.phase()==ReplayPhase::Waiting);
}
void rejectCandidate(const std::string& data) {
    const auto oldLine=serialReceive.currentLineNumber;
    const auto requests=recovery.requests();
    rxFeed(data);GCodeInput::readFromSerial();
    assert(!GCodeInput::peekCurrentCommand() && !frame.borrowedText);
    assert(serialReceive.lastLineNumber==1 && serialReceive.currentLineNumber==oldLine);
    assert(recovery.requests()==requests);
    assert(recovery.phase()==ReplayPhase::Waiting && txDrain().empty() && replies.empty());
}
void replayAscii(bool gap) {
    startResend(false,gap);
    // More than three correctly checksummed expected frames must not
    // publish an aliased ID, reset N, borrow text, or clear recovery.
    for(const char* body : {"G65536", "G65537", "G-65535", "G-1",
            "M65536", "M65646", "M-65426", "M65648", "M65653 alias text",
            "M2147483648", "G-2147483649", "T256", "T-256",
            "M104 S180 T256", "M206 T256 P2307 S80", "G1 T256 T0",
            "T9999999999999999999999999999999999999999999999999999999999999999"})
        rejectCandidate(numbered(std::string("N2 ")+body));
    rejectCandidate(numbered("N3 G1 X3"));
    rejectCandidate(numbered("N65538 G1 X9"));
    rejectCandidate(numbered("N2 M110"));
    rejectCandidate(numbered("N2 M112"));
    rejectCandidate(numbered("N2 N9 G1"));
    rejectCandidate("N2 M117 unchecked text\n");
    rejectCandidate("N2 M105*256\n");
    rxFeed(numbered("N2 M117 retained message")+checkedPacket(3,false));
    GCodeInput::readFromSerial();
    assert(recovery.phase()==ReplayPhase::Healthy && !recovery.requests());
    const auto* msg=GCodeInput::peekCurrentCommand();
    assert(msg && msg->text==std::string("retained message"));
    assert(txDrain()=="ok 2\r\n" && replies.empty());
    GCodeInput::readFromSerial();
    assert(msg->text==std::string("retained message") && txDrain().empty());
    expectN(2);GCodeInput::readFromSerial();
    assert(txDrain()=="ok 3\r\n");expectN(3);
    assert(!GCodeInput::peekCurrentCommand() && !transportStops);
}
void asciiIdRejectHealthy(const std::string& scenario) {
    const std::string body=scenario=="id-g-alias"?"G65537":
        scenario=="id-m110-alias"?"M65646":
        scenario=="id-negative-reset-alias"?"M-65426":
        scenario=="id-m117-alias"?"M65653 borrowed text":
        scenario=="id-t-alias"?"T256":
        scenario=="id-t-param-alias"?"M104 S180 T256":
        scenario=="id-m206-t-alias"?"M206 T256 P2307 S80":
        scenario=="id-m112-alias"?"M65648":"G99999999999999999999999999999";
    startChecked();
    rxFeed(numbered("N2 "+body));
    canonicalRead();
    assert(GCodeInput::transportFailed() && !GCodeInput::peekCurrentCommand());
    assert(!frame.borrowedText && !pendingAck.pending && serialReceive.lastLineNumber==1);
    assert(replies.empty() && txDrain().empty());
    canonicalLoop();
    assert(transportStops==1 && !dispatchedCommands && !heaterRequests && !extrusionRequests);
}
void replayBinary() {
    startResend(true);
    rxFeed(checkedPacket(2,true));GCodeInput::readFromSerial();
    assert(!GCodeInput::peekCurrentCommand() && txDrain().empty());
    rejectCandidate(std::string(31,'\0')+binary({0x83,0,2,0,110}));
    rejectCandidate(std::string(31,'\0')+binary({0x83,0,2,0,112}));
    // Reserved second-word bits remain malformed wire input, including
    // bit 15 formerly named as a decoded format status. Even repeated
    // correctly checksummed expected frames must not bypass recovery.
    for(unsigned bit=11;bit<=15;++bit)
        for(unsigned attempt=0;attempt<4;++attempt)
            rejectCandidate(std::string(31,'\0')+
                binary({0x85,0x10,0,uint8_t(1u<<(bit-8)),2,0,1,0,0,0,0,0}));
    rxFeed(std::string(31,'\0')+checkedPacket(2,true)+checkedPacket(3,true));
    GCodeInput::readFromSerial();GCodeInput::readFromSerial();
    assert(txDrain()=="ok 2\r\nok 3\r\n" && replies.empty());
    expectN(2);expectN(3);
    assert(recovery.phase()==ReplayPhase::Healthy && !transportStops);
}
// Exercise a checked stream with extension payloads on both sides of
// an actual corrupt expected frame. Recovery is a wire property, not
// dependent on retaining values of currently ignored fields.
std::string checkedExtensionPacket(unsigned line, bool binaryMode, bool withI) {
    if (!binaryMode)
        return numbered("N"+std::to_string(line)+" G1 J0 R-2"+(withI?" I2.5":""));
    std::string payload;
    appendU16(payload,0x1085);
    appendU16(payload,withI?7:6); // Independent IJ R wire bits.
    appendU16(payload,line);
    appendU16(payload,1);
    if(withI)appendFloat(payload,2.5f);
    appendFloat(payload,0.0f);
    appendFloat(payload,-2.0f);
    return withBinaryChecksum(payload);
}
void replayExtensions(bool binaryMode) {
    rxFeed(checkedExtensionPacket(1,binaryMode,true));GCodeInput::readFromSerial();
    assert(txDrain()=="ok 1\r\n" && replies.empty());
    GCode* code=GCodeInput::peekCurrentCommand();
    assert(code && code->N==1 && code->extensionMask()==7 && code->getI()==2.5f);
    expectN(1);
    auto damaged=checkedExtensionPacket(2,binaryMode,false);
    if(binaryMode)damaged.back()^=1;
    else damaged[damaged.find("J0")+1]='9';
    rxFeed(damaged);visitAt(1);
    assert(recovery.phase()==ReplayPhase::Sending && recovery.requests()==1);
    assert(!GCodeInput::peekCurrentCommand() && txDrain()==resend2);
    replies.clear();visitAt(1);
    assert(recovery.phase()==ReplayPhase::Waiting);
    const auto sync=binaryMode?std::string(31,'\0'):std::string();
    rxFeed(sync+checkedExtensionPacket(2,binaryMode,false)+checkedExtensionPacket(3,binaryMode,true));
    GCodeInput::readFromSerial();GCodeInput::readFromSerial();
    assert(txDrain()=="ok 2\r\nok 3\r\n" && replies.empty());
    code=GCodeInput::peekCurrentCommand();
    assert(code && code->N==2 && code->extensionMask()==6 && !code->hasI() && code->hasR());
    expectN(2);
    code=GCodeInput::peekCurrentCommand();
    assert(code && code->N==3 && code->extensionMask()==7 && code->getI()==2.5f);
    expectN(3);
    assert(recovery.phase()==ReplayPhase::Healthy && !transportStops && !GCodeInput::peekCurrentCommand());
}
void replayRetries(bool fatal) {
    startResend();
    uint32_t now=1;
    for(unsigned attempt=1;attempt<3;++attempt){
        rejectCandidate(damagedPacket(2,false));
        visitAt(now+1999);assert(txDrain().empty() && recovery.requests()==attempt);
        now+=2000;visitAt(now);
        assert(txDrain()==resend2 && recovery.requests()==attempt+1);
        visitAt(now);
    }
    if(fatal){
        visitAt(now+2000);
        assert(GCodeInput::transportFailed() && recovery.cause()==ResendPolicy::Cause::Exhausted);
        Commands::commandLoop();
        assert(transportLocked && transportStops==1 && txDrain().empty());
        promotedQuarantine();
    }else{
        rxFeed(checkedPacket(2,false));visitAt(now+1);
        assert(txDrain()=="ok 2\r\n" && recovery.phase()==ReplayPhase::Healthy);
        expectN(2);
        // A later independent episode has a fresh budget.
        rxFeed(damagedPacket(3,false));visitAt(now+2);
        assert(txDrain()=="\r\nResend:3\r\nok\r\n" && recovery.requests()==1);
    }
}
void replayUnidentified(const std::string& mode) {
    if(mode=="replay-unidentified")rxFeed("G1 X1*0\n");
    else if(mode=="replay-alias")rxFeed(numbered("N1 F100 N2"));
    else {
        startChecked();
        rxFeed("N2 G1 X");
        visitAt(1);visitAt(202);
        assert(GCodeInput::transportFailed() && !recovery.requests());
        Commands::commandLoop();
        assert(transportStops==1 && txDrain().empty());
        return;
    }
    GCodeInput::readFromSerial();
    assert(GCodeInput::transportFailed() && !recovery.requests());
    Commands::commandLoop();
    assert(transportStops==1 && !GCodeInput::peekCurrentCommand() && txDrain().empty());
    assert(replies.find("ok")==std::string::npos);
}
void replayAck(bool fatal) {
    for(unsigned n=0;n<63;++n)assert(UsbSerial::tryWrite(uint8_t(n)));
    rxFeed(checkedPacket(1,false));visitAt(0);
    assert(pendingAck.pending && GCodeInput::peekCurrentCommand());
    rxFeed(checkedPacket(2,false));visitAt(1999);
    assert(pendingAck.pending && serialReceive.lastLineNumber==1);
    if(fatal){
        visitAt(2000);assert(GCodeInput::transportFailed());
        Commands::commandLoop();assert(transportStops==1);
        assert(txDrain().size()==63);assertQuiet();
    }else{
        assert(txDrain().size()==63);visitAt(1999);
        assert(txDrain()=="ok 1\r\nok 2\r\n");
        expectN(1);expectN(2);
        assert(!pendingAck.pending && !transportStops);
    }
}
void replayMarkerLoss() {
    startChecked();
    rxFeed(damagedPacket(2,false));visitAt(1);
    assert(recovery.phase()==ReplayPhase::Sending && UsbSerial::resyncPending());
    rxByte('x',_BV(DOR0));
    assert(txDrain()==resend2);
    assert(UsbSerial::lossFlags()==_BV(DOR0) && !UsbSerial::resyncPending());
    Commands::commandLoop();
    assert(transportStops==1 && !GCodeInput::peekCurrentCommand());
    promotedQuarantine();
}
void replayDispatchHold(bool ackOnly) {
    if(ackOnly) {
        for(unsigned n=0;n<63;++n)assert(UsbSerial::tryWrite(uint8_t(n)));
        rxFeed(checkedPacket(1,false));
        Commands::commandLoop();
        assert(pendingAck.pending && GCodeInput::dispatchDeferred());
        assert(GCodeInput::peekCurrentCommand() && !dispatchedCommands);
        assert(txDrain().size()==63);
        Commands::commandLoop();
        assert(txDrain()=="ok 1\r\n" && dispatchedCommands==1);
        assert(!GCodeInput::peekCurrentCommand() && !GCodeInput::dispatchDeferred());
    }else{
        rxFeed(checkedPacket(1,false));GCodeInput::readFromSerial();
        assert(txDrain()=="ok 1\r\n" && GCodeInput::peekCurrentCommand());
        rxFeed(damagedPacket(2,false));clockMs=1;
        Commands::commandLoop();
        assert(recovery.phase()==ReplayPhase::Sending && GCodeInput::dispatchDeferred());
        assert(!dispatchedCommands && GCodeInput::peekCurrentCommand()->N==1);
        assert(txDrain()==resend2);
        // No new blocking machine command may start while the policy is
        // waiting for an identifiable verified expected frame.
        for(unsigned n=0;n<8;++n)Commands::commandLoop();
        assert(recovery.phase()==ReplayPhase::Waiting && !dispatchedCommands);
        rxFeed(checkedPacket(2,false));Commands::commandLoop();
        assert(txDrain()=="ok 2\r\n" && dispatchedCommands==1);
        assert(GCodeInput::peekCurrentCommand()->N==2);
        Commands::commandLoop();
        assert(dispatchedCommands==2 && !GCodeInput::peekCurrentCommand());
    }
    assert(!transportStops && replies.empty());
}
void replayThermal() {
    startResend();thermalLocked=true;
    rxFeed(numbered("N2 M105")+numbered("N3 M115"));
    for(unsigned n=0;n<5;++n)Commands::commandLoop();
    assert(!liveRequests && !replayRequests && !transportStops);
    assertQuiet();
}

void numberedLines() {
    feed("N40 M110\n");
    readReply("ok\r\n");
    assert(!GCodeInput::peekCurrentCommand());

    const std::string move = numbered("N41 G1 X1.25 E0.5");
    feed(move.substr(0, 7));
    readReply("");
    assert(!GCodeInput::peekCurrentCommand());
    feed(move.substr(7));
    readReply("ok 41\r\n");
    GCode* code = GCodeInput::peekCurrentCommand();
    assert(code && code->N == 41 && code->G == 1 && code->X == 1.25f && code->E == 0.5f);
    GCodeInput::popCurrentCommand();

    feed(move);
    readReply("skip 41\r\nok\r\n");
    assert(!GCodeInput::peekCurrentCommand());
    feed(numbered("N43 M105"));
    readReply("\r\nResend:42\r\nok\r\n");
    assert(flushes == 0);
    feed(numbered("N42 M105"));
    readReply("ok 42\r\n");
    popM(105);

    feed("N43 M105*0\n");
    readReply("\r\nResend:43\r\nok\r\n");
    assert(!GCodeInput::peekCurrentCommand());
}

void queueBackpressure() {
    feed("M105\r\nM114\nM115\n");
    readReply("ok 0\r\n");
    readReply("ok 0\r\n");
    const auto waiting = incoming.size();
    assert(waiting > 0);
    clockMs = 2000;
    readReply("busy: processing\r\n");
    assert(incoming.size() == waiting);
    popM(105);
    readReply("ok 0\r\n");
    popM(114);
    popM(115);
    assert(!GCodeInput::peekCurrentCommand());
}

void displayText() {
    feed("M117 Cooling down\nM115\n");
    readReply("ok 0\r\n");
    readReply("");
    auto* display = GCodeInput::peekCurrentCommand();
    assert(display && display->text == std::string("Cooling down"));
    popM(117);
    readReply("ok 0\r\n");
    popM(115);
    assert(replies.empty());

    // M117 is opaque panel text, including the normal CGRAM slot codes.
    const std::string glyphs("\001\002\003\004\005\006\007");
    feed("M117 " + glyphs + "\n");
    readReply("ok 0\r\n");
    display = GCodeInput::peekCurrentCommand();
    assert(display && display->hasString() && display->text == glyphs);
    popM(117);
}

void idleAndPartialLine() {
    clockMs = 1000;
    readReply("");
    clockMs = 1001;
    readReply("wait\r\n");
    feed("G1 X");
    readReply("");
    clockMs += 200;
    readReply("");
    ++clockMs;
    readReply("");
    assert(!GCodeInput::peekCurrentCommand() && GCodeInput::transportFailed());
    canonicalLoop();assert(transportStops==1 && flushes==0);
}

// Independent historical wire oracle. Do not construct the inputs from the
// production field definitions: an accidental renumbering must fail here.
void binaryFrameMaskContract() {
    static_assert(GCodeFields::NField == 0x0001 && GCodeFields::MField == 0x0002
        && GCodeFields::GField == 0x0004 && GCodeFields::XField == 0x0008
        && GCodeFields::YField == 0x0010 && GCodeFields::ZField == 0x0020
        && GCodeFields::EField == 0x0040 && GCodeFields::binaryMarker == 0x0080
        && GCodeFields::FField == 0x0100 && GCodeFields::TField == 0x0200
        && GCodeFields::SField == 0x0400 && GCodeFields::PField == 0x0800
        && GCodeFields::version2 == 0x1000 && GCodeFields::futureExtension == 0x2000
        && GCodeFields::internalFlag == 0x4000 && GCodeFields::textField == 0x8000,
        "historical primary wire flags");
    static_assert(GCodeFields::IField == 0x0001 && GCodeFields::JField == 0x0002
        && GCodeFields::RField == 0x0004 && GCodeFields::DField == 0x0008
        && GCodeFields::CField == 0x0010 && GCodeFields::HField == 0x0020
        && GCodeFields::AField == 0x0040 && GCodeFields::BField == 0x0080
        && GCodeFields::KField == 0x0100 && GCodeFields::LField == 0x0200
        && GCodeFields::OField == 0x0400 && GCodeFields::extensionCount == 11
        && GCodeFields::reservedExtensionFields == 0xf800, "historical secondary word; bits 11-15 reserved");
    static_assert(GCodeFields::commandFields == 0x0306
        && GCodeFields::mMetadataFields == 0x1083
        && GCodeFields::reservedPrimaryFields == 0x6000, "historical combined masks");

    // Exhaust both words independently, including unsupported bits. Sizing
    // must consume reserved extension payloads before the decoder rejects them.
    for (uint32_t word = 0; word < 65536; ++word) {
        const bool v2 = word & 0x1000;
        const uint8_t sizes[] = {2, uint8_t(v2 ? 2 : 1), uint8_t(v2 ? 2 : 1),
                                 4, 4, 4, 4, 0, 4, 1, 4, 4, 2, 0, 0, 0};
        unsigned expected = 4;
        for (unsigned bit = 0; bit < 16; ++bit)
            if (word & (1u << bit)) expected += sizes[bit];
        for (unsigned text : {0u, 79u, 80u, 255u}) {
            const uint8_t bytes[] = {uint8_t(word), uint8_t(word >> 8), 0, 0, uint8_t(text)};
            const unsigned payload = word & 0x8000 ? (v2 ? std::min(text + 1, 80u) : 16u) : 0u;
            assert(BinaryFrame::size(bytes) == expected + payload);
        }
        const uint8_t extended[] = {0x82, 0x10, uint8_t(word), uint8_t(word >> 8), 0};
        unsigned extra = 0;
        for (unsigned bit = 0; bit < 16; ++bit)
            if (word & (1u << bit)) extra += 4;
        assert(BinaryFrame::size(extended) == 8 + extra);
    }
}

void binaryFrames() {
    binaryFrameMaskContract();
    feed(binary({0x85, 0x00, 0x01, 0x00, 0x01}));
    readReply("ok 1\r\n");
    GCode* command = GCodeInput::peekCurrentCommand();
    assert(command && command->N == 1 && command->hasG() && command->G == 1 && !command->isV2());
    GCodeInput::popCurrentCommand();

    auto packet = binary({0x83, 0x10, 0x00, 0x00, 0x02, 0x00, 0x2F, 0x0C});
    auto corrupted = packet;
    corrupted.back() ^= 1;
    feed(corrupted);
    readReply("Error:Wrong checksum\r\n\r\nResend:2\r\nok\r\n");
    feed(std::string(31, '\0') + packet);
    readReply("ok 2\r\n");
    assert(GCodeInput::peekCurrentCommand()->isV2());
    popM(3119);

    feed(numbered("N3 M105"));
    readReply("ok 3\r\n");
    popM(105);
}

void corruptAsciiReport() {
    // An unnumbered bad checksum reaches the ASCII diagnostic directly;
    // checked numbered replay errors are rejected earlier by the envelope.
    feed("M105*0\n");
    readReply("Error:Wrong checksum\r\nCorrupted: M105*0\r\n");
    assert(GCodeInput::transportFailed() && !GCodeInput::peekCurrentCommand());
    assert(!pendingAck.pending && !statusCommands && !dispatchedCommands);
    canonicalLoop();
    assert(transportStops==1 && !statusCommands && !dispatchedCommands);
}

void overflowAndRecovery() {
    feed(std::string(96, 'X'));
    readReply("");
    assert(GCodeInput::transportFailed() && !GCodeInput::peekCurrentCommand());
    canonicalLoop();assert(transportStops==1 && flushes==0);
}
void frameLimit() {
    // A terminator in byte 96 is still a complete ASCII frame.
    feed("M105" + std::string(91, ' ') + "\n");
    readReply("ok 0\r\n");
    popM(105);
}

void binaryText() {
    const auto packet = panelPacket(79, 79);
    const auto next = binary({0x82, 0x00, 105});
    feed(packet.substr(0, 5));
    readReply("");
    feed(packet.substr(5) + next);
    readReply("ok 0\r\n");
    const auto waiting = incoming.size();
    readReply("");
    assert(incoming.size() == waiting);
    auto* display = GCodeInput::peekCurrentCommand();
    assert(display && display->text == std::string(79, 'Q'));
    popM(117);
    readReply("ok 0\r\n");
    popM(105);

    // A binary text frame without any text is also valid.
    feed(panelPacket(0, 0));
    readReply("ok 0\r\n");
    assert(GCodeInput::peekCurrentCommand()->text == std::string());
    popM(117);

    // V2 text carries the same nonzero CGRAM codes as ASCII M117.
    feed(binary({0x82, 0x90, 0, 0, 7, 0x75, 0, 1, 2, 3, 4, 5, 6, 7}));
    readReply("ok 0\r\n");
    display = GCodeInput::peekCurrentCommand();
    assert(display && display->hasString() &&
           display->text == std::string("\001\002\003\004\005\006\007"));
    popM(117);
}

void binaryTextClipped(uint8_t badLength) {
    // Valid Fletcher over clipped bytes cannot legitimize an unnumbered
    // packet with an out-of-range declared payload.
    feed(panelPacket(badLength,79));
    readReply("");
    assert(GCodeInput::transportFailed() && !GCodeInput::peekCurrentCommand());
    canonicalLoop();assert(transportStops==1 && flushes==0);
}

// Long discarded input must yield to foreground services even though it
// never fills the command frame. Preserve comment and binary resync state
// across the visit boundary; no command is acknowledged prematurely.
void boundedReceive() {
    feed("M105;" + std::string(400, 'x') + "\nM114\n");
    for (unsigned i = 0; i < 3; ++i) {
        const auto before = incoming.size();
        canonicalLoop();
        assert(before - incoming.size() == 127);
        assert(periodicVisits == i + 1 && replies.empty());
        assert(!GCodeInput::peekCurrentCommand());
    }
    canonicalLoop();
    assert(periodicVisits == 4 && replies == "ok 0\r\n" && statusCommands == 1);
    replies.clear();
    canonicalLoop();
    assert(periodicVisits == 5 && replies == "ok 0\r\n" && statusCommands == 2);
    assert(incoming.empty());
    replies.clear();

    // Establish an actual checked numbered binary stream. Unnumbered
    // traffic cannot prove which packet would need to be replayed.
    feed(binary({0x83,0,1,0,105}));
    readReply("ok 1\r\n");popM(105);
    auto packet=binary({0x83,0,2,0,105});
    auto bad=packet;bad.back()^=1;feed(bad);
    readReply("Error:Wrong checksum\r\n\r\nResend:2\r\nok\r\n");
    feed(std::string(300, 'x') + std::string(31, '\0') + packet);
    for (unsigned i = 0; i < 2; ++i) {
        const auto before = incoming.size();
        readReply("");
        assert(before - incoming.size() == 127);
        assert(!GCodeInput::peekCurrentCommand());
    }
    readReply("ok 2\r\n");
    popM(105);
    assert(incoming.empty());

    // In a healthy checked binary stream, discard idle NULs within the
    // ordinary per-visit budget, then decode the next frame without resync.
    const auto next = binary({0x83,0x10,0,0,3,0,105,0});
    feed(std::string(128, '\0') + next);
    const auto before = incoming.size();
    canonicalLoop();
    assert(before - incoming.size() == 127);
    assert(replies.empty() && !GCodeInput::peekCurrentCommand());
    readReply("ok 3\r\n");
    assert(GCodeInput::peekCurrentCommand()->isV2());
    popM(105);
    assert(incoming.empty() && !GCodeInput::transportFailed());
}

void sustainedAdmission() {
    feed("N65534 M110\n");
    readReply("ok\r\n");
    // Exercise line-number wrap, slot wrap and backpressure, without making
    // host wall-clock timings into claims about the AVR's throughput.
    for (unsigned line = 65535; line < 65535 + 256; line += 2) {
        feed(numbered("N" + std::to_string(line) + " M105") +
             numbered("N" + std::to_string(line + 1) + " M114"));
        readReply("ok " + std::to_string(line) + "\r\n");
        readReply("ok " + std::to_string(line + 1) + "\r\n");
        readReply("");
        assert(GCodeInput::peekCurrentCommand()->N == static_cast<uint16_t>(line));
        popM(105);
        assert(GCodeInput::peekCurrentCommand()->N == static_cast<uint16_t>(line + 1));
        popM(114);
    }
    assert(incoming.empty() && !GCodeInput::peekCurrentCommand() && flushes == 0);
}

void emergencyAdmission() {
    stopped = true;
    // M112 is handled before line-number validation and command blocking.
    feed("N99 M112\n");
    try {
        canonicalRead();
        assert(false && "Emergency stop must not return to admission");
    } catch (const EmergencyReached&) {
        assert(replies.empty() && !GCodeInput::peekCurrentCommand() && flushes == 0);
    }
}

void stopDrainsInput() {
    feed("N1 M104 S200\n");
    readReply("ok 1\r\n");
    assert(GCodeInput::peekCurrentCommand());
    stopped = true;
    canonicalLoop();
    assert(!GCodeInput::peekCurrentCommand());
    feed("N2 M105\n");
    readReply("ok 2\r\n");
    assert(!GCodeInput::peekCurrentCommand());
    stopped = false;
    feed("N3 M105\n");
    readReply("ok 3\r\n");
    popM(105);
}

void legacyStream(const std::string& scenario) {
    // Positive control: retired M111 S7 is harmless; ordinary commands still run.
    feed("M111 S7\nM104 S100\nM140 S40\nG1 E1\n");
    while (!incoming.empty()) canonicalLoop();
    assert(!legacyRejected && heaterRequests == 2 && extrusionRequests == 1);
    replies.clear();
    const unsigned normalDispatches = dispatchedCommands;
    if (scenario == "legacy-during-stop") stopped = true;
    const bool inch = scenario == "inch-ascii" || scenario == "inch-binary";
    const unsigned legacyMask = inch ? 0 : scenario == "legacy-ascii" ? 8 : 15;
    if (scenario == "inch-ascii") {
        feed(numbered("N1 G20"));
    } else if (scenario == "inch-binary") {
        // Binary V1 G20 (G field, one byte).
        feed(binary({0x84, 0x00, 20}));
    } else if (scenario == "legacy-binary") {
        // Binary V1 M111 S15 (M and 32-bit S).
        feed(binary({0x82, 0x04, 111, 15, 0, 0, 0}));
    } else {
        feed(numbered("N1 M111 S" + std::to_string(legacyMask)));
    }
    canonicalLoop();
    assert(legacyRejected && stopRequests == 1);
    assert(replies.find(inch ? "G20 unsupported" : "M111 bit 8 unsupported") != std::string::npos);
    assert(replies.find("ok ") != std::string::npos);
    assert(!GCodeInput::peekCurrentCommand());
    stopped = false; // stop cleanup finished; legacy rejection must survive it
    // A legacy host clears debug, resets line numbers and blindly keeps streaming.
    replies.clear();
    if (scenario == "legacy-binary") {
        feed(binary({0x82, 0x04, 104, 200, 0, 0, 0}));
        canonicalLoop();
        assert(heaterRequests == 2 && dispatchedCommands == normalDispatches);
    }
    // Switching from binary to ASCII requires a checksummed frame.
    feed(numbered("M111 S0"));
    feed("M110\nM104 S200\nM109 S200\nM140 S60\nM190 S60\nM116\n"
         "G28\nG90\nM83\nG1 X1 E5\nG1 E2\nM303 S150\nM223 S10\n"
         "M3912\nM3913\nM3914\nT0\nF1200\nM3029 S1077\nM105\nM114\nM115\n");
    unsigned loops = 0;
    while (!incoming.empty() || GCodeInput::peekCurrentCommand()) {
        assert(++loops < 100);
        canonicalLoop();
    }
    assert(legacyRejected && stopRequests == 1);
    assert(dispatchedCommands == normalDispatches && heaterRequests == 2 && extrusionRequests == 1);
    assert(statusCommands == 3 && replies.find("Job rejected;") != std::string::npos);
    feed("M3079\n");canonicalLoop(); // completion cannot bypass legacy rejection
    assert(dispatchedCommands == normalDispatches && heaterRequests == 2 && extrusionRequests == 1);
    feed("M111 S8\n");
    canonicalLoop();
    assert(legacyRejected && stopRequests == 1);
}

void legacyCorrupt() {
    feed("N1 M111 S8*0\n");
    canonicalLoop();
    assert(!legacyRejected && !stopRequests && transportStops==1 &&
           !GCodeInput::peekCurrentCommand() && !dispatchedCommands);
    assert(replies.find("ok")==std::string::npos);
}

void strictEepromSyntax() {
    // Exhaust both signed alias neighborhoods before the 8-bit/16-bit conversion.
    for(int32_t type=-65536;type<=65536;++type){
        const std::string line="M206 T"+std::to_string(type)+" P2307 "+(type==3?"X1":"S80");
        assert(validEepromAscii(line.c_str())==(type>=0&&type<=3));
    }
    for(int32_t pos=-65536;pos<=65536;++pos){
        const std::string line="M206 T0 P"+std::to_string(pos)+" S80";
        assert(validEepromAscii(line.c_str())==(pos>=2048&&pos<3072));
    }
    for(const char* valid:{"M206 T0 P2307 S80","m206p2307t0s80","N1 M206 T3 P2308 X1.25*12",
                          "M206 T3 P2308 X-1.25e+2","M206 T2 P2723 S2147483647",
                          "M206 T2 P2723 S-2147483648","T0 M206 P2307 S+80",
                          "M206 T0 P2307 S80 ; comment"})assert(validEepromAscii(valid));
    for(const char* invalid:{"M206 T0 P107 S80","M206 T0 P3072 S80","M206 T256 P2307 S80","M206 T-256 P2307 S80","M206 T P2307 S80",
        "M206 T0 P S80","M206 T0 P2307 S","M206 T0 P2307 S1.5","M206 T0 P2307 S2147483648",
        "M206 T0 P2307 S-2147483649","M65742 T0 P2307 S80","M206 T0 P67843 S80",
        "M206 T3 P2308 X","M206 T3 P2308 X1e","M206 T3 P2308 X1.2.3",
        "M206 T0 T0 P2307 S80","M206 T0 P2307 P2308 S80","M206 T0 P2307 S80 X1",
        "M206 T0 P2307 S80*0 T1","M206 T3 P2308 S1","M206 T0 P2307 X1",
        "M206 P2307 S80","M206 T0 P2307","M206 T3 P2308 Xnan"})
        assert(!validEepromAscii(invalid));
    // Ordinary unnumbered commands use the existing numbered-style ACK (current N=0).
    feed("M206 T0 P2307 S80\n");readReply("ok 0\r\n");popM(206);
    // In-range but invalid EEPROM type reaches the strict settings syntax
    // check. Out-of-width T256 is rejected earlier by the ID-domain guard;
    // the separate id-m206-t-alias scenario proves terminal non-admission.
    feed("M206 T4 P2307 S80\n");
    for(unsigned i=0;i<8;++i)canonicalRead();
    assert(!GCodeInput::peekCurrentCommand());
    assert(replies.find("Invalid M206 syntax")!=std::string::npos);
    for (const char* invalid : {"M3902 Z S2","M3902 Z0 S2.5","M3902 Z1e-80",
            "M3902 Z0 Z1 Z0","M3902 Q1 Z0","M3902 S2","M3902 Z0 S1 S2","M3902.2 Z0"})
        assert(!validEepromAscii(invalid,3902));
    assert(validEepromAscii("N12 M3902 Z-0.00 S2*88",3902));
    assert(validEepromAscii("M3009 S-1",3009) && !validEepromAscii("M3009 S1.5",3009));
}

void retiredBedMeshReportWire() {
    using namespace GCodeFields;
    const char* const arguments[] = {"", " S1 P0", " S9 P1"};
    unsigned line = 0;
    for (const bool v2 : {false, true}) {
        for (unsigned variant = 0; variant < 3; ++variant) {
            const bool explicitSlot = variant != 0;
            const uint8_t slot = variant == 1 ? 1 : 9;
            const uint8_t units = variant == 1 ? 0 : 1;
            ++line;
            if (v2) {
                std::string bytes;
                appendU16(bytes, binaryMarker | version2 | NField | MField |
                    (explicitSlot ? SField | PField : 0));
                appendU16(bytes, 0); // No extension fields.
                appendU16(bytes, line);
                appendU16(bytes, 3904);
                if (explicitSlot) {
                    bytes += char(slot);
                    bytes.append(3, '\0');
                    bytes += char(units);
                    bytes.append(3, '\0');
                }
                rxFeed(withBinaryChecksum(bytes));
            } else {
                rxFeed(numbered("N" + std::to_string(line) + " M3904" + arguments[variant]));
            }
            readReply("ok " + std::to_string(line) + "\r\n");
            GCode* cmd = GCodeInput::peekCurrentCommand();
            assert(cmd && cmd->hasN() && cmd->N == line && cmd->hasM() && cmd->M == 3904);
            assert(cmd->isV2() == v2 && cmd->hasS() == explicitSlot && cmd->hasP() == explicitSlot);
            if (explicitSlot) assert(cmd->S == slot && cmd->P == units);
            // cu034-dispatch-contract exercises consumption by the actual dispatcher.
            GCodeInput::popCurrentCommand();
            assert(!GCodeInput::peekCurrentCommand() && serialReceive.lastLineNumber == line);
        }
    }
    readReply("");
    assert(!GCodeInput::transportFailed() && !dispatchedCommands);
}
void thermalEmergency() {
    feed("N1 M104 S200\n");
    readReply("ok 1\r\n");
    assert(GCodeInput::peekCurrentCommand());
    thermalLocked=true;
    canonicalLoop(); // old admitted command is retired without execution/echo
    assert(!GCodeInput::peekCurrentCommand()&&dispatchedCommands==0&&replies.empty());
    feed(numbered("N2 M105"));
    for(unsigned n=0;n<63;++n)assert(UsbSerial::tryWrite(0x55));
    for(unsigned n=0;n<1000;++n)Commands::commandLoop(); // deliberately no TX progress
    assert(!incoming.empty()&&replies.empty()&&liveRequests==0&&periodicVisits==1001);
    assert(txDrain()==std::string(63,'U'));
    readReply("ok 2\r\n");
    assert(liveRequests==1&&!GCodeInput::peekCurrentCommand());
    feed(numbered("N2 M105"));readReply("skip 2\r\nok\r\n");
    assert(liveRequests==1);
    feed(numbered("N4 M105"));readReply("\r\nResend:3\r\nok\r\n");
    feed("N3 M105*0\n");readReply("\r\nResend:3\r\nok\r\n");
    // Terminal diagnostics still work, but narrowed aliases must not request
    // telemetry, reset the line number, or get admitted as machine commands.
    for(const char* body : {"M65641", "M65651", "M65646", "M65648", "M105 T256"}) {
        feed(numbered(std::string("N3 ")+body));readReply("\r\nResend:3\r\nok\r\n");
        assert(thermalLocked && serialReceive.lastLineNumber==2);
        assert(liveRequests==1 && !replayRequests && !historyRequests);
        assert(!frame.borrowedText && !GCodeInput::peekCurrentCommand() && !dispatchedCommands);
    }
    feed(numbered("N3 M112"));readReply("Error: THERMAL EMERGENCY\r\nok 3\r\n");
    feed(numbered("N4 M999"));readReply("Error: THERMAL EMERGENCY\r\nok 4\r\n");
    feed(numbered("N5 M115"));readReply("ok 5\r\n");
    assert(replayRequests==1);
    feed(binary({0x83,0x00,0x06,0x00,105}));readReply("ok 6\r\n");
    assert(liveRequests==2);
    feed(binary({0x85,0x00,0x07,0x00,1}));readReply("Error: THERMAL EMERGENCY\r\nok 7\r\n");
    feed(numbered("N8 M110"));readReply("ok\r\n");
    feed(numbered("N9 M3950"));readReply("ok 9\r\n");
    assert(historyRequests==1);
    feed(numbered("N10 M3079"));readReply("Error: THERMAL EMERGENCY\r\nok 10\r\n");
    assert(!GCodeInput::peekCurrentCommand()&&dispatchedCommands==0&&heaterRequests==0&&flushes==0);
}

void heatWaitTerminal(bool queuedHeat) {
    // Publish an actual M116 and the next host command before the abort.
    // Two processes cover both heating and movement in the final FIFO slot.
    rxFeed(numbered("N1 M116"));
    readReply("ok 1\r\n");
    rxFeed(numbered(queuedHeat ? "N2 M104 S200" : "N2 G1 X20 E2"));
    readReply("ok 2\r\n");
    assert(commandQueue.full() && GCodeInput::peekCurrentCommand()->M == 116);
    replayBlockingWait = true;
    replayWaitState = WaitHeater;
    heatWaitParticipantLoss = true;
    canonicalLoop();
    assert(heatWaitCalls == 1 && heatWaitStops == 1 && heatWaitLocked);
    assert(!thermalLocked && !transportLocked && !GCodeInput::transportFailed());
    assert(blockingWaitVisits == 1 && !Printer::inactivity.waitActive());
    GCode* last = GCodeInput::peekCurrentCommand();
    assert(last && last->hasN() && last->N == 2);
    if (queuedHeat) assert(last->hasM() && last->M == 104 && last->S == 200);
    else assert(last->hasG() && last->G == 1 && last->X == 20 && last->E == 2);
    canonicalLoop(); // retire the last already-published FIFO slot
    assertQuiet();
    assert(!pendingOutputVisits && !stopRequests);

    // Keep the nonthermal receiver contract: future bytes are not admitted
    // or interpreted as diagnostics, reset, presentation or print recovery.
    const std::string future = "M104 S210\nM109 S220\nM140 S60\nM190 S70\nG1 X20 E2\nG28\n"
        "M3079\nM3912\nM502\nM999\nM110\nM112\nM105\nM115\nM3950\nT1\n";
    assert(future.size() < UsbSerial::receiveCapacity);
    rxFeed(future);
    const auto held = UsbSerial::snapshotReceive();
    feed(numbered("N3 M104 S230") + numbered("N4 G1 X30 E3"));
    const auto incomingHeld = incoming.size();
    for (unsigned visit=0; visit<1000; ++visit) canonicalLoop();
    const auto after = UsbSerial::snapshotReceive();
    assert(after.tail == held.tail && after.size == held.size && incoming.size() == incomingHeld);
    assertQuiet();
    assert(serialReceive.lastLineNumber == 2 && !GCodeInput::transportFailed());
    assert(Printer::printJob.heatWaitEmergency() && Printer::printJob.commandsBlocked());
    assert(Printer::printJob.nonThermalEmergency() && Printer::heatingInhibited());
    assert(heatWaitCalls == 1 && heatWaitStops == 1 && !transportStops && !stopRequests);
    assert(!liveRequests && !replayRequests && !historyRequests && !pendingOutputVisits && !flushes);
    assert(GCodeCommands::BlockingWait::coldHeater.targetTemperatureC == 0);
    std::puts("HeatWait terminal: old FIFO retired, continuing UART frozen, no heater/motion/reset/recovery dispatch PASS");
}

void postStopOutputBoundary() {
    feed("G1 X1\nG1 X2\n");
    canonicalRead();
    canonicalRead();
    assert(GCodeInput::peekCurrentCommand());
    stopped = true;
    canonicalLoop();
    assert(GCodeInput::peekCurrentCommand() && !pendingOutputVisits);
    canonicalLoop();
    assert(!GCodeInput::peekCurrentCommand() && pendingOutputVisits == 1);
    assert(!dispatchedCommands);
    thermalLocked = true;
    canonicalLoop();
    assert(pendingOutputVisits == 1);
}

void panelMotionHandoff() {
    assert(Commands::panelJogEntryAllowed());
    checkPanelDuringHost = true;
    maintenanceOpen = jogMoving = true;
    feed("M105\n");
    canonicalLoop();
    assert(statusCommands == 1 && maintenanceOpen && !hostTakeovers);

    feed("G1 X25\nG28\n");
    canonicalLoop();
    auto* const first = GCodeInput::peekCurrentCommand();
    assert(first && first->G == 1 && !maintenanceOpen && hostTakeovers == 1);
    assert(!Commands::panelJogEntryAllowed() && !dispatchedCommands);
    canonicalLoop();
    assert(first == GCodeInput::peekCurrentCommand() && !dispatchedCommands);
    jogMoving = false;
    canonicalLoop();
    assert(dispatchedCommands == 1 && GCodeInput::peekCurrentCommand()->G == 28);
    canonicalLoop();
    assert(dispatchedCommands == 2 && !GCodeInput::peekCurrentCommand());

    // A physical E hardkey may run outside the maintenance page. Its final
    // timer pulse still owns motion after the direct slot has retired.
    idlePanelExtruding = true;
    feed("G28\n");
    canonicalLoop();
    auto* const homing = GCodeInput::peekCurrentCommand();
    assert(homing && homing->G == 28 && dispatchedCommands == 2);
    canonicalLoop();
    assert(homing == GCodeInput::peekCurrentCommand() && dispatchedCommands == 2);
    idlePanelExtruding = false;
    canonicalLoop();
    assert(!GCodeInput::peekCurrentCommand() && dispatchedCommands == 3);

    maintenanceOpen = jogMoving = printPaused = pauseSettled = true;
    feed("G1 X30\nM115\n");
    canonicalLoop();
    assert(Commands::panelJogEntryAllowed() && maintenanceOpen && hostTakeovers == 1);
    // The operator leaves the page, then Play brakes, reheats and returns.
    // Keep both frames in order until the pause owner releases the print.
    maintenanceOpen = pauseSettled = false;
    canonicalLoop();
    jogMoving = false;
    canonicalLoop();
    assert(dispatchedCommands == 3 && statusCommands == 1);
    assert(!Commands::panelJogEntryAllowed());
    printPaused = false;
    canonicalLoop();
    canonicalLoop();
    assert(dispatchedCommands == 4 && statusCommands == 2);

    maintenanceOpen = jogMoving = true;
    rxFeed(numbered("N1 G1 X40") + numbered("N2 G1 X41"));
    canonicalLoop();
    canonicalLoop();
    assert(commandQueue.full() && !maintenanceOpen && hostTakeovers == 2);
    rxFeed(numbered("N3 M112"));
    try {
        for (unsigned visit=0; visit<127; ++visit)
            canonicalLoop();
    } catch (const EmergencyReached&) {
        assert(dispatchedCommands == 4 && commandQueue.full());
        return;
    }
    assert(false && "Emergency reset must precede the jog handoff");
}

void zOffsetHostBarrier() {
    feed("M3900\n");
    canonicalLoop();
    assert(hostZOffsetScan && scanStarts == 1 && calibratingVisits == 1);

    feed("M3900\n");
    for (unsigned visit = 0; visit < 3; ++visit) {
        canonicalLoop();
        auto* head = GCodeInput::peekCurrentCommand();
        assert(head && head->hasM() && head->M == 3900 && scanStarts == 1);
    }
    assert(calibratingVisits == 4 && pendingOutputVisits == 0);
    hostZOffsetScan = false; // The first scan completed.
    canonicalLoop();
    assert(hostZOffsetScan && scanStarts == 2 && !GCodeInput::peekCurrentCommand());

    feed("G1 F600\nM3900\n");
    for (unsigned visit = 0; visit < 3; ++visit) {
        canonicalLoop();
        auto* head = GCodeInput::peekCurrentCommand();
        assert(head && head->hasG() && head->G == 1 && !dispatchedCommands && scanStarts == 2);
    }
    hostZOffsetScan = false; // The scan owner completed a panel cancellation.
    canonicalLoop();
    auto* head = GCodeInput::peekCurrentCommand();
    assert(head && head->hasM() && head->M == 3900 && dispatchedCommands == 1 && scanStarts == 2);
    canonicalLoop();
    assert(hostZOffsetScan && scanStarts == 3 && !GCodeInput::peekCurrentCommand());

    feed("M114\n");
    canonicalRead();
    assert(GCodeInput::peekCurrentCommand());
    stopped = true;
    canonicalLoop();
    assert(!GCodeInput::peekCurrentCommand() && !statusCommands);
}

#include "serial-emergency-priority.inc"
#include "serial-emergency-prefix.inc"
#include "serial-recovery.inc"

// Exercise the real outer dispatch/retirement, UART RX, parser, ACK,
// FIFO and actual periodic receive prefix. The motion portion of M3912
// is a declared blocking-frame fixture here; start-line-motion.py runs
// the real producer and physical motion owners independently.
void primeReceiveWhileExecuting(GCode* code) {
    assert(code==GCodeInput::peekCurrentCommand() && code->hasN() && code->N==1);
    assert(!commandQueue.full() && !dispatchedCommands);
    const bool prime=code->M==3912;
    assert(prime || code->M==3079);
    const auto ownerCommand=code->M;
    Printer::startLine.running=prime;
    completing=!prime;
    replayBlockingWait=true;
    arrivingDuringWait=numbered("N2 G1 X80 Y60 E11.0078125 F1200")+
                       numbered("N3 G1 X90 Y60 E12");
    Commands::checkForPeriodicalActions(replayWaitState);
    drainCanonicalTx();
    assert(replies=="ok 1\r\nok 2\r\n");
    assert(commandQueue.full() && GCodeInput::peekCurrentCommand()==code);
    assert(code->M==ownerCommand && code->N==1 && serialReceive.lastLineNumber==2);
    assert(UsbSerial::available() && primeDispatched.empty());
    // Normal backpressure: N3 remains in the RX ring, no extra ACK,
    // no retirement of the active M3912 frame, no nested dispatch.
    for (unsigned n=0;n<5;++n) {
        Commands::checkForPeriodicalActions(replayWaitState);
        drainCanonicalTx();
        assert(replies=="ok 1\r\nok 2\r\n");
        assert(commandQueue.full() && UsbSerial::available());
        assert(GCodeInput::peekCurrentCommand()==code && code->M==ownerCommand && code->N==1);
        assert(serialReceive.lastLineNumber==2 && !dispatchedCommands);
    }
    Printer::startLine.running=false;
    completing=false;
    replayBlockingWait=false;
    primeDispatched.push_back(code->N);
    ++dispatchedCommands;
    extrusionRequests+=unsigned(prime);
}

void primeSerialBoundary(bool paused,bool completion=false) {
    primeSerialProbe=!completion;
    completionSerialProbe=completion;
    replayWaitState=paused?Paused:Processing;
    rxFeed(numbered(completion?"N1 M3079":"N1 M3912 I1"));
    canonicalLoop();
    assert(!Printer::startLine.active() && !completing && !replayBlockingWait);
    assert(primeDispatched==std::vector<uint32_t>({1}) && dispatchedCommands==1);
    assert(GCodeInput::peekCurrentCommand()->N==2 && !commandQueue.full());
    assert(replies=="ok 1\r\nok 2\r\n");
    canonicalLoop();
    assert(replies=="ok 1\r\nok 2\r\nok 3\r\n");
    assert(primeDispatched==std::vector<uint32_t>({1,2}) && GCodeInput::peekCurrentCommand()->N==3);
    canonicalLoop();
    assert(primeDispatched==std::vector<uint32_t>({1,2,3}));
    assert(dispatchedCommands==3 && extrusionRequests==2+unsigned(!completion) && !GCodeInput::peekCurrentCommand());
    assert(!UsbSerial::available() && !GCodeInput::transportFailed());
    assert(blockingWaitVisits==6 && serialReceive.lastLineNumber==3);
    std::printf("%s serial %s: ACK2 before return, full FIFO holds N3, dispatch 1/2/3, no nested dispatch PASS\n",
                completion?"M3079":"M3912",paused?"PAUSED":"PROCESSING");
}

void postStopPresentationSerial() {
    // The post-Stop physical owner is allowed to move, but its old host
    // stream must not publish work or reheat. Exercise real UART/parser/ACK.
    postStopPresenting=true;
    assert(!Printer::printJob.commandsBlocked() && Printer::printJob.hostCommandsBlocked());
    assert(!Commands::panelJogEntryAllowed());
    replayBlockingWait=true;replayWaitState=Processing;
    arrivingDuringWait=numbered("N1 M104 S200")+numbered("N2 G1 X20 E1")+numbered("N3 M3079");
    for(unsigned n=0;n<3;++n)Commands::checkForPeriodicalActions(Processing);
    drainCanonicalTx();
    assert(replies=="ok 1\r\nok 2\r\nok 3\r\n");
    assert(serialReceive.lastLineNumber==3 && !GCodeInput::peekCurrentCommand() && !UsbSerial::available());
    assert(!dispatchedCommands&&!heaterRequests&&!extrusionRequests&&!GCodeInput::transportFailed());
    arrivingDuringWait=numbered("N4 M112");
    bool reset=false;
    try{Commands::checkForPeriodicalActions(Processing);}catch(const EmergencyReached&){reset=true;}
    assert(reset&&!GCodeInput::peekCurrentCommand()&&!dispatchedCommands);
    std::puts("Post-Stop physical presentation: healthy ACK/discard and M112 priority PASS");
}

} // namespace

int main(int argc, char** argv) {
    assert(argc == 2);
    const std::string scenario = argv[1];
    UsbSerial::begin();
    if(scenario.compare(0,3,"rx-")==0) RecoveryReplay::run(scenario.substr(3));
    else if(scenario.compare(0,7,"prefix-")==0)emergencyPrefixReplay(scenario);
    else if(scenario=="scan-ack" || scenario=="scan-emergency")
        scanReceiveBoundary(scenario=="scan-emergency");
    else if(scenario.compare(0,8,"backlog-")==0) {
        unsigned count, head, mode, text;
        assert(std::sscanf(argv[1], "backlog-%u-%u-%u-%u", &count, &head, &mode, &text) == 4);
        emergencyBacklog(count, head, mode, text);
    }
    else if(scenario=="stage-ring"||scenario=="stage-fe"||scenario=="stage-dor"||scenario=="stage-upe")stageLoss(scenario);
    else if(scenario.compare(0,9,"priority-")==0) emergencyPriority(scenario.substr(9));
    else if(scenario=="stage-before"||scenario=="stage-after"||scenario=="stage-m110"||scenario=="stage-m112")stageBoundary(scenario);
    else if(scenario=="stage-text"||scenario=="stage-full")stageBorrowed(scenario=="stage-full");
    else if(scenario=="stage-tx")stageTx();
    else if(scenario=="stage-thermal-first")stageThermalFirst();
    else if(scenario.compare(0,3,"id-")==0)asciiIdRejectHealthy(scenario);
    else if(scenario=="replay-ascii"||scenario=="replay-gap")replayAscii(scenario=="replay-gap");
    else if(scenario=="replay-binary")replayBinary();
    else if(scenario=="replay-extensions-ascii"||scenario=="replay-extensions-binary")
        replayExtensions(scenario=="replay-extensions-binary");
    else if(scenario=="replay-retries"||scenario=="replay-exhausted")replayRetries(scenario=="replay-exhausted");
    else if(scenario=="replay-unidentified"||scenario=="replay-alias"||scenario=="replay-partial")replayUnidentified(scenario);
    else if(scenario=="replay-ack"||scenario=="replay-ack-stall")replayAck(scenario=="replay-ack-stall");
    else if(scenario=="replay-marker-loss")replayMarkerLoss();
    else if(scenario=="replay-thermal")replayThermal();
    else if(scenario=="replay-dispatch-hold"||scenario=="replay-ack-hold")replayDispatchHold(scenario=="replay-ack-hold");
    else goto legacy;
    std::printf("Stage2 receiver: %s PASS\n",argv[1]);return 0;
legacy:
    if (scenario == "wire-ascii" || scenario == "wire-binary-v1" || scenario == "wire-binary-v2" || scenario == "wire-mixed") wireMoves(scenario);
    else if (scenario.rfind("wire-unsupported-",0)==0) unsupportedExtensionBaseline(unsigned(std::stoi(scenario.substr(17))));
    else if (scenario == "extension-fields") extensionFieldGroups();
    else if (scenario == "decimal32-wire") integerWire();
    else if (scenario == "numbered") numberedLines();
    else if (scenario == "queue") queueBackpressure();
    else if (scenario == "z-offset-host-barrier") zOffsetHostBarrier();
    else if (scenario == "panel-motion-handoff") panelMotionHandoff();
    else if (scenario == "display") displayText();
    else if (scenario == "idle") idleAndPartialLine();
    else if (scenario == "binary") binaryFrames();
    else if (scenario == "corrupt-ascii-report") corruptAsciiReport();
    else if (scenario == "overflow") overflowAndRecovery();
    else if (scenario == "frame-limit") frameLimit();
    else if (scenario == "binary-text-clipped-80") binaryTextClipped(80);
    else if (scenario == "binary-text-clipped-255") binaryTextClipped(255);
    else if (scenario == "legacy-corrupt") legacyCorrupt();
    else if (scenario == "binary-text") binaryText();
    else if (scenario == "sustained") sustainedAdmission();
    else if (scenario == "bounded-receive") boundedReceive();
    else if (scenario == "emergency") emergencyAdmission();
    else if (scenario == "stopping") stopDrainsInput();
    else if (scenario == "completion-serial-processing" || scenario == "completion-serial-paused")
        primeSerialBoundary(scenario == "completion-serial-paused",true);
    else if (scenario == "prime-serial-processing" || scenario == "prime-serial-paused")
        primeSerialBoundary(scenario == "prime-serial-paused");
    else if (scenario == "post-stop-presentation-serial") postStopPresentationSerial();
    else if (scenario == "post-stop-output") postStopOutputBoundary();
    else if (scenario == "thermal-emergency") thermalEmergency();
    else if (scenario == "heat-wait-terminal-heat" || scenario == "heat-wait-terminal-motion")
        heatWaitTerminal(scenario == "heat-wait-terminal-heat");
    else if (scenario == "m206-syntax") strictEepromSyntax();
    else if (scenario == "m3904-retired-wire") retiredBedMeshReportWire();
    else if (scenario == "legacy-ascii" || scenario == "legacy-binary" || scenario == "legacy-during-stop" ||
             scenario == "inch-ascii" || scenario == "inch-binary") legacyStream(scenario);
    else return 1;
    std::printf("Serial protocol replay passed (%s)\n", argv[1]);
}
