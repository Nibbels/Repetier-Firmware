#include "Repetier.h"
#include "EepromZoneAvr.h"
#include "GCodeInput.h"

namespace EepromZones {
namespace {
bool settingsOwned=false;
bool runtimeServicesReady=false;
}
bool& AvrDevice::settingsBusy(){return settingsOwned;}
void AvrDevice::enableRuntimeServices(){runtimeServicesReady=true;}
bool AvrDevice::foreground() const {return (SREG & _BV(SREG_I))!=0;}
bool AvrDevice::ready() const {return eeprom_is_ready() && !(SPMCSR & _BV(SPMEN));}
uint32_t AvrDevice::now() const {return HAL::timeInMilliseconds();}
uint8_t AvrDevice::readReady(uint16_t pos) {return HAL::eprGetByte(pos);}
void AvrDevice::updateReady(uint16_t pos,uint8_t value) {HAL::eprSetByte(pos,value);}

void AvrDevice::service() {
    // Startup and watchdog enable are different states.
    if(!runtimeServicesReady) return;
    HAL::takeScanTick(); // No scan dispatch during a settings session.
    Commands::serviceTemperatureTick();
    GCodeInput::serviceEmergencyInput();
    if(Printer::heatingInhibited() || Printer::printJob.machineFaulted()) return;
    // Maintain existing Z correction and nonblocking DMS acquisition. No
    // slowAction, print-job transition, scan dispatch, G-code dispatch,
    // pause motion, feature tick consumption or recursive persistence.
    // Full settings loads/resets require idle motion and heater inhibition.
    // Live small edits still need a measured maximum feature-service gap.
    if(HAL::takeCompensationTick()) recalculateZCompensation();
    Commands::serviceStrainGauge();
}
}

#include "DiagnosticHistory.h"
#include "EventLogService.h"
#include "EventLogMedia.h"
#include "ThermalEmergencyReport.h"
#include "UsbSerial.h"

namespace DiagnosticHistory {
namespace {
using History=EventLog::Service<NUM_TEMPERATURE_LOOPS,ThermalEmergency::ReportLine,
                                ThermalEmergency::Cause,UsbSerial>;
using WriterFault=EventLog::Writer<NUM_TEMPERATURE_LOOPS>::Fault;
using MediaFault=EventLog::DiagnosticMedia::Fault;
UsbSerial sink;
History history(sink);
EventLog::DiagnosticMedia media(history.media());
bool failureReported=false; // diagnostic notification, not a safety latch

// No new media admission during existing foreground owners. A physically
// admitted unit is continued separately, never rechecked against this gate.
bool mayStart() {
    return !EepromZones::AvrDevice::settingsBusy() && (SREG & _BV(SREG_I))!=0;
}
}

void request() { history.requestHistory(); }

void recordScan(ScanAbort reason,ScanKind kind) {
    // RAM-only admission at confirmed abort. Never delay scan retreat.
    history.submitScan(ThermalEmergency::faultLedger(),reason,
        kind==ScanKind::HeatBed ? EventLog::ScanContext::HeatBed :
        EventLog::ScanContext::ZOffset,HAL::timeInMilliseconds());
}

bool activeUnit() { return media.excludesDispatch(); }

void continueActive() {
    if(!media.excludesDispatch())return;
    media.service(HAL::timeInMilliseconds(),false);
    // Retire the verified result before the next dispatch; never admit
    // another physical unit here. Logical service may prepare its next one.
    if(!media.excludesDispatch())history.service(ThermalEmergency::faultLedger());
}

bool takeStorageFault() {
    if(failureReported || media.pending() || !history.logFailed())return false;
    failureReported=true;
    // A disabled media path is not a diagnosis of a particular dead chip.
    // Invalid/ambiguous record history and deliberate cancel/contract errors
    // are distinct from an unsuccessful physical media operation.
    return history.writer().fault()==WriterFault::Media &&
           media.fault()!=MediaFault::Canceled && media.fault()!=MediaFault::Contract;
}

void service(bool terminalSettled) {
    // Top-level boundary only; no ISR, waits or settings-owned callbacks.
    if(media.excludesDispatch())return; // active continuation is outer-owned
    // New terminal admission follows the existing terminal pump and the
    // separately owned DMS settlement. A fault during ordinary work waits
    // for the next outer visit. No normal DMS service in the terminal state.
    if(Printer::printJob.emergencyLocked()&&!terminalSettled)return;
    const auto& ledger=ThermalEmergency::faultLedger();
    if(!ledger.active()&&!history.historyPending()&&!history.scanPending())return;
    if(!Printer::printJob.emergencyLocked()) {
        if(Printer::printJob.isBusy() || Printer::pause.isPaused() ||
           PrintLine::hasLines() || PrintLine::directMoveActive() ||
           Printer::needsCMPwait() || isAnyScanRunning() ||
           TemperatureController::autotuneActive())return;
    }
    if(!mayStart())return;
    history.service(ledger);
    media.service(HAL::timeInMilliseconds(),true);
    // A failed initial admission (contract fault) is terminal for the
    // backend, not a pending media unit. Publish its logical disposition.
    if(!media.pending() && history.media().status()==EventLogPage::Status::Failed &&
       !history.logFailed())history.service(ledger);
}
}
