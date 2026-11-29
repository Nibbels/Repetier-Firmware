// Shared persisted-settings policy. Validate complete proposed payloads
// before EEPROM commit or publication, never normalize corrupt data in place.
// Bounds come from the established loader, panel, configured board and
// representable motion state; they are not a physical retrofit qualification.
#ifndef RF_EEPROM_ZONE_VALIDATION_H
#define RF_EEPROM_ZONE_VALIDATION_H
#include "EepromZoneCodec.h"
#include "EepromZoneStorage.h"
#include "ManualMotion.h"
#include "DisplayModes.h"
#include "MotionNumericDomain.h"
#include <math.h>
#include <float.h>

namespace EepromZones {
inline bool inRange(float v,float lo,float hi) {return v>=lo && v<=hi;}
// Match the exact persisted field width and signedness. Only typed
// bounds in the same representable domain may be passed to these helpers.
inline bool rangeU8(uint8_t v,uint8_t lo,uint8_t hi) {return v>=lo && v<=hi;}
inline bool rangeU16(uint16_t v,uint16_t lo,uint16_t hi) {return v>=lo && v<=hi;}
inline bool rangeI8(int8_t v,int8_t lo,int8_t hi) {return v>=lo && v<=hi;}
inline bool rangeI16(int16_t v,int16_t lo,int16_t hi) {return v>=lo && v<=hi;}
inline bool positive(float v,float hi) {return v>0 && v<=hi;}
inline Field shifted(Field f,uint8_t bytes) {return static_cast<Field>(address(f)+bytes);}
inline bool sensorSupported(uint8_t v) {
    switch(v) {
    case 0: case 1: case 2: case 3: case 4: case 8: case 9:
    case 10: case 11: case 12: case 13: case 14: case 53: case 60: case 100: return true;
    default:return false;
    }
}
inline bool validPreheat(uint16_t v,bool bed) {
    // The stored preference is independent of the currently commissioned
    // cutoff; target admission is a separate, dynamic check.
    return !v || (bed ? v>=UI_SET_MIN_HEATED_BED_TEMP && v<=140 && v<=UI_SET_MAX_HEATED_BED_TEMP
                      : v>=UI_SET_MIN_EXTRUDER_TEMP && v<=UI_SET_MAX_EXTRUDER_TEMP);
}
inline bool validThermal(BlockDecoder& d,Field p,Field i,Field gainD,Field min,
                         Field max,Field power,Field sensor,Field tag) {
    const float pg=d.f32(p), ig=d.f32(i), dg=d.f32(gainD);
    const uint8_t pwm=d.u8(power), type=d.u8(sensor);
    const uint8_t marker=d.u8(tag), tunedSensor=d.u8(shifted(tag,1)), tunedPower=d.u8(shifted(tag,2));
    return positive(pg,1000) && positive(ig,1000) && inRange(dg,0,100000)
        && d.u8(min)>0 && d.u8(max)>0 && (!pwm || pwm>=40) && sensorSupported(type)
        && ((marker==0 && !tunedSensor && !tunedPower)
            || (marker==0xA9 && type && pwm>=40 && tunedSensor==type && tunedPower==pwm));
}
inline bool validBlock(uint8_t id,const uint8_t* data,uint8_t n) {
    if(!id || id>Last || !data || n!=length(id)) return false;
    BlockDecoder d(id,data,n);
    bool ok=false;
    switch(id) {
    case Geometry: {
        const uint16_t jog=d.u16(Field::F_RF_MOD_Z_STEP_SIZE);
        const uint16_t stepSizes[]=ACCEPTABLE_STEP_SIZE_TABLE;
        ok=jog>=1 && jog<=stepSizes[NUM_ACCEPTABLE_STEP_SIZE_TABLE-1];
        for(uint8_t a=0;a<3;++a) {
            const float steps=d.f32(shifted(Field::F_XAXIS_STEPS_PER_MM,4*a));
            const float travel=d.f32(shifted(Field::F_X_LENGTH,4*a));
            const uint8_t mode=d.u8(shifted(Field::F_RF_MICRO_STEPS_X,a));
            // The six actual acceleration products are checked by the
            // coupled calibration preflight, not a second unrelated
            // worst-case multiplication here. Tool offsets require their
            // actual paired check, independently of this base geometry.
            ok &= mode<=8 && positive(travel,a==0?245.0f:2147483520.0f)
                && MotionNumericDomain::cartesianGeometry(steps,travel,0,
                    a==0?DEFAULT_MANUAL_MM_X:DEFAULT_MANUAL_MM_Y,a==2?Z_ENDSTOP_DRIVE_OVER:0);
        }
        break;
    }
    case Feedrates:
        ok=true;
        for(uint8_t a=0;a<3;++a) {
            const float speed=d.f32(shifted(Field::F_X_MAX_FEEDRATE,4*a));
            const float home=d.f32(shifted(Field::F_X_HOMING_FEEDRATE_PRINT,4*a));
            const float limit=a==0?MAX_FEEDRATE_X:a==1?MAX_FEEDRATE_Y:MAX_FEEDRATE_Z;
            ok &= positive(speed,limit) && positive(home,speed);
        }
        break;
    case Jerk:
        ok=inRange(d.f32(Field::F_MAX_XYJERK),1,33.3f) && inRange(d.f32(Field::F_MAX_ZJERK),.05f,2);
        break;
    case Acceleration:
        ok=true; // retired packing word is not a live setting
        for(uint8_t a=0;a<6;++a)
            ok &= inRange(d.f32(shifted(Field::F_X_MAX_ACCEL,4*a)),a%3==2?ACCELERATION_MIN_Z:ACCELERATION_MIN_XY,
                a%3==2?ACCELERATION_MAX_Z:ACCELERATION_MAX_XY);
        break;
    case MotorCurrent: {
        const uint8_t maxima[]=MOTOR_CURRENT_MAX;
        ok=true;
        for(uint8_t a=0;a<5;++a)
            ok &= rangeU8(d.u8(shifted(Field::F_RF_MOTOR_CURRENT,a)),MOTOR_CURRENT_MIN,maxima[a]);
        break;
    }
    case Extruder0Motion: case Extruder1Motion: {
        const uint8_t delta=(id-Extruder0Motion)*SlotSize;
        const uint8_t micro=d.u8(shifted(Field::F_RF_MICRO_STEPS_E0,delta));
        if(id==Extruder1Motion && NUM_EXTRUDER==1) {
            ok=micro<=8;
            for(uint8_t a=0;a<n-1;++a) ok &= data[a]==0;
            break;
        }
        const float feed=d.f32(shifted(Field::F_E0_MAX_FEEDRATE,delta));
        const float advance=d.f32(shifted(Field::F_E0_ADVANCE_L,delta));
        // Preserve the established speed and acceleration policy. The
        // old steps/mm ceiling was not a representation constraint;
        // validate the actual paired acceleration and jog/park products.
        const float steps=d.f32(shifted(Field::F_E0_STEPS_PER_MM,delta));
        const float accel=d.f32(shifted(Field::F_E0_MAX_ACCELERATION,delta));
        ok=positive(accel,10000)
            && MotionNumericDomain::toolCalibration(steps,accel,DEFAULT_MANUAL_MM_E,SCRIPT_RETRACT_MM)
            && positive(feed,99.99999f) && positive(d.f32(shifted(Field::F_E0_MAX_START_FEEDRATE,delta)),feed)
            && (advance==0 || inRange(advance,20,250)) && micro<=8
            && isfinite(d.f32(shifted(Field::F_E0_X_OFFSET,delta)))
            && isfinite(d.f32(shifted(Field::F_E0_Y_OFFSET,delta)));
        break;
    }
    case Hotend0: case Hotend1: {
        if(id==Hotend1 && NUM_EXTRUDER==1) {
            ok=true;for(uint8_t a=0;a<n;++a) ok &= data[a]==0;break;
        }
        const uint8_t delta=(id-Hotend0)*SlotSize;
        ok=validThermal(d,shifted(Field::F_E0_PID_PGAIN,delta),shifted(Field::F_E0_PID_IGAIN,delta),
            shifted(Field::F_E0_PID_DGAIN,delta),shifted(Field::F_E0_DRIVE_MIN,delta),
            shifted(Field::F_E0_DRIVE_MAX,delta),shifted(Field::F_E0_PID_MAX,delta),
            shifted(Field::F_E0_SENSOR_TYPE,delta),shifted(Field::F_PID_CALIBRATION_SLOT_0,delta));
        break;
    }
    case BedPid:
        ok=validThermal(d,Field::F_BED_PID_PGAIN,Field::F_BED_PID_IGAIN,Field::F_BED_PID_DGAIN,
            Field::F_BED_DRIVE_MIN,Field::F_BED_DRIVE_MAX,Field::F_BED_PID_MAX,
            Field::F_RF_HEATED_BED_SENSOR_TYPE,Field::F_PID_CALIBRATION_SLOT_2);
        break;
    case BedSafety: {
        const uint8_t v=d.u8(Field::F_NEW_BED_EMERGENCY_C);ok=!v || (v>=40 && v<=150);break;
    }
    case Preheat:
        ok=validPreheat(d.u16(Field::F_RF_PREHEAT_A_BED),true)
            && validPreheat(d.u16(Field::F_RF_PREHEAT_B_BED),true)
            && validPreheat(d.u16(Field::F_RF_PREHEAT_A_HOTEND),false)
            && validPreheat(d.u16(Field::F_RF_PREHEAT_B_HOTEND),false);
        break;
    case ZOffset: {
        const int32_t v=int32_t(d.u32(Field::F_RF_Z_OFFSET));
        ok=v>=-10000 && v<=10000;break;
    }
    case SenseOffset:
        ok=rangeU16(d.u16(Field::F_RF_MOD_SENSEOFFSET_OFFSET_MAX),1,300)
            && d.u16(Field::F_RF_MOD_SENSEOFFSET_DIGITS)<=EMERGENCY_PAUSE_DIGITS_MAX
            && d.u8(Field::F_RF_MOD_SENSEOFFSET_AUTOSTART)<=1
            && rangeU8(d.u8(Field::F_RF_ZERO_DIGIT_STATE),1,2)
            && rangeU8(d.u8(Field::F_RF_DIGIT_CMP_STATE),1,2);
        break;
    case Pressure: {
        const int32_t pmin=int32_t(d.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMIN));
        const int32_t pmax=int32_t(d.u32(Field::F_RF_EMERGENCYPAUSEDIGITSMAX));
        const int16_t smin=int16_t(d.u16(Field::F_RF_EMERGENCYZSTOPDIGITSMIN));
        const int16_t smax=int16_t(d.u16(Field::F_RF_EMERGENCYZSTOPDIGITSMAX));
        ok=pmin>=EMERGENCY_PAUSE_DIGITS_MIN && pmax<=EMERGENCY_PAUSE_DIGITS_MAX && pmin<=pmax
            && smin>=EMERGENCY_STOP_DIGITS_MIN && smax<=EMERGENCY_STOP_DIGITS_MAX && smin<=smax && smin && smax;
        break;
    }
    case Scan: {
        // Same grid capacity formulas as RF.h; a zero index is the existing
        // unselected sentinel. Actual matrix extents must be checked later.
        const int xmax=(int(X_MAX_LENGTH_PRINT)-(NUM_EXTRUDER==2?0:20))/10+4;
        const int ymax=(int(Y_MAX_LENGTH)-35)/10+4;
        const uint8_t x=d.u8(Field::F_RF_MOD_ZOS_SCAN_POINT_X), y=d.u8(Field::F_RF_MOD_ZOS_SCAN_POINT_Y);
        ok=(x==0 || (x>=(NUM_EXTRUDER==2?1:2) && x<xmax)) && (y==0 || (y>=2 && y<ymax))
            && inRange(d.f32(Field::F_ZSCAN_START_MM),.3f,6);
        break;
    }
    case Wobble:
        ok=rangeI8(int8_t(d.u8(Field::F_RF_MOD_WOBBLE_FIX_PHASEXY)),-100,101)
            && rangeI16(int16_t(d.u16(Field::F_RF_MOD_WOBBLE_FIX_AMPX)),-995,995)
            && rangeI16(int16_t(d.u16(Field::F_RF_MOD_WOBBLE_FIX_AMPY1)),-995,995)
            && rangeI16(int16_t(d.u16(Field::F_RF_MOD_WOBBLE_FIX_AMPY2)),-995,995);
        break;
    case Panel:
        ok=rangeU8(d.u8(Field::F_RF_MOVE_MODE_X),MOVE_MODE_SINGLE_STEPS,MOVE_MODE_SINGLE_MOVE)
            && rangeU8(d.u8(Field::F_RF_MOVE_MODE_Y),MOVE_MODE_SINGLE_STEPS,MOVE_MODE_SINGLE_MOVE)
            && rangeU8(d.u8(Field::F_RF_MOVE_MODE_Z),MOVE_MODE_SINGLE_STEPS,MOVE_MODE_SINGLE_MOVE)
            && rangeU8(d.u8(Field::F_RF_Z_MODE),1,3)
            && d.u8(Field::F_RF_MOVE_MODE_XY_KOSYS)<=1 && d.u8(Field::F_RF_MOVE_POSITION_FEEDRATE)<=1;
        break;
    case Lighting:
        ok=d.u8(Field::F_RF_CASE_LIGHT_MODE)<=1;
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
        ok &= d.u8(Field::F_RF_FET1_MODE)<=((FET1>=0 && !HOTEND_COOLER_USES_PIN(FET1))?1:0)
            && d.u8(Field::F_RF_FET2_MODE)<=((FET2>=0 && !HOTEND_COOLER_USES_PIN(FET2))?1:0)
            && d.u8(Field::F_RF_FET3_MODE)<=((FET3>=0 && CASE_FAN_PIN<0 && !HOTEND_COOLER_USES_PIN(FET3))?1:0);
#else
        ok &= !d.u8(Field::F_RF_FET1_MODE) && !d.u8(Field::F_RF_FET2_MODE) && !d.u8(Field::F_RF_FET3_MODE);
#endif
        break;
    case PartFan: {
        const uint8_t min=d.u8(Field::F_RF_PART_FAN_PWM_MIN),max=d.u8(Field::F_RF_PART_FAN_PWM_MAX);
        ok=d.u8(Field::F_RF_FAN_MODE)<=1 && rangeU8(d.u8(Field::F_RF_PART_FAN_SPEED),1,7)
            && min && max<255 && int(max)-int(min)>=16;break;
    }
    case System:
        ok=d.u32(Field::F_MAX_INACTIVE_TIME)<=0x7FFFFFFFUL
            && d.u32(Field::F_STEPPER_INACTIVE_TIME)<=0x7FFFFFFFUL;break;
    default:return false;
    }
    return ok && d.good();
}

// Geometry and acceleration are stored in separate blocks, but the
// planner consumes their product. Validate the actual six products;
// individual field bounds are not a proof of the derived Q18 domain.
constexpr uint32_t AxisCalibrationPair=blockBit(Geometry)|blockBit(Acceleration);
constexpr uint8_t GeometryPartners=blockBit(Acceleration)
#if NUM_EXTRUDER > 1
    |blockBit(Extruder0Motion)|blockBit(Extruder1Motion)
#endif
    ;
constexpr uint8_t GeometryGroup=blockBit(Geometry)|GeometryPartners;
static_assert(Extruder1Motion<8,"compact geometry dependency mask");
inline uint8_t geometryCounterparts(uint8_t id) {
    return id==Geometry?GeometryPartners:
        (blockBit(id)&GeometryPartners?blockBit(Geometry):0);
}
inline bool validAxisAccelerationPair(const uint8_t* geometry,const uint8_t* accel) {
    // Internal fixed-layout arrays only; both full payloads have been
    // individually checked before this function. Avoid repeated general
    // Field/address decoding for these adjacent fixed-width values.
    static_assert(address(Field::F_XAXIS_STEPS_PER_MM)==address(Geometry)+PayloadOffset &&
                  address(Field::F_ZAXIS_STEPS_PER_MM)==address(Field::F_XAXIS_STEPS_PER_MM)+8 &&
                  address(Field::F_X_MAX_ACCEL)==address(Acceleration)+PayloadOffset &&
                  address(Field::F_X_MAX_TRAVEL_ACCEL)==address(Field::F_X_MAX_ACCEL)+12 &&
                  address(Field::F_Z_MAX_TRAVEL_ACCEL)==address(Field::F_X_MAX_ACCEL)+20,
                  "axis calibration payload layout");
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "axis calibration payload requires a little endian target"
#endif
    for(uint8_t axis=0;axis<3;++axis) {
        float steps, print, travel;
        memcpy(&steps,geometry+4*axis,4);
        memcpy(&print,accel+4*axis,4);
        memcpy(&travel,accel+12+4*axis,4);
        if(!MotionNumericDomain::acceleration(print,steps) ||
           !MotionNumericDomain::acceleration(travel,steps)) return false;
    }
    return true;
}

// All offset-dependent geometry uses the same contract as live
// microstep/offset changes. Checking each actual tool separately
// suffices: the maximum absolute offset is one of these values.
inline bool validGeometryPartner(const uint8_t* geometry,uint8_t id,const uint8_t* partner) {
#if NUM_EXTRUDER > 1
    if(id!=Acceleration) {
        static_assert(address(Field::F_X_LENGTH)==address(Geometry)+PayloadOffset+12 &&
                      address(Field::F_E0_X_OFFSET)==address(Extruder0Motion)+PayloadOffset+20 &&
                      address(Field::F_E1_X_OFFSET)==address(Extruder1Motion)+PayloadOffset+20 &&
                      address(Field::F_E1_Y_OFFSET)==address(Field::F_E1_X_OFFSET)+4,
                      "geometry/tool payload layout");
        for(uint8_t axis=0;axis<2;++axis) {
            float steps,travel,offset;
            memcpy(&steps,geometry+4*axis,4);
            memcpy(&travel,geometry+12+4*axis,4);
            memcpy(&offset,partner+20+4*axis,4);
            // Base geometry already guarantees resolution, jog and
            // length. Only the additional tool-dependent sum remains.
            if(!MotionNumericDomain::xyHomingFits(steps,travel,fabsf(offset))) return false;
        }
        return true;
    }
#else
    (void)id;
#endif
    return validAxisAccelerationPair(geometry,partner);
}

// Only CRC-valid blocks are considered for semantic failure classification.
// Do not count the same corrupt block twice, or trust a partial read.
template<class Store> uint32_t semanticInvalid(Store& store,const Inspection& state,uint8_t* coupled=nullptr) {
    if(coupled) *coupled=0;
    uint32_t mask=0;
    if(!state.headerValid) return mask;
    uint8_t data[MaxPayload];
    for(uint8_t id=1;id<=Last;++id) {
        if((state.invalid|state.uncertain)&blockBit(id)) continue;
        const uint8_t n=length(id);
        if(!store.readBlock(id,data,n) || !validBlock(id,data,n)) mask|=blockBit(id);
    }
    const uint8_t unavailable=uint8_t(mask|state.invalid|state.uncertain);
    if(!(unavailable&blockBit(Geometry))) {
        uint8_t partner[MaxPayload];
        if(!store.readBlock(Geometry,data,length(Geometry))) mask|=blockBit(Geometry);
        else for(uint8_t id=Acceleration;id<=Extruder1Motion;++id) {
            const uint8_t bit=blockBit(id);
            if(!(GeometryPartners&bit) || (unavailable&bit)) continue;
            if(!store.readBlock(id,partner,length(id))) mask|=bit;
            else if(!validGeometryPartner(data,id,partner)) {
                const uint8_t pair=bit|blockBit(Geometry);
                mask|=pair;
                if(coupled) *coupled|=pair;
            }
        }
    }
    return mask;
}
}
#endif
