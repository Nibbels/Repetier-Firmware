#pragma once

// Foreground admission and terminal mechanical-stop interface (RF.cpp).
extern unsigned char isMovingAllowed(const char* pszCommand, char outputLog = 1);
bool isHomingAllowed(bool outputLog = true);

void doEmergencyStop();
