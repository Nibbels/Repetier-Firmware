// New-schema M205/M206 inventory. Include with EEPROM_HOST_FIELD defined.
// Intentionally no pragma once: each inclusion expands the field inventory
// using the caller's macros (report, table, or replay).
// This becomes the only public field inventory at live-schema cutover.
// The wire type comes from the physical schema; each item declares only
// its physical start, report label, digits and write permission.
// EEPROM_HOST_FIELD consumers retain the existing five-argument interface.
// Default to statements for existing report/replay consumers. A table
// consumer defines EEPROM_HOST_FIELD_END as a comma before including this file.
#ifndef EEPROM_HOST_FIELD_END
#define EEPROM_HOST_FIELD_END ;
#define EEPROM_HOST_DEFAULT_FIELD_END
#endif
#define EEPROM_HOST_ITEM(start,label,digits,writable) \
    EEPROM_HOST_FIELD(hostWireType<(start)>(),start,label,digits,writable) EEPROM_HOST_FIELD_END



    EEPROM_HOST_ITEM(address(Field::F_X_MAX_FEEDRATE), Com::tEPRXMaxFeedrate, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_X_HOMING_FEEDRATE_PRINT), Com::tEPRXHomingFeedrate, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Y_MAX_FEEDRATE), Com::tEPRYMaxFeedrate, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Y_HOMING_FEEDRATE_PRINT), Com::tEPRYHomingFeedrate, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Z_MAX_FEEDRATE), Com::tEPRZMaxFeedrate, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Z_HOMING_FEEDRATE_PRINT), Com::tEPRZHomingFeedrate, 3, true)

    EEPROM_HOST_ITEM(address(Field::F_X_MAX_ACCEL), Com::tEPRXAcceleration, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_X_MAX_TRAVEL_ACCEL), Com::tEPRXTravelAcceleration, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Y_MAX_ACCEL), Com::tEPRYAcceleration, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Y_MAX_TRAVEL_ACCEL), Com::tEPRYTravelAcceleration, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Z_MAX_ACCEL), Com::tEPRZAcceleration, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Z_MAX_TRAVEL_ACCEL), Com::tEPRZTravelAcceleration, 3, true)

    EEPROM_HOST_ITEM(address(Field::F_MAX_XYJERK), Com::tEPRMaxXYJerk, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_MAX_ZJERK), Com::tEPRMaxZJerk, 3, true)

    EEPROM_HOST_ITEM(address(Field::F_RF_MOTOR_CURRENT) + X_AXIS, Com::tEPRPrinter_STEPPER_X, 3, false)
    EEPROM_HOST_ITEM(address(Field::F_RF_MOTOR_CURRENT) + Y_AXIS, Com::tEPRPrinter_STEPPER_Y, 3, false)
    EEPROM_HOST_ITEM(address(Field::F_RF_MOTOR_CURRENT) + Z_AXIS, Com::tEPRPrinter_STEPPER_Z, 3, false)
    EEPROM_HOST_ITEM(address(Field::F_RF_MOTOR_CURRENT) + E_AXIS + 0, Com::tEPRPrinter_STEPPER_E0, 3, false)
#if NUM_EXTRUDER > 1
    EEPROM_HOST_ITEM(address(Field::F_RF_MOTOR_CURRENT) + E_AXIS + 1, Com::tEPRPrinter_STEPPER_E1, 3, false)
#endif //NUM_EXTRUDER > 1

    EEPROM_HOST_ITEM(address(Field::F_XAXIS_STEPS_PER_MM), Com::tEPRXStepsPerMM, 4, true)
    EEPROM_HOST_ITEM(address(Field::F_YAXIS_STEPS_PER_MM), Com::tEPRYStepsPerMM, 4, true)
    EEPROM_HOST_ITEM(address(Field::F_ZAXIS_STEPS_PER_MM), Com::tEPRZStepsPerMM, 4, true)

    EEPROM_HOST_ITEM(address(Field::F_X_LENGTH), Com::tEPRXMaxLength, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Y_LENGTH), Com::tEPRYMaxLength, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_Z_LENGTH), Com::tEPRZMaxLength, 3, true)

    EEPROM_HOST_ITEM(address(Field::F_RF_Z_OFFSET), Com::tEPRZOffset, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_Z_MODE), Com::tEPRZMode, 3, true)


    EEPROM_HOST_ITEM(address(Field::F_RF_ZERO_DIGIT_STATE), Com::tEPRZERO_DIGIT_STATE, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_DIGIT_CMP_STATE), Com::tEPRZDIGIT_CMP_STATE, 3, true)

    EEPROM_HOST_ITEM(address(Field::F_RF_MOD_SENSEOFFSET_DIGITS), Com::tEPRPrinterEPR_RF_MOD_SENSEOFFSET_DIGITS, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX), Com::tEPRPrinterMOD_SENSEOFFSET_OFFSET_MAX, 3, true)

    EEPROM_HOST_ITEM(address(Field::F_RF_EMERGENCYPAUSEDIGITSMIN), Com::tEPRPrinterEPR_RF_EmergencyPauseDigitsMin, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_EMERGENCYPAUSEDIGITSMAX), Com::tEPRPrinterEPR_RF_EmergencyPauseDigitsMax, 3, true)

    EEPROM_HOST_ITEM(address(Field::F_RF_EMERGENCYZSTOPDIGITSMIN), Com::tEPRPrinterEPR_RF_EmergencyStopAllMin, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_EMERGENCYZSTOPDIGITSMAX), Com::tEPRPrinterEPR_RF_EmergencyStopAllMax, 3, true)

    EEPROM_HOST_ITEM(address(Field::F_RF_MOD_ZOS_SCAN_POINT_X), Com::tEPRPrinterMOD_ZOS_SCAN_POINT_X, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_MOD_ZOS_SCAN_POINT_Y), Com::tEPRPrinterMOD_ZOS_SCAN_POINT_Y, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_ZSCAN_START_MM), Com::tEPRZScanStartLift, 3, true)

    EEPROM_HOST_ITEM(address(Field::F_RF_HEATED_BED_SENSOR_TYPE), Com::tEPRBedsensorType, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_BED_PID_PGAIN), Com::tEPRBedPGain, 3, false)
    EEPROM_HOST_ITEM(address(Field::F_BED_PID_IGAIN), Com::tEPRBedIGain, 3, false)
    EEPROM_HOST_ITEM(address(Field::F_BED_PID_DGAIN), Com::tEPRBedDGain, 3, false)
    EEPROM_HOST_ITEM(address(Field::F_BED_PID_MAX), Com::tEPRBedPIDMaxValue, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_BED_DRIVE_MIN), Com::tEPRBedPIDDriveMin, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_BED_DRIVE_MAX), Com::tEPRBedPIDDriveMax, 3, true)

    // Expand the two possible fitted tools at compile time. The shared
    // inventory can now also initialize immutable tables in Flash.
#define EEPROM_HOST_TOOL_FIELDS(i) \
    EEPROM_HOST_ITEM(address(Field::F_E0_STEPS_PER_MM) + uint16_t(i)*SlotSize, Com::tEPRStepsPerMM, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_MAX_FEEDRATE) + uint16_t(i)*SlotSize, Com::tEPRMaxFeedrate, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_MAX_ACCELERATION) + uint16_t(i)*SlotSize, Com::tEPRAcceleration, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_MAX_START_FEEDRATE) + uint16_t(i)*SlotSize, Com::tEPReJerk, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_ADVANCE_L) + uint16_t(i)*SlotSize, Com::tEPRAdvanceL, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_SENSOR_TYPE) + uint16_t(i)*SlotSize, Com::tEPRsensorType, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_PID_PGAIN) + uint16_t(i)*SlotSize, Com::tEPRPGain, 4, false) \
    EEPROM_HOST_ITEM(address(Field::F_E0_PID_IGAIN) + uint16_t(i)*SlotSize, Com::tEPRIGain, 4, false) \
    EEPROM_HOST_ITEM(address(Field::F_E0_PID_DGAIN) + uint16_t(i)*SlotSize, Com::tEPRDGain, 4, false) \
    EEPROM_HOST_ITEM(address(Field::F_E0_PID_MAX) + uint16_t(i)*SlotSize, Com::tEPRPIDMaxValue, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_DRIVE_MIN) + uint16_t(i)*SlotSize, Com::tEPRDriveMin, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_DRIVE_MAX) + uint16_t(i)*SlotSize, Com::tEPRDriveMax, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_X_OFFSET) + uint16_t(i)*SlotSize, Com::tEPRXOffset, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_Y_OFFSET) + uint16_t(i)*SlotSize, Com::tEPRYOffset, 3, true) \
    EEPROM_HOST_ITEM(address(Field::F_E0_COOLER_SPEED) + uint16_t(i)*SlotSize, Com::tEPRExtruderCoolerSpeed, 3, true)
    EEPROM_HOST_TOOL_FIELDS(0)
#if NUM_EXTRUDER > 1
    EEPROM_HOST_TOOL_FIELDS(1)
#endif
#undef EEPROM_HOST_TOOL_FIELDS

    // X24 carrier and duty endpoints are panel-only settings.

#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
    EEPROM_HOST_ITEM(address(Field::F_RF_FET1_MODE), Com::tEPRFET1Mode, 3, (X42_PIN >= 0 && !HOTEND_COOLER_USES_PIN(X42_PIN)))
    EEPROM_HOST_ITEM(address(Field::F_RF_FET2_MODE), Com::tEPRFET2Mode, 3, (X44_PIN >= 0 && !HOTEND_COOLER_USES_PIN(X44_PIN)))
    EEPROM_HOST_ITEM(address(Field::F_RF_FET3_MODE), Com::tEPRFET3Mode, 3, FET3_IS_ACCESSORY)
#endif // MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2

    EEPROM_HOST_ITEM(address(Field::F_RF_CASE_LIGHT_MODE), Com::tEPRCaseLightsMode, 3, true)


    EEPROM_HOST_ITEM(address(Field::F_MAX_INACTIVE_TIME), Com::tEPRMaxInactiveTime, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_STEPPER_INACTIVE_TIME), Com::tEPRStopAfterInactivty, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_PREHEAT_A_BED), zonePreheatABed, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_PREHEAT_A_HOTEND), zonePreheatAHotend, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_PREHEAT_B_BED), zonePreheatBBed, 3, true)
    EEPROM_HOST_ITEM(address(Field::F_RF_PREHEAT_B_HOTEND), zonePreheatBHotend, 3, true)
    // RF specific



    // The limit may be reported; raw M206 is not commissioning authority.
    EEPROM_HOST_ITEM(address(Field::F_NEW_BED_EMERGENCY_C), zoneBedCutoff, 0, false)

#undef EEPROM_HOST_ITEM
#ifdef EEPROM_HOST_DEFAULT_FIELD_END
#undef EEPROM_HOST_DEFAULT_FIELD_END
#undef EEPROM_HOST_FIELD_END
#endif
