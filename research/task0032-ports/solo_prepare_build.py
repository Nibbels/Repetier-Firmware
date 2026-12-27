"""Isolated foreground timing probe on RF2000-X44. No production changes."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base
baseline=base.generate

def generate(src,tree,group,kind):
    baseline(src,tree,group,'plain')
    def at(file,old,new):
        path=tree/'Repetier'/file
        data=path.read_text()
        assert data.count(old)==1,(file,old)
        path.write_text(data.replace(old,new))
    if 'p' in kind:
        at('MotionPlanner.cpp', '''    if (queuedEntries < MOVE_CACHE_LOW && ticks < LOW_TICKS_PER_MOVE)
        ticks = LOW_TICKS_PER_MOVE - ((LOW_TICKS_PER_MOVE - ticks) * (queuedEntries - 2)) / (queuedEntries + 1);''','''    if (queuedEntries < MOVE_CACHE_LOW && ticks < LOW_TICKS_PER_MOVE) {
        // At depth three the weight is exactly 1/4. The subtraction is
        // still rounded first, and the original multiplication by 1
        // and division by 4 amount to an exact binary exponent shift.
        const float gap = LOW_TICKS_PER_MOVE - ticks;
        ticks = LOW_TICKS_PER_MOVE - (queuedEntries == 3 ? gap * 0.25f :
            (gap * (queuedEntries - 2)) / (queuedEntries + 1));
    }''')
    if 'g' in kind:
        at('Motion.cpp','''        float distanceSquared = axisDistanceMM[X_AXIS] * axisDistanceMM[X_AXIS]''','''        if (!conservativeUpper && !isZMove()) {
            // For a positive normal binary32 length d in [2^-63,2^64),
            // d*d remains normal and finite. The correctly rounded root
            // of that rounded square recovers d on an axis-aligned line.
            // Keep the upper metric and exceptional squares unchanged.
            const uint32_t x = MotionNumericDomain::bits(axisDistanceMM[X_AXIS]);
            const uint32_t y = MotionNumericDomain::bits(axisDistanceMM[Y_AXIS]);
            if ((!x || !y) && (x | y) >= 0x20000000UL && (x | y) < 0x5f800000UL) {
                lookahead.distance = RMath::max(MotionNumericDomain::floatFromBits(x | y), lookahead.distance);
                return;
            }
        }
        float distanceSquared = axisDistanceMM[X_AXIS] * axisDistanceMM[X_AXIS]''')
    if 'd' in kind:
        at('Printer.h','''    static INLINE float getDirectMM(uint8_t axis) {
        const DirectPosition* position = directPositionForSnapshot(axis);
        InterruptProtectedBlock lock;
        const int32_t target = position->target();
        lock.unprotect();
        return target * Printer::mmPerStep(axis);
    } // getDirectMM''','''    static INLINE int32_t directTargetSteps(uint8_t axis) {
        const DirectPosition* position = directPositionForSnapshot(axis);
        InterruptProtectedBlock lock;
        const int32_t target = position->target();
        lock.unprotect();
        return target;
    }
    static INLINE float getDirectMM(uint8_t axis) {
        return directTargetSteps(axis) * Printer::mmPerStep(axis);
    } // getDirectMM''')
        at('Printer.cpp','''    const float direct = getDirectMM(axis);
    const float endstop = softwareEndstopSteps(axis) * axisMMPerSteps_[axis];
    const double limit = endstop + 0.1;
    float targetMM = target.machineMM(axis);
    const float translated = targetMM + direct;
    if (!finite(targetMM) || !finite(target.remainderMM(axis)) ||
        !finite(direct) || !finite(endstop) || !finite(float(limit)) ||
        !finite(translated)) return false;''','''    const int32_t jog = directTargetSteps(axis);
    const int32_t stop = softwareEndstopSteps(axis);
    float targetMM = target.machineMM(axis);
    if (!finite(targetMM) || !finite(target.remainderMM(axis))) return false;
    // Without a direct offset or compensation, prove the point is
    // strictly below the software limit using a power-of-two lower bound.
    // 2^14 <= stop < 2^31 and 2^-126 <= scale < 2^96 imply a normal,
    // finite product >= scale*2^14, even after binary32 rounding.
    // The limit's extra 0.1 is positive and cannot overflow. The high
    // word test implies 0 <= target < scale*2^14. Keep all other cases
    // including signed zero, active jog and clamp on the original path.
    const uint16_t scale = uint16_t(bits(axisMMPerSteps_[axis]) >> 16);
    if (!jog && stop >= 16384 && scale >= 128 && scale < 223 * 128 &&
        uint16_t(bits(targetMM) >> 16) < scale + 14 * 128 &&
        !target.hasJogReference(axis) &&
        (axis == Z_AXIS || !bits(correction.offsetMM(axis))))
        return roundStep(targetMM * axisStepsPerMM_[axis],result);
    const float direct = jog * axisMMPerSteps_[axis];
    const float endstop = stop * axisMMPerSteps_[axis];
    const double limit = endstop + 0.1;
    const float translated = targetMM + direct;
    if (!finite(direct) || !finite(endstop) || !finite(float(limit)) ||
        !finite(translated)) return false;''')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or not sys.argv[4] or not set(sys.argv[4])<=set('pgd'):
        raise SystemExit('Supply clean-source-at-1b16d032, arduino-cli, new directory and pgd')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
