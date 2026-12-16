// Actual page/gesture/GPIO functions run against a simulated board and a single
// stoppable motor slot. Motion distances and pulse timing have separate replays.
#include <cassert>
#include <cstdint>
#include <vector>
#include "PanelJogKeys.h"
#include "panel-jog-defs.inc"

using millis_t = uint32_t;
enum { X_AXIS, Y_AXIS, Z_AXIS, E_AXIS, MAX_MENU_LEVELS=6 };
enum { ENABLE_KEY_1, ENABLE_KEY_2, ENABLE_KEY_3, ENABLE_KEY_4, ENABLE_KEY_5,
       ENABLE_KEY_E1, ENABLE_KEY_E2, ENABLE_KEY_E3, ENABLE_KEY_E4, ENABLE_KEY_E5, ENABLE_KEY_E6 };
static uint16_t contacts;
namespace Gpio {
template<int Number> struct Pin {
    static bool read() { return !(contacts & (1U<<Number)); }
};
}
#define PSTR(s) (s)
static bool locked;
struct InterruptProtectedBlock {
    bool saved=locked;
    InterruptProtectedBlock(){protect();}
    void protect(){locked=true;}
    void unprotect(){locked=saved;}
    ~InterruptProtectedBlock(){unprotect();}
};
namespace HAL { millis_t now; millis_t timeInMilliseconds(){return now;} }
namespace Com { void printFLN(const char*){} }
namespace Commands { void emergencyStop(){assert(false);} }
namespace TemperatureController { uint8_t commissionedBedCutoff(){return 0;} }
namespace BedTemperatureLimit { constexpr int DefaultC=100; }
static int ui_menu_maintenance, ui_menu_bed_cutoff_edit, ui_menu_message, menuRoot;
struct Move { int x,y,z; bool held; };
namespace Printer {
    bool moving=false, blocked=false, injectedFault=false, idle=true, paused=false, extruding=false;
    bool terminal=false, permitted=true;
    int brakes=0;
    int32_t motor[3]={}, manualTravel=100; std::vector<Move> moves;
    struct {bool machineFaulted() { return injectedFault || emergencyLocked(); } bool emergencyLocked(){return terminal;}bool isIdle(){return idle;}bool commandsBlocked(){return blocked;}
        bool externalChangesBlocked() const {return terminal||blocked;} } printJob;
    struct {bool isSettled(){return paused;}bool manualExtrusionActive(){return extruding;}
        int32_t manualTravelStepsLocked(){assert(locked);return manualTravel;}} pause;
    struct {int32_t motorSteps(int i){return motor[i];}int32_t motorStepsLocked(int i){assert(locked);return motor[i];}} xyMotion;
    struct {int32_t motorSteps(){return motor[2];}} zMotion;
    float mmPerStep(int axis){return axis==0?.25f:axis==1?.5f:axis==2?.125f:.01f;}
    bool panelJogActive(){return moving;}
    bool canStartPanelJog(){return permitted && !moving;}
    bool startPanelJog(int8_t x,int8_t y,int8_t z,bool held){
        assert(!locked && !moving && !extruding);moving=true;moves.push_back({x,y,z,held});return true;
    }
    void releasePanelJog(){if(moving)++brakes;}
    void allowMovement(){}
}
namespace PrintLine {
    bool hasStoppableDirectMove(){assert(locked);return Printer::moving;}
    void stopDirectMove(){assert(locked);++Printer::brakes;}
}
struct UIDisplay {
    PanelJogKeys jogKeys_;
    int32_t jogOrigin_[4]={}; int pendingMaintenanceAction_=0;
    bool maintenanceFromPause_=false;
    int lastButtonAction=0,lastAction=0,repeatDuration=0,activeAction=0;
    uint8_t flags=0,menuLevel=0,menuTop[MAX_MENU_LEVELS]={},menuPos[MAX_MENU_LEVELS]={},confirmationRows_=0,bedCutoffCandidate_=0;
private:
#include "menu-delay.inc"
    static_assert(menuAutoReturnDelayMs == 120000u, "unchanged menu return delay");
public:
    millis_t lastButtonStart=0,acceptedButtonStart_=0,nextRepeat=0,autoReturnTime_=0,lastSwitch=0,lastRefresh=0;
    bool autoReturnMessage_=false;
    void* menu[MAX_MENU_LEVELS]={};
    std::vector<int> actions;
    bool maintenanceOpen()const{return jogKeys_.active();}
    bool maintenanceHoldCurrentLocked()const{return jogKeys_.holding(lastButtonAction);}
    void recordButtonEdge(int16_t, int16_t);
    int16_t ui_check_keys() const;void slowAction();void fastAction();void executeAction(int);
    void closeMaintenance();void leaveMaintenanceForHost();void captureJogOrigin();
    bool serviceMaintenanceKeys(int,millis_t);float maintenanceMM(uint8_t)const;
    void pushMenu(void*);void menuEsc();void exitmenu();
    void showConfirmation(){}void invalidatePage(){}void refreshPage(){}
    void refreshEmergencyPage(){leaveMaintenanceForHost();}
    void waitWithEmergencyInput(int){assert(false);}
    void mainSwitchCase(int key){actions.push_back(key);}
};
#include "panel-jog-production.inc"

static void sample(UIDisplay& u,int contactsNow,unsigned elapsed=1,bool foreground=true){
    HAL::now+=elapsed;contacts=contactsNow;u.fastAction();if(foreground)u.slowAction();assert(!locked);
}
static int pin(int key){return 1<<key;}
static void page(UIDisplay& u){
    u.menu[0]=&menuRoot;u.pushMenu(&ui_menu_maintenance);assert(u.maintenanceOpen());
}
static void tap(UIDisplay& u,int key,bool service=true){
    sample(u,pin(key),1,false);sample(u,0,20,service);
}

int main(){
    using namespace Printer;
    UIDisplay u; HAL::now=UINT32_MAX-40; // timestamps cross rollover in these traces
    page(u);
    motor[0]=4;motor[1]=-4;motor[2]=6;
    manualTravel += 75;
    assert(u.maintenanceMM(0)==1 && u.maintenanceMM(1)==-2 && u.maintenanceMM(2)==.75f);
    assert(u.maintenanceMM(E_AXIS)==.75f);

    // From physical GPIOs (NEXT = down = bed toward user = Y+, PREVIOUS = Y-).
    const int keys[]={ENABLE_KEY_4,ENABLE_KEY_3,ENABLE_KEY_2,ENABLE_KEY_5,ENABLE_KEY_E1,ENABLE_KEY_E2};
    const int expected[6][3]={{-1,0,0},{1,0,0},{0,1,0},{0,-1,0},{0,0,-1},{0,0,1}};
    for(int k=0;k<6;++k){
        moving=false;const auto before=moves.size();tap(u,keys[k]);
        assert(moves.size()==before+1 && !moves.back().held);
        assert(moves.back().x==expected[k][0] && moves.back().y==expected[k][1] && moves.back().z==expected[k][2]);
    }
    // Successive short clicks finish at their own targets. Only one extra tap
    // may wait for a busy slot, even under a faster-than-motion input stream.
    moving=false;tap(u,ENABLE_KEY_3);const auto first=moves.size();
    tap(u,ENABLE_KEY_3);tap(u,ENABLE_KEY_3);assert(moves.size()==first);
    moving=false;sample(u,0);assert(moves.size()==first+1 && moves.back().x==1);
    moving=false;sample(u,0);assert(moves.size()==first+1);

    // Down/up edges shorter than debounce, two simultaneous directional pins,
    // a key change without neutral, and an unserviced long press produce no tap.
    const auto quiet=moves.size();
    sample(u,pin(ENABLE_KEY_3));sample(u,0,8);
    sample(u,pin(ENABLE_KEY_3)|pin(ENABLE_KEY_2));sample(u,pin(ENABLE_KEY_2),30);sample(u,0,300);
    sample(u,pin(ENABLE_KEY_3));sample(u,pin(ENABLE_KEY_2),30);sample(u,0,30);
    sample(u,pin(ENABLE_KEY_3),1,false);sample(u,0,300);
    assert(moves.size()==quiet && u.actions.empty());

    sample(u,pin(ENABLE_KEY_3));sample(u,pin(ENABLE_KEY_3),249);assert(moves.size()==quiet);
    sample(u,pin(ENABLE_KEY_3),1);assert(moves.size()==quiet+1 && moves.back().held);
    const int stops=brakes;sample(u,0,1,false);assert(brakes>stops); // fast ISR, before any foreground call
    sample(u,pin(ENABLE_KEY_5),1);sample(u,pin(ENABLE_KEY_5),300);assert(moves.size()==quiet+1);
    moving=false;sample(u,pin(ENABLE_KEY_5));assert(moves.size()==quiet+2 && moves.back().y==-1 && moves.back().held);
    sample(u,0,1,false);sample(u,pin(ENABLE_KEY_E2),1);sample(u,0,300);
    moving=false;sample(u,0);assert(moves.size()==quiet+2); // no delayed hold after release

    tap(u,ENABLE_KEY_3);tap(u,ENABLE_KEY_5);
    u.leaveMaintenanceForHost();assert(!u.maintenanceOpen() && !u.menuLevel);
    moving=false;page(u);sample(u,0);assert(moves.size()==quiet+3 && u.maintenanceMM(0)==0);
    assert(u.maintenanceMM(E_AXIS)==0); // Reentry captures the current emitted E origin.
    // OK exits to the previous level only after a currently running step train settles.
    tap(u,ENABLE_KEY_3);sample(u,pin(ENABLE_KEY_1));sample(u,pin(ENABLE_KEY_1),20);assert(u.maintenanceOpen());
    moving=false;sample(u,pin(ENABLE_KEY_1));assert(!u.maintenanceOpen() && !u.menuLevel);
    sample(u,pin(ENABLE_KEY_1),600);assert(u.actions.empty());sample(u,0);

    paused=true;idle=false;page(u);tap(u,ENABLE_KEY_5);
    sample(u,pin(ENABLE_KEY_E4));sample(u,pin(ENABLE_KEY_E4),20);assert(u.actions.empty());
    moving=false;sample(u,pin(ENABLE_KEY_E4));assert(u.actions.size()==1 && u.actions.back()==UI_ACTION_RF_EXTRUDER_OUTPUT);
    sample(u,0);extruding=true;tap(u,ENABLE_KEY_3);const auto n=moves.size();assert(!moving);
    extruding=false;sample(u,0);assert(moves.size()==n+1);
    sample(u,pin(ENABLE_KEY_E5));sample(u,pin(ENABLE_KEY_E5),20);assert(u.maintenanceOpen());
    moving=false;sample(u,pin(ENABLE_KEY_E5));assert(!u.maintenanceOpen() && u.actions.back()==UI_ACTION_RF_CONTINUE);
    // Play stays pending through a second E press while XYZ brakes. A later
    // Pause can still supersede Play; each action is dispatched exactly once.
    for (int following : {ENABLE_KEY_E4,ENABLE_KEY_E6}) {
        sample(u,0);page(u);tap(u,ENABLE_KEY_3);
        sample(u,pin(ENABLE_KEY_E5));sample(u,pin(ENABLE_KEY_E5),20);
        const auto actionsBefore=u.actions.size();
        sample(u,0);sample(u,pin(following));sample(u,pin(following),20);
        moving=false;sample(u,pin(following));sample(u,pin(following),600);
        assert(!u.maintenanceOpen() && u.actions.size()==actionsBefore+1);
        assert(u.actions.back()==(following==ENABLE_KEY_E6?UI_ACTION_RF_PAUSE:UI_ACTION_RF_CONTINUE));
    }
    for (bool resume : {false,true}) {
        sample(u,0);page(u);
        const auto first=u.actions.size();
        sample(u,pin(ENABLE_KEY_E4));sample(u,pin(ENABLE_KEY_E4),20);
        assert(u.actions.size()==first+1);extruding=true;sample(u,0);
        sample(u,pin(ENABLE_KEY_E3));sample(u,pin(ENABLE_KEY_E3),20);sample(u,0);
        if (resume) {
            sample(u,pin(ENABLE_KEY_E5));extruding=false;
            sample(u,pin(ENABLE_KEY_E5),20);sample(u,0);
            assert(!u.maintenanceOpen() && u.actions.back()==UI_ACTION_RF_CONTINUE);
        } else {
            // One pending retract; further E taps cannot replace it or accumulate.
            sample(u,pin(ENABLE_KEY_E4));sample(u,pin(ENABLE_KEY_E4),20);sample(u,0);
            extruding=false;sample(u,0);sample(u,0);
            assert(u.actions.back()==UI_ACTION_RF_EXTRUDER_RETRACT);
            u.leaveMaintenanceForHost();
        }
        assert(u.actions.size()==first+2);
    }
    sample(u,0);page(u);paused=false;sample(u,0);assert(!u.maintenanceOpen());
    idle=true;page(u);terminal=true;sample(u,pin(ENABLE_KEY_3));assert(!u.maintenanceOpen());
}
