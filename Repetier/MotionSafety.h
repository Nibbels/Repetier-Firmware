#pragma once

class GCode;

// Foreground admission and terminal mechanical-stop interface (RF.cpp).
extern unsigned char isMovingAllowed(const char* pszCommand, char outputLog = 1);
extern unsigned char isHomingAllowed(GCode* com, char outputLog = 1);

enum class StopReason : char { ZMin = 1, ZBlock = 2 };
void doEmergencyStop(StopReason reason);
