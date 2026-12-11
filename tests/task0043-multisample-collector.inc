struct Collector {
    Fence fence;
    FreshBlock block;
    bool armed=false,supported=true;
    uint32_t started=0;
    unsigned accepted=0,skipped=0,breaks=0,late=0;

    void discard() {
        {Lock lock;fence.revokeLocked();fence.discardLocked();}
        armed=false;block.revoke();++breaks;
    }
    int observe(const StrainGauge& gauge,uint32_t now,uint8_t event,bool nextSupported,bool nextAdmitted=true,bool adaptive=true) {
        if(event&Event::Failed){discard();return -1;}
        int result=-1;
        if(event&Event::Published) {
            StrainGauge::Sample sample{};
            assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready&&sample.readAtMs==now);
            if(armed) {
                assert(sample.startedAtMs==started);
                assert(!block.seen || (block.lastRead==started && uint16_t(sample.sequence-block.lastSeq)==1));
                const uint32_t dt=now-started;
                if(!dt||dt>200){++late;discard();}
                else {
                    const auto before=block.decisions;
                    const int request=block.visit({sample.sequence,started,now,gauge.correctedDigits(sample),600,true,supported},adaptive);
                    ++accepted;
                    if(block.decisions!=before) {
                        Lock lock;assert(fence.prepareLocked());result=request;
                    }
                }
            } else ++skipped;
            armed=false;
        }
        if(event&Event::Started) {
            assert(!armed);
            // A real time gap ends partial collection, not an ordinary
            // contiguous conversion boundary. Retire only the old block.
            if(block.weight && (!nextAdmitted||block.lastRead!=now))discard();
            Lock lock;
            // Positive weight identifies the still-collecting block. A
            // completed block has zero weight but is Prepared, not Idle.
            armed=nextAdmitted&&(block.weight!=0 || fence.beginLocked());
            if(armed){started=now;supported=nextSupported;}
        }
        return result;
    }
    bool retire(bool revoke) {
        bool take;
        {Lock lock;
         if(revoke)fence.revokeLocked();
         assert(!fence.beginLocked()); // cannot overwrite prepared decision
         take=fence.takeLocked();assert(!fence.takeLocked());}
        assert(!armed&&!block.weight);
        block.revoke();return take;
    }
};
