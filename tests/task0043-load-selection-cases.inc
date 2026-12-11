static void completeLoads(){
    unsigned n=0;
    for(bool startup:{false,true})for(bool alerts:{false,true})
    for(int16_t p:{500,7500,11000})for(int16_t cap:{1,180,300})
    for(uint8_t mode:{0,1})for(uint8_t reserved:{1,2})for(uint8_t digit:{1,2}){
        reset(0,alerts);recordP=p;recordCap=cap;recordMode=mode;recordReserved=reserved;recordDigit=digit;
        assert(loadFull(true,startup));assert(loaded&&selectionResets==1);
        assert(EEPROM::settingsReady()==!alerts&&EEPROM::recoveryPending()==alerts);
        eqSelection(p,p,cap);
        assert(Printer::layers.currentLayerSteps()==0&&Printer::layers.fadeStartSteps()==1280);
        assert(Printer::zOffset.senseMicrometers()==25&&Printer::zOffset.manualMicrometers()==-5&&Printer::zOffset.effectiveSteps()==26);
        assert(Printer::digitCompensation.enabled==(digit==1));
        // The actual encoder preserves the stored P/cap and live Digit-Z.
        // Only the candidate AutoStart byte and CU069's retired byte are zero.
        uint8_t canonical[EepromZones::MaxPayload]{};
        const uint8_t expected[]={uint8_t(cap),uint8_t(cap>>8),uint8_t(p),uint8_t(p>>8),0,0,digit};
        assert(captureSelection(canonical)==sizeof(expected)&&!memcmp(canonical,expected,sizeof(expected)));
        // This is selection admission only; actual learning must separately
        // check settingsReady, references, compensation and fresh ADC.
        assert(!finishObservation());
        if(!alerts){assert(beginObservation() && finishObservation());eqSelection(p,p,cap);}
        ++n;
    }
    assert(n==288);std::printf("Task0043 full selection load: %u startup/runtime, alerts and actual codec cases PASS\n",n);
}
static void failedLoads(){
    unsigned n=0;
    for(bool alerts:{false,true}){
        reset(0,alerts);assert(loadFull(true,false));const unsigned points=steps;
        for(unsigned at=1;at<=points;++at){
            reset(at,alerts);assert(!loadFull(true,false));assert(!loaded&&!outputsAdmitted&&!selectionResets);
            const bool decoded=applied>=EepromZones::SenseOffset;
            eqSelection(1600,decoded?2400:7500,decoded?90:180);assert(!finishObservation());++n;
        }
        for(unsigned id=1;id<=Last;++id){
            reset(0,alerts);storageFailureAt=id;assert(!loadFull(true,false));
            assert(block&&!loaded&&!outputsAdmitted&&!selectionResets);
            const bool decoded=id>EepromZones::SenseOffset;
            eqSelection(1600,decoded?2400:7500,decoded?90:180);assert(!finishObservation());++n;
        }
        for(unsigned late:{1U,2U}){
            reset(0,alerts);lateLoad=late;assert(!loadFull(true,false));assert(!loaded&&!outputsAdmitted&&!selectionResets);
            eqSelection(1600,2400,90);assert(!finishObservation());++n;
        }
        // Report runs after a successful publication; it is not the reset
        // boundary and a later terminal must not cause another reset.
        reset(0,alerts);lateReportFault=true;restoreConfigurationDefaults();
        assert(terminal&&!normal&&selectionResets==1);eqSelection(2400,2400,90);++n;
    }
    std::printf("Task0043 full selection load: %u thermal/transport/late publication and report controls PASS\n",n);
}
static void partialAndPending(){
    unsigned n=0;
    for(bool prepared:{false,true})for(bool full:{false,true}){
        reset(0,false);auto& c=Printer::senseOffsetControl;
        {InterruptProtectedBlock lock;c.discardObservationLocked();}
        c.beginSelection();assert(c.setThresholdDigits(1600));
        assert(beginObservation(prepared));
        if(full){assert(loadFull(false,false));eqSelection(2400,2400,90);assert(selectionResets==1);}
        else{
            uint8_t data[EepromZones::MaxPayload]{};const auto len=encodeSelection(data);
            assert(decodeSelection(data,len));eqSelection(1600,2400,90);assert(!selectionResets);
        }
        assert(!beginObservation() && !finishObservation());
        assert(beginObservation() && finishObservation());eqSelection(full?2400:1600,2400,90);++n;
    }
    // Ordinary selected-block decode does not start a new selection.
    reset(0,false);uint8_t data[EepromZones::MaxPayload]{};const auto len=encodeSelection(data);
    assert(decodeSelection(data,len));eqSelection(1600,2400,90);assert(!selectionResets&&!finishObservation());++n;
    // The real finishMotion body is also called by partial M206. Exercise
    // the shared geometric reset without inventing a new selection epoch.
    loaded=outputsAdmitted=false;LiveSettings{}.finishMotion();
    assert(Printer::layers.currentLayerSteps()==0&&Printer::layers.fadeStartSteps()==1280);
    assert(!selectionResets);eqSelection(1600,2400,90);
    assert(Printer::zOffset.senseMicrometers()==25&&Printer::zOffset.manualMicrometers()==-5&&Printer::zOffset.effectiveSteps()==26);++n;
    assert(n==6);std::printf("Task0043 full selection load: %u partial/serialized pending exit controls PASS\n",n);
}
int main(){originalThermalUnwind();completeLoads();failedLoads();partialAndPending();}
