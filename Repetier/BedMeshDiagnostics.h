// Private implementation fragment; included only by BedMesh.cpp.
#ifndef BED_MESH_DIAGNOSTICS_H
#define BED_MESH_DIAGNOSTICS_H

bool WorkingBedMesh::reportSlot(uint8_t slot, bool millimeters) const {
    return slot && slot <= EEPROM_MAX_HEAT_BED_SECTORS && printGrid(slot, millimeters, slot != slot_ || !available());
}

bool WorkingBedMesh::printGrid(uint8_t slot, bool millimeters, bool stored) const {
    const unsigned int base = slotAddress(slot);
    unsigned short lastX = lastIndex_[X_AXIS], lastY = lastIndex_[Y_AXIS];
    if (stored && !readMeshMetadata(base, lastX, lastY))
        return false;
    Com::printFLN(PSTR("front left ... front right"));
    Com::printFLN(PSTR("...        ...         ..."));
    Com::printFLN(PSTR("back left  ...  back right"));

    int16_t top = INT16_MIN, bottom = INT16_MAX;
    for (uint8_t y = 0; y <= lastY; ++y) {
        for (uint8_t x = 0; x <= lastX; ++x) {
            int16_t value;
            if (stored) {
                unsigned short word;
                const unsigned int index = uint16_t(x) * (lastY + 1) + y;
                if (!readMeshWord(base + EEPROM_OFFSET_MESH_START + 2 * index, word)
                    || (!x && !y && word != EEPROM_FORMAT))
                    return false;
                value = int16_t(word);
            } else {
                value = cells_[x][y];
            }
            if (x && y) {
                if (value > top) top = value;
                if (value < bottom) bottom = value;
            }
            if (x && y && millimeters)
                Com::printF(Com::tSemiColon, value / Printer::stepsPerMm(Z_AXIS));
            else
                Com::printF(Com::tSemiColon, value);
        }
        Com::printFLN(PSTR(" "));
        // Stored cells already service heaters as they are read.
        if (!stored && !meshIOReady())
            return false;
        GCodeInput::keepAlive(Processing);
    }
    Com::printF(PSTR("offset = "), top);
    Com::printF(PSTR(" [steps] (= "), float(top) * Printer::mmPerStep(Z_AXIS));
    Com::printFLN(PSTR(" [mm])"));
    const long warpage = long(bottom) - top;
    Com::printF(PSTR("warpage = "), warpage);
    Com::printF(PSTR(" [steps] (= "), float(warpage) * Printer::mmPerStep(Z_AXIS));
    Com::printFLN(PSTR(" [mm])"));
    Com::printFLN(PSTR("Last X index "), int(lastX));
    Com::printFLN(PSTR("Last Y index "), int(lastY));
    Com::printFLN(PSTR("Mesh slot "), int(slot));
    return true;
}

#endif // BED_MESH_DIAGNOSTICS_H
