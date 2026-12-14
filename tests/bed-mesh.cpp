#include <cassert>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include "TwiTransfer.h"
#include "ExternalEeprom.h"
#include "GCode.h"
#include "BedCompensation.h"
#include "BedMesh.h"
#include "Eeprom.h"
#include "ExtrusionCompensation.h"
#include "PrintLayers.h"
#include "ScanSettings.h"
#include "ZOffset.h"
#include <random>
#include <cmath>
#include <string>

using byte = uint8_t;
#include "Constants.h"
// Storage runs in a foreground fixture; compile the actual observation owner
// used by profile/offset transactions rather than a second controller model.
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
constexpr int16_t EMERGENCY_PAUSE_DIGITS_MAX = 11000;
#include "SenseOffsetControl.h"
enum { COMPENSATION_MESH_MAX_X = 6, COMPENSATION_MESH_MAX_Y = 5 };
enum { I2C_ADDRESS_EXTERNAL_EEPROM = 0x50 };
// Pin physical format-10 layout independently of the working grid.
static_assert(BedMeshProfile::formatVersion==10 && BedMeshProfile::firstAddress==16384
    && BedMeshProfile::sectorSize==1536 && BedMeshProfile::pageSize==64
    && BedMeshProfile::selectorAddress==31744 && BedMeshProfile::maxSlots==9, "profile format");
#define PSTR(text) text

constexpr unsigned int sector = BedMeshProfile::sectorSize;
constexpr unsigned int payload = BedMeshProfile::firstAddress + BedMeshProfile::pageSize;
uint8_t eeprom[ExternalEeprom::capacity]{};
unsigned address = 0;
int readFailure = -1;
int writeFailure = -1;
unsigned payloadReads = 0;
unsigned writes = 0;
uint32_t busClock = 0;
unsigned busyPolls = 0, addressAttempts = 0, probes = 0, readTransfers = 0;
unsigned writeBusyPolls = 4;
bool missingChip = false;
bool writeProtected = false;
bool scanning = false;
unsigned serviceCalls = 0;
unsigned faultOnMeshServiceCall = 0;
struct SimulatedPowerCut {};
int cutAfter = -1, tornByte = -1;
bool cutWasInternal = false;
unsigned cutAddress = 0;
void persistedByte() { if (cutAfter == 0) throw SimulatedPowerCut(); if (cutAfter > 0) --cutAfter; }
void writePhysicalByte(uint8_t& byte, uint8_t value, bool internal, unsigned location) {
    if (!cutAfter) {
        cutWasInternal=internal;
        cutAddress=location;
        if (tornByte>=0) value=uint8_t(tornByte);
    }
    byte=value;
    persistedByte();
}
bool queueBusy = false;
unsigned bootEyeVisits=0;
struct UIDisplay {
    void serviceBootEye() { ++bootEyeVisits; }
} uid;
namespace PrintLine { bool hasLines() { return queueBusy; } bool directMoveActive() { return false; } }
namespace TemperatureController { bool autotuneActive() { return false; } }
namespace HAL {
uint32_t timeInMilliseconds() { return busClock; }
void delayMilliseconds(unsigned int) { assert(false && "no fixed EEPROM delay"); }
}
namespace Printer {
ZOffset zOffset;
SenseOffsetControl senseOffsetControl{180};
float axisLengthMM[3] = {50, 40, 200};
float axisStepsPerMM[3] = {100, 100, 100};
float stepsPerMm(uint8_t axis) { return axisStepsPerMM[axis]; }
float axisLengthMm(uint8_t axis) { return axisLengthMM[axis]; }
void setAxisLengthMm(uint8_t axis, float value) { axisLengthMM[axis] = value; }

bool debugErrors() { return true; }
bool debugInfo() { return false; }
bool injectedFault=false, compensation=false;
struct { bool isIdle() { return !injectedFault; } bool machineFaulted() { return injectedFault || emergencyLocked(); } bool emergencyLocked() { return injectedFault; } } printJob;
struct { bool blocksCalibration() { return false; } } pause;
void disableCMPnow(bool wait) { assert(wait); compensation=false; }
void enableCMPnow() { compensation=!injectedFault; }
}
namespace Com {
constexpr const char* tError = "error";
std::string line, lastLine;
unsigned completeLines = 0;
void println() { lastLine = line; line.clear(); ++completeLines; }
void printF(const char* text) { line += text; }
void printFLN(const char* text) { printF(text); println(); }
void printFLN(const char* text, int value) { printF(text); line += std::to_string(value); println(); }
template<typename... T> void printF(T...) {}
template<typename... T> void printFLN(T...) {}
}
class GCodeInput {
public:
    static void keepAlive(int state) { assert(state == Processing); }
    static GCode command(uint16_t m, uint16_t fields, int32_t slot=0, float z=0, uint16_t extra=0) {
        GCode c{};
        c.M=m; c.params=fields|2; c.params2=extra; c.S=slot; c.Z=z;
        return c;
    }
};
bool isAnyScanRunning() { return scanning; }

TwiTransfer* TwiTransfer::active_ = nullptr;
void TwiTransfer::finishActive() {}

static bool addressAcknowledged(uint32_t now) {
    assert(now == busClock);
    ++busClock; // One synthetic millisecond per transaction, including STOP.
    ++addressAttempts;
    if (busyPolls) {
        --busyPolls;
        return false;
    }
    return !missingChip;
}

bool TwiTransfer::probe(uint8_t device, uint32_t now) {
    assert(device == I2C_ADDRESS_EXTERNAL_EEPROM);
    ++probes;
    state_ = addressAcknowledged(now) ? State::Done : State::AddressNack;
    return true;
}

bool TwiTransfer::writeBuffer(uint8_t device, uint8_t* bytes, uint8_t length, uint32_t now) {
    assert(device == I2C_ADDRESS_EXTERNAL_EEPROM && length >= 2 && length <= 66);
    if (!addressAcknowledged(now)) {
        state_ = State::AddressNack;
        return true;
    }
    address = (unsigned(bytes[0]) << 8) | bytes[1];
    assert(address < sizeof(eeprom));
    state_ = State::Done;
    if (length > 2) {
        assert((address % 64) + length - 2 <= 64 && address + length - 2 <= sizeof(eeprom));
        ++writes;
        for (uint8_t i = 2; i < length; ++i) {
            const unsigned pos = address + i - 2;
            if (int(pos) == writeFailure) {
                state_ = State::Error;
                break;
            }
            if (!writeProtected) {
                // A reset may occur at any byte, and a busy program may
                // outlive the simulated MCU reset.
                busyPolls = writeBusyPolls;
                writePhysicalByte(eeprom[pos], bytes[i], false, pos);
            }
        }
    }
    return true;
}

bool TwiTransfer::readBuffer(uint8_t device, uint8_t* data, uint8_t length, uint32_t now) {
    assert(device == I2C_ADDRESS_EXTERNAL_EEPROM && length && length <= 64 && address + length <= sizeof(eeprom));
    assert(now == busClock && !busyPolls && !missingChip);
    ++busClock;
    ++readTransfers;
    state_ = State::Done;
    for (uint8_t i = 0; i < length; ++i) {
        if (address + i >= payload)
            ++payloadReads;
        if (int(address + i) == readFailure) {
            state_ = State::Error;
            break;
        }
        data[i] = eeprom[address + i];
    }
    return true;
}

// This bus adapter completes each transaction synchronously. The actual
// bounded-wait loop is separately exercised by the TWI register fixture.
void TwiTransfer::service(uint32_t) { assert(false && "synchronous bus adapter"); }
void TwiTransfer::cancel() { assert(false && "synchronous bus adapter"); }

float scanStartLiftMm() { return 5.0f; }

namespace GCodeCommands {
unsigned syntaxErrors = 0;
void showInvalidSyntax(unsigned int command) {
    assert(command == 3902 || command == 3009);
    ++syntaxErrors;
}
}

namespace Calibration {
short fastApproachStepsAt(float stepsPerMm) { return short(stepsPerMm * -0.02f); }
}

void EEPROM::meshTransferFault() { Printer::injectedFault=true; }
bool EEPROM::serviceMeshIO(bool frameActive) {
    // All transactions in this fixture complete synchronously.
    assert(!frameActive);
    ++serviceCalls;
    if (serviceCalls == faultOnMeshServiceCall)
        Printer::injectedFault = true;
    return !Printer::injectedFault && !Printer::printJob.emergencyLocked();
}
#include "bed-mesh-firmware.inc"

static void acquireGrid(uint8_t nx, uint8_t ny, int16_t firstX=10, int16_t firstY=10) {
    workingMesh.beginScanGrid();
    for (uint8_t x=1; x<=nx; ++x) {
        workingMesh.recordScanColumn(x, firstX+10*(x-1));
        for (uint8_t y=1; y<=ny; ++y)
            workingMesh.recordScanPoint(x,y,firstY+10*(y-1),int16_t(9-6*int(x)-4*int(y)));
    }
}

// Independent legacy-padded oracle: materialize the old constant boundary
// copies in the TEST ONLY, then evaluate by wide integer interpolation.
// Same X-then-Y truncation as the pinned format-9 geometry at 53b407cc.
static void clampedMeasuredGrid() {
    struct Axis {
        int32_t mm[5];
        uint8_t source[5];
        uint8_t count;
    };
    const auto padded=[](int16_t first, int16_t length, int16_t stride, uint8_t count) {
        Axis a{};
        if(first>0) {a.mm[a.count]=0; a.source[a.count++]=1;}
        for(uint8_t i=1;i<=count;++i) {
            a.mm[a.count]=(first+stride*(i-1))*100;
            a.source[a.count++]=i;
        }
        if(a.mm[a.count-1]<length*100) {
            a.mm[a.count]=length*100; a.source[a.count++]=count;
        }
        return a;
    };
    const auto interpolate=[](const Axis& a,int32_t at,const int32_t* v) {
        if(at<=a.mm[0])return v[0];
        for(uint8_t i=1;i<a.count;++i) if(at<=a.mm[i])
            return v[i-1]+int32_t(int64_t(v[i]-v[i-1])*(int64_t(at)-a.mm[i-1])/
                                 (a.mm[i]-a.mm[i-1]));
        return v[a.count-1];
    };
    const int16_t shape[3][3]={{-32768,123,-321},{32766,-17,441},{-111,2731,-1234}};
    unsigned comparisons=0;
    for(int16_t firstX:{0,10}) for(int16_t firstY:{0,10})
        for(bool trailingX:{false,true}) for(bool trailingY:{false,true}) {
            const int16_t lenX=firstX+20+(trailingX?7:0);
            const int16_t lenY=firstY+20+(trailingY?9:0);
            Printer::setAxisLengthMm(X_AXIS,lenX);
            Printer::setAxisLengthMm(Y_AXIS,lenY);
            workingMesh.beginScanGrid();
            for(uint8_t x=1;x<=3;++x) {
                workingMesh.recordScanColumn(x,firstX+10*(x-1));
                for(uint8_t y=1;y<=3;++y)
                    workingMesh.recordScanPoint(x,y,firstY+10*(y-1),shape[x-1][y-1]);
            }
            assert(workingMesh.prepareGrid()==0);
            assert(workingMesh.maxIndex(X_AXIS)==3 && workingMesh.maxIndex(Y_AXIS)==3);
            assert(workingMesh.highestZSteps()==32766 && workingMesh.lowestZSteps()==-32768);
            for(uint8_t x=1;x<=3;++x) for(uint8_t y=1;y<=3;++y)
                assert(workingMesh.entry(x,y)==shape[x-1][y-1]);
            const Axis ax=padded(firstX,lenX,10,3), ay=padded(firstY,lenY,10,3);
            for(int32_t x=-1;x<=lenX*100+100;x+=37)
                for(int32_t y=-1;y<=lenY*100+100;y+=41) {
                    int32_t rows[5];
                    for(uint8_t j=0;j<ay.count;++j) {
                        int32_t values[5];
                        for(uint8_t i=0;i<ax.count;++i)
                            values[i]=shape[ax.source[i]-1][ay.source[j]-1];
                        rows[j]=interpolate(ax,x,values);
                    }
                    assert(workingMesh.depthAt(x,y)==interpolate(ay,y,rows));
                    ++comparisons;
                }
            for(uint8_t x=1;x<=3;++x) for(uint8_t y=1;y<=3;++y)
                assert(workingMesh.depthAt((firstX+10*(x-1))*100,(firstY+10*(y-1))*100)==shape[x-1][y-1]);
            assert(workingMesh.depthAt(INT32_MIN,INT32_MIN)==shape[0][0]);
            assert(workingMesh.depthAt(INT32_MAX,INT32_MAX)==shape[2][2]);
            assert(workingMesh.depthAt(INT32_MIN,INT32_MAX)==shape[0][2]);
            assert(workingMesh.depthAt(INT32_MAX,INT32_MIN)==shape[2][0]);
        }
    Printer::setAxisLengthMm(X_AXIS,50);
    Printer::setAxisLengthMm(Y_AXIS,40);
    workingMesh.clearWorking();
    std::printf("%u legacy-padded vs measured-only integer interpolation comparisons\n",comparisons);
}

static void actualProfileGridRoundTrip() {
    using namespace BedMeshProfile;
    // Real page transport and real working-grid codec; no separate fake
    // shape implementation. The old format-9 evidence is pinned in the task record.
    struct PageIO {
        bool read(uint16_t pos, uint8_t* bytes, uint8_t count) {
            return ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM, pos, bytes, count);
        }
        bool writePage(uint16_t pos, const uint8_t* bytes, uint8_t count) {
            return ExternalEeprom::writePage(I2C_ADDRESS_EXTERNAL_EEPROM, pos, bytes, count);
        }
    } io;
    Store<PageIO> store(io);
    acquireGrid(3, 3);
    assert(!workingMesh.prepareGrid());
    const float zScale = Printer::stepsPerMm(Z_AXIS);
    Header header{3, 3, 3, {0, 15}};
    assert(stepsToFine(workingMesh.highestZSteps(), zScale, header.offset.referenceFine));
    uint16_t shape[15];
    for (uint16_t i=0; i<15; ++i) shape[i]=workingMesh.profileWord(i);
    const auto initialRelief=workingMesh.reliefSteps();
    const auto initialReference=workingMesh.highestZSteps();
    const long depth=workingMesh.depthAt(1500, 1700);
    Verified saved{}, loaded{};
    assert(store.save(header, workingMesh, saved));
    assert(store.select(header.slot));
    const auto writesBefore=writes;
    assert(workingMesh.readVerifiedProfile(store, header.slot, loaded)==Result::Ok);
    assert(!workingMesh.available()); // CRC alone does not publish geometry.
    ZOffset offset;
    assert(offset.setPersistentOffset(loaded.header.offset,zScale));
    workingMesh.publishVerifiedGeometry(header.slot);
    assert(workingMesh.available() && workingMesh.activeSlot()==3);
    assert(workingMesh.highestZSteps()==initialReference && workingMesh.reliefSteps()==initialRelief);
    assert(workingMesh.depthAt(1500,1700)==depth);
    for (uint16_t i=0; i<15; ++i) assert(workingMesh.profileWord(i)==shape[i]);

    // Same-slot normalization must program the header once, not the shape,
    // and leave the actual ZOffset owner's whole-step output unchanged.
    auto next=offset.persistentOffset();
    const auto target=offset.effectiveSteps();
    assert(next.normalize());
    assert(store.saveOffset(loaded,next,saved) && writes==writesBefore+1);
    assert(offset.setPersistentOffset(saved.header.offset,zScale) && offset.effectiveSteps()==target);
    assert(workingMesh.readVerifiedProfile(store,3,loaded)==Result::Ok);
    assert(!workingMesh.available());
    workingMesh.publishVerifiedGeometry(3);
    for (uint16_t i=0; i<15; ++i) assert(workingMesh.profileWord(i)==shape[i]);
    assert(workingMesh.reliefSteps()==initialRelief);

    const uint16_t pos=slotAddress(3)+pageSize+7;
    eeprom[pos]^=1;
    assert(workingMesh.readVerifiedProfile(store,3,loaded)==Result::Invalid && !workingMesh.available());
    eeprom[pos]^=1;
    assert(workingMesh.readVerifiedProfile(store,3,loaded)==Result::Ok);
    readFailure=pos;
    assert(workingMesh.readVerifiedProfile(store,3,loaded)==Result::TransportFault && !workingMesh.available());
    readFailure=-1;
    // Restore fixture selection and erase only the private test region.
    assert(workingMesh.selectSlot(1));
    workingMesh.clearWorking();
    std::memset(eeprom+firstAddress,0xff,ExternalEeprom::capacity-firstAddress);
    payloadReads=0;
}

static void wideGeometry() {
    using namespace BedCompensation;
    static_assert(PrintLayers::fadeMultiplier == 20, "fixed automatic fade");
    const int32_t top=32767, bottom=-32768;
    const int32_t start=65535, end=start+20*(top-bottom);
    constexpr int32_t maxRatioUnits=419430;
    const auto reader=[&] { return bottom; };
    // These are actual formerly overflowing signed32 products, not a
    // widened host long accidentally hiding the AVR defect.
    Geometry g{start+1,start,end,1,INT32_MAX,top};
    auto r=calculate(g,reader);
    assert(r.zCorrectionSteps==bottom+1);
    assert(ExtrusionCompensation::prepareRatio(r.extraExtrusionPerStep)<=maxRatioUnits);
    g={end,start,end,-INT32_MAX,INT32_MAX,top};
    r=calculate(g,reader);
    assert(r.zCorrectionSteps==top);
    assert(ExtrusionCompensation::prepareRatio(r.extraExtrusionPerStep)<=maxRatioUnits);
    assert(ExtrusionCompensation::prepareRatio(crossingRatio(65535,1310700,UINT32_MAX,UINT32_MAX))==maxRatioUnits);
    assert(scaledDelta(-65535,65535,65535)==-65535);
    assert(scaledDelta(-65535,65536,65536)==-65535);
    assert(scaledDelta(65535,UINT32_MAX,UINT32_MAX)==65535);
    // Every nonzero signed16 relief attains the same quantized maximum.
    for (int32_t relief=1; relief<=65535; ++relief)
        assert(ExtrusionCompensation::prepareRatio(extrusionRatio(relief,20*relief))==maxRatioUnits);

    // Exercise actual two-dimensional interpolation at representable
    // large coordinates, not only the isolated arithmetic helper.
    // 65535*125000000 cannot fit signed32 or unsigned32.
    const float savedScale=Printer::axisStepsPerMM[X_AXIS];
    Printer::axisStepsPerMM[X_AXIS]=25000.0f;
    workingMesh.beginScanGrid();
    workingMesh.recordScanColumn(1, 10000);
    workingMesh.recordScanColumn(2, 20000);
    workingMesh.recordScanPoint(1, 1, 10, -32768);
    workingMesh.recordScanPoint(2, 1, 10, 32767);
    workingMesh.recordScanPoint(1, 2, 20, 32767);
    workingMesh.recordScanPoint(2, 2, 20, -32768);
    // Format-9 loads admit INT16_MAX as data (not as a raw scan point).
    // Normalization must preserve the complete 65535-step unsigned relief.
    workingMesh.normalizeRawGrid();
    assert(workingMesh.reliefSteps() == UINT16_MAX);
    assert(workingMesh.profileWord(4) == UINT16_MAX && workingMesh.profileWord(5) == 0
        && workingMesh.profileWord(6) == 0 && workingMesh.profileWord(7) == UINT16_MAX);
    assert(workingMesh.depthAt(375000000,1000)==-1);
    assert(workingMesh.depthAt(375000000,2000)==0);
    assert(workingMesh.depthAt(375000000,1500)==-1);
    assert(workingMesh.depthAt(250000000,1500)==-1);
    assert(workingMesh.depthAt(500000000,1500)==0);
    Printer::axisStepsPerMM[X_AXIS]=savedScale;
    workingMesh.clearWorking();
    std::mt19937 rng(320039);
    for(unsigned i=0;i<200000;++i) {
        const int32_t relief=1+int32_t(rng()%65535);
        const int32_t rise=int32_t(rng()%(relief+1));
        const int32_t fade=relief*20;
        const int32_t before=int32_t(rng()%65536);
        const int32_t after=before+fade;
        const int32_t depth=top-rise;
        const uint32_t width=1+uint32_t(rng()%UINT32_MAX);
        const uint32_t distance=uint32_t(rng()%width);
        for(int32_t delta:{rise,-rise}) {
            const int32_t expected=int32_t((int64_t(delta)*distance)/width);
            assert(scaledDelta(delta,distance,width)==expected);
        }
        const int32_t z=before+1+int32_t(rng()%(fade-1));
        const uint32_t layerSpan=1+uint32_t(rng()%UINT32_MAX);
        const uint32_t overlap=uint32_t(rng()%layerSpan)+1;
        const float ratio=crossingRatio(rise,fade,overlap,layerSpan);
        assert(ExtrusionCompensation::prepareRatio(ratio)<=maxRatioUnits);
        const long double exact=static_cast<long double>(rise)*overlap/
                                (static_cast<long double>(fade)*layerSpan);
        assert(std::abs(static_cast<long double>(ratio)-exact)<=1e-8L);
        if(uint64_t(rise)*overlap<=INT32_MAX && uint64_t(fade)*layerSpan<=INT32_MAX)
            assert(ratio==float(int32_t(rise*int32_t(overlap)))/
                          float(int32_t(fade*int32_t(layerSpan))));
        const Geometry mid{z,before,after,before,before+1,top};
        const auto m=calculate(mid,[&]{return depth;});
        const int32_t expected=top+int32_t(int64_t(-rise)*(after-z)/fade);
        assert(m.zCorrectionSteps==expected && depth<=expected && expected<=top);
        assert(ExtrusionCompensation::prepareRatio(m.extraExtrusionPerStep)<=maxRatioUnits);
    }
}

static void bootMesh() {
    Printer::injectedFault = false;
    Printer::compensation = false;
    Printer::zOffset.setPersistentOffset({0,0},0,Printer::stepsPerMm(Z_AXIS));
    workingMesh.restoreAtStartup(false);
}

static void saveMeasured(uint8_t slot, uint8_t nx=3, uint8_t ny=3) {
    assert(workingMesh.selectSlot(slot));
    acquireGrid(nx,ny);
    assert(!workingMesh.prepareGrid());
    assert(!workingMesh.profileReady() && workingMesh.normalized());
    assert(workingMesh.saveScannedGrid());
    assert(workingMesh.profileReady() && workingMesh.available());
}

static void profileLifecycle() {
    using namespace BedMeshProfile;
    using namespace GCodeCommands::Calibration;
    std::memset(eeprom,0xff,sizeof(eeprom));
    // Preserve all legacy bytes, including an old format and selector.
    eeprom[0]=0; eeprom[1]=9; eeprom[4]=0; eeprom[5]=7;
    uint8_t legacy[firstAddress];
    std::memcpy(legacy,eeprom,sizeof(legacy));
    unsigned lines = Com::completeLines;
    bootMesh();
    assert(Com::completeLines == lines + 1 &&
           Com::lastLine == "Bed mesh has no valid slot selection. Select Off or scan a new mesh.");
    assert(!workingMesh.profileReady() && !workingMesh.available() && !Printer::compensation);
    assert(workingMesh.activeSlot()==1 && !Printer::zOffset.manualMicrometers());
    assert(!workingMesh.setManualOffset(50)); // cannot commission a missing measured grid
    assert(workingMesh.selectSlot(0) && workingMesh.profileReady() && !workingMesh.available());
    assert(workingMesh.setManualOffset(50));
    lines = Com::completeLines;
    bootMesh();
    assert(Com::completeLines == lines);
    assert(!workingMesh.activeSlot() && workingMesh.profileReady() && !workingMesh.available());
    assert(Printer::zOffset.manualMicrometers()==50 && Printer::zOffset.effectiveSteps()==5);
    lines = Com::completeLines;
    saveMeasured(1);
    assert(Com::completeLines == lines + 1 &&
           Com::lastLine == "Bed mesh profile unavailable. Select a valid profile or scan a new mesh.");
    assert(!Printer::zOffset.manualMicrometers());
    assert(workingMesh.highestZSteps()==-1 && workingMesh.reliefSteps()==20);
    const auto shapeStart=slotAddress(1)+pageSize;
    uint8_t shape[payloadCapacity];
    std::memcpy(shape,eeprom+shapeStart,sizeof(shape));
    assert(workingMesh.setManualOffset(15));
    const auto oldTarget=Printer::zOffset.effectiveSteps();
    unsigned previous=writes;
    assert(workingMesh.foldManualOffset(1) && writes==previous+1);
    assert(!Printer::zOffset.manualMicrometers() && Printer::zOffset.effectiveSteps()==oldTarget);
    assert(!std::memcmp(shape,eeprom+shapeStart,sizeof(shape)));
    previous=writes;
    assert(workingMesh.foldManualOffset(1) && writes==previous);
    bootMesh();
    assert(workingMesh.available() && Printer::zOffset.effectiveSteps()==oldTarget);
    // Exercise the runtime reload entrypoint as well as startup: it must
    // verify the selector and full payload without writing another page.
    previous=writes;
    assert(workingMesh.reload() && workingMesh.available());
    assert(writes==previous && Printer::zOffset.effectiveSteps()==oldTarget);
    const auto eyes=bootEyeVisits;
    workingMesh.restoreAtStartup(true);
    assert(workingMesh.available() && bootEyeVisits>eyes && writes==previous);
    assert(Printer::zOffset.effectiveSteps()==oldTarget);
    GCode query=GCodeInput::command(3009,0);
    selectBedMesh(&query);
    assert(Com::lastLine=="M3009: mesh 1" && writes==previous);
    GCode off=GCodeInput::command(3009,1024,-1);
    selectBedMesh(&off);
    assert(Com::lastLine=="M3009: mesh -1" && Printer::zOffset.manualMicrometers()==50);
    GCode select=GCodeInput::command(3009,1024,1);
    selectBedMesh(&select);
    assert(Com::lastLine=="M3009: mesh 1" && workingMesh.available() && !Printer::zOffset.manualMicrometers());

    // The full reference and user offset are one quantization. No
    // uncommitted target is exposed, and the 5um transfer is exact.
    Printer::zOffset.applySenseIncrement(Printer::zOffset.prepareSenseIncrement(200,300,100));
    const int32_t live=Printer::zOffset.effectiveSteps();
    assert(workingMesh.adjustManualOffset(5));
    assert(workingMesh.adjustManualOffset(-5));
    assert(Printer::zOffset.manualMicrometers()==5 && Printer::zOffset.senseMicrometers()==195);
    assert(Printer::zOffset.effectiveSteps()==live);
    assert(workingMesh.setManualOffset(150));
    const auto staticBefore=Printer::zOffset.persistentOffset();
    int32_t oldStatic;
    assert(staticBefore.effectiveSteps(0,100,oldStatic));
    previous=writes;
    auto result=workingMesh.applyZOffset(-20,0,500);
    assert(!result.overflow && !result.tooHigh && !result.writeFailed && !result.deltaSteps && writes==previous);
    assert(Printer::zOffset.manualMicrometers()==150);
    result=workingMesh.applyZOffset(-20,50,500);
    Offset expected=staticBefore;
    int32_t measuredFine, expectedSteps;
    assert(stepsToFine(-20,100,measuredFine) && expected.learn(measuredFine,50)
        && expected.effectiveSteps(0,100,expectedSteps));
    assert(!result.overflow && !result.tooHigh && !result.writeFailed && writes==previous+1);
    assert(workingMesh.highestZSteps()==expectedSteps && result.deltaSteps==expectedSteps-oldStatic);
    assert(!Printer::zOffset.manualMicrometers() && !Printer::zOffset.senseMicrometers());
    previous=writes;
    result=workingMesh.applyZOffset(-30,100,500);
    assert(!result.overflow && !result.tooHigh && !result.writeFailed && writes==previous+1
        && workingMesh.highestZSteps()==-30);
    assert(!std::memcmp(shape,eeprom+shapeStart,sizeof(shape)));

    // Invalid edits and measured reference overflow do not mutate a profile.
    previous=writes;
    assert(!workingMesh.setManualOffset(10001));
    assert(workingMesh.applyZOffset(500,100,100).tooHigh);
    assert(workingMesh.applyZOffset(INT32_MAX,100,500).overflow);
    assert(writes==previous && workingMesh.highestZSteps()==-30);
    assert(workingMesh.setManualOffset(-150));
    uint8_t source[sector];
    std::memcpy(source,eeprom+slotAddress(1),sizeof(source));
    const auto combined=Printer::zOffset.effectiveSteps();
    GCode copy=GCodeInput::command(3902,32|1024,2);
    lines = Com::completeLines;
    adjustBedMesh(&copy);
    assert(Com::completeLines == lines + 1);
    assert(Com::lastLine=="M3902: OK" && workingMesh.activeSlot()==2 && !Printer::zOffset.manualMicrometers());
    assert(Printer::zOffset.effectiveSteps()==combined);
    assert(!std::memcmp(source,eeprom+slotAddress(1),sizeof(source)));
    assert(workingMesh.selectSlot(1) && Printer::zOffset.manualMicrometers()==-150);

    for (GCode bad : {GCodeInput::command(3902,0),GCodeInput::command(3902,32,0,-0.1f),
         GCodeInput::command(3902,32|1024,0),GCodeInput::command(3902,1024,10),
         GCodeInput::command(3902,1024,2),GCodeInput::command(3902,32|1024|64,2),
         GCodeInput::command(3902,32|1024,2,0,4)}) {
        const auto errors=GCodeCommands::syntaxErrors;
        previous=writes;
        lines = Com::completeLines;
        adjustBedMesh(&bad);
        assert(Com::completeLines == lines); // syntax reporter is a separate stub
        assert(GCodeCommands::syntaxErrors==errors+1 && writes==previous);
    }
    previous=writes;
    const auto target=Printer::zOffset.effectiveSteps();
    const unsigned serviceBefore=serviceCalls;
    assert(workingMesh.reload() && serviceCalls>serviceBefore);
    assert(writes==previous && workingMesh.activeSlot()==1 && Printer::zOffset.effectiveSteps()==target);
    // Cancel via restricted service after reading the selector and header.
    // A terminal service result must abandon the live profile before payload access.
    const unsigned reads=readTransfers;
    faultOnMeshServiceCall=serviceCalls+4;
    assert(!workingMesh.reload() && Printer::injectedFault && !workingMesh.profileReady());
    assert(serviceCalls==faultOnMeshServiceCall && readTransfers==reads+2 && writes==previous);
    assert(!Printer::compensation && workingMesh.activeSlot()==1);
    faultOnMeshServiceCall=0;
    bootMesh();
    assert(workingMesh.available() && Printer::zOffset.effectiveSteps()==target && writes==previous);

    GCode transfer=GCodeInput::command(3902,32|1024,2);
    queueBusy=true;
    lines = Com::completeLines;
    adjustBedMesh(&transfer);
    assert(Com::completeLines == lines + 2 && Com::lastLine == "M3902: ERROR");
    assert(writes==previous && Printer::zOffset.manualMicrometers()==-150);
    queueBusy=false;scanning=true;
    assert(!workingMesh.foldManualOffset(2) && !workingMesh.selectSlot(2));
    assert(!workingMesh.setManualOffset(0) && !workingMesh.adjustManualOffset(5));
    adjustBedMesh(&transfer);
    assert(Com::lastLine=="M3902: ERROR");
    assert(writes==previous && workingMesh.activeSlot()==1);
    scanning=false;

    // Bad CRC is not a flat profile. The operator can select Off or rescan.
    eeprom[shapeStart+7]^=1;
    previous=writes;
    lines = Com::completeLines;
    assert(!workingMesh.reload());
    assert(Com::completeLines == lines + 1 &&
           Com::lastLine == "Bed mesh profile unavailable. Select a valid profile or scan a new mesh.");
    assert(!workingMesh.profileReady() && !Printer::compensation && !Printer::zOffset.manualMicrometers());
    assert(writes==previous);
    lines = Com::completeLines;
    bootMesh();
    assert(Com::completeLines == lines + 1 &&
           Com::lastLine == "Bed mesh profile unavailable. Select a valid profile or scan a new mesh.");
    assert(!workingMesh.profileReady() && !Printer::compensation);
    eeprom[shapeStart+7]^=1;bootMesh();
    assert(workingMesh.available() && Printer::zOffset.manualMicrometers()==-150);
    lines = Com::completeLines;
    eeprom[selectorAddress+7]^=1;bootMesh();
    assert(Com::completeLines == lines + 1 &&
           Com::lastLine == "Bed mesh has no valid slot selection. Select Off or scan a new mesh.");
    assert(!workingMesh.profileReady() && !Printer::compensation);
    eeprom[selectorAddress+7]^=1;bootMesh();
    assert(workingMesh.available());

    // A transport failure takes the modeled terminal fault path, never
    // the human missing/invalid-profile recommissioning message.
    for (unsigned failure : {selectorAddress, slotAddress(1)}) {
        lines = Com::completeLines;
        readFailure = int(failure);
        bootMesh();
        assert(Printer::injectedFault && !workingMesh.profileReady() && !Printer::compensation);
        assert(Com::completeLines == lines);
        readFailure = -1;
        bootMesh();
        assert(workingMesh.available() && Printer::zOffset.manualMicrometers()==-150);
        assert(Com::completeLines == lines);
    }
    writeProtected=true;
    assert(!workingMesh.setManualOffset(80) && Printer::injectedFault && !workingMesh.profileReady());
    writeProtected=false;bootMesh();
    assert(workingMesh.available() && Printer::zOffset.manualMicrometers()==-150);

    // Every external profile, including flat, is revoked by geometry reset.
    readFailure=slotAddress(2);
    assert(!workingMesh.invalidateAllStored());
    assert(!workingMesh.profileReady());
    readFailure=-1;
    assert(workingMesh.invalidateAllStored());
    previous=writes;
    assert(workingMesh.invalidateAllStored() && writes==previous);
    bootMesh();
    assert(!workingMesh.profileReady());
    assert(!std::memcmp(legacy,eeprom,sizeof(legacy)));
}

// Terminate at each restricted visit of a 5 um offset edit. The mock
// commits at STOP and NACKs during tWR. Startup must find only the fully
// verified old or new profile, never a live value from an aborted edit.
static void interruptedOffsetService() {
    using namespace BedMeshProfile;
    unsigned tested=0;
    for (uint8_t slot : {0,1}) {
        std::memset(eeprom,0xff,sizeof(eeprom));
        bootMesh();
        if (slot) saveMeasured(slot,2,2);
        else assert(workingMesh.selectSlot(0));
        assert(workingMesh.setManualOffset(25));
        uint8_t before[sizeof(eeprom)], after[sizeof(eeprom)];
        std::memcpy(before,eeprom,sizeof(eeprom));
        const auto start=serviceCalls;
        assert(workingMesh.adjustManualOffset(5));
        const auto visits=serviceCalls-start;
        assert(visits>4 && Printer::zOffset.manualMicrometers()==30);
        std::memcpy(after,eeprom,sizeof(eeprom));
        for (unsigned i=1;i<=visits;++i) {
            std::memcpy(eeprom,before,sizeof(eeprom));
            bootMesh();
            assert(workingMesh.profileReady() && Printer::zOffset.manualMicrometers()==25);
            const auto sent=writes;
            faultOnMeshServiceCall=serviceCalls+i;
            assert(!workingMesh.adjustManualOffset(5));
            assert(serviceCalls==faultOnMeshServiceCall && Printer::injectedFault);
            assert(!workingMesh.profileReady() && !Printer::zOffset.manualMicrometers());
            assert(writes==sent+(i>1));
            assert(!std::memcmp(eeprom,i>1?after:before,sizeof(eeprom)));
            faultOnMeshServiceCall=0;
            bootMesh();
            assert(workingMesh.activeSlot()==slot && workingMesh.profileReady());
            assert(workingMesh.available()==bool(slot) && writes==sent+(i>1));
            assert(Printer::zOffset.manualMicrometers()==(i>1?30:25));
            ++tested;
        }
    }
    std::printf("%u interrupted offset service and restart checks passed\n",tested);
}

static void interruptedProfileWrites() {
    using namespace BedMeshProfile;
    std::memset(eeprom,0xff,sizeof(eeprom));
    bootMesh();
    saveMeasured(1,2,2);
    assert(workingMesh.setManualOffset(-150));
    const int32_t expected=Printer::zOffset.effectiveSteps();
    uint8_t baseline[sizeof(eeprom)];
    std::memcpy(baseline,eeprom,sizeof(eeprom));
    unsigned cases=0;
    for (uint8_t target:{1,2}) {
        for (int torn:{-1,0,90,255}) {
            bool complete=false;
            for (int cut=0;cut<200 && !complete;++cut) {
                std::memcpy(eeprom,baseline,sizeof(eeprom));
                bootMesh();
                assert(workingMesh.available() && Printer::zOffset.effectiveSteps()==expected);
                tornByte=torn;cutAfter=cut;
                try {
                    assert(workingMesh.foldManualOffset(target));
                    complete=true;
                } catch (const SimulatedPowerCut&) {}
                cutAfter=tornByte=-1;
                bootMesh();
                if (workingMesh.profileReady()) {
                    assert(workingMesh.available() && Printer::zOffset.effectiveSteps()==expected);
                    assert(workingMesh.activeSlot()==1 || workingMesh.activeSlot()==target);
                } else {
                    assert(!Printer::compensation && !Printer::zOffset.manualMicrometers());
                }
                if (target==2)
                    assert(!std::memcmp(baseline+slotAddress(1),eeprom+slotAddress(1),sector));
                assert(!std::memcmp(baseline,eeprom,firstAddress));
                ++cases;
            }
            assert(complete);
        }
    }
    std::printf("%u actual profile-owner interrupted fold programs passed\n",cases);
}

static void rawGridAdmission() {
    using namespace BedMeshProfile;
    acquireGrid(1,3);
    assert(workingMesh.prepareGrid()!=0 && !workingMesh.profileReady());
    acquireGrid(3,1);
    assert(workingMesh.prepareGrid()!=0 && !workingMesh.profileReady());
    acquireGrid(2,2);
    workingMesh.recordScanPoint(1,1,10,BedMesh::missingScanPoint);
    assert(workingMesh.prepareGrid()!=0);
    workingMesh.recordScanPoint(1,1,10,0);
    assert(!workingMesh.prepareGrid() && !workingMesh.profileReady() && workingMesh.entry(1,1)==0);
    acquireGrid(2,2);
    workingMesh.recordScanColumn(2,10);
    assert(workingMesh.prepareGrid()!=0);
    acquireGrid(2,2);
    Printer::axisStepsPerMM[X_AXIS]=0.01f;
    assert(workingMesh.prepareGrid()!=0);
    Printer::axisStepsPerMM[X_AXIS]=100;
    acquireGrid(2,2);
    workingMesh.recordScanColumn(2,16384);
    Printer::axisStepsPerMM[X_AXIS]=131072.0f;
    assert(workingMesh.prepareGrid()!=0);
    Printer::axisStepsPerMM[X_AXIS]=100;
    acquireGrid(COMPENSATION_MESH_MAX_X-1,COMPENSATION_MESH_MAX_Y-1);
    assert(!workingMesh.prepareGrid());
    std::memset(eeprom,0xff,sizeof(eeprom));
    bootMesh();saveMeasured(1,2,2);
    acquireGrid(3,3);
    assert(!workingMesh.prepareGrid());
    Printer::injectedFault=true;
    const auto previous=writes;
    assert(!workingMesh.saveScannedGrid() && writes==previous && !workingMesh.profileReady());
    bootMesh();
    assert(workingMesh.available() && workingMesh.maxIndex(X_AXIS)==2 && workingMesh.maxIndex(Y_AXIS)==2);
    ProfileIO io{false}; ProfileStore store(io); Verified saved{};
    struct Source { uint16_t data[8]; uint16_t word(uint16_t i)const{return data[i];} } bad{{10,10,10,20,0,1,2,3}};
    assert(store.save({2,2,2,{0,0}},bad,saved) && store.select(2));
    bootMesh();
    assert(!workingMesh.profileReady() && workingMesh.activeSlot()==2);
    bad.data[1]=20;bad.data[4]=1;
    assert(store.save({2,2,2,{0,0}},bad,saved));
    bootMesh();
    assert(!workingMesh.profileReady()); // CRC-valid shape without a top
    bad.data[4]=0;
    assert(store.save({2,2,2,{0,0}},bad,saved));
    bootMesh();
    assert(workingMesh.available());
    readFailure=slotAddress(2)+pageSize+7;
    bootMesh();
    assert(Printer::injectedFault && !workingMesh.profileReady());
    readFailure=-1;bootMesh();
    assert(workingMesh.available());
}

static void externalEepromTransactions() {
    constexpr unsigned at = 64;
    uint8_t result[4] = {0xa5,0xaa,0xaa,0x5a};
    const unsigned beforeRead = readTransfers, beforeProbe = probes, beforeAddress = addressAttempts;
    eeprom[at] = 0x12;
    eeprom[at+1] = 0x34;
    assert(ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM, at, result+1, 2));
    assert(result[1]==0x12 && result[2]==0x34);
    assert(readTransfers == beforeRead+1 && probes == beforeProbe && addressAttempts == beforeAddress+1);
    // Retain busy retry across wrap. Block reads may fill scratch partially;
    // profile publication on error is independently denied by owner tests.
    busClock = UINT32_MAX-2;
    busyPolls = 4;
    assert(ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM, at, result+1, 2));
    assert(result[1]==0x12 && result[2]==0x34 && busClock==3 && !busyPolls);
    for (unsigned byte=0; byte<2; ++byte) {
        readFailure=at+byte;
        const unsigned before=addressAttempts;
        result[1]=0xab; result[2]=0xcd;
        assert(!ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM,at,result+1,2));
        assert(addressAttempts==before+1 && result[0]==0xa5 && result[3]==0x5a);
        assert(result[1]==(byte?0x12:0xab) && result[2]==0xcd);
    }
    readFailure=-1;
    const unsigned beforeMissing=addressAttempts;
    missingChip=true;
    assert(!ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM,at,result+1,2));
    assert(addressAttempts==beforeMissing+10);
    missingChip=false;
    const unsigned beforeWrites=writes,beforePoll=probes;
    const uint8_t value[]={0x45,0x67};
    assert(ExternalEeprom::writePage(I2C_ADDRESS_EXTERNAL_EEPROM,at,value,2));
    assert(writes==beforeWrites+1 && probes==beforePoll+5 && !busyPolls);
    assert(eeprom[at]==0x45 && eeprom[at+1]==0x67);
    // A data NACK can leave a partly written page. Never replay it.
    const uint8_t next[]={0x89,0xab};
    writeFailure=at+1;
    const unsigned beforeFailure=writes,beforeFailureProbe=probes;
    assert(!ExternalEeprom::writePage(I2C_ADDRESS_EXTERNAL_EEPROM,at,next,2));
    assert(writes==beforeFailure+1 && probes==beforeFailureProbe);
    assert(eeprom[at]==0x89 && eeprom[at+1]==0x67);
    writeFailure=-1;
    assert(ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM,at,result+1,2));
    assert(result[1]==0x89 && result[2]==0x67);
    // A programming timeout can still leave both page bytes durable.
    // Report failure, do not replay, and allow a later independent read.
    writeBusyPolls=12;
    const unsigned beforeTimeout=writes;
    assert(!ExternalEeprom::writePage(I2C_ADDRESS_EXTERNAL_EEPROM,at,value,2));
    assert(writes==beforeTimeout+1 && busyPolls==2);
    writeBusyPolls=4;
    assert(ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM,at,result+1,2));
    assert(result[1]==0x45 && result[2]==0x67 && writes==beforeTimeout+1);
    eeprom[at]=eeprom[at+1]=0xff;
}

static void pageTransactions() {
    constexpr unsigned at = 64;
    uint8_t data[64], result[64];
    for (uint8_t i = 0; i < sizeof(data); ++i) data[i] = i ^ 0xa7;
    const unsigned before = writes;
    assert(!ExternalEeprom::writePage(I2C_ADDRESS_EXTERNAL_EEPROM, at+1, data, 64));
    assert(!ExternalEeprom::writePage(I2C_ADDRESS_EXTERNAL_EEPROM, at, data, 0));
    assert(!ExternalEeprom::writePage(I2C_ADDRESS_EXTERNAL_EEPROM, 32767, data, 2));
    assert(!ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM, 32767, result, 2));
    assert(writes == before);
    assert(ExternalEeprom::writePage(I2C_ADDRESS_EXTERNAL_EEPROM, at, data, 64));
    assert(writes == before+1 && !busyPolls);
    assert(ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM, at, result, 64));
    assert(!std::memcmp(data, result, 64));
    assert(ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM, at+63, result, 2));
    assert(result[0] == data[63]);
    writeFailure = at+31;
    const unsigned beforeFault = writes;
    assert(!ExternalEeprom::writePage(I2C_ADDRESS_EXTERNAL_EEPROM, at, data, 64));
    assert(writes == beforeFault+1);
    writeFailure = -1;
    assert(ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM, at, result, 64));
    assert(!std::memcmp(data, result, 64));
    readFailure = at+31;
    assert(!ExternalEeprom::readBlock(I2C_ADDRESS_EXTERNAL_EEPROM, at, result, 64));
    readFailure = -1;
    std::memset(eeprom+at, 0xff, 64);
}

int main() {
    externalEepromTransactions();
    pageTransactions();
    clampedMeasuredGrid();
    wideGeometry();
    std::memset(eeprom,0xff,sizeof(eeprom));
    actualProfileGridRoundTrip();
    profileLifecycle();
    interruptedOffsetService();
    interruptedProfileWrites();
    rawGridAdmission();
}
