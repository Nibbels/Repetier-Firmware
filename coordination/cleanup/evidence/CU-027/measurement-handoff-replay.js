"use strict";
// Actual-source characterization; intentionally models only the scanner/profile seam, not a full scan or EEPROM timing.
const BASE="485720bf6abea2ecd42e1e19aab5feabe1345b26";
const PINS={
  "BedMeshProfile.h": "2eadd0f623f2ae85ebb9869161742523024d6252",
  "BedMesh.h": "3578bcfab3350afc4654ade14a820a652ac2eb13",
  "BedMeshGrid.h": "83467a4272bb54eab1babca377a592a52d1db15e",
  "BedMeshStorage.h": "4e158791481717aeb0b8a6084a0d7b789235ed85",
  "ZOffsetScan.cpp": "d5def84e0eeaf1eff6762ff6cf16d57a1955c57f"
};
function assemble(f) {
 const part=(s,a,b)=>{const i=s.indexOf(a),j=s.indexOf(b,i);if(i<0||j<=i)throw Error(a);return s.slice(i,j);};
 const profile=part(f["BedMeshProfile.h"],"namespace BedMeshProfile {","// Candidate format 10")+"}\n";
 const result="namespace BedMesh {\n"+part(f["BedMesh.h"],"struct ZOffsetResult {","// Absolute measured reference")+"}\n";
 const fits=f["BedMeshGrid.h"].slice(f["BedMeshGrid.h"].indexOf("bool WorkingBedMesh::referenceFits("));
 const apply=part(f["BedMeshStorage.h"],"BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(","bool WorkingBedMesh::selectSlot(");
 const zos=part(f["ZOffsetScan.cpp"],"void ZOffsetScan::measureSurface()","void ZOffsetScan::retreatForFinish()");
 const pre=String.raw`#include <cassert>
#include <cstdint>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdlib>
`;
 const mock=String.raw`
enum {Z_AXIS=2};
enum class ScanAbort {None, AveragePressure, EndstopProtection, MeshOverflow, MeshHeight};
enum class ProbeProgress {Pending, Failed, Done};
static unsigned saves, reports, enables, pages, discards, aborts, errors, retries, warnings;
static bool homed, locked, failWrite, lockOnWrite, available;
static int32_t reportedTop, reportedRelief, requestedReference;
static uint16_t localDepth;
#define PSTR(x) (x)
#define UI_TEXT_DO_MHIER_BED_SCAN "scan"
constexpr char ui_text_mesh_save_failed[]="save failed";
constexpr char ui_text_heat_bed_zoffset_search_status[]="",ui_text_heat_bed_zoffset_fix_z1[]="",ui_text_heat_bed_zoffset_fix_z2[]="",ui_text_statusmsg[]="";
namespace Printer {
struct Offset { BedMeshProfile::Offset value; BedMeshProfile::Offset persistentOffset()const{return value;} } zOffset;
float stepsPerMm(int a){assert(a==Z_AXIS);return 1280.f;}
float mmPerStep(int a){return 1.f/stepsPerMm(a);}
bool areAxisHomed(){return homed;}
struct {bool emergencyLocked()const{return locked;}} printJob;
void enableCMPnow(){++enables;}
struct {void schedule(uint32_t){}} idleStatus;
}
class WorkingBedMesh {
public:
 int16_t referenceZSteps_=0; uint16_t reliefSteps_=0;
 bool available()const{return ::available;}
 bool referenceFits(int32_t,int32_t&)const;
 bool saveProfileOffset(const BedMeshProfile::Offset& offset,int16_t sense){
   ++saves;assert(sense==0);
   if(lockOnWrite){locked=true;return false;}
   if(failWrite)return false;
   int32_t next;assert(referenceFits(offset.referenceFine,next));
   referenceZSteps_=int16_t(next);Printer::zOffset.value=offset;return true;
 }
 BedMesh::ZOffsetResult applyZOffset(long,uint8_t,long);
} mesh;
long bedMeshHighestZSteps(){return mesh.referenceZSteps_;}
short bedMeshLowestZSteps(){return short(int32_t(mesh.referenceZSteps_)-mesh.reliefSteps_);}
long getZMeshDepth_CurrentXY(){return bedMeshHighestZSteps()-localDepth;}
namespace BedMesh {
ZOffsetResult applyZOffset(long h,uint8_t pct,long max){
  requestedReference=h;return mesh.applyZOffset(h,pct,max);
}}
namespace Calibration {
struct {ScanAbort reason=ScanAbort::None;void requestAbort(ScanAbort x){reason=x;}} scanSession;
struct ProbeSettings {float startLiftMm=1.f;short fastApproachSteps=-25;} settings;
const ProbeSettings& probeSettings(){return settings;}
struct {ProbeProgress state=ProbeProgress::Done;long z=0;ProbeProgress measurePoint()const{return state;}long measuredZ()const{return z;}} scanProbe;
}
using Calibration::scanSession;
namespace HAL {uint32_t timeInMilliseconds(){return 0;}}
namespace Com {
void printFLN(const char* x){if(!std::strcmp(x,"Warning: clean nozzle and check Z screw"))++warnings;}
void printFLN(const char*,float,int){}
}
void showError(const char*,const char*){++errors;}
void showMyPage(const char*,const char*,const char*,const char*){++pages;}
struct {void scheduleMessageReturn(uint32_t){}} uid;
namespace ZScrewAdjustment {
void calculate(){++reports;reportedTop=bedMeshHighestZSteps();reportedRelief=reportedTop-bedMeshLowestZSteps();}
}
class ZOffsetScan {
public:
 enum class Phase {MeasureSurface,RetreatForFinish,Idle};
 Phase phase_=Phase::MeasureSurface;
 struct {float learningRate=1.f;} settings_;
 long probeZSteps_=1280;
 void retryProbe(ScanAbort r){assert(r==ScanAbort::AveragePressure);++retries;}
 void abort(){++aborts;phase_=Phase::Idle;}
 void discard(){++discards;phase_=Phase::Idle;}
 void measureSurface();
 void commitMeshCorrection();
};
`;
 const driver=String.raw`
static void reset(int16_t stored,int32_t manual,uint16_t relief,uint16_t depth,long measured){
  assert(depth<=relief&&int32_t(stored)-relief>=INT16_MIN);
  saves=reports=enables=pages=discards=aborts=errors=retries=warnings=0;
  homed=available=true;locked=failWrite=lockOnWrite=false;
  reportedTop=reportedRelief=requestedReference=INT32_MIN;
  localDepth=depth;mesh.referenceZSteps_=stored;mesh.reliefSteps_=relief;
  Printer::zOffset.value={int32_t(stored)*100,manual};
  Calibration::scanSession.reason=ScanAbort::None;
  Calibration::scanProbe.state=ProbeProgress::Done;
  Calibration::scanProbe.z=measured;
}
static long roundSteps(long fine){return fine>=0?(fine+50)/100:-((-fine+50)/100);}
static long learnedFine(int16_t stored,int32_t manual,long observed,int pct){
  const long start=long(stored)*100+long(manual)*128;
  const long diff=observed*100-start;
  const long n=(std::labs(diff)*pct+50)/100;
  return start+(diff>=0?n:-n);
}
int main(){
 unsigned cases=0,mismatches=0;
 for(const int stored:{-640,-320,-100,0,320})
 for(const int manual:{-100,0,75})
 for(const int depth:{0,64,192,400})
 for(const int local:{-320,-128,-32})
 for(int pct=0;pct<=100;++pct){
   reset(stored,manual,400,depth,local);
   ZOffsetScan z;z.settings_.learningRate=float(pct)/100.f;
   z.measureSurface();
   const long observed=local+depth;
   assert(z.phase_==ZOffsetScan::Phase::RetreatForFinish&&z.probeZSteps_==observed);
   z.commitMeshCorrection();
   assert(requestedReference==observed&&reports==1&&pages==1&&enables==1&&discards==1);
   const long expected=pct?roundSteps(learnedFine(stored,manual,observed,pct)):stored;
   assert(mesh.referenceZSteps_==expected&&reportedTop==expected&&reportedRelief==400);
   assert(Printer::zOffset.value.manualMicrometers==(pct?0:manual));
   assert(saves==unsigned(pct!=0));
   assert(warnings==unsigned(pct!=0&&expected>0));
   mismatches+=reportedTop!=observed;
   ++cases;
 }
 // Reproduce a correction in the wrong direction: cold-free local point,
 // positive inferred top, old negative stored top with S0. At legacy
 // reference temperatures the historic added correction is 200 um.
 reset(-640,0,192,192,-128); ZOffsetScan zero;zero.settings_.learningRate=0.f;
 zero.measureSurface();zero.commitMeshCorrection();
 assert(zero.probeZSteps_==64&&reportedTop==-640&&!warnings&&!saves);
 assert(200.f+reportedTop*1000.f/1280.f<0.f);
 assert(200.f+zero.probeZSteps_*1000.f/1280.f>0.f);
 std::printf("S0 direction witness: stored=%ld steps, fresh estimated=%ld steps\n",long(reportedTop),zero.probeZSteps_);
 // S0 also bypasses learned-reference height checks. The advisory must
 // independently reject/qualify invalid inferred geometry, without changing S0.
 reset(-100,0,2000,2000,-10);ZOffsetScan high0;high0.settings_.learningRate=0.f;
 high0.measureSurface();high0.commitMeshCorrection();
 assert(high0.probeZSteps_==1990&&reports==1&&!saves&&!warnings);
 reset(-100,0,2000,2000,-10);ZOffsetScan high100;
 high100.measureSurface();high100.commitMeshCorrection();
 assert(!reports&&!enables&&!saves&&aborts==1&&scanSession.reason==ScanAbort::MeshHeight);
 // Same fixture with invalid fitted top representation, or persistence fault.
 reset(0,0,32768,32768,-1);ZOffsetScan overflow;
 overflow.measureSurface();overflow.commitMeshCorrection();
 assert(overflow.probeZSteps_==32767&&aborts==1&&scanSession.reason==ScanAbort::MeshOverflow&&!reports&&!saves);
 for(int fault=0;fault<3;++fault){
   reset(-640,0,192,192,-128);ZOffsetScan z;
   z.measureSurface();
   if(fault==0)homed=false;
   if(fault==1)failWrite=true;
   if(fault==2)lockOnWrite=true;
   z.commitMeshCorrection();
   assert(!reports&&!enables&&!pages);
   if(fault==0)assert(!saves&&scanSession.reason==ScanAbort::EndstopProtection);
   if(fault==1)assert(saves==1&&errors==1&&discards==1);
   if(fault==2)assert(saves==1&&locked&&!errors&&!discards);
 }
 for(auto progress:{ProbeProgress::Pending,ProbeProgress::Failed}){
   reset(-640,0,192,192,-128);ZOffsetScan z;Calibration::scanProbe.state=progress;
   z.measureSurface();
   assert(z.phase_==ZOffsetScan::Phase::MeasureSurface&&z.probeZSteps_==1280);
   assert(!reports&&!saves&&retries==unsigned(progress==ProbeProgress::Failed));
 }
 std::printf("actual-source ZOS/profile reference handoff: %u cases, %u stored vs fresh mismatches; directed controls PASS\n",cases,mismatches);
}
`;
 return [pre,"#include <initializer_list>",profile,result,mock,fits,apply,zos,driver].join("\n");
}

const cp=require("child_process"), fs=require("fs"), os=require("os"), path=require("path");
const root=cp.execFileSync("git",["rev-parse","--show-toplevel"],{encoding:"utf8"}).trim();
const files={};
for(const [name,sha] of Object.entries(PINS)){
 const s=cp.execFileSync("git",["show",BASE+":Repetier/"+name],{cwd:root,encoding:"utf8"});
 if(cp.execFileSync("git",["hash-object","--stdin"],{input:s,encoding:"utf8"}).trim()!==sha)throw Error("pin mismatch "+name);
 files[name]=s;
}
const dir=fs.mkdtempSync(path.join(os.tmpdir(),"cu027-handoff-"));
try {
 const cpp=path.join(dir,"replay.cpp"),exe=path.join(dir,"replay");
 fs.writeFileSync(cpp,assemble(files));
 cp.execFileSync("g++",["-std=c++11","-O1","-Wall","-Wextra","-Werror","-fsanitize=undefined,float-cast-overflow","-fno-sanitize-recover=all",cpp,"-o",exe],{stdio:"inherit"});
 cp.execFileSync(exe,[],{stdio:"inherit"});
} finally {fs.rmSync(dir,{recursive:true,force:true});}
