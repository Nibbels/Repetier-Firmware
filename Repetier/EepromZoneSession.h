// Checked, non-reentrant settings transactions over an arbitrary backend.
// A caller owns hardware admission and publishing; this layer never applies
// a corrupt/partial payload and never touches old EEPROM addresses.
#ifndef RF_EEPROM_ZONE_SESSION_H
#define RF_EEPROM_ZONE_SESSION_H
#include "EepromZoneByteIO.h"
#include "EepromZoneRecovery.h"
#include "EepromZoneValidation.h"
#include "EepromZoneHostAccess.h"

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
    // Only the fixed geometry/tool dependencies can cross block
    // boundaries. Reuse this checked read in saves, admission and repair.
    __attribute__((noinline)) static Result validateStoredPartner(IO& io,Store& store,
        uint8_t id,uint8_t other,const uint8_t* data) {
        uint8_t counterpart[MaxPayload];
        const uint8_t n=length(other);
        if(!store.readBlock(other,counterpart,n) || !validBlock(other,counterpart,n) || !io.good())
            return io.good()?Result::NeedsRecovery:Result::TransportFault;
        return validGeometryPartner(id==Geometry?data:counterpart,
            id==Geometry?other:id,id==Geometry?counterpart:data)?Result::Ok:Result::Invalid;
    }
    __attribute__((noinline)) static Result validateStoredRelations(IO& io,Store& store,
        uint8_t id,const uint8_t* data,uint8_t proposed) {
        const uint8_t retained=geometryCounterparts(id)&~proposed;
        for(uint8_t other=Geometry;other<=Extruder1Motion;++other) {
            if(!(retained&blockBit(other))) continue;
            const auto result=validateStoredPartner(io,store,id,other,data);
            if(result!=Result::Ok) return result;
        }
        return Result::Ok;
    }

    template<class Provider> Result saveChecked(IO& io,Store& store,uint32_t mask,Provider& provider) {
        CheckedProvider<Provider> checked{provider};
        if(!mask || (mask & ~Active) || (mask & blockBit(BedSafety))) return Result::Invalid;
        uint8_t data[MaxPayload];
        const uint8_t proposed=uint8_t(mask)&GeometryGroup;
        for(uint8_t id=1;id<=Last;++id) {
            const uint32_t bit=blockBit(id);
            if(!(mask&bit)) continue;
            if(!checked(id,data,length(id)))
                return io.good()?Result::Invalid:Result::TransportFault;
            if(proposed&bit) {
                const auto result=validateStoredRelations(io,store,id,data,proposed);
                if(result!=Result::Ok) return result;
            }
        }
        // Check any jointly proposed pairs using the proposed payloads,
        // never the old member of a pair. Ordinary single-block saves
        // do not need an additional buffer in this frame.
        if((proposed&blockBit(Geometry)) && (proposed&GeometryPartners)) {
            uint8_t partner[MaxPayload];
            if(!checked(Geometry,data,length(Geometry)))
                return io.good()?Result::Invalid:Result::TransportFault;
            for(uint8_t id=Extruder0Motion;id<=Extruder1Motion;++id) {
                if(!(proposed&GeometryPartners&blockBit(id))) continue;
                if(!checked(id,partner,length(id)) || !validGeometryPartner(data,id,partner))
                    return io.good()?Result::Invalid:Result::TransportFault;
            }
        }
        const bool ok=store.commit(mask,checked);
        if(!io.good()) return Result::TransportFault;
        return ok?Result::Ok:Result::NeedsRecovery;
    }
public:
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
        const bool ok=store.readCommittedBlock(id,data,n,alerts);
        if(!io.good()) return Result::TransportFault;
        return ok && validBlock(id,data,n)?Result::Ok:Result::NeedsRecovery;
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
            if(!store.readCommittedBlock(id,data,n,alerts) || !validBlock(id,data,n) || !io.good())
                return io.good()?Result::NeedsRecovery:Result::TransportFault;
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
        if(!store.readCommittedBlock(id,data,n,alerts) || !validBlock(id,data,n) || !io.good())
            return io.good()?Result::NeedsRecovery:Result::TransportFault;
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
            ++count;
            const uint8_t tag=edits[1].pos-address(id)-PayloadOffset;
            for(uint8_t b=0;b<3;++b)data[tag+b]=0;
        }
        if(!patchMask(edits,count) || !validBlock(id,data,n)) return Result::Invalid;
        // The global commit state/directory were already verified by
        // readCommittedBlock above, under this same exclusive guard.
        if(blockBit(id)&GeometryGroup) {
            const auto result=validateStoredRelations(io,store,id,data,0);
            if(result!=Result::Ok) return result;
        }
        if(!admit(id,alerts,edits,count)) return Result::AdmissionRejected;
        return patchAndPublishOwned(io,store,edits,count,publish);
    }

    template<class Defaults> Result restore(Defaults& defaults,Inspection& state,bool fullReset=false) {
        SessionGuard guard(busy_);
        if(!guard.entered()) return Result::Busy;
        IO io(device_);Store store(io,profile_);
        CheckedProvider<Defaults> checked{defaults};
        state=store.inspect();
        if(!io.good()) return Result::TransportFault;
        uint8_t coupled;
        const uint32_t invalid=semanticInvalid(store,state,&coupled);
        if(!io.good()) return Result::TransportFault;
        auto plan=fullReset?RecoveryPlan{RecoveryKind::Reset,Active}:
            recoveryPlan(state,invalid,coupled);
        // Preflight default/retained combinations before writing. The
        // dependency graph is a star: a repaired partner may require
        // Geometry; if so, check every retained partner against default
        // Geometry. Only incompatible neighbors are added to the repair.
        if(plan.kind==RecoveryKind::Repair && (plan.mask&GeometryGroup)) {
            uint8_t data[MaxPayload];
            if(!(plan.mask&blockBit(Geometry))) {
                for(uint8_t id=Extruder0Motion;id<=Extruder1Motion;++id) {
                    if(!(plan.mask&GeometryPartners&blockBit(id))) continue;
                    if(!checked(id,data,length(id))) return Result::Invalid;
                    const auto result=validateStoredPartner(io,store,id,Geometry,data);
                    if(result==Result::TransportFault) return result;
                    if(result!=Result::Ok) {
                        plan.mask|=blockBit(Geometry);
                        break;
                    }
                }
            }
            if(plan.mask&blockBit(Geometry)) {
                if(!checked(Geometry,data,length(Geometry))) return Result::Invalid;
                for(uint8_t id=Extruder0Motion;id<=Extruder1Motion;++id) {
                    if(!(GeometryPartners&blockBit(id)) || (plan.mask&blockBit(id))) continue;
                    const auto result=validateStoredPartner(io,store,Geometry,id,data);
                    if(result==Result::TransportFault) return result;
                    if(result!=Result::Ok) plan.mask|=blockBit(id);
                }
            }
        }
        const bool ok=applyRecoveryPlan(store,checked,plan);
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
#endif
