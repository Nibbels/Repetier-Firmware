// Factory provider for the NEW EEPROM schema. Values come from the actual
// selected board configuration, not from historical EEPROM or live RAM.
// Caller includes the resolved BoardConfiguration first. No hardware writes.
#pragma once
#include "EepromZoneCodec.h"
#include "Drv8711Current.h"
#include "MachineInactivity.h"
#include <math.h>
#include <stddef.h>

namespace EepromZones {
static_assert(STEPPER_INACTIVE_TIME >= 0 && STEPPER_INACTIVE_TIME <= MachineInactivity::maximumStepperTimeoutSeconds,
              "factory stepper inactivity timeout outside supported seconds");
// Stable identity for the four supported board/retrofit builds. A change to
// an unmodeled connector assignment needs an explicit profile review.
constexpr uint16_t configuredProfile() {
    return (uint16_t(MOTHERBOARD)<<8) | (uint16_t(NUM_EXTRUDER)<<4)
        | ((X44_PIN >= 0 && HOTEND_COOLER_USES_PIN(X44_PIN)) ? 1 : 0)
        ;
}

// Fixed-size factory records use the same little-endian binary32 representation
// as the codec on supported AVR and host replay targets. Every member is
// typed by the schema, its offset checked, and the record length checked before copying.
#if !defined(__BYTE_ORDER__) || __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error Factory records require a little-endian target
#endif
static_assert(sizeof(float)==4,"factory records require binary32");
#ifdef __AVR__
#define EEPROM_FACTORY_FLASH PROGMEM
#else
#define EEPROM_FACTORY_FLASH
#endif
#define EEPROM_FACTORY_MEMBER(field,value) StoredType<Field::field> field;
#define EEPROM_FACTORY_VALUE(field,value) StoredType<Field::field>(value),
#define EEPROM_FACTORY_OFFSET(field,value) \
    static_assert(offsetof(Record,field)+address(blockId)+PayloadOffset==address(Field::field),"factory field offset");
#define EEPROM_FACTORY_RECORD(block,fields) \
    case block: { \
        constexpr uint8_t blockId=block; \
        struct __attribute__((packed)) Record { fields(EEPROM_FACTORY_MEMBER) }; \
        fields(EEPROM_FACTORY_OFFSET) \
        static constexpr Record record EEPROM_FACTORY_FLASH={fields(EEPROM_FACTORY_VALUE)}; \
        return copyRecord(data,n,record); \
    }

class FactoryDefaults {
    template<class Record> static bool copyRecord(uint8_t* data,uint8_t n,const Record& record) {
        if(n!=sizeof(record))return false;
#ifdef __AVR__
        memcpy_P(data,&record,n);
#else
        memcpy(data,&record,n);
#endif
        return true;
    }
    float scanLift_;
    uint8_t scanIndex_;
public:
    FactoryDefaults(float scanLift,uint8_t scanIndex) : scanLift_(scanLift),scanIndex_(scanIndex) {}
    bool operator()(uint8_t id,uint8_t* data,uint8_t n) const {
        if(!id || id>Last || !data || n!=length(id)) return false;
        BlockEncoder w(id,data,n);
        switch(id) {
        case Geometry:
            w.f32(Field::F_XAXIS_STEPS_PER_MM,XAXIS_STEPS_PER_MM);
            w.f32(Field::F_YAXIS_STEPS_PER_MM,YAXIS_STEPS_PER_MM);
            w.f32(Field::F_ZAXIS_STEPS_PER_MM,ZAXIS_STEPS_PER_MM);
            w.f32(Field::F_X_LENGTH,X_MAX_LENGTH_PRINT);
            w.f32(Field::F_Y_LENGTH,Y_MAX_LENGTH);
            w.f32(Field::F_Z_LENGTH,Z_MAX_LENGTH);
            w.u8(Field::F_RF_MICRO_STEPS_X,Drv8711::modeFromMicrosteps(RF_MICRO_STEPS_XY));
            w.u8(Field::F_RF_MICRO_STEPS_Y,Drv8711::modeFromMicrosteps(RF_MICRO_STEPS_XY));
            w.u8(Field::ReservedGeometry,0);
            w.u16(Field::ReservedZJogSteps,0);
            break;
#define EEPROM_FACTORY_Feedrates(X) \
            X(F_X_MAX_FEEDRATE,MAX_FEEDRATE_X) \
            X(F_Y_MAX_FEEDRATE,MAX_FEEDRATE_Y) \
            X(F_Z_MAX_FEEDRATE,MAX_FEEDRATE_Z) \
            X(F_X_HOMING_FEEDRATE_PRINT,HOMING_FEEDRATE_X_PRINT) \
            X(F_Y_HOMING_FEEDRATE_PRINT,HOMING_FEEDRATE_Y_PRINT) \
            X(F_Z_HOMING_FEEDRATE_PRINT,HOMING_FEEDRATE_Z_PRINT)
        EEPROM_FACTORY_RECORD(Feedrates,EEPROM_FACTORY_Feedrates)
#undef EEPROM_FACTORY_Feedrates
#define EEPROM_FACTORY_Jerk(X) \
            X(F_MAX_XYJERK,MAX_JERK) \
            X(F_MAX_ZJERK,MAX_ZJERK)
        EEPROM_FACTORY_RECORD(Jerk,EEPROM_FACTORY_Jerk)
#undef EEPROM_FACTORY_Jerk
#define EEPROM_FACTORY_Acceleration(X) \
            X(F_X_MAX_ACCEL,MAX_ACCELERATION_UNITS_PER_SQ_SECOND_X) \
            X(F_Y_MAX_ACCEL,MAX_ACCELERATION_UNITS_PER_SQ_SECOND_Y) \
            X(F_Z_MAX_ACCEL,MAX_ACCELERATION_UNITS_PER_SQ_SECOND_Z) \
            X(F_X_MAX_TRAVEL_ACCEL,MAX_TRAVEL_ACCELERATION_UNITS_PER_SQ_SECOND_X) \
            X(F_Y_MAX_TRAVEL_ACCEL,MAX_TRAVEL_ACCELERATION_UNITS_PER_SQ_SECOND_Y) \
            X(F_Z_MAX_TRAVEL_ACCEL,MAX_TRAVEL_ACCELERATION_UNITS_PER_SQ_SECOND_Z) \
            X(ReservedPacking,3300) // preserve the historical factory payload
        EEPROM_FACTORY_RECORD(Acceleration,EEPROM_FACTORY_Acceleration)
#undef EEPROM_FACTORY_Acceleration
        case MotorCurrent: {
            uint8_t current[Drv8711::channelCount];
            for (uint8_t axis = 0; axis < Drv8711::channelCount; ++axis)
                current[axis] = Drv8711::factoryCurrent(axis);
            w.bytes(Field::F_RF_MOTOR_CURRENT,current,sizeof(current));break;
        }
#define EEPROM_FACTORY_Extruder0Motion(X) \
            X(F_E0_STEPS_PER_MM,EXT0_STEPS_PER_MM) \
            X(F_E0_MAX_FEEDRATE,EXT0_MAX_FEEDRATE) \
            X(F_E0_MAX_START_FEEDRATE,EXT0_MAX_START_FEEDRATE) \
            X(F_E0_MAX_ACCELERATION,EXT0_MAX_ACCELERATION) \
            X(F_E0_ADVANCE_L,EXT0_ADVANCE_L) \
            X(F_E0_X_OFFSET,EXT0_X_OFFSET_MM) \
            X(F_E0_Y_OFFSET,EXT0_Y_OFFSET_MM) \
            X(F_RF_MICRO_STEPS_E0,Drv8711::modeFromMicrosteps(RF_MICRO_STEPS_E))
        EEPROM_FACTORY_RECORD(Extruder0Motion,EEPROM_FACTORY_Extruder0Motion)
#undef EEPROM_FACTORY_Extruder0Motion
#if NUM_EXTRUDER > 1
#define EEPROM_FACTORY_Extruder1Motion(X) \
            X(F_E1_STEPS_PER_MM,EXT1_STEPS_PER_MM) \
            X(F_E1_MAX_FEEDRATE,EXT1_MAX_FEEDRATE) \
            X(F_E1_MAX_START_FEEDRATE,EXT1_MAX_START_FEEDRATE) \
            X(F_E1_MAX_ACCELERATION,EXT1_MAX_ACCELERATION) \
            X(F_E1_ADVANCE_L,EXT1_ADVANCE_L) \
            X(F_E1_X_OFFSET,EXT1_X_OFFSET_MM) \
            X(F_E1_Y_OFFSET,EXT1_Y_OFFSET_MM) \
            X(F_RF_MICRO_STEPS_E1,Drv8711::modeFromMicrosteps(RF_MICRO_STEPS_E))
        EEPROM_FACTORY_RECORD(Extruder1Motion,EEPROM_FACTORY_Extruder1Motion)
#undef EEPROM_FACTORY_Extruder1Motion
#else
#define EEPROM_FACTORY_Extruder1Motion(X) \
            X(F_E1_STEPS_PER_MM,0) \
            X(F_E1_MAX_FEEDRATE,0) \
            X(F_E1_MAX_START_FEEDRATE,0) \
            X(F_E1_MAX_ACCELERATION,0) \
            X(F_E1_ADVANCE_L,0) \
            X(F_E1_X_OFFSET,0) \
            X(F_E1_Y_OFFSET,0) \
            X(F_RF_MICRO_STEPS_E1,Drv8711::modeFromMicrosteps(RF_MICRO_STEPS_E))
        EEPROM_FACTORY_RECORD(Extruder1Motion,EEPROM_FACTORY_Extruder1Motion)
#undef EEPROM_FACTORY_Extruder1Motion
#endif
#define EEPROM_FACTORY_Hotend0(X) \
            X(F_E0_PID_PGAIN,EXT0_HOTEND_PROFILE.pidPGain) \
            X(F_E0_PID_IGAIN,EXT0_HOTEND_PROFILE.pidIGain) \
            X(F_E0_PID_DGAIN,EXT0_HOTEND_PROFILE.pidDGain) \
            X(F_E0_DRIVE_MIN,EXT0_HOTEND_PROFILE.pidDriveMin) \
            X(F_E0_DRIVE_MAX,EXT0_HOTEND_PROFILE.pidDriveMax) \
            X(F_E0_PID_MAX,EXT0_HOTEND_PROFILE.pidMax) \
            X(F_E0_SENSOR_TYPE,EXT0_TEMPSENSOR_TYPE) \
            X(F_PID_CALIBRATION_SLOT_0,PidIdentityBytes{}) \
            X(F_E0_COOLER_SPEED,EXT0_EXTRUDER_COOLER_SPEED)
        EEPROM_FACTORY_RECORD(Hotend0,EEPROM_FACTORY_Hotend0)
#undef EEPROM_FACTORY_Hotend0
#if NUM_EXTRUDER > 1
#define EEPROM_FACTORY_Hotend1(X) \
            X(F_E1_PID_PGAIN,EXT1_HOTEND_PROFILE.pidPGain) \
            X(F_E1_PID_IGAIN,EXT1_HOTEND_PROFILE.pidIGain) \
            X(F_E1_PID_DGAIN,EXT1_HOTEND_PROFILE.pidDGain) \
            X(F_E1_DRIVE_MIN,EXT1_HOTEND_PROFILE.pidDriveMin) \
            X(F_E1_DRIVE_MAX,EXT1_HOTEND_PROFILE.pidDriveMax) \
            X(F_E1_PID_MAX,EXT1_HOTEND_PROFILE.pidMax) \
            X(F_E1_SENSOR_TYPE,EXT1_TEMPSENSOR_TYPE) \
            X(F_PID_CALIBRATION_SLOT_1,PidIdentityBytes{}) \
            X(F_E1_COOLER_SPEED,EXT1_EXTRUDER_COOLER_SPEED)
        EEPROM_FACTORY_RECORD(Hotend1,EEPROM_FACTORY_Hotend1)
#undef EEPROM_FACTORY_Hotend1
#else
#define EEPROM_FACTORY_Hotend1(X) \
            X(F_E1_PID_PGAIN,0) \
            X(F_E1_PID_IGAIN,0) \
            X(F_E1_PID_DGAIN,0) \
            X(F_E1_DRIVE_MIN,0) \
            X(F_E1_DRIVE_MAX,0) \
            X(F_E1_PID_MAX,0) \
            X(F_E1_SENSOR_TYPE,0) \
            X(F_PID_CALIBRATION_SLOT_1,PidIdentityBytes{}) \
            X(F_E1_COOLER_SPEED,0)
        EEPROM_FACTORY_RECORD(Hotend1,EEPROM_FACTORY_Hotend1)
#undef EEPROM_FACTORY_Hotend1
#endif
#define EEPROM_FACTORY_BedPid(X) \
            X(F_BED_PID_PGAIN,HEATED_BED_PID_PGAIN) \
            X(F_BED_PID_IGAIN,HEATED_BED_PID_IGAIN) \
            X(F_BED_PID_DGAIN,HEATED_BED_PID_DGAIN) \
            X(F_BED_DRIVE_MIN,HEATED_BED_PID_INTEGRAL_DRIVE_MIN) \
            X(F_BED_DRIVE_MAX,HEATED_BED_PID_INTEGRAL_DRIVE_MAX) \
            X(F_BED_PID_MAX,HEATED_BED_PID_MAX) \
            X(F_RF_HEATED_BED_SENSOR_TYPE,HEATED_BED_SENSOR_TYPE) \
            X(F_PID_CALIBRATION_SLOT_2,PidIdentityBytes{})
        EEPROM_FACTORY_RECORD(BedPid,EEPROM_FACTORY_BedPid)
#undef EEPROM_FACTORY_BedPid
        case BedSafety:
            // UI may offer 120 C for explicit commissioning; no permission
            // to heat is stored on first install or automatic repair.
            w.u8(Field::F_NEW_BED_EMERGENCY_C,0);break;
#define EEPROM_FACTORY_Preheat(X) \
            X(F_RF_PREHEAT_A_BED,PREHEAT_A_BED_C) \
            X(F_RF_PREHEAT_A_HOTEND,PREHEAT_A_HOTEND_C) \
            X(F_RF_PREHEAT_B_BED,PREHEAT_B_BED_C) \
            X(F_RF_PREHEAT_B_HOTEND,PREHEAT_B_HOTEND_C)
        EEPROM_FACTORY_RECORD(Preheat,EEPROM_FACTORY_Preheat)
#undef EEPROM_FACTORY_Preheat
#define EEPROM_FACTORY_ZOffset(X) \
            X(F_RF_Z_OFFSET,0)
        EEPROM_FACTORY_RECORD(ZOffset,EEPROM_FACTORY_ZOffset)
#undef EEPROM_FACTORY_ZOffset
#define EEPROM_FACTORY_SenseOffset(X) \
            X(F_RF_MOD_SENSEOFFSET_OFFSET_MAX,SENSIBLE_PRESSURE_MAX_OFFSET) \
            X(F_RF_MOD_SENSEOFFSET_DIGITS,0) \
            X(F_RF_MOD_SENSEOFFSET_AUTOSTART,0) \
            X(F_RF_ZERO_DIGIT_STATE,1) \
            X(F_RF_DIGIT_CMP_STATE,1)
        EEPROM_FACTORY_RECORD(SenseOffset,EEPROM_FACTORY_SenseOffset)
#undef EEPROM_FACTORY_SenseOffset
#define EEPROM_FACTORY_Pressure(X) \
            X(F_RF_EMERGENCYPAUSEDIGITSMIN,uint32_t(EMERGENCY_PAUSE_DIGITS_MIN)) \
            X(F_RF_EMERGENCYPAUSEDIGITSMAX,EMERGENCY_PAUSE_DIGITS_MAX) \
            X(F_RF_EMERGENCYZSTOPDIGITSMIN,uint16_t(EMERGENCY_STOP_DIGITS_MIN)) \
            X(F_RF_EMERGENCYZSTOPDIGITSMAX,EMERGENCY_STOP_DIGITS_MAX)
        EEPROM_FACTORY_RECORD(Pressure,EEPROM_FACTORY_Pressure)
#undef EEPROM_FACTORY_Pressure
        case Scan:
            w.u8(Field::F_RF_MOD_ZOS_SCAN_POINT_X,scanIndex_);
            w.u8(Field::F_RF_MOD_ZOS_SCAN_POINT_Y,scanIndex_);
            w.f32(Field::F_ZSCAN_START_MM,scanLift_);break;
#define EEPROM_FACTORY_Wobble(X) \
            X(F_RF_MOD_WOBBLE_FIX_PHASEXY,0) \
            X(F_RF_MOD_WOBBLE_FIX_AMPX,0) \
            X(F_RF_MOD_WOBBLE_FIX_AMPY1,0) \
            X(F_RF_MOD_WOBBLE_FIX_AMPY2,0)
        EEPROM_FACTORY_RECORD(Wobble,EEPROM_FACTORY_Wobble)
#undef EEPROM_FACTORY_Wobble
        case Reserved18:
            // No settings remain; retain the physical schema-5 record.
            memset(data,0,n);return true;
        case Lighting: {
            w.u8(Field::F_RF_CASE_LIGHT_MODE,CASE_LIGHTS_DEFAULT_ON);
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
            w.u8(Field::F_RF_FET1_MODE,HOTEND_COOLER_USES_PIN(X42_PIN)?0:FET1_DEFAULT_ON);
            w.u8(Field::F_RF_FET2_MODE,HOTEND_COOLER_USES_PIN(X44_PIN)?0:FET2_DEFAULT_ON);
            w.u8(Field::F_RF_FET3_MODE,FET3_IS_ACCESSORY?FET3_DEFAULT_ON:0);
#else
            w.u8(Field::F_RF_FET1_MODE,0);w.u8(Field::F_RF_FET2_MODE,0);w.u8(Field::F_RF_FET3_MODE,0);
#endif
            break;
        }
#define EEPROM_FACTORY_PartFan(X) \
            X(F_RF_PART_FAN_SPEED,PART_FAN_DEFAULT_PWM_SPEED_DIVISOR) \
            X(F_RF_PART_FAN_PWM_MIN,PART_FAN_PWM_MIN) \
            X(F_RF_PART_FAN_PWM_MAX,PART_FAN_PWM_MAX)
        EEPROM_FACTORY_RECORD(PartFan,EEPROM_FACTORY_PartFan)
#undef EEPROM_FACTORY_PartFan
#define EEPROM_FACTORY_System(X) \
            X(F_MAX_INACTIVE_TIME,uint32_t(MAX_INACTIVE_TIME)*1000) \
            X(F_STEPPER_INACTIVE_TIME,uint32_t(STEPPER_INACTIVE_TIME)*1000)
        EEPROM_FACTORY_RECORD(System,EEPROM_FACTORY_System)
#undef EEPROM_FACTORY_System
        default:return false;
        }
        return w.complete();
    }
};
#undef EEPROM_FACTORY_RECORD
#undef EEPROM_FACTORY_OFFSET
#undef EEPROM_FACTORY_VALUE
#undef EEPROM_FACTORY_MEMBER
#undef EEPROM_FACTORY_FLASH
}
