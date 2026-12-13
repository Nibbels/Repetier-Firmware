// Host-only observation. Epoch is a Timer0 time in microseconds,
// optionally already past the 32-bit micros or millis rollover.
uint64_t diagonalRefillTicks();
unsigned long long epochUs;
unsigned lateOvf,lateStep,lateE,hold,initial,current,pulses,pendingTicks;
uint64_t lastEdge;
struct Record {
    uint32_t due,accepted,depth,vmax,refill,motor,sample,steps,elapsed,x,y,duration,reverse,e;
} rec[1000];
struct Edge { uint32_t gap,mask,rate,period; } edges[32000];
uint64_t instant() {
    return uint64_t(epochUs)+diagonalRefillTicks()/16;
}
uint32_t supplyMillis() {
    return epochUs==0 ? HAL::timeInMilliseconds() :
        uint32_t(((instant()-lateOvf)/1024)*1024/1000);
}
uint32_t micros() {
    return uint32_t(instant())&~3U;
}
