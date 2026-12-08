"use strict";
// Actual-source probe boundary characterization. Modeled hardware and DMS; not a new scan or safety limit.
const BASE="485720bf6abea2ecd42e1e19aab5feabe1345b26";
const PINS={
  "ScanProbe.cpp": "5ffea5bbdcb8cfbf3c58e357baeec6b47f21767e",
  "ScanProbe.h": "cc5c6f42ca2aaee9d1be84095ff14eb678e642db",
  "ScanApproachBudget.h": "dddce9aeafb44fda77d51a5b3c208fcddb2582bb",
  "ScanSettings.cpp": "9c83b242cf171534a2d012b798dec075d0b4283e",
  "RF1000.h": "6c0078a2f362afc4c1dd39da2e159d8448915948",
  "RF2000.h": "8aee9eef91b50319bbb82a74b9fdef2db400e222"
};
function assemble(f){
 const part=(s,a,b)=>{const i=s.indexOf(a),j=s.indexOf(b,i);if(i<0||j<=i)throw Error(a);return s.slice(i,j);};
 const a=f["ScanProbe.cpp"],h=f["ScanProbe.h"],settings=f["ScanSettings.cpp"];
 const funcs=part(a,"void ScanProbe::setPressureLimits(","ProbeProgress ScanProbe::measurePoint(")+part(a,"ProbeProgress ScanProbe::approachLimit(","// Both the full segment")+part(a,"__attribute__((noinline)) bool ScanProbe::admitRelease(","bool ScanProbe::moveRelease(");
 const budget=f["ScanApproachBudget.h"].replace(/^#pragma once\n/,"");
 const cfg=part(settings,"constexpr float fastApproachMm","ScanSettings scanSettings");
 const geom=part(settings,"    const float zStepsPerMm = Printer::stepsPerMm(Z_AXIS);","\n}");
 const get=(s,re)=>{const m=s.match(re);if(!m)throw Error("config pin");return m[1];};
 const limits=[get(f["RF1000.h"],/#define Z_ENDSTOP_DRIVE_OVER ([0-9.]+f)/),get(f["RF2000.h"],/#define Z_ENDSTOP_DRIVE_OVER ([0-9.]+f)/),get(f["RF2000.h"],/#define UI_PRINTER_NAME "RF2000"\s+#define Z_ENDSTOP_DRIVE_OVER ([0-9.]+f)/)];
 const boardConfig=`#define DEVICE_TYPE_RF1000 1\n#define DEVICE_TYPE_RF2000 2\n#define DEVICE_TYPE_RF2000v2 3\n#if MOTHERBOARD == DEVICE_TYPE_RF1000\n#define Z_ENDSTOP_DRIVE_OVER ${limits[0]}\n#elif MOTHERBOARD == DEVICE_TYPE_RF2000v2\n#define Z_ENDSTOP_DRIVE_OVER ${limits[1]}\n#else\n#define Z_ENDSTOP_DRIVE_OVER ${limits[2]}\n#endif\n`;
 const pre=String.raw`#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cmath>
#include <initializer_list>
#include <algorithm>
#define PSTR(x) x
enum {Z_AXIS=2};
enum class ScanAbort {None,MaxCompensation,AveragePressure,IdlePressure,AboveStart,UnevenBed,StepDeltaOutOfRange};
namespace RMath {
template<class T> T max(T a,T b){return std::max(a,b);}
template<class T> T min(T a,T b){return std::min(a,b);}
template<class T> T clamp(T a,T l,T h){return max(l,min(a,h));}
template<class T> T absolute(T a){return a<0?-a:a;}
}
namespace Printer {
float scale=1280.f;
float stepsPerMm(int a){assert(a==Z_AXIS);return scale;}
struct {long z=0;long scanSteps()const{return z;}} zMotion;
}
namespace HAL {uint32_t timeInMilliseconds(){return 0;}}
namespace Com {void printFLN(const char*,long){}}
`;
 const stub=String.raw`
namespace Calibration {
struct ScanSettings {
 float startLiftMm=1.f; short fastApproachSteps=0,fastRetreatSteps=0,slowRetreatSteps=0;
 uint16_t maxTravelSteps=0;uint16_t fastStepDelayMs=1;
} scanSettings;
const ScanSettings& probeSettings(){return scanSettings;}
struct {
 ScanAbort reason=ScanAbort::None;
 void requestAbort(ScanAbort x){reason=x;}
 void requestRetryOrAbort(ScanAbort x){reason=x;}
 int retriesRemaining()const{return 5;}
} scanSession;
constexpr int heatBedScanRetries=5;
bool moveZ(long step){Printer::zMotion.z+=step;return true;}
struct {void afterStep(short&,uint16_t,bool){}} scanPressure;
enum class ProbeProgress {Pending,Failed,Done};
class ScanProbe {
public:
 short idleDigits_=0,contactMin_=0,contactMax_=0,releaseMin_=0,releaseMax_=0;
 uint32_t phaseStartedAt_=0;long lastProbeZ_=0,releaseStartZ_=0;
 void setPressureLimits(short,uint16_t,uint16_t);
 ProbeProgress approachLimit(long)const;
 ProbeProgress approach(short,short,short);
 bool admitRelease(long);
`;
 const travel=part(h,"    ProbeProgress travelLimit(ScanAbort reason) const {","\n    }")+"\n    }\n";
 const driver=String.raw`
} // namespace Calibration
using namespace Calibration;
static void reset(float scale){
 Printer::scale=scale;Printer::zMotion.z=0;scanSession.reason=ScanAbort::None;
 refreshScanGeometry();
}
static ProbeProgress sample(ScanProbe& p,long z,short d){
 Printer::zMotion.z=z;scanSession.reason=ScanAbort::None;return p.approach(d,d,d);
}
int main(){
 unsigned checked=0;
 for(float scale:{640.f,1280.f,1600.f,3200.f,12000.f,21000.f}){
  // Stay within the actual uint16 representable configured travel.
  reset(scale);ScanProbe p;p.setPressureLimits(0,33,5);
  const long limit=std::min<long>(scanSettings.maxTravelSteps,32768);
  assert(limit>0);
  assert(p.contactMin_==-1024);
  assert(sample(p,-limit+1,-1025)==ProbeProgress::Done);
  assert(scanSession.reason==ScanAbort::None);
  // Even an already loaded DMS input cannot pass at the hard boundary.
  assert(sample(p,-limit,-1025)==ProbeProgress::Failed);
  assert(scanSession.reason==ScanAbort::MaxCompensation);
  assert(sample(p,-limit,-500)==ProbeProgress::Failed);
  assert(scanSession.reason==ScanAbort::MaxCompensation);
  assert(sample(p,-limit,0)==ProbeProgress::Failed);
  assert(scanSession.reason==ScanAbort::MaxCompensation);
  assert(sample(p,-limit+1,-1024)==ProbeProgress::Pending);
  assert(Printer::zMotion.z==-limit);
  assert(sample(p,-limit,-1025)==ProbeProgress::Failed);
  assert(scanSession.reason==ScanAbort::MaxCompensation);
  // Three modeled situations at a single final position: free (deep
  // surface), already touching but compliant, and >threshold load.
  // All receive the same scan-limit outcome, because the position guard
  // precedes acceptance of the loaded sample.
  // Test actual release envelope separately. This is a retrospective
  // limit on admitted release travel, not a physical stiffness bound.
  scanSession.reason=ScanAbort::None; p.releaseStartZ_=-limit+1;
  p.lastProbeZ_=0; Printer::zMotion.z=p.releaseStartZ_;
  const long r=scanSettings.fastRetreatSteps;
  assert(p.admitRelease(2*r));
  assert(!p.admitRelease(2*r+1)&&scanSession.reason==ScanAbort::StepDeltaOutOfRange);
  ++checked;
 }
 reset(1280.f);
 std::printf("board=%d reach=%u last=%ld fastRetreat=%d observed-release envelope=%ld steps; %u scale cases PASS\n",
   MOTHERBOARD,unsigned(scanSettings.maxTravelSteps),std::min<long>(scanSettings.maxTravelSteps,32768)-1,
   int(scanSettings.fastRetreatSteps),2L*scanSettings.fastRetreatSteps,checked);
}
`;
 return [pre,boardConfig,budget,stub,travel,"};\n",cfg,"short fastApproachStepsAt(float stepsPerMm){return short(stepsPerMm * fastApproachMm);}\nvoid refreshScanGeometry(){",geom,"}\n",funcs,driver].join("\n");
}

const cp=require("child_process"),fs=require("fs"),os=require("os"),path=require("path");
const root=cp.execFileSync("git",["rev-parse","--show-toplevel"],{encoding:"utf8"}).trim();
const files={};
for(const [name,sha] of Object.entries(PINS)){
 const s=cp.execFileSync("git",["show",BASE+":Repetier/"+name],{cwd:root,encoding:"utf8"});
 if(cp.execFileSync("git",["hash-object","--stdin"],{input:s,encoding:"utf8"}).trim()!==sha)throw Error("pin mismatch "+name);
 files[name]=s;
}
const dir=fs.mkdtempSync(path.join(os.tmpdir(),"cu027-reach-"));
try {
 const cpp=path.join(dir,"replay.cpp"),exe=path.join(dir,"replay");fs.writeFileSync(cpp,assemble(files));
 for(const board of [1,2,3,2]){
  cp.execFileSync("g++",["-std=c++11","-O1","-Wall","-Wextra","-Werror","-fsanitize=undefined,float-cast-overflow","-fno-sanitize-recover=all","-DMOTHERBOARD="+board,cpp,"-o",exe],{stdio:"inherit"});
  cp.execFileSync(exe,[],{stdio:"inherit"});
 }
}finally{fs.rmSync(dir,{recursive:true,force:true});}
