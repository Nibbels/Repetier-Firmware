// Private implementation fragment; included only by BedMesh.cpp.
#ifndef BED_MESH_STORAGE_H
#define BED_MESH_STORAGE_H

static inline void reportMeshWriteFailure() {
    printBedMeshMessage(PSTR("EEPROM write failed"));
}

static __attribute__((noinline)) bool writeVerifiedMeshWord(unsigned int address, unsigned short value) {
    const uint8_t device = I2C_ADDRESS_EXTERNAL_EEPROM;
    unsigned short stored;
    return ExternalEeprom::writeWord(device, address, value)
        && ExternalEeprom::readWord(device, address, stored) && stored == value;
}

bool WorkingBedMesh::writeSector(unsigned int address, bool clear) {
    const uint8_t eeprom = I2C_ADDRESS_EXTERNAL_EEPROM;
    const unsigned int formatAddress = address + EEPROM_OFFSET_SECTOR_FORMAT;
    const unsigned short format = clear ? 0 : EEPROM_FORMAT;
    const uint8_t lastX = clear ? COMPENSATION_MESH_MAX_X - 1 : lastIndex_[X_AXIS];
    const uint8_t lastY = clear ? COMPENSATION_MESH_MAX_Y - 1 : lastIndex_[Y_AXIS];
    const unsigned short microsteps = clear ? 0 : drv8711ModeValue_2_MicroSteps(Drv8711::microstepMode(Z_AXIS));

    // Invalidate the sector before replacing any payload. A reset mid-save
    // must leave this sector unavailable to the loader.
    if (!writeVerifiedMeshWord(formatAddress, 0)
        || !ExternalEeprom::writeWord(eeprom, EEPROM_OFFSET_HEADER_FORMAT, EEPROM_FORMAT)
        || !ExternalEeprom::writeWord(eeprom, address + EEPROM_OFFSET_DIMENSION_X, clear ? 0 : lastX)
        || !ExternalEeprom::writeWord(eeprom, address + EEPROM_OFFSET_DIMENSION_Y, clear ? 0 : lastY)
        || !ExternalEeprom::writeWord(eeprom, address + EEPROM_OFFSET_MICRO_STEPS, microsteps)) {
        return false;
    }

    unsigned int offset = address + EEPROM_OFFSET_MESH_START;
    for (uint8_t x = 0; x <= lastX; ++x) {
        for (uint8_t y = 0; y <= lastY; ++y) {
            if (!ExternalEeprom::writeWord(eeprom, offset, clear ? 0 : cells_[x][y]))
                return false;
            offset += 2;
        }
        GCodeInput::keepAlive(Processing);
    }

    // A read after the marker write also waits for the last EEPROM write cycle.
    if (!clear)
        return writeVerifiedMeshWord(formatAddress, format);
    unsigned short storedFormat;
    return ExternalEeprom::readWord(eeprom, formatAddress, storedFormat) && storedFormat == format;
}

// Invalidate every eligible sector, not just the global header. A later
// successful scan rewrites the global header and must not resurrect old
// geometry. This only touches format words in the mesh EEPROM (0x50).
bool WorkingBedMesh::invalidateStoredMarkers(void (*progress)()) {
    for(uint8_t slot=1;slot<=EEPROM_MAX_HEAT_BED_SECTORS;++slot) {
        const unsigned int pos=slotAddress(slot)+EEPROM_OFFSET_SECTOR_FORMAT;
        unsigned short marker;
        if(!ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,pos,marker))return false;
        if(marker==EEPROM_FORMAT && !writeVerifiedMeshWord(pos,0))return false;
        if(progress)progress();
    }
    return true;
}

bool WorkingBedMesh::saveSector(unsigned int address) {
    if (!address || cells_[0][0] != EEPROM_FORMAT
        || lastIndex_[X_AXIS] < 2 || lastIndex_[X_AXIS] >= COMPENSATION_MESH_MAX_X
        || lastIndex_[Y_AXIS] < 2 || lastIndex_[Y_AXIS] >= COMPENSATION_MESH_MAX_Y) {
        printBedMeshMessage(PSTR("invalid, save refused"));
        return false;
    }
    const bool savesActiveSlot = address == activeAddress();
    if (!savesActiveSlot && Printer::zOffset.meshTransferPending())
        return false;
    if (!writeSector(address, false)) {
        reportMeshWriteFailure();
        return false;
    }

    updateExtents();
    if (savesActiveSlot) {
        if (Printer::zOffset.meshTransferPending()) {
            if (!EEPROM::storeManualZOffset(true))
                return false;
            Printer::zOffset.finishMeshTransfer();
        }
        dirty_ = 0;
    }
    return true;
}

bool WorkingBedMesh::saveSlot(uint8_t slot) {
    return requireNoScan() && saveSector(slotAddress(slot));
}

bool WorkingBedMesh::saveScannedGrid() {
    dirty_ = 1;
    return saveSector(activeAddress());
}

bool WorkingBedMesh::writeSlotSelection(char newActiveHeatBed) {
    if (newActiveHeatBed < 1 || newActiveHeatBed > EEPROM_MAX_HEAT_BED_SECTORS) {
        return false;
    }

    const uint8_t device = I2C_ADDRESS_EXTERNAL_EEPROM;
    const unsigned int address = EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MESH;
    unsigned short stored;
    if (ExternalEeprom::readWord(device, address, stored) && stored == static_cast<unsigned short>(newActiveHeatBed))
        return true;
    if (writeVerifiedMeshWord(address, static_cast<unsigned short>(newActiveHeatBed)))
        return true;
    reportMeshWriteFailure();
    return false;
}

bool WorkingBedMesh::readSlotSelection() {
    const unsigned short slot = ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MESH);

    if (slot < 1 || slot > EEPROM_MAX_HEAT_BED_SECTORS) {
        reportBedMeshSlot(slot);
        writeSlotSelection(activeSlot());

        return false;
    }

    activeSlotIndex_ = slot - 1;
    return true;
}

static __attribute__((noinline)) bool readMeshMetadata(unsigned int address, unsigned short& value,
                                                          uint16_t minimum, uint16_t maximum,
                                                          const char* field) {
    if (!ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, address, value))
        return false;
    if (value >= minimum && value <= maximum)
        return true;
    reportBedMeshField(field, value, minimum, maximum);
    return false;
}

char WorkingBedMesh::loadSector(unsigned int uAddress, void (*progress)()) {
    if (uAddress == 0) {
        printBedMeshMessage(PSTR("storage address missing"));
        return -1;
    }

    unsigned short uTemp;
    unsigned short uDimensionX;
    unsigned short uDimensionY;
    unsigned short uMicroSteps;

    Printer::disableCMPnow(true); // vorher, nicht nachher ausschalten, sonst arbeitet unter Umständen die alte mesh.
    discardMeshOffsetTransfer();
    // The payload is read into the working buffer. Publish the format marker
    // and dimensions only after the whole sector has been accepted.
    cells_[0][0] = 0;

    if (!readMeshMetadata(EEPROM_OFFSET_HEADER_FORMAT, uTemp, EEPROM_FORMAT, EEPROM_FORMAT,
                            PSTR("header format "))
        || !readMeshMetadata(uAddress + EEPROM_OFFSET_SECTOR_FORMAT, uTemp, EEPROM_FORMAT, EEPROM_FORMAT,
                               PSTR("slot format "))
        || !readMeshMetadata(uAddress + EEPROM_OFFSET_DIMENSION_X, uDimensionX, 2, COMPENSATION_MESH_MAX_X - 1,
                               meshSizeLabel(X_AXIS))
        || !readMeshMetadata(uAddress + EEPROM_OFFSET_DIMENSION_Y, uDimensionY, 2, COMPENSATION_MESH_MAX_Y - 1,
                               meshSizeLabel(Y_AXIS))) {
        return -1;
    }

    // check the stored microsteps
    if (!ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, uAddress + EEPROM_OFFSET_MICRO_STEPS, uMicroSteps))
        return -1;
    if (!uMicroSteps || uMicroSteps > 256 || (uMicroSteps & (uMicroSteps - 1))) {
        Com::printF(bedMeshPrefix());
        Com::printFLN(PSTR("has invalid Z microsteps "), uint32_t(uMicroSteps));
        return -1;
    }

    const unsigned short currentMicrosteps = drv8711ModeValue_2_MicroSteps(Drv8711::microstepMode(Z_AXIS));
    float fMicroStepCorrection = 1.0f;
    if (uMicroSteps != currentMicrosteps) {
        fMicroStepCorrection = float(currentMicrosteps) / uMicroSteps;
        Com::printF(bedMeshPrefix());
        Com::printF(PSTR("Z microstep scale "), fMicroStepCorrection);
        Com::printF(PSTR(" (stored="), (int)uMicroSteps);
        Com::printF(PSTR(", current="), int(currentMicrosteps));
        Com::printFLN(PSTR(")"));
    }

    // read out the actual compensation values
    unsigned int uOffset = uAddress + EEPROM_OFFSET_MESH_START;
    for (uint8_t x = 0; x <= uDimensionX; ++x) {
        for (uint8_t y = 0; y <= uDimensionY; ++y) {
            if (!ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, uOffset, uTemp)) {
                printBedMeshMessage(PSTR("EEPROM read failed"));
                return -1;
            }
            const int16_t value = static_cast<int16_t>(uTemp);
            if (x == 0 && y == 0) {
                if (value != EEPROM_FORMAT) {
                    reportBedMeshField(PSTR("data format "), value, EEPROM_FORMAT, EEPROM_FORMAT);
                    return -1;
                }
            } else if (x == 0 || y == 0) {
                // we must not modify our header row/column
                cells_[x][y] = value;
            } else {
                // we may have to update all z-compensation values
                long transformedMeshElement = long((float)value * fMicroStepCorrection);
                if (transformedMeshElement > 32767 || transformedMeshElement < -32768) {
                    printBedMeshMessage(PSTR("depth overflows after microstep scaling"));
                    return -1;
                }
                cells_[x][y] = short(transformedMeshElement);
            }
            uOffset += 2;
            if (progress)
                progress(); // completed EEPROM word; no TWI transaction is active
        }
        GCodeInput::keepAlive(Processing);
    }

    if (!validCoordinates(uDimensionX, uDimensionY)) {
        reportInvalidMeshCoordinates();
        return -1;
    }
    lastIndex_[X_AXIS] = uDimensionX;
    lastIndex_[Y_AXIS] = uDimensionY;
    updateExtents();
    cells_[0][0] = EEPROM_FORMAT;
    dirty_ = 0; // The loaded mesh matches the stored sector.

    return 0;
}

bool WorkingBedMesh::clearSlot(uint8_t slot) {
    // The caller has selected this sector. Invalidate the RAM copy even if the
    // sector could only be partially cleared.
    clearWorking();
    if (!writeSector(slotAddress(slot), true)) {
        reportMeshWriteFailure();
        return false;
    }
    return true;
}

bool WorkingBedMesh::selectSlot(char newActiveHeatBed) {
    if (!requireNoScan())
        return false;
    if (!writeSlotSelection(newActiveHeatBed)) {
        // do not allow not-supported z-compensation mesh
        return false;
    }

    activeSlotIndex_ = newActiveHeatBed - 1;

    if (!reload()) {
        // there is no valid z-compensation mesh available
        clearWorking();
    }
    return true;
}

void WorkingBedMesh::prepareForUse(void (*progress)()) {
    if (COMPENSATION_MESH_SIZE > EEPROM_SECTOR_SIZE) {
        printBedMeshMessage(PSTR("too large for EEPROM slot"));
        // TODO: show a message at the display in this case
        return;
    }

    // restore the default scan parameters
    restoreDefaultScanParameters();

    // restore the last known compensation mesh
    // this operation must be performed after restoring of the default scan parameters because the values from the EEPROM can overwrite some scan parameters
    if (!reload(progress)) {
        // there is no valid compensation mesh available
        clearWorking();
        printBedMeshMessage(PSTR("unavailable"));
    }

}

bool WorkingBedMesh::reload(void (*progress)()) {
    return loadSector(activeAddress(), progress) == 0;
}

void WorkingBedMesh::restoreAtStartup(void (*progress)()) {
    readSlotSelection();
    if (!available())
        prepareForUse(progress);
}

bool WorkingBedMesh::invalidateAllStored(void (*progress)()) {
    Printer::disableCMPnow(true);
    clearWorking();
    return invalidateStoredMarkers(progress);
}

uint8_t WorkingBedMesh::storedMaxIndex(uint8_t axis) const {
    const unsigned int dimension = axis == X_AXIS ? EEPROM_OFFSET_DIMENSION_X : EEPROM_OFFSET_DIMENSION_Y;
    return (uint8_t)ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, activeAddress() + dimension);
}

#endif // BED_MESH_STORAGE_H
