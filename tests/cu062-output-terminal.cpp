// Actual nonthermal report prefix, bounded builders and full LCD row renderer.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include "PrintJob.h"
#define PSTR(x) x
constexpr int UI_ROWS=4;
static unsigned attempts,thermalVisits,panelThermal;
static bool blocked,cancelPending,ledgerActive;
static std::vector<std::string> lines;
struct UsbSerial {static constexpr uint8_t transmitCapacity=63;
    bool tryWriteSpan(const char* p,uint8_t n){++attempts;assert(n<=63&&n>=2&&p[n-2]=='\r'&&p[n-1]=='\n');if(blocked)return false;lines.emplace_back(p,n);return true;}
};
namespace Printer {PrintJob printJob;}
namespace ThermalEmergency {
#include "report-builder.inc"
#include "panel-builder.inc"
struct Ledger{bool active()const{return ledgerActive;}} ledger;
const Ledger& faultLedger(){return ledger;}
struct Fault{uint8_t channel=0;};static const Fault fault{};
const Fault& primaryFault(const Ledger&){return fault;}
bool liveTemperatureValid(uint8_t){return false;}
template<int C,int R>void panelRow(char(&out)[C+1],uint8_t,const Ledger&,bool,float){++panelThermal;std::strcpy(out,"THERMAL");}
enum class ReportProgress {Idle,Blocked};
struct Cancellation{ReportProgress service(bool active,UsbSerial&){assert(active);return cancelPending?ReportProgress::Blocked:ReportProgress::Idle;}} cancellation;
#include "report-prefix.inc"
}
struct Temp{float currentTemperatureC=0;} temp;Temp* tempController[]={&temp};
struct UIDisplay{char before='L',printCols[UI_COLS+1],after='R';void renderEmergencyRow(uint8_t);};
#include "lcd.inc"
int main(int argc,char**argv){assert(argc==2);int mode=std::atoi(argv[1]);auto& job=Printer::printJob;
    assert(mode>=0&&mode<4);
    if(mode==0)assert(job.beginDiagnosticStorageEmergency());else if(mode==1)assert(job.beginTransportEmergency());else assert(job.beginMotionEmergency());
    if(mode==3)assert(job.finishMotionEmergency());
    const unsigned cause=mode>=2?2:mode; // pending and disposed motion retain the same diagnosis
    const char* labels[]={"DIAGNOSTIC STORAGE FAULT","COMMUNICATION LOST","MOTION FAULT"};
    const char* lcd[]={"STORAGE FAULT","COMMUNICATION","MOTION FAULT"};
    const char* hints[]={"CHECK STORAGE","CHECK SERIAL","CHECK MOTION"};
    const char* prefixes[]={"fatal: ","!! ","Error: "};
    UIDisplay u;
    for(int row=0;row<4;++row){u.renderEmergencyRow(row);assert(u.before=='L'&&u.after=='R');const char* expected=row==0?lcd[cause]:row==1?"PRINT STOPPED":row==2?hints[cause]:"RESTART PRINTER";assert(std::strcmp(u.printCols,expected)==0);}
    cancelPending=true;ThermalEmergency::serviceReport();assert(attempts==0&&lines.empty());cancelPending=false;
    for(unsigned n=0;n<3;++n){blocked=true;ThermalEmergency::serviceReport();assert(lines.size()==n);blocked=false;ThermalEmergency::serviceReport();assert(lines.size()==n+1&&lines.back()==std::string(prefixes[n])+labels[cause]+"\r\n");}
    for(unsigned i=0;i<5;++i){ThermalEmergency::serviceReport();}
    assert(lines.size()==3&&attempts==6);
    // Thermal evidence wins after nonthermal cursor exhaustion; existing thermal tail is outside this witness.
    job.beginThermalEmergency();ledgerActive=true;ThermalEmergency::serviceReport();assert(thermalVisits==1&&lines.size()==3);
    for(int row=0;row<4;++row){u.renderEmergencyRow(row);}
    assert(panelThermal==4);
    std::printf("LCD%dx4 cause %d, bounded report bytes %zu/%zu/%zu, retry/cancellation/promotion PASS\n",UI_COLS,mode,lines[0].size(),lines[1].size(),lines[2].size());
}
