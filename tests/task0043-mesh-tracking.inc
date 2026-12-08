// Research only: conservative geometry drift between real mesh publications.
// This is an offline/host bound, not an installed runtime tolerance or ISR.
#include <algorithm>
#include <vector>

namespace {
struct TrackingSlope {
    uint32_t x=0,y=0; // upper bounds, Z steps per nominal XY step in Q16
    uint16_t relief=0;
};
static constexpr uint32_t trackingQ=65536UL;
static uint64_t abs64(int64_t v) { return v<0?uint64_t(-v):uint64_t(v); }
static uint32_t upperSlope(uint32_t d,uint32_t width) {
    assert(width);
    return uint32_t((uint64_t(d)*trackingQ+width-1)/width);
}
static uint32_t driftBound(const TrackingSlope& slope,uint32_t dx,uint32_t dy,bool rounding=true) {
    const uint64_t a=uint64_t(slope.x)*dx,b=uint64_t(slope.y)*dy;
    if(!a&&!b)return 0; // no motion along a nonconstant axis
    const uint64_t cap=uint64_t(slope.relief)*trackingQ;
    if(a>=cap||b>=cap)return slope.relief; // cap before sum, including full uint32 domain
    return std::min(uint32_t(slope.relief),uint32_t((a+b+trackingQ-1)/trackingQ)+(rounding?3:0));
}
struct TrackingCell {
    unsigned low,high;
    int32_t distance,width;
};
static TrackingCell cell(const int32_t (&axis)[3],int32_t p) {
    if(p<=axis[0])return {0,0,0,1};
    if(p>=axis[2])return {2,2,0,1};
    const unsigned i=p<=axis[1]?0:1;
    return {i,i+1,p-axis[i],axis[i+1]-axis[i]};
}
static int64_t exactNumerator(const uint16_t (&depth)[3][3],TrackingCell x,TrackingCell y) {
    // Independent continuous bilinear surface, before either integer truncation.
    return -(int64_t(depth[x.low][y.low])*(x.width-x.distance)*(y.width-y.distance)
        +int64_t(depth[x.high][y.low])*x.distance*(y.width-y.distance)
        +int64_t(depth[x.low][y.high])*(x.width-x.distance)*y.distance
        +int64_t(depth[x.high][y.high])*x.distance*y.distance);
}
static void loadTrackingGrid(const uint16_t (&depth)[3][3]) {
    assert(lineageMesh.begin({1,3,3,{40960000,0}})); // 32000 Z steps at 100/mm
    const int16_t coords[]={-1,0,2,-2,1,4};
    unsigned index=0;
    for(auto coordinate:coords)assert(lineageMesh.word(index++,uint16_t(coordinate)));
    for(const auto& row:depth)for(auto value:row)assert(lineageMesh.word(index++,value));
    assert(index==15&&lineageMesh.finish());lineageMesh.publishVerifiedGeometry(1);
    assert(lineageMesh.available());
}
static void task0043TrackingEnvelope() {
    const int32_t gx[]={-100,0,200},gy[]={-200,100,400}; // exact 100 steps/mm
    const uint16_t profiles[][3][3]={
        {{0,0,0},{0,0,0},{0,0,0}},
        {{0,7,12},{3,10,15},{10,17,22}},
        {{0,11,1},{18,2,23},{5,32,8}},
        {{0,64768,200},{64000,12345,0},{21,16000,60000}},
        {{0,20,1},{0,20,1},{0,20,1}},
        {{0,0,0},{3,3,3},{9,9,9}}
    };
    struct Point { int32_t x,y,shape; };
    unsigned points=0,rawSlopeMisses=0;
    uint64_t pairs=0;
    for(const auto& depth:profiles) {
        loadTrackingGrid(depth);
        TrackingSlope slope;
        for(unsigned x=0;x<3;++x)for(unsigned y=0;y<3;++y) {
            slope.relief=std::max(slope.relief,depth[x][y]);
            if(x<2)slope.x=std::max(slope.x,upperSlope(uint32_t(abs64(int32_t(depth[x+1][y])-depth[x][y])),gx[x+1]-gx[x]));
            if(y<2)slope.y=std::max(slope.y,upperSlope(uint32_t(abs64(int32_t(depth[x][y+1])-depth[x][y])),gy[y+1]-gy[y]));
        }
        assert(slope.relief==lineageMesh.reliefSteps());
        std::vector<Point> samples;
        for(int32_t x=-140;x<=240;x+=13)for(int32_t y=-230;y<=430;y+=23) {
            const int32_t shape=int32_t(lineageMesh.shapeCorrectionAt(x,y));
            const auto cx=cell(gx,x),cy=cell(gy,y);
            const int64_t den=int64_t(cx.width)*cy.width;
            assert(abs64(int64_t(shape)*den-exactNumerator(depth,cx,cy))<2*uint64_t(den));
            samples.push_back({x,y,shape});
        }
        points+=samples.size();
        for(const auto& a:samples)for(const auto& b:samples) {
            const uint32_t dx=uint32_t(abs64(int64_t(a.x)-b.x)),dy=uint32_t(abs64(int64_t(a.y)-b.y));
            const auto drift=abs64(int64_t(a.shape)-b.shape);
            assert(drift<=driftBound(slope,dx,dy));
            rawSlopeMisses+=drift>driftBound(slope,dx,dy,false);
            ++pairs;
        }
        // Saturation occurs before combining products, including extreme
        // displacement; no claim that these are physically reachable XY.
        assert(driftBound(slope,UINT32_MAX,UINT32_MAX)==slope.relief);
    }
    assert(rawSlopeMisses); // a slope alone is not an integer interpolation bound

    // Real publication/applied ledger under an explicitly fixed Z-only
    // correction context, with nominal XY movement supplied by the fixture.
    reset(50);Printer::layers.resetTracking(100);Printer::zOffset.steps=100;
    task0043Fence=SettleFence{};
    assert(lineageMesh.begin({1,2,2,{128000,0}}));
    const uint16_t words[]={0,100,0,100,0,0,100,100};
    for(uint16_t i=0;i<8;++i)assert(lineageMesh.word(i,words[i]));
    assert(lineageMesh.finish());lineageMesh.publishVerifiedGeometry(1);
    useLineageMesh=true;Printer::xyMotion.x=0;Printer::xyMotion.y=5000;
    recalculateZCompensation();settleCorrection();
    assert(motorPosition==150&&zMotion.task0043CorrectionSettled());
    Printer::xyMotion.x=600; // coordinates change before next publication
    assert(zMotion.correctionTarget()==100&&zMotion.task0043CorrectionSettled());
    assert(lineageMesh.shapeCorrectionAt(600,5000)==-6&&motorPosition-50==100);
    // Zero published debt is not a bound on local mesh error (6 steps here).
    assert(abs64(motorPosition-50-(100+lineageMesh.shapeCorrectionAt(600,5000)))==6);
    TrackingSlope slope;slope.x=upperSlope(100,10000);slope.relief=100;
    unsigned checks=0,maxDebt=0,maxError=0,maxBound=0;
    for(unsigned interval=0;interval<100;++interval) {
        recalculateZCompensation();
        const int32_t target=zMotion.correctionTarget(),x0=Printer::xyMotion.x;
        const auto debt=abs64(int64_t(target)-(motorPosition-50));
        assert(target==100+lineageMesh.shapeCorrectionAt(x0,5000));
        maxDebt=std::max(maxDebt,unsigned(debt));
        // Supplied per-visit travel bound 37 XY steps. Visit index is a
        // model chronology, not a physical time or Timer1 speed proof.
        for(unsigned age=1;age<=16;++age) {
            const int direction=((interval+age/5)%2)?1:-1;
            Printer::xyMotion.x+=direction*37;
            if(age%3==0)tick(); // partial correction, no nominal Z/direct move
            assert(abs64(int64_t(Printer::xyMotion.x)-x0)<=37*age);
            const auto residual=abs64(int64_t(target)-(motorPosition-50));
            assert(residual<=debt); // fixed-target pending correction cannot grow
            const auto ideal=100+lineageMesh.shapeCorrectionAt(Printer::xyMotion.x,5000);
            const auto error=abs64(int64_t(ideal)-(motorPosition-50));
            const auto bound=debt+driftBound(slope,37*age,0);
            assert(error<=bound);
            maxError=std::max(maxError,unsigned(error));maxBound=std::max(maxBound,unsigned(bound));
            ++checks;
        }
    }
    useLineageMesh=false;Printer::xyMotion.x=Printer::xyMotion.y=0;
    std::printf("Task0043 mesh tracking envelope: points=%u pairs=%llu slopeOnlyMisses=%u checks=%u maxDebt=%u maxError=%u maxBound=%u PASS\n",
        points,static_cast<unsigned long long>(pairs),rawSlopeMisses,checks,maxDebt,maxError,maxBound);
}
} // namespace
