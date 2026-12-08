#pragma once

// Foreground admission and terminal mechanical-stop interface (RF.cpp).
extern unsigned char isMovingAllowed(const char* pszCommand, char outputLog = 1);
bool isHomingAllowed(bool outputLog = true);

enum class StopReason : char { ZMin = 1, ZBlock = 2 };
void doEmergencyStop(StopReason reason);
