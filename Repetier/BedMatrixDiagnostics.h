// Private implementation fragment; included only by BedMatrix.cpp.
#ifndef BED_MATRIX_DIAGNOSTICS_H
#define BED_MATRIX_DIAGNOSTICS_H

static void outputCompensationMatrix(char format) {
    short x;
    short y;

    Com::printFLN(PSTR("front left ... front right"));
    Com::printFLN(PSTR("...        ...         ..."));
    Com::printFLN(PSTR("back left  ...  back right"));

    for (y = 0; y <= g_uZMatrixMax[Y_AXIS]; y++) {
        for (x = 0; x <= g_uZMatrixMax[X_AXIS]; x++) {
            if (x == 0 || y == 0) {
                Com::printF(Com::tSemiColon, g_ZCompensationMatrix[x][y]);
            } else {
                if (format) {
                    // output in [mm]
                    Com::printF(Com::tSemiColon, g_ZCompensationMatrix[x][y] / Printer::stepsPerMm(Z_AXIS));
                } else {
                    // output in [steps]
                    Com::printF(Com::tSemiColon, g_ZCompensationMatrix[x][y]);
                }
            }
        }
        Com::printFLN(PSTR(" "));
    }

    Com::printF(PSTR("offset = "), g_offsetZCompensationSteps);
    Com::printF(PSTR(" [steps] (= "), (float)g_offsetZCompensationSteps * Printer::mmPerStep(Z_AXIS));
    Com::printFLN(PSTR(" [mm])"));

    Com::printF(PSTR("warpage = "), g_ZCompensationMax - g_offsetZCompensationSteps);
    Com::printF(PSTR(" [steps] (= "), float(g_ZCompensationMax - g_offsetZCompensationSteps) * Printer::mmPerStep(Z_AXIS));
    Com::printFLN(PSTR(" [mm])"));

    Com::printFLN(PSTR("g_uZMatrixMax[X_AXIS] = "), g_uZMatrixMax[X_AXIS]);
    Com::printFLN(PSTR("g_uZMatrixMax[Y_AXIS] = "), g_uZMatrixMax[Y_AXIS]);

    {
        Com::printFLN(PSTR("g_nActiveHeatBed = "), g_nActiveHeatBed);
    }

} // outputCompensationMatrix

void fixKeramikLochInMatrix(void) {
    //Com::printFLN( PSTR( "fixKeramikLochInMatrix(): 1 Init" ) );

    if (g_ZCompensationMatrix[0][0] != EEPROM_FORMAT) {
        // we load the z compensation matrix before its first usage because this can take some time
        prepareZCompensation();
    }
    if (g_ZCompensationMatrix[0][0] == EEPROM_FORMAT) {
        long deepest = 0;
        uint8_t peakX = 0, peakY = 0;
        const uint8_t lastX = g_uZMatrixMax[X_AXIS], lastY = g_uZMatrixMax[Y_AXIS];
        for (uint8_t x = 1; x <= lastX; ++x) {
            const uint8_t firstNeighborX = x > 1 ? x - 1 : x;
            const uint8_t lastNeighborX = x < lastX ? x + 1 : x;
            for (uint8_t y = 1; y <= lastY; ++y) {
                const uint8_t firstNeighborY = y > 1 ? y - 1 : y;
                const uint8_t lastNeighborY = y < lastY ? y + 1 : y;
                const short center = g_ZCompensationMatrix[x][y];
                long heights = -long(center);
                uint8_t neighbors = 0;
                for (uint8_t xx = firstNeighborX; xx <= lastNeighborX; ++xx)
                    for (uint8_t yy = firstNeighborY; yy <= lastNeighborY; ++yy) {
                        heights += g_ZCompensationMatrix[xx][yy];
                        ++neighbors;
                    }
                --neighbors; // Exclude the center.
                if (neighbors <= 3)
                    continue;
                // At most eight int16_t depths. Binary32 division on this
                // domain cannot round across an integer truncation boundary.
                const long depth = heights / neighbors - center;
                if (depth > deepest) {
                    deepest = depth;
                    peakX = x;
                    peakY = y;
                }
            }
        }

        if (deepest > 100) {
            g_ZCompensationMatrix[peakX][peakY] += deepest;
            Com::printF(PSTR("Fixed: [peak_x,peak_y]="), g_ZCompensationMatrix[peakX][peakY]);
            g_ZMatrixChangedInRam = 1;
        } else {
            Com::printF(PSTR("Fix not needed dh<100 dh="), deepest);
        }

    } else {
        Com::printFLN(Com::tError);
    }

    determineCompensationOffsetZ(); // Zur sicherheit und zukünftiger kompatibilität (Popel rausrechnen, würde den minimalen Z-Abstand verändern.)

    //Com::printFLN( PSTR( "fixKeramikLochInMatrix(): finished" ) );
    return;
} // fixKeramikLochInMatrix

void setMatrixNull(void) {
    discardMatrixOffsetTransfer();
    // Damit kann die Matrix eingeebnet werden. Anschließend mit M3902 Zx.x verschoben, dann mit dem M3900/M3901 mit Distance-Schalter ein Auto-Bed-Leveling auf die Alte Art gemacht werden.
    // Man hätte dann eine total ebene Matrix. Die Z-Kompensation ist dann faktisch aus, kann aber weiterlaufen.

    if (g_ZCompensationMatrix[0][0] != EEPROM_FORMAT) {
        // we load the z compensation matrix before its first usage because this can take some time
        prepareZCompensation();
    }
    if (g_ZCompensationMatrix[0][0] == EEPROM_FORMAT) {
        for (short x = 1; x <= g_uZMatrixMax[X_AXIS]; x++) { // In der matrix ist alles von 1 an (?) -> also vermutlich anzahl = indexmax.
            for (short y = 1; y <= g_uZMatrixMax[Y_AXIS]; y++) {
                g_ZCompensationMatrix[x][y] = 0;
            }
        }
        g_ZMatrixChangedInRam = 1; // Man kan die matrix mit diesem marker nun sichern.
        Com::printFLN(PSTR("Matrix set to 0!"));
    } else {
        Com::printFLN(Com::tError);
    }
    determineCompensationOffsetZ(); // Zur sicherheit und zukünftiger kompatibilität (Popel rausrechnen, würde den minimalen Z-Abstand verändern.)
    return;
} // setMatrixNull

#endif // BED_MATRIX_DIAGNOSTICS_H
