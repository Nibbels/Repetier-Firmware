// Private implementation fragment; included only by BedMesh.cpp.
#pragma once

static void reportMeshWriteFailure() { printBedMeshMessage(PSTR("EEPROM write failed")); }

static bool meshIOReady() {
    // No dispatch, scan recursion or second persistence transaction.
    EEPROM::serviceMeshIO();
    return !Printer::blockAll && !Printer::printJob.emergencyLocked();
}

static bool meshEditAllowed() {
    if (!requireNoScan())
        return false;
    if (!Printer::blockAll && Printer::printJob.isIdle() && !Printer::pause.blocksCalibration()
        && !PrintLine::hasLines() && !PrintLine::directMoveActive()
        && !TemperatureController::autotuneActive())
        return true;
    printBedMeshMessage(PSTR("requires idle motion"));
    return false;
}

namespace {
struct ProfileIO {
    void (*progress)();
    bool finish(bool ok) {
        if (!ok || !meshIOReady()) return false;
        if (progress) progress();
        GCodeInput::keepAlive(Processing);
        return true;
    }
    bool read(uint16_t address, uint8_t* bytes, uint8_t count) {
        return meshIOReady() && finish(ExternalEeprom::readBlock(
            I2C_ADDRESS_EXTERNAL_EEPROM, address, bytes, count, meshIOReady));
    }
    bool writePage(uint16_t address, const uint8_t* bytes, uint8_t count) {
        return meshIOReady() && finish(ExternalEeprom::writePage(
            I2C_ADDRESS_EXTERNAL_EEPROM, address, bytes, count, meshIOReady));
    }
};
using ProfileStore = BedMeshProfile::Store<ProfileIO>;
using ProfileResult = BedMeshProfile::Result;
}

BedMeshProfile::Header WorkingBedMesh::currentHeader() const {
    return {slot_, lastIndex_[X_AXIS], lastIndex_[Y_AXIS], Printer::zOffset.persistentOffset()};
}

void WorkingBedMesh::abandonProfile() {
    // Never use a missing/corrupt calibration as a flat profile. The
    // selected slot remains available for an explicit new calibration.
    Printer::disableCMPnow(true);
    clearWorking();
    Printer::zOffset.setPersistentOffset({0, 0}, 0, Printer::stepsPerMm(Z_AXIS));
}

bool WorkingBedMesh::publishProfile(const BedMeshProfile::Verified& profile, int16_t sense) {
    int32_t reference;
    if (Printer::blockAll || Printer::printJob.emergencyLocked()
        || !referenceFits(profile.header.offset.referenceFine, reference)
        || !Printer::zOffset.setPersistentOffset(profile.header.offset, sense, Printer::stepsPerMm(Z_AXIS)))
        return false;
    referenceZSteps_ = int16_t(reference);
    payloadCrc_ = profile.payloadCrc;
    publishVerifiedGeometry(profile.header.slot);
    return true;
}

bool WorkingBedMesh::loadSector(unsigned int base, void (*progress)()) {
    ProfileIO io{progress};
    ProfileStore store(io);
    BedMeshProfile::Verified profile{};
    const uint8_t slot = uint8_t((base - BedMeshProfile::firstAddress) / BedMeshProfile::sectorSize);
    const auto status = readVerifiedProfile(store, slot, profile);
    if (status == ProfileResult::Ok && publishProfile(profile, 0))
        return true;
    abandonProfile();
    if (status == ProfileResult::TransportFault)
        EEPROM::meshTransferFault();
    else
        printBedMeshMessage(PSTR("profile unavailable; select Off or scan"));
    return false;
}

bool WorkingBedMesh::saveSector(unsigned int base) {
    if (!slot_ || !normalized()) return false;
    const uint8_t target = uint8_t((base - BedMeshProfile::firstAddress) / BedMeshProfile::sectorSize);
    BedMeshProfile::Header header{target, lastIndex_[X_AXIS], lastIndex_[Y_AXIS], {0, 0}};
    const float scale = Printer::stepsPerMm(Z_AXIS);
    if (!BedMeshProfile::stepsToFine(referenceZSteps_, scale, header.offset.referenceFine)
        || !Printer::zOffset.canSetPersistentOffset(header.offset, 0, scale))
        return false;
    ProfileIO io{nullptr};
    ProfileStore store(io);
    BedMeshProfile::Verified saved{};
    // HBS is a new absolute measurement. It resets the manual offset.
    return store.save(header, *this, saved) && store.select(target) && publishProfile(saved, 0);
}

bool WorkingBedMesh::saveScannedGrid() {
    if (slot_ && saveSector(activeAddress()))
        return true;
    // The failed save may have invalidated the old image or selector.
    // Re-read the actual durable selection, never publish the scratch grid.
    restoreAtStartup(nullptr);
    reportMeshWriteFailure();
    return false;
}

bool WorkingBedMesh::saveProfileOffset(const BedMeshProfile::Offset& offset, int16_t sense) {
    if (!profileReady()) return false;
    int32_t reference;
    const float scale = Printer::stepsPerMm(Z_AXIS);
    if (!referenceFits(offset.referenceFine, reference)
        || !Printer::zOffset.canSetPersistentOffset(offset, sense, scale))
        return false;
    const BedMeshProfile::Verified before{currentHeader(), payloadCrc_};
    BedMeshProfile::Verified saved{};
    ProfileIO io{nullptr};
    ProfileStore store(io);
    // Keep the old live target while the header is being programmed.
    // Restricted service can still run heaters, M112, CMP and DMS.
    if (!store.saveOffset(before, offset, saved) || !publishProfile(saved, sense)) {
        EEPROM::meshTransferFault();
        abandonProfile();
        return false;
    }
    return true;
}

bool WorkingBedMesh::setManualOffset(int32_t micrometers) {
    if (!requireNoScan() || Printer::blockAll || Printer::printJob.emergencyLocked())
        return false;
    auto offset = Printer::zOffset.persistentOffset();
    offset.manualMicrometers = micrometers;
    if (profileReady())
        return saveProfileOffset(offset, Printer::zOffset.senseMicrometers());
    // An explicitly selected flat slot can be recommissioned by a deliberate
    // new manual value. A missing measured profile cannot be made valid here.
    if (slot_ || !meshEditAllowed()) return false;
    offset.referenceFine = 0;
    const float scale = Printer::stepsPerMm(Z_AXIS);
    if (!Printer::zOffset.canSetPersistentOffset(offset, 0, scale)) return false;
    ProfileIO io{nullptr};
    ProfileStore store(io);
    BedMeshProfile::Verified saved{};
    if (!store.save({0, 0, 0, offset}, *this, saved)
        || !store.select(0) || !publishProfile(saved, 0)) {
        EEPROM::meshTransferFault();
        abandonProfile();
        return false;
    }
    Printer::enableCMPnow();
    return true;
}

bool WorkingBedMesh::adjustManualOffset(int16_t deltaMicrometers) {
    if (!requireNoScan() || !profileReady() || Printer::blockAll || Printer::printJob.emergencyLocked())
        return false;
    BedMeshProfile::Offset next;
    int16_t sense;
    Printer::zOffset.prepareBedButton(deltaMicrometers, ZOffset::maxManualMicrometers, next, sense);
    return saveProfileOffset(next, sense);
}

bool WorkingBedMesh::foldManualOffset(uint8_t target) {
    if (!meshEditAllowed() || !available() || !target || target > BedMesh::maxSlots)
        return false;
    auto next = Printer::zOffset.persistentOffset();
    if (target == slot_ && !next.manualMicrometers) return true;
    if (!next.normalize()) return false;
    int32_t reference;
    const float scale = Printer::stepsPerMm(Z_AXIS);
    const long maximumHeight = long(scale * scanStartLiftMm()) + ::Calibration::fastApproachStepsAt(scale);
    const int16_t sense = Printer::zOffset.senseMicrometers();
    if (!referenceFits(next.referenceFine, reference) || reference > maximumHeight
        || !Printer::zOffset.canSetPersistentOffset(next, sense, scale))
        return false;
    Printer::disableCMPnow(true);
    if (!meshIOReady()) return false;
    bool ok;
    if (target == slot_) {
        ok = saveProfileOffset(next, sense);
    } else {
        auto header = currentHeader();
        header.slot = target;
        header.offset = next;
        ProfileIO io{nullptr};
        ProfileStore store(io);
        BedMeshProfile::Verified saved{};
        // A copy never mutates the source slot. Selector is last.
        ok = store.save(header, *this, saved) && store.select(target) && publishProfile(saved, sense);
        if (!ok) {
            EEPROM::meshTransferFault();
            abandonProfile();
        }
    }
    if (ok) Printer::enableCMPnow();
    return ok;
}

BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(long measuredReference, uint8_t learningPercent, long maximumHeight) {
    BedMesh::ZOffsetResult result{};
    if (!available() || learningPercent > 100) {
        result.overflow = true;
        return result;
    }
    // Zero learning really is a no-op, including visible offset and wear.
    if (!learningPercent) return result;
    const float scale = Printer::stepsPerMm(Z_AXIS);
    auto next = Printer::zOffset.persistentOffset();
    int32_t oldStatic, measuredFine, reference;
    if (!next.effectiveSteps(0, scale, oldStatic)
        || !BedMeshProfile::stepsToFine(measuredReference, scale, measuredFine)
        || !next.learn(measuredFine, learningPercent)
        || !referenceFits(next.referenceFine, reference)) {
        result.overflow = true;
        return result;
    }
    result.aboveZero = reference > 0;
    result.tooHigh = reference > maximumHeight;
    if (!result.tooHigh) {
        result.deltaSteps = reference - oldStatic;
        result.writeFailed = !saveProfileOffset(next, 0);
    }
    return result;
}

bool WorkingBedMesh::selectSlot(char slot) {
    if (slot < 0 || slot > BedMesh::maxSlots || !meshEditAllowed())
        return false;
    if (slot_ == slot && profileReady()) return true;
    Printer::disableCMPnow(true);
    if (!meshIOReady()) return false;
    ProfileIO io{nullptr};
    ProfileStore store(io);
    BedMeshProfile::Verified profile{};
    auto status = readVerifiedProfile(store, uint8_t(slot), profile);
    // Explicit Off selection initializes an empty flat profile; corruption
    // is not silently reset. A deliberate M3006 can recommission it.
    if (!slot && status == ProfileResult::Empty) {
        if (store.save({0, 0, 0, {0, 0}}, *this, profile))
            status = ProfileResult::Ok;
        else
            status = ProfileResult::TransportFault;
    }
    if (status == ProfileResult::TransportFault || !store.select(uint8_t(slot))) {
        EEPROM::meshTransferFault();
        abandonProfile();
        return false;
    }
    slot_ = uint8_t(slot);
    if (status != ProfileResult::Ok || !publishProfile(profile, 0)) {
        abandonProfile();
        printBedMeshMessage(PSTR("profile unavailable; select Off or scan"));
    } else {
        Printer::enableCMPnow();
    }
    return true; // an empty measured slot can receive a new HBS
}

bool WorkingBedMesh::reload(void (*progress)()) {
    Printer::disableCMPnow(true);
    ProfileIO io{progress};
    ProfileStore store(io);
    uint8_t selected;
    const auto status = store.readSelector(selected);
    if (status == ProfileResult::Ok && selected == slot_)
        return loadSector(activeAddress(), progress);
    abandonProfile();
    if (status == ProfileResult::TransportFault)
        EEPROM::meshTransferFault();
    return false;
}

void WorkingBedMesh::prepareForUse(void (*progress)()) {
    static_assert(2UL * (COMPENSATION_MESH_MAX_X * COMPENSATION_MESH_MAX_Y - 1)
                  <= BedMeshProfile::payloadCapacity, "Mesh exceeds profile sector");
    reload(progress);
}

void WorkingBedMesh::restoreAtStartup(void (*progress)()) {
    abandonProfile();
    if (Printer::blockAll || Printer::printJob.emergencyLocked()) return;
    ProfileIO io{progress};
    ProfileStore store(io);
    uint8_t selected;
    const auto status = store.readSelector(selected);
    if (status == ProfileResult::Ok) {
        slot_ = selected;
        loadSector(activeAddress(), progress);
    } else {
        // Never reinterpret a format-9 padded grid as measured geometry.
        // Leave the entire old EEPROM region untouched; require a scan or
        // explicit Off selection before admitting host print motion.
        slot_ = 1;
        if (status == ProfileResult::TransportFault)
            EEPROM::meshTransferFault();
        else
            printBedMeshMessage(PSTR("select Off or scan new mesh"));
    }
}

bool WorkingBedMesh::invalidateStoredMarkers(void (*progress)()) {
    ProfileIO io{progress};
    ProfileStore store(io);
    // The internal geometry recovery alert remains durable until all
    // format-10 profiles, including flat, have been revoked.
    for (uint8_t slot = 0; slot <= BedMesh::maxSlots; ++slot)
        if (!store.invalidate(slot)) return false;
    return true;
}

bool WorkingBedMesh::invalidateAllStored(void (*progress)()) {
    abandonProfile();
    return invalidateStoredMarkers(progress);
}
