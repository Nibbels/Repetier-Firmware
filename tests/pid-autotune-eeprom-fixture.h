#pragma once

// Compiled into the existing thermal replay. The actual UI confirmation,
// status buffer, thermal block codec and runtime save/load owners are
// extracted from firmware by temperature-control-replay.py.
#include "Eeprom.h"
#include "ScanSettings.h"
#include "CalibrationScan.h"
#include "EepromZoneLive.h"
#include "EepromZoneStorage.h"
#include "pid-eeprom-types.inc"
#include "PanelJogKeys.h"
namespace PidEepromReplay {
void seed();
void arm(unsigned);
bool faultFired();
void reboot();
uint8_t save(uint32_t,void*,bool(*)(void*,uint8_t,uint8_t*,uint8_t));
uint8_t restore(EepromZones::Inspection&,bool);
uint8_t load(EepromZones::Inspection&,void*,bool(*)(void*,uint8_t,const uint8_t*,uint8_t,uint32_t));
bool valid(uint8_t,const uint8_t*,uint8_t);
void defaultGains(float*);
}
using PGM_P=const char*;
static uint8_t pgm_read_byte(PGM_P p){return *p;}
static uint16_t pgm_read_word(const int* p){return uint16_t(*p);}
#include "pid-menu-records.inc"
static uint8_t pgm_read_byte(const MenuPageKind* p){return static_cast<uint8_t>(*p);}
struct UIDisplay {
    uint8_t menuLevel=0,menuPos[6]{},confirmationRows_=0,confirmation_=0;
    UIMenu* menu[6]{};
    uint8_t pidMenuHeater() const;
    char statusMsg[UI_COLS+1]{};
    void setStatusP(PGM_P,bool error=false);
    PanelJogKeys jogKeys_; // Configuration confirmation starts outside maintenance.
    int lastButtonAction=0, pendingMaintenanceAction_=0;
    bool maintenanceOpen() const { return jogKeys_.active(); }
    void closeMaintenance();
    void dismissRecoveryDialog();
    void exitmenu();
    void finishAction(int);
    void invalidatePage(){}
};
static UIDisplay pidPanel;
static void recordStatus(const char* msg){pidPanel.setStatusP(msg);}
#include "pid-menu.inc"
static const char* dialogTag=nullptr;
void UIDisplay::dismissRecoveryDialog(){assert(Printer::injectedFault);dialogTag=nullptr;}
static void showInformation(const char* tag,const char* line1,const char* line2){
    dialogTag=tag;
    assert(!std::strcmp(line1,"Verify defaults") && !std::strcmp(line2,"OK to confirm"));
}
namespace AccessoryOutputs {
void initializeBoardOutputs(){assert(false);}
void initializeCaseLight(){assert(false);}
}
#include "pid-eeprom-live.inc"
using namespace EepromZones;
namespace {
bool menuReplay=false;
bool loaded=true;
volatile bool outputsAdmitted=true;
bool settingsFaultLatched=false;
uint32_t pending=0;
constexpr uint32_t OrdinaryAlerts=AllAlerts&~blockBit(BedSafety);
Result lastSaveResult=Result::Ok;
// Other existing thermal-only scenarios retain the previous counted save
// seam; the new menu cases require the actual EEPROM session and bytes.
struct ReplaySession {
    template<class P> Result save(uint32_t mask,P& provider){
        assert(tuned && mask==blockBit(tuned->pwmIndex==NUM_EXTRUDER?BedPid:Hotend0+tuned->pwmIndex));
        assert(tuned->pidCalibrationValid());
        for(auto* h:tempController)assert(h->targetTemperatureC==0 && HAL::outputDuty(h->pwmIndex)==0);
        ++stores;
        if(!menuReplay)return Result::Ok;
        lastSaveResult=Result(PidEepromReplay::save(mask,&provider,[](void* p,uint8_t id,uint8_t* d,uint8_t n){
            return (*static_cast<P*>(p))(id,d,n);
        }));
        return lastSaveResult;
    }
    template<class D> Result restore(D&,Inspection& state,bool reset){
        assert(menuReplay);
        return Result(PidEepromReplay::restore(state,reset));
    }
    template<class C> Result load(C& consumer,Inspection& state){
        assert(menuReplay);
        return Result(PidEepromReplay::load(state,&consumer,[](void* c,uint8_t id,const uint8_t* d,uint8_t n,uint32_t alerts){
            return (*static_cast<C*>(c))(id,d,n,alerts);
        }));
    }
};
ReplaySession session(){return ReplaySession{};}
struct FactoryDefaults {FactoryDefaults(float,uint8_t){}};
bool invalidateMeshes(){assert(false);return false;}
}
#include "pid-eeprom-runtime.inc"
