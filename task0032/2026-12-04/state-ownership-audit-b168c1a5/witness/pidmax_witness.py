from pathlib import Path
from tempfile import TemporaryDirectory
import argparse, re, subprocess
parser=argparse.ArgumentParser(description='Exercise PID power edits through a checked EEPROM session with simulated hardware.')
parser.add_argument('source',type=Path)
fw=(parser.parse_args().source/'Repetier').resolve()
base=fw.parent/'tests'
def cut(src,start,end):
    n=src.index(start);return src[n:src.index(end,n)]
src=(base/'eeprom-zone-defaults.cpp').read_text().split('#include "runtime-menu.inc"')[0].replace('uint8_t cutoff=0;', '''uint8_t cutoff=0, sensorType=3, pidMax=40, pidDriveMin=20, pidDriveMax=40, tunedSensorType=3, tunedPowerLimit=40;
    float pidPGain=12,pidIGain=1,pidDGain=10;
    bool pidCalibrationValid()const{return sensorType && sensorType==tunedSensorType && pidMax==tunedPowerLimit && pidMax>=40;}
    void invalidatePidCalibration(){tunedSensorType=tunedPowerLimit=0;setTargetTemperature(0);}
    void updateTempControlVars(){}''')
rt=(fw/'EepromZoneRuntime.cpp').read_text()
ui=(fw/'UiSettings.cpp').read_text()
live=(fw/'EepromZoneLive.cpp').read_text()
src+=cut(rt,'uint8_t thermalBlock(', 'TemperatureController& controller(')
src+='namespace {\n'+cut(live,'Field at(', 'void applyThermal(')+'}\n'
src+='''struct LiveSettings {bool operator()(uint8_t id,uint8_t* data,uint8_t n)const{
    FactoryDefaults defaults(1.0f,5,true,false);
    if(!defaults(id,data,n)) return false;
    BlockEncoder w(id,data,n);
    if(id==Hotend0) encodeThermal(w,*tempController[0],Field::F_E0_PID_PGAIN,Field::F_E0_PID_IGAIN,Field::F_E0_PID_DGAIN,Field::F_E0_DRIVE_MIN,Field::F_E0_DRIVE_MAX,Field::F_E0_PID_MAX,Field::F_E0_SENSOR_TYPE,Field::F_PID_CALIBRATION_SLOT_0);
    if(id==BedPid) encodeThermal(w,heatedBedController,Field::F_BED_PID_PGAIN,Field::F_BED_PID_IGAIN,Field::F_BED_PID_DGAIN,Field::F_BED_DRIVE_MIN,Field::F_BED_DRIVE_MAX,Field::F_BED_PID_MAX,Field::F_RF_HEATED_BED_SENSOR_TYPE,Field::F_PID_CALIBRATION_SLOT_2);
    return true;
}};
'''
src+=cut(rt,'void revokeOutputs()', 'bool persist(const Patch*')+cut(rt,'bool saveLive(uint32_t mask)', 'void progress()')+cut(rt,'void EEPROM::storePidCalibration(', 'void EEPROM::storeDriveLimit(')
src+='#define UI_ACTION_CHOOSE_PIDMAX 17\n'+re.search(r'^#define INCREMENT_MIN_MAX[^\n]*',ui,re.M)[0]+'''
template<class T,class U,class V> T constrain(T v,U l,V h){return v<l?l:v>h?h:v;}
struct UIDisplay {int menuLevel=4;uint8_t menuPos[6]{};
void changeHeaterSetting(int action,int8_t increment) {
    if(TemperatureController::autotuneActive())return;
    switch(action){
'''+cut(ui[ui.index('void UIDisplay::changeHeaterSetting('):],'    case UI_ACTION_CHOOSE_PIDMAX:', '    case UI_ACTION_CHOOSE_SENSOR:')+'}}};\n'
src+='''
int main(){
    for(uint8_t h=0;h<NUM_TEMPERATURE_LOOPS;++h)tempController[h]=&simulatedHeaters[h];
    auto s=session();Inspection state;
    FactoryDefaults defaults(1.0f,5,true,false);
    assert(s.restore(defaults,state)==Result::Ok);
    for(uint8_t heater: {uint8_t(0),uint8_t(NUM_EXTRUDER)}) {
        for(auto before: {41,40,0}) {
            loaded=outputsAdmitted=true;settingsFaultLatched=Printer::blockAll=Printer::locked=false;
            auto& t=simulatedHeaters[heater];t.pidMax=before;t.tunedSensorType=0;t.tunedPowerLimit=0;
            assert(saveLive(blockBit(thermalBlock(heater))) && !settingsFaultLatched);
            for(auto& c:simulatedHeaters)c.targetTemperatureC=20;
            const auto writes=menuDevice.programs;
            UIDisplay panel;panel.menuPos[3]=heater;
            panel.changeHeaterSetting(UI_ACTION_CHOOSE_PIDMAX,before? -1:1);
            const auto fails=before!=41;
            assert(settingsFaultLatched==fails && Printer::blockAll==fails && Printer::locked==fails);
            assert(loaded!=fails && outputsAdmitted!=fails && (menuDevice.programs==writes)==fails);
            if(fails)for(auto& c:simulatedHeaters)assert(c.targetTemperatureC==0);
            printf("heater=%u %u->%u fault=%d locked=%d outputAdmission=%d\\n",unsigned(heater),unsigned(before),unsigned(t.pidMax),settingsFaultLatched,Printer::locked,outputsAdmitted);
        }
    }
}
'''
with TemporaryDirectory() as d:
    p=Path(d)/'pidmax.cpp';p.write_text(src)
    for model in ['RF1000','RF2000','RF2000v2','RF2000-X44']:
        args=['-DMOTHERBOARD=DEVICE_TYPE_'+model.split('-')[0]]
        if model.endswith('X44'):args+=['-DNUM_EXTRUDER=1','-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN']
        result=subprocess.run(['c++','-std=c++11','-O1','-I',str(fw),*args,str(p),'-o',d+'/run'],capture_output=True)
        if result.returncode:raise SystemExit(result.stderr.decode())
        print(model,subprocess.check_output([d+'/run']).decode())
