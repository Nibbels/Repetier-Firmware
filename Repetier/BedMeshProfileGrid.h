// Private measured-profile source/sink for the single working grid.
#pragma once

bool WorkingBedMesh::begin(const BedMeshProfile::Header& header) {
    clearWorking();
    if (!header.valid() || header.x >= COMPENSATION_MESH_MAX_X
        || header.y >= COMPENSATION_MESH_MAX_Y)
        return false;
    int32_t reference;
    if (!BedMeshProfile::fineToSteps(header.offset.referenceFine, Printer::stepsPerMm(Z_AXIS), reference)
        || reference < INT16_MIN || reference >= INT16_MAX)
        return false;
    referenceZSteps_ = int16_t(reference);
    lastIndex_[X_AXIS] = header.x;
    lastIndex_[Y_AXIS] = header.y;
    return true;
}

bool WorkingBedMesh::word(uint16_t index, uint16_t value) {
    if (index >= BedMeshProfile::payloadSize(lastIndex_[X_AXIS], lastIndex_[Y_AXIS]) / 2)
        return false;
    const auto cell = profileIndex(index);
    cells_[cell.x][cell.y] = value;
    return true;
}

bool WorkingBedMesh::finish() {
    // Off has a verified empty payload; measured grids must have a
    // genuine zero-depth support, monotone calibrated XY and valid relief.
    if (!lastIndex_[X_AXIS] && !lastIndex_[Y_AXIS])
        return !referenceZSteps_;
    if (!validCoordinates(lastIndex_[X_AXIS], lastIndex_[Y_AXIS]))
        return false;
    bool hasTop = false;
    uint16_t relief = 0;
    for (uint8_t x = 1; x <= lastIndex_[X_AXIS]; ++x)
        for (uint8_t y = 1; y <= lastIndex_[Y_AXIS]; ++y) {
            const uint16_t depth = cells_[x][y];
            hasTop |= !depth;
            if (depth > relief) relief = depth;
        }
    if (!hasTop || int32_t(referenceZSteps_) - relief < INT16_MIN)
        return false;
    reliefSteps_ = relief;
    cells_[0][0] = uint16_t(BedMesh::preparedGridMarker);
    return true;
}
