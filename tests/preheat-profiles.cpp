#include "BoardConfiguration.h"
#include "preheat-settings.inc"
#include "PreheatProfiles.h"
#include <cassert>
#include <cstring>
#include <string>

#include "EepromZoneLayout.h"
#include "MachineInactivity.h"
#include "PrintJob.h"
using namespace EepromZones;
namespace HAL { uint32_t timeInMilliseconds() { return 5; } }

namespace Printer {
PreheatProfiles preheatProfiles;
MachineInactivity inactivity;
PrintJob printJob;
bool inhibited=false;
bool heatingInhibited(){return inhibited;}
struct {
    void schedule(uint32_t delay) { assert(delay == 10005); }
} idleStatus;
}

struct EEPROM { static void storePreheatProfiles(); };
using Profile=PreheatProfiles::Profile;
static PreheatProfiles::Temperatures saved[2];
static unsigned saves=0;
static bool saveLive(uint32_t mask) {
    assert(mask==blockBit(Preheat));
    saved[0]=Printer::preheatProfiles.get(Profile::A);
    saved[1]=Printer::preheatProfiles.get(Profile::B);
    ++saves;return true;
}
struct BedFixture {int maximum=110;int maximumTargetC()const{return maximum;}} heatedBedController;
#include "preheat-firmware.inc"
// The actual LiveSettings codec and durable checked session are exercised in
// eeprom-storage.py. This fixture simulates loading a committed preference.
static bool loadProfiles() {
    const bool a=Printer::preheatProfiles.readStored(Profile::A,saved[0]);
    const bool b=Printer::preheatProfiles.readStored(Profile::B,saved[1]);
    return a||b;
}

constexpr uint8_t NUM_TEMPERATURE_LOOPS=NUM_EXTRUDER+1;
struct TemperatureController {
    float target=0;
    static bool isHeatingTarget(float value){return value>=MAX_ROOM_TEMPERATURE;}
    bool heatingRequested() const{return isHeatingTarget(target);}
};
static TemperatureController controllers[NUM_TEMPERATURE_LOOPS];
static TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
static bool acceptHeat=true;
namespace Extruder {
int bed = 0, hotend = 0;
static bool admitted(){return acceptHeat && !Printer::heatingInhibited() && !Printer::printJob.machineFaulted() &&
    !Printer::printJob.externalChangesBlocked();}
void setTemperatureForAllExtruders(int value) {
    hotend=value;
    for(uint8_t h=0;h<NUM_EXTRUDER;++h)controllers[h].target=admitted()?value:0;
}
void setHeatedBedTemperature(int value) { bed=value;controllers[NUM_EXTRUDER].target=admitted()?value:0; }
}

std::string status, label;
#define UI_STATUS_UPD(text) status = text
uint8_t bedCutoffCandidate_=0;
void addInt(int value, uint8_t width) {
    const auto number=std::to_string(value);
    if(number.size()<width)label.append(width-number.size(),' ');
    label+=number;
}

#include "preheat-panel.inc"

std::string render(const char* text) {
    label.clear();
    while (*text) {
        if (*text == '%') {
            assert((text[1] == 'V' || text[1] == 'v') && text[2]);
            renderField(text[1],text[2]);
            text += 3;
        } else {
            label += *text++;
        }
    }
    assert(label.size() + 1 <= UI_COLS); // The menu reserves one column for its cursor.
    return label;
}

int main() {
    // Cold validation must use selected static profiles, before live controller
    // pointers exist. Full unsigned EEPROM words must never narrow to int16_t.
    for (auto* controller : tempController) assert(!controller);
    using Heater=PreheatProfiles::Heater;
    for (int32_t raw=-1;raw<=65535;++raw) {
        const bool valid=raw==0 || (raw>=70 && raw<=EXPECTED_PREHEAT_MAX);
        assert(PreheatProfiles::validStoredTemperature(raw,Heater::Hotend)==valid);
    }
    assert(HotendProfiles::commonMaximumTargetC==EXPECTED_PREHEAT_MAX);
    // Both stored profiles reject an above-bound word as a preference; they
    // recover to the corresponding existing factory setting, never clamp it.
    for (auto profile : {Profile::A,Profile::B}) {
        PreheatProfiles owner;
        const int factory=profile==Profile::A?180:210;
        for (int requested : {0,69,70,EXPECTED_PREHEAT_MAX-1,EXPECTED_PREHEAT_MAX,EXPECTED_PREHEAT_MAX+1,32767}) {
            const bool valid=requested==0 || (requested>=70 && requested<=EXPECTED_PREHEAT_MAX);
            assert(owner.readStored(profile,{60,int16_t(requested)})==!valid);
            assert(owner.get(profile).hotend==(valid?requested:factory));
        }
        assert(!owner.readStored(profile,{60,EXPECTED_PREHEAT_MAX}));
        assert(!owner.adjust(profile,Heater::Hotend,1));
        assert(owner.adjust(profile,Heater::Hotend,-1));
        assert(owner.get(profile).hotend==EXPECTED_PREHEAT_MAX-1);
        assert(owner.adjust(profile,Heater::Hotend,1));
        assert(owner.get(profile).hotend==EXPECTED_PREHEAT_MAX);
        assert(!owner.readStored(profile,{60,0}));
        assert(owner.adjust(profile,Heater::Hotend,1) && owner.get(profile).hotend==70);
        assert(owner.adjust(profile,Heater::Hotend,-1) && owner.get(profile).hotend==0);
    }
    for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]=&controllers[h];
    assert(Printer::inactivity.setStepperTimeoutSeconds(1));
    Printer::preheatProfiles.restoreDefaults();
    EEPROM::storePreheatProfiles();
    assert(!loadProfiles());
    saves=0;
    activate(UI_ACTION_PREHEAT_A);
    assert(Extruder::bed==60 && Extruder::hotend==180 && status=="Preheat A");
    // Literal clock/timeout boundary distinguishes an accepted heat request
    // (timestamp 5) from no refresh (timestamp 0).
    assert(!Printer::inactivity.stepperTimeoutExpired(1005));
    assert(Printer::inactivity.stepperTimeoutExpired(1006));
    for(unsigned denial=0;denial<4;++denial){
        Printer::inactivity.recordActivity(0);
        if(denial==0)assert(Printer::printJob.beginMechanicalStop());
        Printer::inhibited=denial==1;
        acceptHeat=denial!=2;
        if(denial==3)assert(Printer::printJob.beginCompletion());
        activate(UI_ACTION_PREHEAT_A);
        assert(Printer::inactivity.stepperTimeoutExpired(1001));
        Printer::inhibited=false;acceptHeat=true;
        Printer::printJob=PrintJob{};
    }
    edit(UI_ACTION_PREHEAT_A_BED,-5);
    edit(UI_ACTION_PREHEAT_A_HOTEND,20);
    edit(UI_ACTION_PREHEAT_B_BED,-10);
    edit(UI_ACTION_PREHEAT_B_HOTEND,25);
    assert(saves==4);
    Printer::preheatProfiles.restoreDefaults();
    assert(!loadProfiles());
    activate(UI_ACTION_PREHEAT_B);
    assert(Extruder::bed==90 && Extruder::hotend==235 && status=="Preheat B");
    activate(UI_ACTION_PREHEAT_A);
    assert(Extruder::bed==55 && Extruder::hotend==200);
    assert(render(ui_menu_quick_preheat_a)==(UI_COLS==16?"Bed  55 Ext 200":"Bed  55\002C Ext 200\002C"));
    assert(render(ui_menu_quick_preheat_b)==(UI_COLS==16?"Bed  90 Ext 235":"Bed  90\002C Ext 235\002C"));
    assert(render("A Bed %Vb C")=="A Bed 55 C"); // Profile editing retains its compact fields.
    saved[1].hotend=300;
    assert(loadProfiles());
    assert(Printer::preheatProfiles.get(Profile::B).hotend==210);
    assert(Printer::preheatProfiles.get(Profile::B).bed==90);
    edit(UI_ACTION_PREHEAT_A_BED,-10);assert(saved[0].bed==45);
    assert(!loadProfiles() && Printer::preheatProfiles.get(Profile::A).bed==45);
    edit(UI_ACTION_PREHEAT_A_BED,-13);assert(saved[0].bed==0);
    edit(UI_ACTION_PREHEAT_A_BED,1);assert(saved[0].bed==UI_SET_MIN_HEATED_BED_TEMP);
    edit(UI_ACTION_PREHEAT_A_HOTEND,127);assert(saved[0].hotend==EXPECTED_PREHEAT_MAX);
    saved[1].bed=150;assert(loadProfiles());
    assert(Printer::preheatProfiles.get(Profile::B).bed==100);
    edit(UI_ACTION_PREHEAT_B_BED,100);assert(saved[1].bed==110);
    heatedBedController.maximum=UI_SET_MIN_HEATED_BED_TEMP-1;
    assert(!loadProfiles());
    assert(saved[0].bed==UI_SET_MIN_HEATED_BED_TEMP && saved[1].bed==110);
    const auto writes=saves;
    edit(UI_ACTION_PREHEAT_A_BED,1);
    assert(saved[0].bed==UI_SET_MIN_HEATED_BED_TEMP && saves==writes);
    heatedBedController.maximum=0;
    assert(!loadProfiles() && saved[1].bed==110);
    // A valid 140 C preference survives disabling or lowering the live cap
    // and is still present when the commissioned limit is restored.
    saved[1].bed=140;
    assert(!loadProfiles() && Printer::preheatProfiles.get(Profile::B).bed==140);
    heatedBedController.maximum=70;
    assert(!loadProfiles() && Printer::preheatProfiles.get(Profile::B).bed==140);
    heatedBedController.maximum=140;
    assert(!loadProfiles() && Printer::preheatProfiles.get(Profile::B).bed==140);
    edit(UI_ACTION_PREHEAT_B_BED,-1);
    assert(saved[1].bed==139);
    edit(UI_ACTION_PREHEAT_B_BED,1);
    assert(saved[1].bed==140 && !loadProfiles());
    // Independent row goldens include off and a three-digit bed preference.
    // These are display samples, not changes to the factory profile defaults.
    assert(!Printer::preheatProfiles.readStored(Profile::A,{0,0}));
    assert(!Printer::preheatProfiles.readStored(Profile::B,{100,210}));
    assert(render(ui_menu_quick_preheat_a)==(UI_COLS==16?"Bed   0 Ext   0":"Bed   0\002C Ext   0\002C"));
    assert(render(ui_menu_quick_preheat_b)==(UI_COLS==16?"Bed 100 Ext 210":"Bed 100\002C Ext 210\002C"));
}
