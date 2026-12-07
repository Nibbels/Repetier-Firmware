#pragma once

// One compile-time catalogue for the ledger, both diagnostic outputs and
// the stable EventLog wire mapping. The row arguments are:
// (name, internal ordinal, severity, wire reason, host text, LCD text).
// Internal ordinals index the ledger masks/report cursor. Wire reasons are
// persisted independently; 12..31 belong to scans, and SharedFaultCount
// uses EventLog::sharedThermalFaultReason (32, owned by EventLog.h).
// Texts are emitted only by the consuming PSTR-based renderers on AVR.
#define THERMAL_FAULTS(X) \
    X(SensorInvalid, 1, ThermalError, 1, "SENSOR INVALID", "SENSOR") \
    X(StaleSample, 2, ThermalError, 2, "STALE SAMPLE", "STALE ADC") \
    X(NoRise, 3, ThermalError, 3, "NO RISE", "NO RISE") \
    X(ExcessiveRise, 4, FireWarning, 4, "EXCESSIVE RISE", "FAST RISE") \
    X(HoldFailure, 5, ThermalError, 5, "HOLD FAILURE", "HOLD FAIL") \
    X(OverTemperature, 6, FireWarning, 6, "OVER TEMP", "OVER TEMP") \
    X(HeatingWhileOff, 7, FireWarning, 7, "HEATING WHILE OFF", "HEAT STUCK") \
    X(LeaseExpired, 8, ThermalError, 8, "LEASE EXPIRED", "LEASE") \
    X(WatchdogReset, 9, ThermalError, 9, "WATCHDOG RESET", "WDT RESET") \
    X(CalibrationMismatch, 10, ThermalError, 10, "CALIBRATION MISMATCH", "CALIBRATION") \
    X(InterruptedHeating, 11, ThermalError, 11, "HEATING INTERRUPTED", "INTERRUPTED") \
    X(SharedFaultCount, 12, ThermalError, EventLog::sharedThermalFaultReason, "SHARED FAULT COUNT", "MIXED FAULTS")
