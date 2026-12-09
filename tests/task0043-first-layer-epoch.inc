// Independent lifecycle controls. These are explicit supplied epoch events,
// not evidence that G28, Stop or EEPROM currently publish them.
static void epochControls(){
    const auto fresh=[](){
        PrintLine m;
        m.setAxisSteps(X_AXIS,20);m.setAxisSteps(E_AXIS,3);
        m.primaryAxis=X_AXIS;m.stepsRemaining=19;recordFlow(m,3);
        return m;
    };
    for(bool plannedClosed:{false,true}){
        FirstLayerTag epoch;
        auto old=fresh();
        assert(!epoch.publish(old,256,true,false)); // boot without new epoch
        epoch.reset();assert(epoch.publish(old,256,true,false));
        if(plannedClosed){auto later=fresh();assert(!epoch.publish(later,512,true,false));}
        // Mesh/prime layer resets do not themselves create a learning epoch.
        for(unsigned mode=0;mode<2;++mode){
            if(mode)Printer::layers.clearConfirmedLayers(oneMM);
            else Printer::layers.resetTracking(oneMM);
            assert(Printer::layers.fadeStartSteps()==oneMM);
            assert(epoch.eligible(&old,256,true,true));
            auto next=fresh();assert(epoch.publish(next,256,true,false)==!plannedClosed);
        }
        // A genuine reference/epoch retirement is stronger than closure by
        // planner lookahead: even an old, still-marked slot is inadmissible.
        epoch.retire();assert(old.joinFlags&FLAG_JOIN_FIRST_LAYER);
        for(unsigned mode=0;mode<2;++mode){
            if(mode)Printer::layers.clearConfirmedLayers(oneMM);
            else Printer::layers.resetTracking(oneMM);
            auto next=fresh();assert(!epoch.publish(next,256,true,false));
            assert(!epoch.taggedPath(&old,256)&&!epoch.eligible(&old,256,true,true));
        }
        // Supplied settled new-epoch boundary; no old slot is executed
        // after reopening. New publication must mark its own slot.
        epoch.reset();assert(!epoch.taggedPath(&old,256));
        auto next=fresh();assert(epoch.publish(next,384,true,false));
        assert(epoch.eligible(&next,384,true,true)&&!epoch.eligible(&old,256,true,true));
    }
    std::puts("Task0043 layer epoch: boot closed, planning closure distinct from retirement, generic geometry resets cannot reopen PASS (epoch events supplied)");
}
