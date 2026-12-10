#pragma once
#include <stdint.h>

// Diagnostic history has no authority over the active fault latch, heater
// admission or settings recovery. Only the top-level command loop services it.
enum class ScanAbort : uint8_t;
namespace DiagnosticHistory {
constexpr uint16_t ReadCommand=3950;
enum class ScanKind : uint8_t { HeatBed, ZOffset };
void request();
void recordScan(ScanAbort reason,ScanKind kind);
// Outer loop only. A denied initial admission does not own the bus;
// an admitted unit must be serviced before any dispatch-capable path.
bool activeUnit();
void continueActive();
bool takeStorageFault();
void service(bool terminalSettled=false);
}
