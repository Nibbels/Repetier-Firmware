// Private implementation fragment; included only by BedMesh.cpp.
#ifndef BED_MESH_DIAGNOSTICS_H
#define BED_MESH_DIAGNOSTICS_H

void WorkingBedMesh::report(char format) const {
    short x;
    short y;

    Com::printFLN(PSTR("front left ... front right"));
    Com::printFLN(PSTR("...        ...         ..."));
    Com::printFLN(PSTR("back left  ...  back right"));

    for (y = 0; y <= lastIndex_[Y_AXIS]; y++) {
        for (x = 0; x <= lastIndex_[X_AXIS]; x++) {
            if (x == 0 || y == 0) {
                Com::printF(Com::tSemiColon, cells_[x][y]);
            } else {
                if (format) {
                    // output in [mm]
                    Com::printF(Com::tSemiColon, cells_[x][y] / Printer::stepsPerMm(Z_AXIS));
                } else {
                    // output in [steps]
                    Com::printF(Com::tSemiColon, cells_[x][y]);
                }
            }
        }
        Com::printFLN(PSTR(" "));
    }

    Com::printF(PSTR("offset = "), highestZSteps_);
    Com::printF(PSTR(" [steps] (= "), (float)highestZSteps_ * Printer::mmPerStep(Z_AXIS));
    Com::printFLN(PSTR(" [mm])"));

    const long warpage = long(lowestZSteps_) - highestZSteps_;
    Com::printF(PSTR("warpage = "), warpage);
    Com::printF(PSTR(" [steps] (= "), float(warpage) * Printer::mmPerStep(Z_AXIS));
    Com::printFLN(PSTR(" [mm])"));

    Com::printFLN(PSTR("Last X index "), lastIndex_[X_AXIS]);
    Com::printFLN(PSTR("Last Y index "), lastIndex_[Y_AXIS]);
    Com::printFLN(PSTR("Mesh slot "), int(activeSlot()));

}

#endif // BED_MESH_DIAGNOSTICS_H
