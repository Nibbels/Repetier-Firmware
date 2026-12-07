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

// Board startup and foreground integration services implemented in RF.cpp.

#pragma once

#include "QueueTask.h"

extern void initRF(void);
bool hardwareTypeMatches();
extern void loopFeatures(void);
extern void outputObject(bool showerrors = true);
extern void queueTask(QueueTask task);
extern void cleanupEPositions(void);
