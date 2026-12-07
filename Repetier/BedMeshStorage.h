// Private implementation fragment; included only by BedMesh.cpp.
#pragma once

static void reportMeshWriteFailure() { printBedMeshMessage(PSTR("EEPROM write failed")); }

static bool meshIOReady() {
    // Service heaters between mesh operations without dispatching G-code,
    // UI, scans, or a second persistence transaction.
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

static bool readMeshWord(unsigned int address, unsigned short& value) {
    return meshIOReady() && ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, address, value);
}
static __attribute__((noinline)) bool writeVerifiedMeshWord(unsigned int address, unsigned short value) {
    unsigned short stored;
    return meshIOReady() && ExternalEeprom::writeWord(I2C_ADDRESS_EXTERNAL_EEPROM, address, value)
        && readMeshWord(address, stored) && stored == value;
}

// Address zero selects the staging image in the unused part of sector zero.
// Its metadata must never overwrite the global format, legacy word or selector.
static unsigned int meshFormatAddress(unsigned int base) { return base ? base : 10; }
static unsigned int meshDimensionAddress(unsigned int base) { return base ? base + BedMesh::Storage::dimensionXOffset : 6; }
static constexpr unsigned int foldIntentAddress = 12, foldTargetAddress = 14;
static constexpr unsigned short foldIntent = 0xa95e;

static bool readMeshMetadata(unsigned int base, unsigned short& x, unsigned short& y) {
    unsigned short word;
    if (!readMeshWord(BedMesh::Storage::globalFormatAddress, word) || word != BedMesh::Storage::formatVersion
        || !readMeshWord(meshFormatAddress(base), word) || word != BedMesh::Storage::formatVersion
        || !readMeshWord(meshDimensionAddress(base), x) || x < 2 || x >= COMPENSATION_MESH_MAX_X
        || !readMeshWord(meshDimensionAddress(base) + 2, y) || y < 2 || y >= COMPENSATION_MESH_MAX_Y)
        return false;
    return true;
}

static bool readFoldTarget(uint8_t& target) {
    unsigned short marker, slot, x, y;
    target=0;
    if (!readMeshWord(foldIntentAddress, marker))
        return false;
    if (marker != foldIntent)
        return true;
    // The fixed marker is written after verifying the separate target and
    // complete image. An interrupted marker byte cannot alias a different slot.
    if (!readMeshWord(foldTargetAddress, slot) || !slot || slot > BedMesh::maxSlots
        || !readMeshMetadata(0, x, y) || !readMeshWord(BedMesh::Storage::payloadOffset, marker) || marker != BedMesh::Storage::formatVersion)
        return false;
    target=uint8_t(slot);
    return true;
}

bool BedMesh::readFoldIntent(bool& pending) {
    uint8_t target;
    const bool ok=readFoldTarget(target);
    pending=target!=0;
    return ok;
}

bool WorkingBedMesh::saveSector(unsigned int base) {
    if (!available() || lastIndex_[X_AXIS] < 2 || lastIndex_[X_AXIS] >= COMPENSATION_MESH_MAX_X
        || lastIndex_[Y_AXIS] < 2 || lastIndex_[Y_AXIS] >= COMPENSATION_MESH_MAX_Y)
        return false;
    const unsigned int format = meshFormatAddress(base);
    if (!writeVerifiedMeshWord(format, 0)
        || !writeVerifiedMeshWord(BedMesh::Storage::globalFormatAddress, BedMesh::Storage::formatVersion)
        || !writeVerifiedMeshWord(meshDimensionAddress(base), lastIndex_[X_AXIS])
        || !writeVerifiedMeshWord(meshDimensionAddress(base) + 2, lastIndex_[Y_AXIS]))
        return false;
    unsigned int pos = base + BedMesh::Storage::payloadOffset;
    for (uint8_t x = 0; x <= lastIndex_[X_AXIS]; ++x) {
        for (uint8_t y = 0; y <= lastIndex_[Y_AXIS]; ++y, pos += 2) {
            if (!writeVerifiedMeshWord(pos, cells_[x][y]))
                return false;
        }
        GCodeInput::keepAlive(Processing);
    }
    return writeVerifiedMeshWord(format, BedMesh::Storage::formatVersion);
}

bool WorkingBedMesh::loadSector(unsigned int base, void (*progress)()) {
    cells_[0][0] = 0;
    unsigned short lastX, lastY;
    if (!readMeshMetadata(base, lastX, lastY))
        return false;
    unsigned int pos = base + BedMesh::Storage::payloadOffset;
    for (uint8_t x = 0; x <= lastX; ++x) {
        for (uint8_t y = 0; y <= lastY; ++y, pos += 2) {
            unsigned short word;
            if (!readMeshWord(pos, word))
                return false;
            if (x == 0 && y == 0) {
                if (word != BedMesh::Storage::formatVersion)
                    return false;
            } else {
                cells_[x][y] = int16_t(word);
            }
            if (progress)
                progress();
        }
        GCodeInput::keepAlive(Processing);
    }
    if (!validCoordinates(lastX, lastY)) {
        reportInvalidMeshCoordinates();
        return false;
    }
    lastIndex_[X_AXIS] = lastX;
    lastIndex_[Y_AXIS] = lastY;
    updateExtents();
    cells_[0][0] = BedMesh::Storage::formatVersion;
    return true;
}

bool WorkingBedMesh::saveScannedGrid() {
    if (slot_ && saveSector(activeAddress()))
        return true;
    reload(); // Never expose an uncommitted candidate after a failed automatic save.
    reportMeshWriteFailure();
    return false;
}

bool WorkingBedMesh::writeSlotSelection(uint8_t selector) {
    unsigned short stored;
    return (readMeshWord(BedMesh::Storage::activeSlotAddress, stored) && stored == selector)
        || writeVerifiedMeshWord(BedMesh::Storage::activeSlotAddress, selector);
}

bool WorkingBedMesh::finishFold(uint8_t target) {
    if (!saveSector(slotAddress(target)) || !meshIOReady() || !EEPROM::clearManualZOffset()
        || !writeSlotSelection(target) || !writeVerifiedMeshWord(foldIntentAddress, 0))
        return false;
    slot_ = target;
    Printer::zOffset.setManualMicrometers(0, Printer::stepsPerMm(Z_AXIS));
    return true;
}

bool WorkingBedMesh::foldManualOffset(uint8_t target) {
    if (!meshEditAllowed() || !slot_ || !target || target > BedMesh::maxSlots || !available())
        return false;
    const float stepsPerMm = Printer::stepsPerMm(Z_AXIS);
    const long delta = Printer::zOffset.manualSteps(stepsPerMm);
    const long maximumHeight = long(stepsPerMm * scanStartLiftMm()) + ::Calibration::fastApproachStepsAt(stepsPerMm);
    if (!shiftFits(delta) || long(highestZSteps_) + delta > maximumHeight)
        return false;
    if (target == slot_ && !Printer::zOffset.manualMicrometers())
        return true;

    Printer::disableCMPnow(true);
    if (!meshIOReady())
        return false;
    shiftDepths(delta);
    if (!saveSector(0) || !writeVerifiedMeshWord(foldTargetAddress, target)) {
        shiftDepths(-delta);
        Printer::enableCMPnow();
        return false;
    }
    // Until the fixed intent is published, the previous selection and image
    // are intact. The intent remains valid through every destination, settings
    // and selector byte, so resetting never applies a delta twice.
    if (!writeVerifiedMeshWord(foldIntentAddress, foldIntent) || !finishFold(target)) {
        clearWorking();
        slot_ = 0;
        EEPROM::meshTransferFault();
        return false;
    }
    Printer::enableCMPnow();
    return true;
}

bool WorkingBedMesh::selectSlot(char slot) {
    if (slot < 0 || slot > BedMesh::maxSlots || !meshEditAllowed())
        return false;
    if (slot_ == slot)
        return true;
    Printer::disableCMPnow(true);
    if (!meshIOReady() || !writeSlotSelection(slot)) {
        // A verification read can fail after the selector was written.
        clearWorking();
        slot_ = 0;
        return false;
    }
    slot_ = slot;
    reload(); // A selected empty slot can receive a new HBS.
    Printer::enableCMPnow();
    return true;
}

bool WorkingBedMesh::reload(void (*progress)()) {
    Printer::disableCMPnow(true);
    if (slot_ && loadSector(activeAddress(), progress))
        return true;
    clearWorking();
    return false;
}

void WorkingBedMesh::prepareForUse(void (*progress)()) {
    static_assert(sizeof(cells_) + BedMesh::Storage::payloadOffset <= BedMesh::Storage::sectorSize, "Mesh exceeds EEPROM sector");
    reload(progress);
}

void WorkingBedMesh::restoreAtStartup(void (*progress)()) {
    slot_ = 0;
    clearWorking();
    uint8_t target;
    if (!readFoldTarget(target)) {
        EEPROM::meshTransferFault();
        return;
    }
    if (target) {
        if (!loadSector(0, progress) || !finishFold(target)) {
            clearWorking();
            EEPROM::meshTransferFault();
        }
        return;
    }
    unsigned short selector;
    if (!readMeshWord(BedMesh::Storage::activeSlotAddress, selector)) {
        EEPROM::meshTransferFault();
        return;
    }
    if (selector <= BedMesh::maxSlots)
        slot_ = selector;
    else if (selector == 0xffff) // first startup on a blank device
        slot_ = 1;
    prepareForUse(progress);
}

// The internal geometry-reset alert stays durable until all eligible markers
// and any staged fold have been invalidated. A later scan cannot revive them.
bool WorkingBedMesh::invalidateStoredMarkers(void (*progress)()) {
    // The internal geometry alert remains durable during this invalidation.
    // Cancel a fold before clearing its stage so a reset can resume the purge.
    unsigned short marker;
    if (!readMeshWord(foldIntentAddress, marker) || (marker == foldIntent && !writeVerifiedMeshWord(foldIntentAddress, 0)))
        return false;
    for (uint8_t slot = 0; slot <= BedMesh::maxSlots; ++slot) {
        const unsigned int pos = meshFormatAddress(slotAddress(slot));
        unsigned short marker;
        if (!readMeshWord(pos, marker) || (marker == BedMesh::Storage::formatVersion && !writeVerifiedMeshWord(pos, 0)))
            return false;
        if (progress)
            progress();
    }
    return true;
}

bool WorkingBedMesh::invalidateAllStored(void (*progress)()) {
    Printer::disableCMPnow(true);
    clearWorking();
    return invalidateStoredMarkers(progress);
}

