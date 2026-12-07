// Private implementation fragment; included only by BedMesh.cpp.
#pragma once

namespace {
// Validate a foreign profile without replacing the active working grid.
// The CRC store streams each byte; the sink retains just ordered-coordinate
// state and extrema, not a second mesh.
struct ReportGrid {
    BedMeshProfile::Header header{};
    int32_t reference = 0, previous = 0;
    uint16_t relief = 0;
    bool top = false;

    bool begin(const BedMeshProfile::Header& h) {
        header = h;
        return h.slot && h.x < COMPENSATION_MESH_MAX_X && h.y < COMPENSATION_MESH_MAX_Y
            && BedMeshProfile::fineToSteps(h.offset.referenceFine, Printer::stepsPerMm(Z_AXIS), reference)
            && reference >= INT16_MIN && reference < INT16_MAX;
    }
    bool word(uint16_t index, uint16_t value) {
        if (index < uint16_t(header.x) + header.y) {
            const uint8_t axis = index < header.x ? X_AXIS : Y_AXIS;
            const int16_t mm = int16_t(value);
            const float scaled = float(mm) * Printer::stepsPerMm(axis);
            if (!(scaled >= -2147483648.0f && scaled < 2147483648.0f)) return false;
            const int32_t steps = int32_t(scaled);
            if (index && index != header.x && steps <= previous) return false;
            previous = steps;
        } else {
            top |= !value;
            if (value > relief) relief = value;
        }
        return true;
    }
    bool finish() const { return top && reference - int32_t(relief) >= INT16_MIN; }
};
}

bool WorkingBedMesh::reportSlot(uint8_t slot, bool millimeters) const {
    return slot && slot <= BedMesh::maxSlots && printGrid(slot, millimeters, slot != slot_ || !available());
}

bool WorkingBedMesh::printGrid(uint8_t slot, bool millimeters, bool stored) const {
    ProfileIO io{false};
    ReportGrid report;
    BedMeshProfile::Verified profile{};
    if (stored) {
        ProfileStore store(io);
        if (store.load(slot, report, profile) != ProfileResult::Ok)
            return false;
    } else {
        profile.header = currentHeader();
        report.reference = referenceZSteps_;
        report.relief = reliefSteps_;
    }
    const auto& h = profile.header;
    Com::printFLN(PSTR("front left ... front right"));
    Com::printFLN(PSTR("...        ...         ..."));
    Com::printFLN(PSTR("back left  ...  back right"));

    for (uint8_t y = 0; y <= h.y; ++y) {
        for (uint8_t x = 0; x <= h.x; ++x) {
            int32_t value;
            if (stored) {
                if (!x && !y) {
                    value = BedMesh::Storage::formatVersion;
                } else {
                    const uint16_t index = !x ? uint16_t(h.x) + y - 1
                        : !y ? uint16_t(x - 1)
                        : uint16_t(h.x) + h.y + uint16_t(x - 1) * h.y + y - 1;
                    uint8_t bytes[2];
                    if (!io.read(slotAddress(slot) + BedMeshProfile::pageSize + 2 * index, bytes, 2))
                        return false;
                    const uint16_t word = BedMeshProfile::get16(bytes);
                    value = x && y ? report.reference - int32_t(word) : signedWord(word);
                }
            } else {
                value = entry(x, y);
            }
            if (x && y && millimeters)
                Com::printF(Com::tSemiColon, float(value) / Printer::stepsPerMm(Z_AXIS));
            else
                Com::printF(Com::tSemiColon, value);
        }
        Com::printFLN(PSTR(" "));
        if (!EEPROM::serviceMeshIO()) return false;
        GCodeInput::keepAlive(Processing);
    }
    Com::printF(PSTR("offset = "), report.reference);
    Com::printF(PSTR(" [steps] (= "), float(report.reference) * Printer::mmPerStep(Z_AXIS));
    Com::printFLN(PSTR(" [mm])"));
    Com::printFLN(PSTR("Manual Z offset [um]: "), h.offset.manualMicrometers);
    const long warpage = -long(report.relief);
    Com::printF(PSTR("warpage = "), warpage);
    Com::printF(PSTR(" [steps] (= "), float(warpage) * Printer::mmPerStep(Z_AXIS));
    Com::printFLN(PSTR(" [mm])"));
    Com::printFLN(PSTR("Last X index "), int(h.x));
    Com::printFLN(PSTR("Last Y index "), int(h.y));
    Com::printFLN(PSTR("Mesh slot "), int(slot));
    return true;
}
