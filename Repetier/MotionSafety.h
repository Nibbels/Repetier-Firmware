#pragma once

// Foreground admission and terminal mechanical-stop interface (RF.cpp).
bool isMovingAllowed();
bool isHomingAllowed(bool outputLog = true);

void doEmergencyStop();
