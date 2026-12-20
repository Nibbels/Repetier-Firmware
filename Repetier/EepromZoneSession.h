// Checked, non-reentrant settings transactions over an arbitrary backend.
// A caller owns hardware admission and publishing; this layer never applies
// a corrupt/partial payload and never touches old EEPROM addresses.
#pragma once
#include "EepromZoneByteIO.h"
#include "EepromZoneRecovery.h"
#include "EepromZoneValidation.h"
#include "EepromZoneHostAccess.h"
#include "PhysicalEClock.h"

namespace EepromZones {
enum class Result : uint8_t { Ok, Busy, Invalid, TransportFault, NeedsRecovery, PublishRejected, ReadOnly, AdmissionRejected };

// Provider fills complete blocks with immutable proposed values. Validation
// wraps both normal live saves and factory reset/recovery.
template<class Provider> struct CheckedProvider {
    Provider& source;
    bool operator()(uint8_t id,uint8_t* data,uint8_t n) {
        return source(id,data,n) && validBlock(id,data,n);
    }
};

template<class Device> class Session {
    bool& busy_;
    uint16_t profile_;
    Device& device_;
    using IO=ReadyByteIO<Device>;
    using Store=Storage<IO>;
public:
    Session(Device& device,bool& busy,uint16_t profile)
        :busy_(busy),profile_(profile),device_(device) {}

private:
    static Result readCheckedOwned(IO& io,Store& store,uint8_t id,uint8_t* data,uint32_t& alerts) {
        const uint8_t n=length(id);
        const bool ok=store.readCommittedBlock(id,data,n,alerts);
        if(!io.good())return Result::TransportFault;
        return ok && validBlock(id,data,n)?Result::Ok:Result::NeedsRecovery;
    }
    // Steps/mm and the configured maximum feed live in different blocks.
    // Check the persisted companion even when the live tool has an override.
    static Result checkToolClockOwned(IO& io,Store& store,uint8_t tool,bool changeSteps,float value) {
        const uint8_t id=changeSteps?uint8_t(Extruder0Motion+tool):uint8_t(ECalibration);
        const Field other=changeSteps?shifted(Field::F_E0_MAX_FEEDRATE,tool*SlotSize)
                                     :shifted(Field::F_E0_STEPS_PER_MM,tool*CalibrationStride);
        uint8_t data[MaxPayload];
        uint32_t alerts=AllAlerts;
        const auto read=readCheckedOwned(io,store,id,data,alerts);
        if(read!=Result::Ok)return read;
        BlockDecoder d(id,data,length(id));
        const float paired=d.f32(other);
        if(!d.good())return Result::NeedsRecovery;
        return PhysicalEClock::prepareInterval(changeSteps?paired:value,changeSteps?value:paired)
            ?Result::Ok:Result::AdmissionRejected;
    }

    template<class Provider> Result saveChecked(IO& io,Store& store,uint32_t mask,Provider& provider) {
        CheckedProvider<Provider> checked{provider};
        if(!mask || (mask & ~Active) || (mask & blockBit(BedSafety))) return Result::Invalid;
        uint8_t data[MaxPayload];
        for(uint8_t id=1;id<=Last;++id)
            if((mask&blockBit(id)) && !checked(id,data,length(id)))
                return io.good()?Result::Invalid:Result::TransportFault;
        const bool ok=store.commit(mask,checked);
        if(!io.good()) return Result::TransportFault;
        return ok?Result::Ok:Result::NeedsRecovery;
    }
public:
    Result checkToolClock(uint8_t tool,bool changeSteps,float value) {
        SessionGuard guard(busy_);
        if(!guard.entered())return Result::Busy;
        if(tool>=NUM_EXTRUDER)return Result::Invalid;
        IO io(device_);Store store(io,profile_);
        return checkToolClockOwned(io,store,tool,changeSteps,value);
    }

    template<class Provider> Result save(uint32_t mask,Provider& provider) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        IO io(device_);Store store(io,profile_);
        return saveChecked(io,store,mask,provider);
    }
    Result patch(const Patch* edits,uint8_t count) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        const uint32_t mask=patchMask(edits,count);
        if(!mask) return Result::Invalid;
        IO io(device_);Store store(io,profile_);
        PatchProvider<Store> proposed{store,edits,count};
        return saveChecked(io,store,mask,proposed);
    }
    // Read one checked block without recovery, unrelated payload reads or
    // write side effects. The application UART rate is independent of EEPROM.
    Result read(uint8_t id,uint8_t* data,uint8_t n,uint32_t& alerts) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        if(!id || id>Last || !data || n!=length(id)) return Result::Invalid;
        IO io(device_);Store store(io,profile_);
        return readCheckedOwned(io,store,id,data,alerts);
    }

private:
    // Guard is held by the caller, including throughout publication.
    template<class Consumer> Result patchAndPublishOwned(IO& io,Store& store,
        const Patch* edits,uint8_t count,Consumer& publish) {
        const uint32_t mask=patchMask(edits,count);
        if(!mask) return Result::Invalid;
        PatchProvider<Store> proposed{store,edits,count};
        const Result saved=saveChecked(io,store,mask,proposed);
        if(saved!=Result::Ok) return saved;
        uint8_t data[MaxPayload];
        for(uint8_t id=1;id<=Last;++id) {
            if(!(mask&blockBit(id))) continue;
            uint32_t alerts=AllAlerts;
            const uint8_t n=length(id);
            const auto read=readCheckedOwned(io,store,id,data,alerts);
            if(read!=Result::Ok)return read;
            if(!publish(id,data,n,alerts,edits,count)) return Result::PublishRejected;
        }
        return Result::Ok;
    }
public:
    // Only after verified durable commit invoke the field-specific owner.
    // The guard spans publication too. The caller must preflight live
    // admission before entering and recheck terminal faults in publish.
    // A publish rejection is not a rollback: caller must keep outputs
    // inhibited if required and report the durable/live discrepancy.
    template<class Consumer> Result patchAndPublish(const Patch* edits,uint8_t count,Consumer& publish) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        IO io(device_);Store store(io,profile_);
        return patchAndPublishOwned(io,store,edits,count,publish);
    }

    // Public host edit: exact whitelist and wire values, compare persisted
    // value before invalidating calibration, validate proposed full block,
    // ask the live owner to admit/revoke affected hardware BEFORE writing.
    // Only a changed writable field may enter the transaction.
    template<class Admission,class Consumer> Result hostEdit(int32_t pos,int32_t wire,
        int32_t value,float real,Admission& admit,Consumer& publish) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        Patch edits[2];HostAccess access=HostAccess::Unknown;
        if(!decodeHostEdit(pos,wire,value,real,edits[0],access)) return Result::Invalid;
        IO io(device_);Store store(io,profile_);
        const uint8_t id=blockOf(edits[0].pos),n=length(id);
        uint8_t data[MaxPayload];uint32_t alerts=AllAlerts;
        const auto read=readCheckedOwned(io,store,id,data,alerts);
        if(read!=Result::Ok)return read;
        const uint8_t offset=edits[0].pos-address(id)-PayloadOffset;
        bool different=false;
        uint32_t bits=edits[0].bits;
        for(uint8_t b=0;b<edits[0].width;++b) {
            const uint8_t v=uint8_t(bits);
            bits>>=8;
            different|=data[offset+b]!=v;
            data[offset+b]=v;
        }
        if(!different) return Result::Ok; // read-only host echo too
        if(access!=HostAccess::Writable) return Result::ReadOnly;
        uint8_t count=1;
        if(calibrationRevocation(edits[0],edits[1])) {
            // The PID identity occupies payload bytes 16..18 in every
            // fitted heater record. Bound the exact patch before touching data.
            constexpr uint8_t tag=16;
            static_assert(tag+sizeof(PidIdentityBytes)<=MaxPayload,"PID identity fits payload");
            if(edits[1].pos!=address(id)+PayloadOffset+tag ||
               edits[1].width!=sizeof(PidIdentityBytes) || n<tag+sizeof(PidIdentityBytes))
                return Result::Invalid;
            memset(data+tag,0,sizeof(PidIdentityBytes));
            ++count;
        }
        if(!patchMask(edits,count) || !validBlock(id,data,n)) return Result::Invalid;
        float proposedClockField=0;
        if(id==ECalibration || id==Extruder0Motion || id==Extruder1Motion) {
            const bool steps=id==ECalibration;
            const uint8_t tool=steps?(edits[0].pos-address(Field::F_E0_STEPS_PER_MM))/CalibrationStride
                                    :id-Extruder0Motion;
            if(tool>=NUM_EXTRUDER)return Result::Invalid;
            // M206 publishes only one calibration field, but any change
            // to tool motion republishes the entire stored motion block.
            const Field f=steps?shifted(Field::F_E0_STEPS_PER_MM,tool*CalibrationStride)
                               :shifted(Field::F_E0_MAX_FEEDRATE,tool*SlotSize);
            if(!steps || edits[0].pos==address(f)) {
                BlockDecoder d(id,data,n);
                proposedClockField=d.f32(f);
                if(!d.good())return Result::Invalid;
                const auto checked=checkToolClockOwned(io,store,tool,steps,proposedClockField);
                if(checked!=Result::Ok)return checked;
            }
        }
        if(!admit(id,alerts,edits,count,proposedClockField)) return Result::AdmissionRejected;
        return patchAndPublishOwned(io,store,edits,count,publish);
    }

    template<class Defaults> Result restore(Defaults& defaults,Inspection& state,bool fullReset=false) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        IO io(device_);Store store(io,profile_);
        CheckedProvider<Defaults> checked{defaults};
        state=store.inspect();
        if(!io.good()) return Result::TransportFault;
        const uint32_t invalid=semanticInvalid(store,state);
        if(!io.good()) return Result::TransportFault;
        const bool ok=fullReset?store.initialize(checked,AllAlerts):recover(store,checked,invalid);
        if(!io.good()) return Result::TransportFault;
        if(!ok) return Result::NeedsRecovery;
        state=store.inspect();
        const uint32_t finalInvalid=semanticInvalid(store,state);
        if(!io.good()) return Result::TransportFault;
        return state.headerValid && state.masterValid && state.clean && state.alertsValid
            && !state.invalid && !state.uncertain && !finalInvalid?Result::Ok:Result::NeedsRecovery;
    }

    // Consumer may stage live values only after full image inspection and
    // semantic preflight. It must not call a persistence entry recursively.
    template<class Consumer> Result load(Consumer& consumer,Inspection& state) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        IO io(device_);Store store(io,profile_);
        state=store.inspect();
        const uint32_t invalid=semanticInvalid(store,state);
        if(!io.good()) return Result::TransportFault;
        if(!state.headerValid || !state.masterValid || !state.clean || !state.alertsValid ||
           state.invalid || state.uncertain || invalid) return Result::NeedsRecovery;
        uint8_t data[MaxPayload];
        // A legacy image can pass both individual domain checks and
        // still overflow the physical E period. Reject it before the
        // first consumer can apply a driver setting. Never pass this
        // cross-block error to single-block factory recovery.
        const uint8_t size=length(ECalibration);
        if(!store.readBlock(ECalibration,data,size) || !io.good())
            return io.good()?Result::NeedsRecovery:Result::TransportFault;
        BlockDecoder calibration(ECalibration,data,size);
        for(uint8_t tool=0;tool<NUM_EXTRUDER;++tool) {
            const float steps=calibration.f32(shifted(Field::F_E0_STEPS_PER_MM,tool*CalibrationStride));
            if(!calibration.good())return Result::Invalid;
            const auto checked=checkToolClockOwned(io,store,tool,true,steps);
            if(checked!=Result::Ok)return checked;
        }
        for(uint8_t id=1;id<=Last;++id) {
            const uint8_t n=length(id);
            if(!store.readBlock(id,data,n) || !io.good()) return io.good()?Result::NeedsRecovery:Result::TransportFault;
            if(!validBlock(id,data,n) || !consumer(id,data,n,state.alerts)) return Result::Invalid;
        }
        return Result::Ok;
    }

    Result commission(uint8_t cutoff) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        IO io(device_);Store store(io,profile_);
        const auto state=store.inspect();
        const uint32_t invalid=semanticInvalid(store,state);
        if(!io.good())return Result::TransportFault;
        if(invalid)return Result::NeedsRecovery;
        const bool ok=commissionBed(store,cutoff);
        if(!io.good())return Result::TransportFault;
        return ok?Result::Ok:Result::Invalid;
    }

    Result acknowledge(uint32_t mask) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        IO io(device_);Store store(io,profile_);
        const auto state=store.inspect();
        const uint32_t invalid=semanticInvalid(store,state);
        if(!io.good())return Result::TransportFault;
        if(invalid)return Result::NeedsRecovery;
        const bool ok=acknowledgeOrdinary(store,mask);
        if(!io.good())return Result::TransportFault;
        return ok?Result::Ok:Result::Invalid;
    }
};
}
