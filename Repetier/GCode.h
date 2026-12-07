/*
    This file is part of the Repetier-Firmware for RF devices from Conrad Electronic SE.

    Repetier-Firmware is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    Repetier-Firmware is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Repetier-Firmware.  If not, see <http://www.gnu.org/licenses/>.
*/

// Decoded command data and firmware busy-state values; see GCodeInput for receiver ownership.

#pragma once

#include "GCodeFields.h"

enum FirmwareState { NotBusy = 0,
                     Processing,
                     Paused,
                     WaitHeater,
                     Calibrating };

class GCode {
    friend class GCodeInput;

    uint16_t params;
    uint16_t params2;

public:
    uint16_t N; ///< Line number reduced to 16 bit
    uint16_t M; ///< G-code M value if set
    uint16_t G; ///< G-code G value if set
    float X;    ///< G-code X value if set
    float Y;    ///< G-code Y value if set
    float Z;    ///< G-code Z value if set
    float E;    ///< G-code E value if set
    float F;    ///< G-code F value if set
    int32_t S;  ///< G-code S value if set
    int32_t P;  ///< G-code P value if set
private:
    // Only I has a numeric consumer (M3912). Keep all extension presence
    // bits in params2 for syntax/rejection and wire compatibility.
    float i_;
    static char extensionLetter(uint8_t index);

public:
    uint16_t extensionMask() const { return params2 & GCodeFields::extensionFields; }
    float getI() const { return i_; } // Only valid when hasI() is true.
    char* text; ///< Text message of g-code if present.
    // Moved the byte to the end and aligned ints on short boundary
    // Old habit from PC, which require alignments for data types such as int and long to be on 2 or 4 byte boundary
    // Otherwise, the compiler adds padding, wasted space.
    uint8_t T; // This may not matter on any of these controllers, but it can't hurt

    // True if origin did not come from serial console. That way we can send status messages to
    // a host only if he would normally not know about the mode switch.
    bool internalCommand;

    bool hasOnlyMFields(uint16_t allowed) const {
        // N, M and the two binary framing bits carry no command arguments.
        return !(params & ~(GCodeFields::mMetadataFields | allowed)) && !params2;
    }

    inline bool hasM() {
        return ((params & GCodeFields::MField) != 0);
    } // hasM

    inline bool hasN() {
        return ((params & GCodeFields::NField) != 0);
    } // hasN

    inline bool hasG() {
        return ((params & GCodeFields::GField) != 0);
    } // hasG

    inline void setX(char set) {
        if (set)
            params |= GCodeFields::XField;
        else
            params &= ~GCodeFields::XField;
    } // setX

    inline bool hasX() {
        return ((params & GCodeFields::XField) != 0);
    } // hasX

    inline void setY(char set) {
        if (set)
            params |= GCodeFields::YField;
        else
            params &= ~GCodeFields::YField;
    } // setY

    inline bool hasY() {
        return ((params & GCodeFields::YField) != 0);
    } // hasY

    inline void setZ(char set) {
        if (set)
            params |= GCodeFields::ZField;
        else
            params &= ~GCodeFields::ZField;
    } // setZ

    inline bool hasZ() {
        return ((params & GCodeFields::ZField) != 0);
    } // hasZ

    inline bool hasNoXYZ() {
        return ((params & (GCodeFields::XField | GCodeFields::YField | GCodeFields::ZField)) == 0);
    } // hasNoXYZ

    inline bool hasE() {
        return ((params & GCodeFields::EField) != 0);
    } // hasE

    inline bool hasF() {
        return ((params & GCodeFields::FField) != 0);
    } // hasF

    inline bool hasT() {
        return ((params & GCodeFields::TField) != 0);
    } // hasT

    inline bool hasS() {
        return ((params & GCodeFields::SField) != 0);
    } // hasS

    inline bool hasP() {
        return ((params & GCodeFields::PField) != 0);
    } // hasP

    inline bool isV2() {
        return ((params & GCodeFields::version2) != 0);
    } // isV2

    inline bool hasString() {
        return ((params & GCodeFields::textField) != 0);
    } // hasString

    inline bool hasI() {
        return ((params2 & GCodeFields::IField) != 0);
    } // hasI

    inline bool hasJ() {
        return ((params2 & GCodeFields::JField) != 0);
    } // hasJ

    inline bool hasR() {
        return ((params2 & GCodeFields::RField) != 0);
    } // hasR

    inline long getS(long def) {
        return (hasS() ? S : def);
    } // getS
    inline long getP(long def) {
        return (hasP() ? P : def);
    } // getP
    inline void setFormatError() {
        params2 |= GCodeFields::formatError;
    }
    inline bool hasFormatError() {
        return ((params2 & GCodeFields::formatError) != 0);
    }
    void printCommand();
};

