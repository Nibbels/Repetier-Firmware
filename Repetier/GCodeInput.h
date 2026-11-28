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

#ifndef GCODE_INPUT_H
#define GCODE_INPUT_H

#include "gcode.h"
struct ResendEnvelope;

class GCodeInput {
public:
    static constexpr uint32_t keepAliveIntervalMs = 2000;

    static void readFromSerial();
    static bool transportFailed();
    static bool dispatchDeferred();
    static void serviceTransportTx();
    static GCode* peekCurrentCommand();
    static void popCurrentCommand();
    static void keepAlive(FirmwareState state);
    static void executeSoftFilament(bool unload);
    static void executeHardFilament(bool unload);
    static bool executeOutputProgram();
    static bool flashScriptActive();

private:
    static void runSoftFilament(bool unload);
    static void runHardFilament(bool unload);
    static bool runOutputProgram();
    static bool parseAscii(GCode& command, char* line);
    static bool parseBinary(GCode& command, uint8_t* buffer, int8_t length);
    static uint8_t computeBinarySize(char* frame);
    static void requestResend(bool replayable=false);
    static void readFrame();
    static void processFrame(GCode& command);
    static void checkAndPushCommand(GCode& command,const ResendEnvelope& evidence);
    static void reportCorruptCommand(GCode& command);
};

#endif
