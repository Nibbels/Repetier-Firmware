// Actual handlers from the pinned mesh source; only dependencies are modeled.
// This captures semantic line/field order, not actual AVR byte formatting.
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iomanip>
#include <initializer_list>
#include <limits>
#include <sstream>
#include <string>
#include <vector>
#define PSTR(x) x
constexpr int X_AXIS=0, Y_AXIS=1, Z_AXIS=2;
namespace Com {
std::string line;
std::vector<std::string> lines;
void printF(const char* t) { line += t; }
void printF(const char* t,int n) { line += t + std::to_string(n); }
void printFLN(const char* t) { line += t; lines.push_back(line); line.clear(); }
void printFLN(const char* t,float n,int precision=2) {
    std::ostringstream s; s << std::fixed << std::setprecision(precision) << n;
    line += t + s.str(); printFLN("");
}
void printErrorFLN(const char* t) { printF("Error:"); printFLN(t); }
}
unsigned cases=0;
void expect(std::initializer_list<std::string> l) {
    assert(Com::line.empty()); assert(Com::lines==std::vector<std::string>(l));
    Com::lines.clear(); ++cases;
}
const char* choice(const char* old,const char* next) { return CANDIDATE ? next : old; }
namespace Printer {
bool blockAll=false, homed=true;
struct { bool locked=false; bool emergencyLocked() const { return locked; } } printJob;
unsigned enables=0, disables=0;
void disableCMPnow(bool wait) { assert(wait); ++disables; }
void enableCMPnow() { ++enables; }
bool areAxisHomed() { return homed; }
float stepsPerMm(int) { return 100; }
float mmPerStep(int) { return .01f; }
struct { void cancel(){} void schedule(uint32_t){} } idleStatus;
}
namespace EEPROM {
unsigned faults=0, writes=0; bool ready=true, io=true;
void meshTransferFault() { ++faults; }
bool serviceMeshIO() { return io; }
bool settingsReady() { return ready; }
void storeScanPoint(uint8_t,uint8_t,bool,bool) { ++writes; }
}
namespace BedMeshProfile {
constexpr unsigned firstAddress=16384, sectorSize=1536;
struct Verified {};
struct Header { int slot,x,y; struct {int ref,manual;} offset; };
enum class Result { Ok, Empty, Invalid, TransportFault };
}
using ProfileResult=BedMeshProfile::Result;
struct ProfileIO { bool bootEye; };
ProfileResult loaded=ProfileResult::Ok, selector=ProfileResult::Ok;
bool saveOk=true, selectOk=true, publishOk=true, editAllowed=true;
uint8_t selected=3;
unsigned storeSaves=0, selects=0, publishes=0;
struct ProfileStore {
    explicit ProfileStore(ProfileIO&) {}
    template<class T> bool save(BedMeshProfile::Header h,T&,BedMeshProfile::Verified&) { assert(h.slot==0); ++storeSaves; return saveOk; }
    bool select(uint8_t) { ++selects; return selectOk; }
    ProfileResult readSelector(uint8_t& slot) { slot=selected; return selector; }
};
namespace BedMesh {
constexpr uint8_t maxSlots=9;
struct ZOffsetResult { bool overflow=false, tooHigh=false, aboveZero=false, writeFailed=false; long deltaSteps=0; };
ZOffsetResult result;
bool reload=true, emergencyDuringApply=false;
unsigned applies=0;
bool reloadActive() { return reload; }
ZOffsetResult applyZOffset(long steps,uint8_t rate,long maxHeight) {
    assert(steps==-10 && rate==50 && maxHeight==96); ++applies;
    if(emergencyDuringApply) Printer::printJob.locked=true;
    return result;
}
}
bool meshEditAllowed() { return editAllowed; }
struct WorkingBedMesh {
    uint8_t slot_=1; bool ready=false, foldOk=true; unsigned folds=0;
    uint8_t activeSlot() const { return slot_; }
    unsigned activeAddress() const { return BedMeshProfile::firstAddress+slot_*BedMeshProfile::sectorSize; }
    bool profileReady() const { return ready; }
    bool publishProfile(const BedMeshProfile::Verified&,int) { ++publishes; return ready=publishOk; }
    void abandonProfile() { ready=false; }
    ProfileResult readVerifiedProfile(ProfileStore&,uint8_t,BedMeshProfile::Verified&) { return loaded; }
    bool foldManualOffset(uint8_t) { ++folds; return foldOk; }
    bool loadSector(unsigned int,bool); bool selectSlot(char); void restoreAtStartup(bool);
} workingMesh;
namespace GCodeFields { constexpr int SField=1, ZField=2; }
struct GCode {
    int M=3901, S=50; float X=2,Y=3,Z=0;
    bool x=false,y=false,s=false,z=false,p=false,r=false,only=true;
    bool hasX()const{return x;} bool hasY()const{return y;} bool hasS()const{return s;}
    bool hasZ()const{return z;} bool hasP()const{return p;} bool hasR()const{return r;}
    bool hasOnlyMFields(int)const{return only;}
};
unsigned invalidSyntax=0;
void showInvalidSyntax(int) { ++invalidSyntax; }
enum class ScanAbort { None, MissingMesh, EndstopProtection, MeshOverflow, MeshHeight };
namespace Calibration {
struct { ScanAbort reason=ScanAbort::None; bool aborting()const{return reason!=ScanAbort::None;} void requestAbort(ScanAbort x){reason=x;} } scanSession;
struct ProbeSettings {float startLiftMm=1; long fastApproachSteps=-4;} probe;
const ProbeSettings& probeSettings(){return probe;}
void showAbortScanReason(const char*,ScanAbort x){scanSession.reason=x;}
void refreshScanGeometry(){}
struct {void reset(){}} scanProbe;
}
namespace DiagnosticHistory { enum class ScanKind { ZOffset }; void recordScan(ScanAbort,ScanKind){} }
namespace Commands { enum class MotionWait{AllOutputs}; enum class PauseWait{Cancel}; bool drain=true; bool waitForMotion(MotionWait,PauseWait){return drain;} }
namespace Extruder { unsigned off=0; void disableAllExtruders(){++off;} }
namespace ZScrewAdjustment { unsigned calls=0; void calculate(){++calls;} }
namespace HAL { uint32_t timeInMilliseconds(){return 0;} }
namespace MotionNumericDomain { uint32_t bits(float v){uint32_t x;std::memcpy(&x,&v,sizeof x);return x;} }
namespace ScanPointSpread { struct Sample{uint8_t x,y;}; Sample fromMillis(uint32_t){return{0,0};} }
bool mesh=true,running=false,support=true;
bool bedMeshAvailable(){return mesh;}
uint8_t activeBedMeshSlot(){return workingMesh.slot_;}
bool isAnyScanRunning(){return running;}
struct Neighborhood { uint8_t anchor; bool valid; };
Neighborhood scanNeighborhood(uint8_t,uint8_t,uint8_t requested){return {uint8_t(requested?requested:2),support};}
unsigned starts=0, errors=0, pages=0;
void startZOScan(bool fromHost){assert(fromHost);++starts;}
const char UI_TEXT_DO_MHIER_BED_SCAN[]="scan", ui_text_mesh_save_failed[]="save failed";
const char ui_text_heat_bed_zoffset_search_status[]="status", ui_text_heat_bed_zoffset_fix_z1[]="z1", ui_text_heat_bed_zoffset_fix_z2[]="z2", ui_text_statusmsg[]="message";
void showError(const char*,const char* t){assert(t==ui_text_mesh_save_failed);++errors;}
void showMyPage(const char* a,const char* b,const char* c,const char* d){
    assert(a==ui_text_heat_bed_zoffset_search_status && b==ui_text_heat_bed_zoffset_fix_z1);
    assert(c==ui_text_heat_bed_zoffset_fix_z2 && d==ui_text_statusmsg);
    ++pages;
}
struct { void scheduleMessageReturn(uint32_t){} } uid;
struct ZOffsetScan {
    struct Settings{struct {uint8_t x,y;} point{5,5};float learningRate=.5f;};
    Settings settings_;
    Settings settings()const{return settings_;}
    void configure(const Settings& s){settings_=s;}
    enum class Phase{Idle,HomeForProbe}; Phase phase_=Phase::Idle;
    long probeZSteps_=-10; unsigned discarded=0,aborts=0;
    void discard(){++discarded;phase_=Phase::Idle;}
    void abort(){++aborts;discard();Com::printFLN("Z-offset scan aborted");}
    void initialize();void commitMeshCorrection();
} zOffsetScan;
#include "handlers.inc"
int main(){
    const std::string unavailable=choice("Bed mesh profile unavailable; select Off or scan","Bed mesh profile unavailable. Select a valid profile or scan a new mesh.");
    const std::string noSelector=choice("Bed mesh select Off or scan new mesh","Bed mesh has no valid slot selection. Select Off or scan a new mesh.");
    for(auto state:{ProfileResult::Ok,ProfileResult::Empty,ProfileResult::Invalid,ProfileResult::TransportFault}) {
        loaded=state; auto faults=EEPROM::faults;
        assert(workingMesh.loadSector(workingMesh.activeAddress(),false)==(state==ProfileResult::Ok));
        assert(workingMesh.ready==(state==ProfileResult::Ok));
        assert(EEPROM::faults-faults==unsigned(state==ProfileResult::TransportFault));
        if(state==ProfileResult::Empty||state==ProfileResult::Invalid) expect({unavailable}); else expect({});
        for(int slot:{0,2}){
            workingMesh.ready=false; faults=EEPROM::faults; auto saves=storeSaves;
            const bool flat=slot==0&&state==ProfileResult::Empty;
            assert(workingMesh.selectSlot(char(slot))==(state!=ProfileResult::TransportFault));
            assert(workingMesh.ready==(state==ProfileResult::Ok||flat));
            assert(storeSaves-saves==unsigned(flat));
            assert(EEPROM::faults-faults==unsigned(state==ProfileResult::TransportFault));
            if(state==ProfileResult::Invalid||(state==ProfileResult::Empty&&!flat))expect({unavailable});else expect({});
        }
        selector=state; loaded=ProfileResult::Ok; faults=EEPROM::faults;
        workingMesh.restoreAtStartup(false);
        assert(workingMesh.ready==(state==ProfileResult::Ok));
        assert(EEPROM::faults-faults==unsigned(state==ProfileResult::TransportFault));
        if(state==ProfileResult::Empty||state==ProfileResult::Invalid)expect({noSelector});else expect({});
    }
    loaded=ProfileResult::Ok; publishOk=false;
    assert(!workingMesh.loadSector(workingMesh.activeAddress(),false));expect({unavailable});
    assert(workingMesh.selectSlot(2));expect({unavailable});publishOk=true;
    loaded=ProfileResult::Empty;saveOk=false;auto faults=EEPROM::faults;
    assert(!workingMesh.selectSlot(0)&&EEPROM::faults==faults+1);expect({});saveOk=true;
    loaded=ProfileResult::Ok;selectOk=false;faults=EEPROM::faults;
    assert(!workingMesh.selectSlot(2)&&EEPROM::faults==faults+1);expect({});selectOk=true;
    selector=ProfileResult::Ok;loaded=ProfileResult::Invalid;workingMesh.restoreAtStartup(false);expect({unavailable});
    loaded=ProfileResult::TransportFault;faults=EEPROM::faults;workingMesh.restoreAtStartup(false);assert(EEPROM::faults==faults+1);expect({});
    Printer::blockAll=true; workingMesh.restoreAtStartup(false); assert(!workingMesh.ready); expect({}); Printer::blockAll=false;
    Printer::printJob.locked=true; workingMesh.restoreAtStartup(false); assert(!workingMesh.ready); expect({}); Printer::printJob.locked=false;
    loaded=ProfileResult::Ok; workingMesh.ready=true; auto beforeSelect=selects;
    assert(workingMesh.selectSlot(char(workingMesh.slot_)) && selects==beforeSelect); expect({});
    editAllowed=false; assert(!workingMesh.selectSlot(2) && selects==beforeSelect); expect({}); editAllowed=true;
    GCode c;c.M=3902;c.z=true;
    adjustBedMesh(&c);expect({"M3902: OK"});workingMesh.foldOk=false;
    adjustBedMesh(&c);expect({"M3902: ERROR"});c.Z=1;adjustBedMesh(&c);assert(invalidSyntax==1&&workingMesh.folds==2);expect({});
    const char* bad=choice("M3900/M3901: invalid settings","M3900/M3901: Invalid settings; use X/Y mesh indices and S (0..100%).");
    const char* noSupport=choice("M3900/M3901: no safe support","M3900/M3901: No admissible probe point in the measured area.");
    const char* badS=choice("M3900/M3901: S outside 0..100","M3900/M3901: S must be 0..100%; previous rate retained.");
    const char* missing=choice("Error: Run a bed scan first","Error: Select a valid measured bed mesh or run a bed mesh scan.");
    for(int m:{3900,3901}) {
        c=GCode{};c.M=m;auto before=starts;auto writes=EEPROM::writes;
        for(float invalid:{-1.f,256.f,std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}){
            c.x=true;c.X=invalid;configureZOffsetScan(&c);expect({bad});
        }
        c.x=false;c.p=true;configureZOffsetScan(&c);expect({bad});c.p=false;
        c.r=true;configureZOffsetScan(&c);expect({bad});c.r=false;
        running=true;configureZOffsetScan(&c);expect({"M3900/M3901: scan in progress"});running=false;
        EEPROM::ready=false;configureZOffsetScan(&c);expect({});EEPROM::ready=true;
        mesh=false;configureZOffsetScan(&c);expect({missing});mesh=true;
        support=false;c.x=true;c.X=0;configureZOffsetScan(&c);expect({noSupport});support=true;
        assert(starts==before&&EEPROM::writes==writes);
        zOffsetScan.settings_.learningRate=.5f;c.x=true;c.y=true;c.X=2.9f;c.Y=3;c.s=true;c.S=101;
        configureZOffsetScan(&c);
        if(m==3900)expect({badS,"M3900/M3901 X:2 Y:3 S:0.50","M3900: invalid settings; scan skipped"});
        else expect({badS,"M3900/M3901 X:2 Y:3 S:0.50"});
        assert(starts==before&&EEPROM::writes==writes+1&&zOffsetScan.settings_.learningRate==.5f);
        for(int rate:{0,25,100}){
            c.S=rate;configureZOffsetScan(&c);
            expect({rate==0?"M3900/M3901 X:2 Y:3 S:0.00":rate==25?"M3900/M3901 X:2 Y:3 S:0.25":"M3900/M3901 X:2 Y:3 S:1.00"});
        }
        assert(starts==before+(m==3900?3:0));
    }
    Commands::drain=false;zOffsetScan.initialize();expect({});Commands::drain=true;
    mesh=false;zOffsetScan.initialize();assert(Calibration::scanSession.reason==ScanAbort::MissingMesh);expect({});mesh=true;
    Calibration::scanSession.reason=ScanAbort::None;Printer::printJob.locked=true;zOffsetScan.initialize();expect({});Printer::printJob.locked=false;
    zOffsetScan.initialize();expect({choice("Scan: free hotend; release filament or wait","Scan: Keep the hotend unloaded. Relieve filament tension; allow DMS readings to settle.")});assert(Extruder::off==1);
    zOffsetScan.settings_.learningRate=.5f;Printer::homed=false;zOffsetScan.commitMeshCorrection();assert(Calibration::scanSession.reason==ScanAbort::EndstopProtection&&!BedMesh::applies);expect({});Printer::homed=true;
    BedMesh::result.overflow=true;zOffsetScan.commitMeshCorrection();expect({choice("Bed mesh shift out of range","Z-offset scan: Invalid or out-of-range bed reference."),"Z-offset scan aborted"});assert(Calibration::scanSession.reason==ScanAbort::MeshOverflow);
    BedMesh::result={};BedMesh::result.tooHigh=true;zOffsetScan.commitMeshCorrection();expect({choice("Bed mesh too high for probe start","Z-offset scan: Proposed bed reference exceeds probe start limit."),"Z-offset scan aborted"});assert(Calibration::scanSession.reason==ScanAbort::MeshHeight);
    const char* warning=choice("Warning: clean nozzle and check Z screw","Warning: Proposed bed reference above Z=0; clean the nozzle and check the Z screw.");
    BedMesh::result={};BedMesh::result.aboveZero=true;BedMesh::result.writeFailed=true;zOffsetScan.commitMeshCorrection();expect({warning});assert(errors==1&&!pages&&!ZScrewAdjustment::calls);
    BedMesh::result={};BedMesh::emergencyDuringApply=true;zOffsetScan.commitMeshCorrection();expect({});assert(!pages&&!ZScrewAdjustment::calls);BedMesh::emergencyDuringApply=false;Printer::printJob.locked=false;
    BedMesh::result={}; BedMesh::result.writeFailed=true; zOffsetScan.commitMeshCorrection(); expect({}); assert(errors==2&&!pages&&!ZScrewAdjustment::calls);
    BedMesh::result.aboveZero=true; BedMesh::emergencyDuringApply=true; zOffsetScan.commitMeshCorrection(); expect({warning});
    assert(errors==2&&!pages&&!ZScrewAdjustment::calls); BedMesh::emergencyDuringApply=false; Printer::printJob.locked=false; BedMesh::result={};
    BedMesh::result.deltaSteps=-25;zOffsetScan.commitMeshCorrection();expect({"Z correction [mm]: -0.2500","Z-offset scan complete"});
    BedMesh::result.deltaSteps=0;zOffsetScan.commitMeshCorrection();expect({"Z correction [mm]: 0.0000","Z-offset scan complete"});
    BedMesh::result.aboveZero=true;BedMesh::result.deltaSteps=25;zOffsetScan.commitMeshCorrection();expect({warning,"Z correction [mm]: 0.2500","Z-offset scan complete"});
    assert(pages==3&&ZScrewAdjustment::calls==3);
    std::printf("%s: %u transcript scenarios PASS\n",CANDIDATE?"candidate":"predecessor",cases);
}
