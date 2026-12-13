// Unit = sqrt(2) XY motor pitches. Host and standalone AVR probes only.
// For 1 <= major <= 64, minor <= major, k = ceil(512*g/sqrt(2)),
// where g is distance per primary step in motor pitches. k = 363..512.
PROBE uint8_t xyDiscount(uint8_t major, uint8_t minor) {
    const uint16_t norm2=uint16_t(major)*major+uint16_t(minor)*minor;
    const uint32_t below=(uint32_t(norm2)<<17)-1;
    return uint8_t(511-HAL::integerSqrt(int32_t(below))/major);
}
PROBE uint32_t normalizedPeriod(uint16_t d, uint8_t discount) {
    if (d<489) return (62500UL*(512u-discount)+d-1)/d;
    const uint16_t t=uint16_t(fromRoots(d));
    // ceil(t*k/512) = t - floor(t*(512-k)/512). Largest
    // high product plus carry <=255*149+148. No AVR long shift.
    const uint16_t carry=(uint16_t(uint8_t(t))*discount)>>8;
    const uint16_t upper=uint16_t(uint8_t(t>>8))*discount+carry;
    return t-(upper>>1);
}
