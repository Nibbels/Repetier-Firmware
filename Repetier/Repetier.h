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

// Shared firmware umbrella for existing callers; board selection is in BoardConfiguration.h.

#pragma once

#include "BoardConfiguration.h"
#include "HAL.h"
#include "GCode.h"
#include "RF.h"
#include "AccessoryOutputs.h"
#include "MotionSafety.h"
#include "CalibrationScan.h"
#include "ScanSettings.h"
#include "ScanGeometry.h"
#include "BedMesh.h"
#include "PressureFeatures.h"
#include "Lighting.h"
#include "Drv8711.h"
#include "Ui.h"
#include "Communication.h"

#include "RMath.h"

#include "Extruder.h"



#include "Printer.h"
#include "Motion.h"
#include "SenseOffsetMinimum.h"
#include "MoveQueue.h"




#include "Commands.h"
#include "Eeprom.h"

