// Sole internal EEPROM settings owner. The upper-bank schema is mandatory.
#include "Repetier.h"
#include "EepromZoneAvr.h"
#include "EepromZoneSession.h"
#include "EepromZoneDefaults.h"
#include "EepromZoneLive.h"
#include "BedMesh.h"
#include "GCodeInput.h"
#include "ScanSettings.h"
#include "CaseFan.h"

using namespace EepromZones;
namespace {
AvrDevice device;
bool loaded=false;
volatile bool outputsAdmitted=false;
bool settingsFaultLatched=false;
uint32_t pending=AllAlerts;
constexpr uint32_t OrdinaryAlerts=AllAlerts&~blockBit(BedSafety);
using ZoneSession=Session<AvrDevice>;
ZoneSession session(){return ZoneSession(device,AvrDevice::settingsBusy(),configuredProfile());}
Field at(Field field,uint8_t delta){return shifted(field,delta);}
uint8_t thermalBlock(uint8_t heater){return heater==NUM_EXTRUDER?BedPid:Hotend0+heater;}
TemperatureController& controller(uint8_t block){return *tempController[block==BedPid?NUM_EXTRUDER:block-Hotend0];}
bool idle() {
    return !Printer::printJob.machineFaulted() && !Printer::printJob.isBusy()
        && !Printer::printJob.commandsBlocked() && !Printer::pause.isPaused()
        && !PrintLine::hasLines() && !PrintLine::directMoveActive() && !Printer::needsCMPwait()
        && !isAnyScanRunning() && !TemperatureController::autotuneActive();
}
bool heatersOff() {
    for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h)
        if(tempController[h]->targetTemperatureC>0 || HAL::outputDuty(h))return false;
    return !TemperatureController::autotuneActive();
}
void revokeOutputs() {
    {
        InterruptProtectedBlock lock;
        outputsAdmitted=false;
        loaded=false;
        Printer::senseOffsetControl.revokeObservationLocked();
    }
    for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]->setTargetTemperature(0);
    heatedBedController.setBedEmergencyCutoff(0);
    Printer::lockMovement();
}
void failSettings(Result result) {
    if(settingsFaultLatched)return;
    // Latch admission before any cleanup or diagnostic output. A failed
    // statistics-page read must not recursively render the same page.
    settingsFaultLatched=true;
    Printer::stopForSettingsFault();
    revokeOutputs();
    // Not a sensor fault: separate settings failure, terminal this boot.
    Com::printErrorFLN(PSTR("EEPROM settings fault"));
    Com::printFLN(PSTR("EEPROM result: "),int(result));
    uid.dismissRecoveryDialog();
    UI_STATUS("EEPROM fault"); // deferred render, never re-enter EEPROM here
}
bool accept(Result result) {
    if(settingsFaultLatched)return false;
    if(result==Result::Ok)return true;
    failSettings(result);return false;
}
bool persist(const Patch* edits,uint8_t count) {
    if(!loaded)return false;
    auto s=session();
    return accept(s.patch(edits,count));
}
bool persist(Patch p){return persist(&p,1);}
bool saveLive(uint32_t mask) {
    if(!loaded)return false;
    LiveSettings provider;
    auto s=session();
    return accept(s.save(mask,provider));
}
void progress(){device.service();GCodeInput::keepAlive(Processing);}
bool invalidateMeshes() {
    if(!BedMesh::invalidateAllStored()) {
        failSettings(Result::TransportFault);return false;
    }
    return true;
}
void reportRecovery() {
    if (!loaded || Printer::printJob.machineFaulted()) return;
    if (pending & OrdinaryAlerts) {
        Com::printErrorFLN(PSTR("EEPROM recovery: verify defaults; acknowledge settings"));
        Com::printFLN(PSTR("EEPROM alert mask: "),pending);
    }
    if (pending & blockBit(BedSafety))
        Com::printFLN(PSTR("Bed max. Temp. unset; Configuration > Temperatures > Bed"));
    EEPROM::showRecovery();
}
bool loadFull(bool reset,bool startup) {
    if(!startup && (!idle() || !heatersOff())) {
        Com::printErrorFLN(PSTR("EEPROM load requires idle cold targets"));
        return false;
    }
    revokeOutputs();
    if(!startup) {
        Printer::disableAllSteppersNow();
        Printer::setHomed(false,false,false);
    }
    FactoryDefaults defaults(ScanSettings::defaultLiftMm,ZOffsetScanPoint::defaultIndex);
    auto s=session();Inspection state;
    // Format-10 profiles own the complete persistent Z calibration.
    // No internal/external fold completion is admitted at startup.
    if(!accept(s.restore(defaults,state,reset)))return false;
    // Keep recovery alerts durable until all external mesh markers have
    // been invalidated. A power cut here repeats this work on next boot.
    if((state.alerts&blockBit(Geometry)) && !invalidateMeshes())return false;
    LiveSettings live;
    auto consumer=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t alerts){
        if(Printer::printJob.emergencyLocked())return false;
        return live.applyBlock(id,data,n,alerts);
    };
    if(!accept(s.load(consumer,state)))return false;
    // Legacy images may contain individually valid blocks whose combined
    // E period does not fit. Inhibit outputs before any tool is selected.
    for(uint8_t i=0;i<NUM_EXTRUDER;++i)
        if(!PhysicalEClock::prepareInterval(extruder[i].maxFeedrate,extruder[i].stepsPerMM)) {
            failSettings(Result::Invalid);return false;
        }
    if(Printer::printJob.emergencyLocked())return false;
    live.finishMotion();
    if(Printer::printJob.emergencyLocked())return false;
    pending=state.alerts;
    const uint8_t cutoff=live.bedCutoff();
    if(cutoff && !heatedBedController.setBedEmergencyCutoff(cutoff)){
        failSettings(Result::Invalid);return false;
    }
    // Runtime output pins are already initialized; at boot Printer::setup
    // owns their initialization after the settings have been applied.
    if(!startup) {
        AccessoryOutputs::initializeBoardOutputs();
#if (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && X45_IS_CASE_FAN
        CaseFan::initialize();
#endif
        AccessoryOutputs::initializeCaseLight();
    }
    {
        InterruptProtectedBlock lock;
        if(Printer::printJob.machineFaulted())return false;
        Printer::beginSenseOffsetSelection();
        loaded=true;
        outputsAdmitted=!(pending&OrdinaryAlerts);
    }
    reportRecovery();
    return true;
}
bool readBlockChecked(uint8_t id,uint8_t* data,uint32_t& alerts) {
    // At startup and after terminal failure there is no published settings
    // snapshot. Repeated diagnostics must not access the failed transport.
    if(!loaded || settingsFaultLatched)return false;
    auto s=session();
    return accept(s.read(id,data,length(id),alerts));
}
bool driveOnly(uint8_t id,const Patch* edits,uint8_t count) {
    if(count!=1 || edits[0].width!=1 || (id!=BedPid && (id<Hotend0 || id>=Hotend0+NUM_EXTRUDER)))return false;
    const uint8_t offset=edits[0].pos-address(id)-PayloadOffset;
    return offset==12 || offset==13;
}
bool motionBlock(uint8_t id) {
    return (id>=Geometry && id<=ECalibration) || id==Extruder0Motion || id==Extruder1Motion;
}
const char zonePreheatABed[] PROGMEM="Preheat A bed [C]";
const char zonePreheatAHotend[] PROGMEM="Preheat A hotend [C]";
const char zonePreheatBBed[] PROGMEM="Preheat B bed [C]";
const char zonePreheatBHotend[] PROGMEM="Preheat B hotend [C]";
const char zoneBedCutoff[] PROGMEM="Bed emergency cutoff [C]";
struct Report {
    uint8_t data[MaxPayload];
    uint8_t cached=0;
    bool ok=true;
    void field(uint8_t wire,uint16_t pos,PGM_P label,uint8_t digits) {
        if(!ok)return;
        // Preserve the established M205 wire address as a virtual field.
        // Never report an obsolete internal ZOffset record as live data.
        if(pos==address(Field::F_RF_Z_OFFSET)) {
            if(bedCalibrationReady()) {
                Com::printF(Com::tEPR2,int(pos));Com::print(' ');
                Com::print(Printer::zOffset.manualMicrometers());Com::print(' ');
                Com::printFLN(label);
            } else {
                Com::printErrorFLN(PSTR("Z-offset profile unavailable"));
            }
            progress();
            return;
        }
        const uint8_t id=blockOf(pos);
        if(id!=cached) {
            uint32_t alerts;
            if(!readBlockChecked(id,data,alerts)){ok=false;return;}
            cached=id;
        }
        BlockDecoder d(id,data,length(id));
        const auto f=static_cast<Field>(pos);
        switch(wire) {
        case 0:Com::printF(Com::tEPR0,int(pos));Com::print(' ');Com::print(int(d.u8(f)));break;
        case 1:Com::printF(Com::tEPR1,int(pos));Com::print(' ');Com::print(int16_t(d.u16(f)));break;
        case 2: {
            Com::printF(Com::tEPR2,int(pos));Com::print(' ');Com::print(int32_t(d.u32(f)));break;
        }
        case 3:Com::printF(Com::tEPR3,int(pos));Com::print(' ');Com::printFloat(d.f32(f),digits);break;
        }
        Com::print(' ');
        uint8_t tool=0;
        if(id==ECalibration)
            tool=1+(pos-address(Field::F_E0_STEPS_PER_MM))/CalibrationStride;
        else if(id==Extruder0Motion || id==Extruder1Motion)
            tool=1+id-Extruder0Motion;
        else if(id==Hotend0 || id==Hotend1)
            tool=1+id-Hotend0;
        if(tool){
            Com::printF(Com::tExtrDot,int(tool));
            Com::print(' ');
        }
        Com::printFLN(label);
        progress();
    }
};
}
bool EEPROM::settingsReady(){return outputsAdmitted && !Printer::printJob.machineFaulted();}
namespace EepromZones {bool machineSettingsReady(){return EEPROM::settingsReady();}}
bool EEPROM::recoveryPending(){return loaded && (pending&OrdinaryAlerts);}
const char* EEPROM::recoveryDialogTag(){return PSTR("EEPROM recovery");}
void EEPROM::showRecovery(bool explicitCheck) {
    if (Printer::printJob.emergencyLocked()) return;
    if (settingsFaultLatched) {
        UI_STATUS_UPD("EEPROM fault");
        return;
    }
    if (!loaded || Printer::printJob.machineFaulted()) return;
    if (pending & OrdinaryAlerts) {
        UI_STATUS_UPD("EEPROM check/OK");
        showInformation(recoveryDialogTag(), PSTR("Verify defaults"), PSTR("OK to confirm"));
    } else if (pending & blockBit(BedSafety)) {
        UI_STATUS_UPD("Bed max unset");
    } else if (explicitCheck) {
        UI_STATUS_UPD("EEPROM OK");
    }
}
bool EEPROM::acknowledgeRecovery() {
    if(!loaded || !idle() || !heatersOff())return false;
    auto s=session();
    const uint32_t mask=pending&OrdinaryAlerts;
    if(mask && !accept(s.acknowledge(mask)))return false;
    uint8_t cutoff=0;uint32_t alerts=AllAlerts;
    if(!accept(s.read(BedSafety,&cutoff,1,alerts)))return false;
    pending=alerts;
    // The byte transport can service a terminal thermal fault while
    // committing the operator's acknowledgment. Never reopen admission.
    if(!idle() || !heatersOff()) {
        outputsAdmitted=false;return false;
    }
    outputsAdmitted=loaded && !(pending&OrdinaryAlerts) && !Printer::printJob.machineFaulted();
    reportRecovery();
    return !(pending&OrdinaryAlerts);
}
bool EEPROM::commissionBedCutoff(uint8_t cutoff) {
    if(!settingsReady() || !idle() || !heatersOff() || cutoff<40 || cutoff>150)return false;
    // Revoke before changing the stored permission, including lower limits.
    heatedBedController.setBedEmergencyCutoff(0);
    auto s=session();
    if(!accept(s.commission(cutoff)))return false;
    uint8_t actual=0;uint32_t alerts=AllAlerts;
    if(!accept(s.read(BedSafety,&actual,1,alerts)))return false;
    pending=alerts;
    // A durable write is not authorization to re-arm after a terminal
    // thermal fault during the EEPROM wait/readback.
    if(!idle() || !heatersOff()) {
        outputsAdmitted=false;return false;
    }
    if(actual!=cutoff || (alerts&AllAlerts) || !heatedBedController.setBedEmergencyCutoff(actual)) {
        failSettings(Result::NeedsRecovery);return false;
    }
    return true;
}
void EEPROM::init() {
    const bool reset=Gpio::Pin<ENABLE_KEY_1>::read()==0 && Gpio::Pin<ENABLE_KEY_4>::read()==0 && Gpio::Pin<ENABLE_KEY_E5>::read()==0;
    loadFull(reset,true);
}
bool EEPROM::restoreEEPROMSettingsFromConfiguration() {
    // Successful application is distinct from ordinary recovery admission.
    const bool restored=loadFull(true,false);
    if (restored && idle() && !Printer::pause.blocksCalibration())
        Printer::pause.restoreDefaultParking();
    return restored;
}
void EEPROM::writeSettings() {
    // All report metadata is immutable and remains in near Flash.
    struct ReportField {uint16_t key;PGM_P label;uint8_t digits;};
    static const ReportField fields[] PROGMEM = {
#define EEPROM_HOST_FIELD_END ,
#define EEPROM_HOST_FIELD(type,start,label,digits,writable) {hostFieldKey(start,type),label,digits}
#include "EepromZoneHostFields.h"
#undef EEPROM_HOST_FIELD
#undef EEPROM_HOST_FIELD_END
    };
    Report report;
    for(const auto& field:fields) {
        const uint16_t key=pgm_read_word(&field.key);
        const auto label=reinterpret_cast<PGM_P>(pgm_read_word(&field.label));
        report.field(uint8_t(key>>10),uint16_t(Base+(key&0x03FF)),label,pgm_read_byte(&field.digits));
        if(!report.ok)break;
    }
}
bool EEPROM::update(GCode* com) {
    if(!loaded || !com->hasP() || !com->hasT() || !(com->T==3?com->hasX():com->hasS()))return false;
    // The old physical field is reserved; M206 remains a virtual
    // external-profile edit with the existing cold/idle admission.
    if(com->P==address(Field::F_RF_Z_OFFSET)) {
        const bool saved=com->T==2 && com->hasS() && !settingsFaultLatched && !Printer::printJob.machineFaulted() && !TemperatureController::autotuneActive()
           && idle() && heatersOff() && BedMesh::setManualOffset(com->S);
        if(!saved)Com::printErrorFLN(PSTR("EEPROM Z-offset edit rejected"));
        return saved;
    }
    LiveSettings live;
    auto admit=[&](uint8_t id,uint32_t,const Patch* edits,uint8_t count,float proposedClockField){
        if(Printer::printJob.machineFaulted() || TemperatureController::autotuneActive())return false;
        if(driveOnly(id,edits,count))return true;
        if(!idle() || !heatersOff())return false;
        if(id==ECalibration) {
            // The durable pair is validated by Session; a field-only publish
            // also has to fit the other, potentially volatile, live value.
            if(count!=1 || edits[0].width!=4)return false;
            const Field f=static_cast<Field>(edits[0].pos);
            bool valid=false;
            for(uint8_t tool=0;tool<NUM_EXTRUDER;++tool) {
                const Field steps=at(Field::F_E0_STEPS_PER_MM,tool*CalibrationStride);
                const Field accel=at(Field::F_E0_MAX_ACCELERATION,tool*CalibrationStride);
                if(f!=steps && f!=accel)continue;
                const float value=MotionNumericDomain::floatFromBits(edits[0].bits);
                const auto& e=extruder[tool];
                if(f==steps && !PhysicalEClock::prepareInterval(e.maxFeedrate,value))return false;
                valid=MotionNumericDomain::toolCalibration(f==steps?value:e.stepsPerMM,
                    f==accel?value:e.maxAcceleration,DEFAULT_MANUAL_MM_E,SCRIPT_RETRACT_MM);
                break;
            }
            if(!valid)return false;
        } else if(id==Extruder0Motion || id==Extruder1Motion) {
            const uint8_t tool=id-Extruder0Motion;
            if(tool>=NUM_EXTRUDER ||
               !PhysicalEClock::prepareInterval(proposedClockField,extruder[tool].stepsPerMM))return false;
        }
        if(id==Geometry && !invalidateMeshes())return false;
        if(count==2 && (id==BedPid || id==Hotend0 || id==Hotend1))controller(id).invalidatePidCalibration();
        if(motionBlock(id)) {
            Printer::disableAllSteppersNow();
            Printer::setHomed(false,false,false);
        }
        return true;
    };
    auto publish=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t alerts,const Patch* edits,uint8_t count){
        if(Printer::printJob.machineFaulted())return false;
        if(driveOnly(id,edits,count))return live.applyDriveLimits(id,data,n,edits,count);
        if(id==ECalibration) {
            // M206 edits one individual calibration field, not the group mode
            // or unrelated tool's volatile settings.
            if(count!=1 || edits[0].width!=4)return false;
            BlockDecoder d(id,data,n);
            for(uint8_t tool=0;tool<NUM_EXTRUDER;++tool) {
                const Field steps=at(Field::F_E0_STEPS_PER_MM,tool*CalibrationStride);
                const Field accel=at(Field::F_E0_MAX_ACCELERATION,tool*CalibrationStride);
                const Field f=static_cast<Field>(edits[0].pos);
                if(f!=steps && f!=accel)continue;
                const float value=d.f32(f);
                if(!d.good())return false;
                if(f==steps)extruder[tool].stepsPerMM=value;
                else extruder[tool].maxAcceleration=value;
                if(&extruder[tool]==Extruder::current)Extruder::applyCurrentSettings();
                return !Printer::printJob.machineFaulted();
            }
            return false;
        }
        if(!live.applyBlock(id,data,n,alerts))return false;
        if(motionBlock(id))live.finishMotion();
        if(id==EepromZones::Lighting) {
            AccessoryOutputs::initializeBoardOutputs();
            AccessoryOutputs::initializeCaseLight();
        }
        return true;
    };
    auto s=session();
    const auto result=s.hostEdit(com->P,com->T,com->hasS()?com->S:0,com->hasX()?com->X:0,admit,publish);
    if(result==Result::Ok)return !settingsFaultLatched;
    if(result==Result::Invalid || result==Result::ReadOnly || result==Result::AdmissionRejected || result==Result::Busy) {
        Com::printErrorFLN(PSTR("EEPROM edit rejected"));
        Com::printFLN(PSTR("EEPROM result: "),int(result));return false;
    }
    failSettings(result);
    return false;
}

bool EEPROM::storePidCalibration(uint8_t heater) {
    if(heater>=NUM_TEMPERATURE_LOOPS)return false;
    if(saveLive(blockBit(thermalBlock(heater))))return true;
    tempController[heater]->invalidatePidCalibration();
    return false;
}
void EEPROM::storeDriveLimit(uint8_t heater,bool maximum,uint8_t value) {
    if(heater>=NUM_TEMPERATURE_LOOPS)return;
    const Field f=heater==NUM_EXTRUDER?(maximum?Field::F_BED_DRIVE_MAX:Field::F_BED_DRIVE_MIN)
        :at(maximum?Field::F_E0_DRIVE_MAX:Field::F_E0_DRIVE_MIN,heater*SlotSize);
    persist(Patch::byte(f,value));
}
void EEPROM::storePreheatProfiles(){saveLive(blockBit(Preheat));}
void EEPROM::meshTransferFault() {
    if (!Printer::printJob.machineFaulted())
        failSettings(Result::TransportFault);
}
bool EEPROM::serviceMeshIO(bool frameActive) {
    device.service();
    // Only at a frame boundary, including the gap after a completed
    // address NACK. A page already sent may still be programming.
    // Stop before retry/readback or RAM publication, never mid-frame.
    if (!frameActive && GCodeInput::transportFailed() && settingsReady())
        Printer::stopForTransportFault();
    return !Printer::printJob.machineFaulted();
}
void EEPROM::storeSenseOffsetSettings(int16_t digits,int16_t micrometers,bool saveDigits,bool saveMaximum) {
    if((saveDigits && !SenseOffsetControl::validSelectionDigits(digits))
        || (saveMaximum && !SenseOffsetControl::validMaximumMicrometers(micrometers)))return;
    Patch p[2];uint8_t n=0;
    if(saveDigits)p[n++]=Patch::word(Field::F_RF_MOD_SENSEOFFSET_DIGITS,digits);
    if(saveMaximum)p[n++]=Patch::word(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX,micrometers);
    if(!n || !persist(p,n))return;
    const auto old=Printer::senseOffsetControl.storedLimits();
    Printer::senseOffsetControl.publishStoredLimits(saveDigits?digits:old.thresholdDigits,saveMaximum?micrometers:old.maxMicrometers);
}
bool EEPROM::storePressureLimits(bool stop,int32_t min,int32_t max,bool saveMin,bool saveMax) {
    if(!loaded || Printer::printJob.machineFaulted())return false;
    if(!saveMin && !saveMax)return true;
    // The other live pause endpoint can be a temporary M3075 override.
    // Validate the proposed DURABLE pair before publishing a menu change.
    uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
    auto s=session();
    if(!accept(s.read(Pressure,data,length(Pressure),alerts)))return false;
    BlockDecoder d(Pressure,data,length(Pressure));
    const int32_t lo=saveMin?min:(stop?int32_t(int16_t(d.u16(Field::F_RF_EMERGENCYZSTOPDIGITSMIN))):int32_t(d.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMIN)));
    const int32_t hi=saveMax?max:(stop?int32_t(int16_t(d.u16(Field::F_RF_EMERGENCYZSTOPDIGITSMAX))):int32_t(d.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMAX)));
    if(lo>hi || (stop?(lo<EMERGENCY_STOP_DIGITS_MIN || hi>EMERGENCY_STOP_DIGITS_MAX || !lo || !hi):
                          (lo<EMERGENCY_PAUSE_DIGITS_MIN || hi>EMERGENCY_PAUSE_DIGITS_MAX))) {
        Com::printErrorFLN(PSTR("EEPROM pressure band rejected"));
        UI_STATUS_UPD("Invalid digit band");
        return false;
    }
    Patch p[2];uint8_t n=0;
    if(stop){
        if(saveMin)p[n++]=Patch::word(Field::F_RF_EMERGENCYZSTOPDIGITSMIN,uint16_t(lo));
        if(saveMax)p[n++]=Patch::word(Field::F_RF_EMERGENCYZSTOPDIGITSMAX,uint16_t(hi));
    }else{
        if(saveMin)p[n++]=Patch::dword(Field::F_RF_EMERGENCYPAUSEDIGITSMIN,uint32_t(lo));
        if(saveMax)p[n++]=Patch::dword(Field::F_RF_EMERGENCYPAUSEDIGITSMAX,uint32_t(hi));
    }
    if(!accept(s.patch(p,n)))return false;
    if(Printer::printJob.emergencyLocked())return false;
    return true;
}
bool EEPROM::storeMicrostepConfiguration(Drv8711::MicrostepGroup group, Drv8711::MicrostepMode mode) {
    using namespace Drv8711;
    auto admitted=[](){
        return loaded && !settingsFaultLatched && !Printer::printJob.machineFaulted() &&
            Printer::printJob.isIdle() && !Printer::printJob.emergencyLocked() &&
            !PrintLine::hasLines() && !PrintLine::directMoveActive() &&
            !Printer::pause.blocksCalibration() && !isAnyScanRunning();
    };
    if(!admitted() || (group!=MicrostepGroup::XY && group!=MicrostepGroup::E) || !validMicrostepMode(modeValue(mode)))return false;
    const auto previous=microstepMode(group);
    if(!validMicrostepMode(modeValue(previous))) {failSettings(Result::NeedsRecovery);return false;}
    if(previous==mode)return true;
    const bool xy=group==MicrostepGroup::XY;
    const float factor=float(microstepsFromMode(mode))/microstepsFromMode(previous);
    const uint8_t id=xy?Geometry:ECalibration,n=length(id);
    const Field modeField=xy?Field::F_RF_MICRO_STEPS_XY:Field::F_RF_MICRO_STEPS_E;
    const uint8_t members=xy?1:NUM_EXTRUDER;
    const Field firstSteps=xy?Field::F_XYAXIS_STEPS_PER_MM:Field::F_E0_STEPS_PER_MM;
    Patch edits[1+NUM_EXTRUDER];
    edits[0]=Patch::byte(modeField,modeValue(mode));
    auto s=session();
    {
        uint8_t proposed[MaxPayload];uint32_t alerts=AllAlerts;
        if(!accept(s.read(id,proposed,n,alerts)) || !admitted())return false;
        BlockDecoder old(id,proposed,n);
        if(old.u8(modeField)!=modeValue(previous)) {
            failSettings(Result::NeedsRecovery);return false;
        }
        BlockEncoder e(id,proposed,n);
        e.u8(modeField,modeValue(mode));
        for(uint8_t member=0;member<members;++member) {
            const Field f=at(firstSteps,member*CalibrationStride);
            const float steps=(xy?Printer::stepsPerMm(X_AXIS):extruder[member].stepsPerMM)*factor;
            if(xy) {
                // validBlock below checks the common resolution. Check both
                // live travel lengths too, as these can differ from EEPROM.
                if(Printer::stepsPerMm(X_AXIS)!=Printer::stepsPerMm(Y_AXIS) ||
                   !MotionNumericDomain::cartesianGeometry(steps,Printer::axisLengthMm(X_AXIS),0) ||
                   !MotionNumericDomain::cartesianGeometry(steps,Printer::axisLengthMm(Y_AXIS),0))return false;
            } else {
                if(!MotionNumericDomain::toolCalibration(steps,extruder[member].maxAcceleration,
                       DEFAULT_MANUAL_MM_E,SCRIPT_RETRACT_MM) ||
                   !PhysicalEClock::prepareInterval(extruder[member].maxFeedrate,steps))return false;
                const auto checked=s.checkToolClock(member,true,steps);
                if(checked==Result::AdmissionRejected || !accept(checked) || !admitted())return false;
            }
            e.f32(f,steps);
            edits[1+member]=Patch::real(f,steps);
        }
        // Validate the complete committed proposal, including independently
        // stored acceleration. A live override is not part of this patch.
        if(!validBlock(id,proposed,n))return false;
    }
    Printer::disableAllSteppersNow();
    if(!admitted())return false;
    if(xy && !invalidateMeshes())return false;
    if(!admitted())return false;
    auto publish=[&](uint8_t block,const uint8_t* data,uint8_t size,uint32_t,const Patch*,uint8_t){
        if(!admitted() || block!=id)return false;
        BlockDecoder d(block,data,size);
        if(d.u8(modeField)!=modeValue(mode))return false;
        // Read the complete durable group before touching any driver.
        float steps[NUM_EXTRUDER];
        for(uint8_t member=0;member<members;++member)
            steps[member]=d.f32(at(firstSteps,member*CalibrationStride));
        if(!d.good())return false;
        setMicrostepMode(group,mode);
        if(xy) {
            Printer::setXYStepsPerMm(steps[0]);
            Printer::updateDerivedParameter();
        } else {
            for(uint8_t member=0;member<members;++member)
                extruder[member].stepsPerMM=steps[member];
            Extruder::applyCurrentSettings();
        }
        return admitted();
    };
    // Session ownership spans verified durable commit and group publication.
    // A publish rejection is not rollback: accept() makes it terminal.
    return accept(s.patchAndPublish(edits,1+members,publish));
}
void EEPROM::storeCaseLight(bool on){persist(Patch::byte(Field::F_RF_CASE_LIGHT_MODE,on));}
void EEPROM::storeCaseFanMode(uint8_t mode) {
#if (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && X45_IS_CASE_FAN
    persist(Patch::byte(Field::F_RF_FET3_MODE,mode));
#else
    (void)mode;
#endif
}
void EEPROM::storeFet(uint8_t channel,bool on) {
    if(channel<1 || channel>2)return;
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
    if((channel==1 && !FET1_IS_ACCESSORY) ||
       (channel==2 && !FET2_IS_ACCESSORY))return;
    persist(Patch::byte(at(Field::F_RF_FET1_MODE,channel-1),on));
#else
    (void)on;
#endif
}
void EEPROM::storeScanPoint(uint8_t x,uint8_t y,bool saveX,bool saveY) {
    Patch p[2];uint8_t n=0;
    if(saveX)p[n++]=Patch::byte(Field::F_RF_MOD_ZOS_SCAN_POINT_X,x);
    if(saveY)p[n++]=Patch::byte(Field::F_RF_MOD_ZOS_SCAN_POINT_Y,y);
    if(n)persist(p,n);
}
void EEPROM::storeFanDivisor(uint8_t divisor) {
    if (PartFanControl::validCarrier(divisor) && divisor != HAL::partFanDivisor()
        && persist(Patch::byte(Field::F_RF_PART_FAN_SPEED,divisor)))
        HAL::setPartFanDivisor(divisor);
}
void EEPROM::storeFanDuty(bool maximum,uint8_t duty) {
    const uint8_t min = maximum ? HAL::partFanMinDuty() : duty;
    const uint8_t max = maximum ? duty : HAL::partFanMaxDuty();
    if (PartFanControl::validRange(min,max)
        && duty != (maximum ? HAL::partFanMaxDuty() : HAL::partFanMinDuty())
        && persist(Patch::byte(maximum?Field::F_RF_PART_FAN_PWM_MAX:Field::F_RF_PART_FAN_PWM_MIN,duty)))
        HAL::setPartFanDutyRange(min,max);
}
#if NUM_EXTRUDER > 1
void EEPROM::storeSecondaryToolOffset(bool yAxis, float value) {
    persist(Patch::real(yAxis ? Field::F_E1_Y_OFFSET : Field::F_E1_X_OFFSET, value));
}
#endif
bool EEPROM::storeInactivity(bool motor,uint8_t quanta) {
    auto admitted=[](){return EEPROM::settingsReady() && !settingsFaultLatched
        && !Printer::printJob.externalChangesBlocked();};
    if(!MachineInactivity::validQuanta(quanta) || !admitted())return false;
    auto& owner=Printer::inactivity;
    if(quanta==(motor?owner.motorPreference():owner.heatPreference()))return true;
    const Field f=motor?Field::F_MOTOR_IDLE_QUANTA:Field::F_HEAT_IDLE_QUANTA;
    const Patch patch=Patch::byte(f,quanta);
    auto s=session();
    auto publish=[&](uint8_t id,const uint8_t* data,uint8_t n,uint32_t,const Patch*,uint8_t){
        if(!admitted() || id!=System)return false;
        BlockDecoder d(id,data,n);
        const uint8_t value=d.u8(f);
        if(!d.good() || value!=quanta)return false;
        return motor?owner.setMotorPreference(value):owner.setHeatPreference(value);
    };
    const auto result=s.patchAndPublish(&patch,1,publish);
    if(result==Result::Busy)return false;
    return accept(result);
}
void EEPROM::storeScanLift(float lift){persist(Patch::real(Field::F_ZSCAN_START_MM,lift));}
void EEPROM::storeWobblePhase(int8_t phase){persist(Patch::byte(Field::F_RF_MOD_WOBBLE_FIX_PHASEXY,phase));}
void EEPROM::storeWobbleAmplitude(uint8_t component,int16_t amplitude){if(component<3)persist(Patch::word(at(Field::F_RF_MOD_WOBBLE_FIX_AMPX,2*component),amplitude));}
bool EEPROM::storeMotorCurrent(uint8_t axis, uint8_t current) {
    static_assert(Drv8711::channelCount == 5, "EEPROM motor-current field has five bytes");
    if (axis >= Drv8711::channelCount || !persist(Patch::byte(at(Field::F_RF_MOTOR_CURRENT,axis),current))
        || Printer::printJob.machineFaulted())
        return false;
    Drv8711::setConfiguredCurrent(axis, current);
    return true;
}
void EEPROM::storeAxisAcceleration(uint8_t axis,bool travel,float v){if(axis<3)persist(Patch::real(at(travel?Field::F_X_MAX_TRAVEL_ACCEL:Field::F_X_MAX_ACCEL,4*axis),v));}
void EEPROM::storeAxisJerk(bool z,float v){persist(Patch::real(z?Field::F_MAX_ZJERK:Field::F_MAX_XYJERK,v));}
void EEPROM::storeAxisFeedrate(uint8_t axis,bool homing,float v){if(axis<3)persist(Patch::real(at(homing?Field::F_X_HOMING_FEEDRATE_PRINT:Field::F_X_MAX_FEEDRATE,4*axis),v));}
bool EEPROM::storeToolMotion(uint8_t tool,ToolMotionSetting setting,float v) {
    auto admitted=[](){return loaded && !settingsFaultLatched && !Printer::printJob.machineFaulted();};
    if(tool>=NUM_EXTRUDER || !admitted())return false;
    Field f;
    float* live;
    switch(setting){
    case ToolMotionSetting::Steps:f=Field::F_E0_STEPS_PER_MM;live=&extruder[tool].stepsPerMM;break;
    case ToolMotionSetting::Advance:f=Field::F_E0_ADVANCE_L;live=&extruder[tool].advanceL;break;
    case ToolMotionSetting::Acceleration:f=Field::F_E0_MAX_ACCELERATION;live=&extruder[tool].maxAcceleration;break;
    case ToolMotionSetting::Feedrate:f=Field::F_E0_MAX_FEEDRATE;live=&extruder[tool].maxFeedrate;break;
    case ToolMotionSetting::Jerk:f=Field::F_E0_MAX_START_FEEDRATE;live=&extruder[tool].maxEJerk;break;
    default:return false;
    }
    f=at(f,tool*((setting==ToolMotionSetting::Steps || setting==ToolMotionSetting::Acceleration)?CalibrationStride:SlotSize));
    const uint8_t id=blockOf(address(f)),n=length(id);
    auto s=session();
    {
        // Distinguish an invalid proposal from a corrupt committed block.
        // Other live fields can contain intentional volatile host overrides.
        uint8_t proposed[MaxPayload];uint32_t alerts=AllAlerts;
        const auto result=s.read(id,proposed,n,alerts);
        if(result!=Result::Ok)return accept(result);
        if(!admitted())return false; // service during read can latch a fault
        BlockEncoder e(id,proposed,n);e.f32(f,v);
        if(!validBlock(id,proposed,n))return false;
    }
    if(setting==ToolMotionSetting::Steps || setting==ToolMotionSetting::Feedrate) {
        const bool steps=setting==ToolMotionSetting::Steps;
        const auto& e=extruder[tool];
        if(!PhysicalEClock::prepareInterval(steps?e.maxFeedrate:v,steps?v:e.stepsPerMM))return false;
        const auto checked=s.checkToolClock(tool,steps,v);
        if(checked==Result::AdmissionRejected || !accept(checked) || !admitted())return false;
    }
    const Patch patch=Patch::real(f,v);
    auto publish=[&](uint8_t block,const uint8_t* data,uint8_t size,uint32_t,const Patch*,uint8_t){
        if(!admitted())return false;
        BlockDecoder d(block,data,size);
        const float value=d.f32(f);
        if(!d.good())return false;
        *live=value;
        if(&extruder[tool]==Extruder::current) {
            if(setting==ToolMotionSetting::Advance)Printer::applyAdvanceSettings();
            else Extruder::applyCurrentSettings();
        }
        return admitted();
    };
    // Session ownership spans verified commit and publication, even for a
    // durable no-op whose live field still differs. Failure is not rollback.
    return accept(s.patchAndPublish(&patch,1,publish));
}
