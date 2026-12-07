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
enum { COMPENSATION_MESH_MAX_X = 6, COMPENSATION_MESH_MAX_Y = 5 };
enum { I2C_ADDRESS_EXTERNAL_EEPROM = 0x50 };
// Independently pin the actual on-chip storage layout; do not mock addresses.
static_assert(BedMesh::Storage::formatVersion == 9 && BedMesh::Storage::sectorSize == 1536 &&
              BedMesh::Storage::globalFormatAddress == 0 && BedMesh::Storage::activeSlotAddress == 4 &&
              BedMesh::Storage::dimensionXOffset == 2 && BedMesh::Storage::payloadOffset == 28 &&
              BedMesh::maxSlots == 9, "external EEPROM format");
#define PSTR(text) text

constexpr unsigned int sector = BedMesh::Storage::sectorSize;
constexpr unsigned int payload = sector + BedMesh::Storage::payloadOffset;
uint8_t eeprom[ExternalEeprom::capacity]{};
unsigned address = 0;
int readFailure = -1;
int writeFailure = -1;
unsigned payloadReads = 0;
unsigned progressCalls = 0;
void meshProgress() { ++progressCalls; assert(payloadReads == progressCalls * 2); }
unsigned writes = 0;
uint32_t busClock = 0;
unsigned busyPolls = 0, addressAttempts = 0, probes = 0, readTransfers = 0;
unsigned writeBusyPolls = 4;
bool missingChip = false;
bool writeProtected = false;
bool scanning = false;
unsigned serviceCalls = 0;
bool faultOnMeshService = false;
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
bool queueBusy = false, printing = false, scanDuringDrain = false, cancelDrain = false;
bool attemptPanelHome=false, panelActionsExcluded=false;
unsigned nestedHomes=0;
struct UIDisplay {
    struct ScopedActionExclusion {
        bool previous;
        explicit ScopedActionExclusion(UIDisplay&):previous(panelActionsExcluded) { panelActionsExcluded=true; }
        ~ScopedActionExclusion(){panelActionsExcluded=previous;}
    };
} uid;
unsigned drainCalls = 0;
namespace Commands {
enum class MotionWait { AllOutputs }; enum class PauseWait { Cancel };
bool waitForMotion(MotionWait, PauseWait) {
    ++drainCalls;
    if (attemptPanelHome && !panelActionsExcluded) ++nestedHomes;
    if (cancelDrain)
        return false;
    queueBusy=false;
    if (scanDuringDrain) scanning=true;
    return true;
}
}
namespace PrintLine { bool hasLines() { return queueBusy; } bool directMoveActive() { return false; } }
namespace TemperatureController { bool autotuneActive() { return false; } }
int32_t savedManualOffset = 0;
unsigned offsetSaveAttempts = 0;
bool offsetSaveFails = false;
#ifdef MESH_ZONE_CUTS
namespace InternalFoldTest {
bool set(int32_t offset);
void initialize(int32_t offset);
int32_t restore(bool pending,bool& geometryInvalid);
void corruptIndependentGeometry();
void checkpoint();
void resetToCheckpoint();
}
bool realInternalStore=false;
#endif

namespace HAL {
uint32_t timeInMilliseconds() { return busClock; }
void delayMilliseconds(unsigned int) { assert(false && "no fixed EEPROM delay"); }
}
namespace Printer {
ZOffset zOffset;
float axisLengthMM[3] = {50, 40, 200};
float axisStepsPerMM[3] = {100, 100, 100};
float stepsPerMm(uint8_t axis) { return axisStepsPerMM[axis]; }
float mmPerStep(uint8_t axis) { return 1.0f / stepsPerMm(axis); }
float axisLengthMm(uint8_t axis) { return axisLengthMM[axis]; }
void setAxisLengthMm(uint8_t axis, float value) { axisLengthMM[axis] = value; }

bool debugErrors() { return true; }
bool debugInfo() { return false; }
bool blockAll=false, compensation=false;
struct { bool isIdle() { return !blockAll && !printing; } bool emergencyLocked() { return blockAll; } } printJob;
struct { bool blocksCalibration() { return false; } } pause;
void disableCMPnow(bool wait) { assert(wait); compensation=false; }
void enableCMPnow() { compensation=!blockAll; }
}
namespace Com {
constexpr const char* tError = "error";
constexpr const char* tSemiColon = ";";
std::string line, lastLine;
void println() { lastLine = line; line.clear(); }
void printF(const char* text) { line += text; }
void printFLN(const char* text) { printF(text); println(); }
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

bool TwiTransfer::waitBounded(uint32_t, uint8_t, bool (*)()) { return succeeded(); }

float scanStartLiftMm() { return 5.0f; }

namespace GCodeCommands {
unsigned syntaxErrors = 0;
void showInvalidSyntax(unsigned int command) {
    assert(command == 3902 || command == 3904 || command == 3009);
    ++syntaxErrors;
}
}

namespace Calibration {
short fastApproachStepsAt(float stepsPerMm) { return short(stepsPerMm * -0.02f); }
}

void EEPROM::meshTransferFault() { Printer::blockAll=true; }
void EEPROM::serviceMeshIO() {
    ++serviceCalls;
    if (faultOnMeshService)
        Printer::blockAll = true;
}
bool EEPROM::clearManualZOffset() {
    ++offsetSaveAttempts;
    if (offsetSaveFails)
        return false;
#ifdef MESH_ZONE_CUTS
    if (realInternalStore) {
        if (!InternalFoldTest::set(0))
            return false;
    } else
#endif
        persistedByte();
    savedManualOffset = 0;
    return true;
}

#include "bed-mesh-firmware.inc"

void storeWord(unsigned offset, uint16_t value) {
    eeprom[offset] = value >> 8;
    eeprom[offset + 1] = value;
}

void storeMesh(unsigned lastX, unsigned lastY) {
    storeWord(BedMesh::Storage::globalFormatAddress, BedMesh::Storage::formatVersion);
    storeWord(sector, BedMesh::Storage::formatVersion);
    storeWord(sector + BedMesh::Storage::dimensionXOffset, lastX);
    storeWord(sector + 4, lastY);
    unsigned offset = payload;
    for (unsigned x = 0; x <= lastX; ++x) {
        for (unsigned y = 0; y <= lastY; ++y) {
            int16_t value;
            if (!x && !y)
                value = BedMesh::Storage::formatVersion;
            else if (!y)
                value = 10 * x;
            else if (!x)
                value = 10 * y;
            else
                value = 9 - 6 * int(x) - 4 * int(y);
            storeWord(offset, value);
            offset += 2;
        }
    }
    payloadReads = 0;
}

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
    // shape implementation. The fixture still retains format-9 tests.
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
    // Restore legacy fixture selection and erase only the private test region.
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
    Printer::blockAll = false;
#ifdef MESH_ZONE_CUTS
    if (realInternalStore) {
        bool pending=false, geometryInvalid=false;
        assert(BedMesh::readFoldIntent(pending));
        savedManualOffset=InternalFoldTest::restore(pending,geometryInvalid);
        if (geometryInvalid) assert(workingMesh.invalidateAllStored(nullptr));
    }
#endif
    Printer::zOffset.setManualMicrometers(savedManualOffset, Printer::stepsPerMm(Z_AXIS));
    workingMesh.restoreAtStartup(nullptr);
}

#ifdef MESH_ZONE_CUTS
static void interruptedInternalFold() {
    realInternalStore=true;
    // Both EEPROM adapters now cut after each physical byte. Reboot runs the
    // real internal recovery, its geometry alert invalidation, then the mesh
    // owner's normal selector/staging replay using the restored manual value.
    for(int target : {1,2}) {
        bool finished=false, repeated=false;
        for(int cut=0; cut<200 && !finished; ++cut) {
            std::memset(eeprom,0xff,sizeof(eeprom));
            storeMesh(2,2);
            storeWord(BedMesh::Storage::activeSlotAddress,1);
            InternalFoldTest::initialize(-150);
            bootMesh();
            const short original=workingMesh.entry(2,2);
            cutAfter=cut;
            try { assert(workingMesh.foldManualOffset(target)); finished=true; }
            catch(const SimulatedPowerCut&) {}
            cutAfter=-1;
            if (!finished && cutWasInternal && !repeated) {
                uint8_t interrupted[sizeof(eeprom)];
                std::memcpy(interrupted,eeprom,sizeof(eeprom));
                InternalFoldTest::checkpoint();
                bool restored=false;
                for(int bootCut=0; bootCut<200 && !restored; ++bootCut) {
                    std::memcpy(eeprom,interrupted,sizeof(eeprom));
                    InternalFoldTest::resetToCheckpoint();
                    cutAfter=bootCut;
                    try { bootMesh(); restored=true; } catch (const SimulatedPowerCut&) {}
                    cutAfter=-1;
                    bootMesh();
                    assert(workingMesh.available() && workingMesh.activeSlot()==target && !savedManualOffset);
                    assert(workingMesh.entry(2,2)==original-15);
                }
                assert(restored);
                repeated=true;
            }
            bootMesh();
            assert(!Printer::blockAll && workingMesh.available());
            assert(workingMesh.entry(2,2)+Printer::zOffset.manualSteps(100)==original-15);
            if(savedManualOffset) assert(savedManualOffset==-150 && workingMesh.activeSlot()==1);
            else assert(workingMesh.activeSlot()==target && workingMesh.entry(2,2)==original-15);
            if(target==2) assert(int16_t(uint16_t(eeprom[payload+16])<<8|eeprom[payload+17])==original);
        }
        assert(finished && repeated);
    }
    // A genuine independent geometry fault must still revoke every slot even
    // with an otherwise valid, verified pending fold.
    assert(workingMesh.selectSlot(1));
    assert(InternalFoldTest::set(-150));
    bootMesh();
    offsetSaveFails=true;
    assert(!workingMesh.foldManualOffset(2) && Printer::blockAll);
    offsetSaveFails=false;
    InternalFoldTest::corruptIndependentGeometry();
    bootMesh();
    assert(!workingMesh.available() && eeprom[sector+1]==0 && eeprom[2*sector+1]==0);
    realInternalStore=false;
}
#endif

static void tornFoldControlBytes(const uint8_t* baseline,short before) {
    // A physical EEPROM programming failure may leave *any* byte, not only
    // its old or new value. Exhaust the control bytes that select/commit an
    // image, both when the fixed intent is published and when it is cleared.
    for(int cut=0; cut<200; ++cut) {
        bool control=false;
        for(int torn=-1; torn<256; ++torn) {
            std::memcpy(eeprom,baseline,sizeof(eeprom));
            savedManualOffset=-150;
            bootMesh();
            cutAfter=cut; tornByte=torn;
            bool completed=false;
            try { assert(workingMesh.foldManualOffset(2)); completed=true; }
            catch(const SimulatedPowerCut&) {}
            cutAfter=tornByte=-1;
            if(completed) return;
            if(torn<0) control=!cutWasInternal &&
                (cutAddress==4 || cutAddress==5 || (cutAddress>=12 && cutAddress<=15));
            bootMesh();
            assert(workingMesh.available() && !Printer::blockAll);
            assert(workingMesh.entry(2,2)+Printer::zOffset.manualSteps(100)==before-15);
            assert(workingMesh.activeSlot()==(savedManualOffset ? 1 : 2));
            assert(!std::memcmp(eeprom+sector,baseline+sector,sector));
            if(!control) break;
        }
    }
    assert(false);
}

static void saveMeshOffsetTransfer() {
    std::memset(eeprom, 0xff, sizeof(eeprom));
    storeMesh(2, 2);
    storeWord(BedMesh::Storage::activeSlotAddress, 1);
    savedManualOffset = -150;
    bootMesh();
    const short before = workingMesh.entry(2, 2);
    std::memcpy(eeprom+2*sector, eeprom+sector, sector);
    storeWord(2*sector+BedMesh::Storage::payloadOffset+2*(2*3+2), uint16_t(-1024));
    uint8_t baseline[sizeof(eeprom)];
    std::memcpy(baseline, eeprom, sizeof(eeprom));
    tornFoldControlBytes(baseline,before);
    std::memcpy(eeprom,baseline,sizeof(eeprom));
    savedManualOffset=-150; bootMesh();
    using namespace GCodeCommands::Calibration;

    for (GCode bad : {GCodeInput::command(3902, 0), GCodeInput::command(3902, 32, 0, -0.1f),
            GCodeInput::command(3902, 32|1024, 0), GCodeInput::command(3902, 1024, 10), GCodeInput::command(3902, 1024, 2),
            GCodeInput::command(3902, 32|1024|64, 2), GCodeInput::command(3902, 32|1024, 2, 0, 4)}) {
        const unsigned errors = GCodeCommands::syntaxErrors, previous = writes;
        adjustBedMesh(&bad);
        assert(errors + 1 == GCodeCommands::syntaxErrors && previous == writes);
        assert(workingMesh.entry(2, 2) == before && savedManualOffset == -150);
    }
    for (int target : {1, 2}) {
        // Interrupt every individual external EEPROM byte and the internal
        // atomic zone commit, for both in-place and foreign-slot transfer.
        bool finished = false;
        for (int cut = 0; cut < 200 && !finished; ++cut) {
            std::memcpy(eeprom, baseline, sizeof(eeprom));
            savedManualOffset = -150;
            bootMesh();
            cutAfter = cut;
            GCode cmd = GCodeInput::command(3902, target==1 ? 32 : 32|1024, target);
            try {
                adjustBedMesh(&cmd);
                finished = true;
                assert(Com::lastLine == "M3902: OK");
            } catch (const SimulatedPowerCut&) {}
            cutAfter = -1;
            const unsigned selector = eeprom[BedMesh::Storage::activeSlotAddress+1];
            bootMesh();
            assert(workingMesh.available() && !Printer::blockAll);
            assert(workingMesh.entry(2, 2) + Printer::zOffset.manualSteps(100) == before - 15);
            if (savedManualOffset == 0)
                assert(workingMesh.activeSlot()==target && workingMesh.entry(2, 2)==before-15);
            else
                assert(savedManualOffset==-150 && workingMesh.activeSlot()==1 && workingMesh.entry(2,2)==before && selector==1);
            if (target == 2) {
                assert(!std::memcmp(eeprom+sector, baseline+sector, sector));
                if (savedManualOffset)
                    assert(!std::memcmp(eeprom+2*sector, baseline+2*sector, sector));
            }
        }
        assert(finished);
        const unsigned alreadyDone = writes, cleared = offsetSaveAttempts;
        assert(workingMesh.foldManualOffset(target) && writes == alreadyDone && cleared == offsetSaveAttempts);
    }

    std::memcpy(eeprom,baseline,sizeof(eeprom));
    savedManualOffset = -150;
    bootMesh();
    // A zero manual offset makes Z0 S<n> an exact copy and selects its destination.
    savedManualOffset=0;
    bootMesh();
    GCode copy=GCodeInput::command(3902,32|1024,2);
    adjustBedMesh(&copy);
    assert(Com::lastLine=="M3902: OK" && workingMesh.activeSlot()==2 && !savedManualOffset);
    assert(workingMesh.entry(2,2)==before && !std::memcmp(eeprom+sector,baseline+sector,sector));
    assert(workingMesh.selectSlot(1));
    savedManualOffset=-150;
    bootMesh();
    Printer::compensation = true;
    const unsigned copied = writes;
    const unsigned readsBeforeReport = payloadReads;
    const unsigned servicesBeforeReport = serviceCalls;
    const unsigned rows = workingMesh.maxIndex(Y_AXIS) + 1;
    assert(workingMesh.reportSlot(workingMesh.activeSlot(), true));
    assert(serviceCalls == servicesBeforeReport + rows);
    faultOnMeshService = true;
    assert(!workingMesh.reportSlot(workingMesh.activeSlot(), false));
    assert(Printer::blockAll && serviceCalls == servicesBeforeReport + rows + 1);
    assert(payloadReads == readsBeforeReport && writes == copied);
    faultOnMeshService = Printer::blockAll = false;
    GCode report=GCodeInput::command(3904,1024,2);
    reportBedMesh(&report);
    assert(writes==copied && Printer::compensation && workingMesh.entry(2,2)==before && workingMesh.activeSlot()==1);
    for (int requested : {0,1,2}) {
        GCode cmd=GCodeInput::command(3904,requested?1024:0,requested);
        scanning=true;
        workingMesh.beginScanGrid();
        workingMesh.recordScanPoint(2,2,22,777);
        const unsigned reads=payloadReads;
        reportBedMesh(&cmd);
        assert(payloadReads==reads && writes==copied && workingMesh.entry(2,2)==777 && !workingMesh.available());
        scanning=false;
    }
    assert(workingMesh.reload());
    GCode transfer=GCodeInput::command(3902,32|1024,2);
    const unsigned count=writes;
    printing=true;
    queueBusy=true;
    const unsigned readAtBusy=payloadReads, drainsBefore=drainCalls;
    attemptPanelHome=true;
    cancelDrain=true;
    reportBedMesh(&report);
    assert(payloadReads==readAtBusy && queueBusy && drainCalls==drainsBefore+1);
    cancelDrain=false;
    scanDuringDrain=true;
    reportBedMesh(&report);
    assert(scanning && !queueBusy && payloadReads==readAtBusy);
    scanDuringDrain=scanning=false;
    reportBedMesh(&report);
    assert(payloadReads>readAtBusy && writes==count && workingMesh.activeSlot()==1);
    assert(!nestedHomes && !panelActionsExcluded);
    attemptPanelHome=false;
    printing=false;
    queueBusy=true;
    adjustBedMesh(&transfer);
    assert(writes==count && savedManualOffset==-150);
    queueBusy=false;
    offsetSaveFails=true;
    adjustBedMesh(&transfer);
    assert(Com::lastLine=="M3902: ERROR" && Printer::blockAll && !workingMesh.available());
    offsetSaveFails=false;
    bootMesh();
    assert(workingMesh.activeSlot()==2 && workingMesh.entry(2,2)==before-15 && !savedManualOffset);
    assert(workingMesh.selectSlot(0) && !workingMesh.available());
    bootMesh();
    assert(!workingMesh.activeSlot() && !workingMesh.available());
    assert(!workingMesh.foldManualOffset(1));
    assert(workingMesh.reportSlot(1,false) && !workingMesh.activeSlot());
    assert(workingMesh.selectSlot(1));
    assert(serviceCalls>0);
}
static void externalEepromTransactions() {
    constexpr unsigned at = 64;
    unsigned short value = 0xaaaa;
    const unsigned beforeRead = readTransfers, beforeProbe = probes, beforeAddress = addressAttempts;
    eeprom[at] = 0x12;
    eeprom[at+1] = 0x34;
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, at, value) && value == 0x1234);
    assert(readTransfers == beforeRead+1 && probes == beforeProbe && addressAttempts == beforeAddress+1);

    // Reboot with a busy chip across millis() wrap: only address NACKs
    // are retried, and the result is published only on complete success.
    busClock = UINT32_MAX-2;
    busyPolls = 4;
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, at, value) && value == 0x1234);
    assert(busClock == 3 && !busyPolls);

    for (unsigned byte = 0; byte < 2; ++byte) {
        readFailure = at+byte;
        const unsigned before = addressAttempts;
        value = 0xabcd;
        assert(!ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, at, value) && value == 0xabcd);
        assert(addressAttempts == before+1);
    }
    readFailure = -1;
    const unsigned beforeMissing = addressAttempts;
    missingChip = true;
    assert(!ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, at, value) && value == 0xabcd);
    assert(addressAttempts == beforeMissing+10);
    missingChip = false;

    const unsigned beforeWrites = writes, beforePoll = probes;
    assert(ExternalEeprom::writeWord(I2C_ADDRESS_EXTERNAL_EEPROM, at, 0x4567));
    assert(writes == beforeWrites+2 && probes == beforePoll+10 && !busyPolls);
    assert(eeprom[at] == 0x45 && eeprom[at+1] == 0x67);

    // Failed data writes may already be partly persistent: do not retry
    // them and do not write the low byte after the high byte fails.
    writeFailure = at;
    const unsigned beforeFailure = writes, beforeFailureProbe = probes;
    assert(!ExternalEeprom::writeWord(I2C_ADDRESS_EXTERNAL_EEPROM, at, 0x89ab));
    assert(writes == beforeFailure+1 && probes == beforeFailureProbe);
    writeFailure = -1;

    // A timed-out program may still finish later. Report failure without
    // writing the low byte; the next independent access can recover.
    writeBusyPolls = 12;
    const unsigned beforeTimeout = writes;
    assert(!ExternalEeprom::writeWord(I2C_ADDRESS_EXTERNAL_EEPROM, at, 0x89ab));
    assert(writes == beforeTimeout+1 && busyPolls == 2 && eeprom[at+1] == 0x67);
    writeBusyPolls = 4;
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, at, value) && value == 0x8967);
    eeprom[at] = eeprom[at+1] = 0xff;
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
    clampedMeasuredGrid();
    actualProfileGridRoundTrip();
    externalEepromTransactions();
    pageTransactions();
    wideGeometry();
#ifdef MESH_ZONE_CUTS
    interruptedInternalFold();
#endif
    saveMeshOffsetTransfer();

    // Reject malformed EEPROM headers before publishing availability.
    // In a 2x2 payload, index (x,y) is x*3+y; headers are signed16 mm.
    storeMesh(2, 2);
    storeWord(payload + 2 * (2 * 3), 10); // duplicate X
    assert(!workingMesh.reload() && !workingMesh.entry(0, 0));
    storeMesh(2, 2);
    storeWord(payload + 2 * 2, 9); // descending Y
    assert(!workingMesh.reload() && !workingMesh.entry(0, 0));

    storeMesh(2, 2);
    storeWord(payload + 2 * (2 * 3), 11);
    Printer::axisStepsPerMM[X_AXIS] = 0.25f; // distinct mm, identical truncated steps
    assert(!workingMesh.reload() && !workingMesh.entry(0, 0));
    Printer::axisStepsPerMM[X_AXIS] = 100.0f;

    // Force exactly +2^31 after binary32 scaling: host long would accept it.
    storeMesh(2, 2);
    storeWord(payload + 2 * (2 * 3), 16384);
    Printer::axisStepsPerMM[X_AXIS] = 131072.0f;
    assert(!workingMesh.reload() && !workingMesh.entry(0, 0));
    // The negative signed endpoint itself is representable.
    storeWord(payload + 2 * (1 * 3), uint16_t(-16384));
    storeWord(payload + 2 * (2 * 3), 0);
    assert(workingMesh.reload());
    assert(workingMesh.depthAt(-2147483647L-1, 1000) == -1);
    // Negative underflow must be rejected before the conversion.
    storeWord(payload + 2 * (1 * 3), uint16_t(-16385));
    assert(!workingMesh.reload() && !workingMesh.entry(0, 0));
    Printer::axisStepsPerMM[X_AXIS] = 100.0f;

    // Final measured-grid acceptance must repeat the same calibrated check.
    Printer::axisStepsPerMM[X_AXIS] = 0.01f;
    acquireGrid(2,2);
    assert(workingMesh.prepareGrid() != 0 && !workingMesh.entry(0, 0));
    Printer::axisStepsPerMM[X_AXIS] = 100.0f;

    storeMesh(COMPENSATION_MESH_MAX_X - 1, COMPENSATION_MESH_MAX_Y - 1);
    assert(workingMesh.reload(meshProgress));
    assert(progressCalls == COMPENSATION_MESH_MAX_X * COMPENSATION_MESH_MAX_Y);
    assert(workingMesh.entry(0, 0) == BedMesh::Storage::formatVersion && workingMesh.entry(1, 1) == -1);
    assert(workingMesh.highestZSteps() == -1 && workingMesh.lowestZSteps() == -37);
    assert(workingMesh.maxIndex(X_AXIS) == COMPENSATION_MESH_MAX_X - 1);
    assert(workingMesh.maxIndex(Y_AXIS) == COMPENSATION_MESH_MAX_Y - 1);
    assert(workingMesh.depthAt(0, 0) == -1);
    assert(workingMesh.depthAt(1000, 1000) == -1);
    assert(workingMesh.depthAt(1500, 1500) == -6);
    assert(workingMesh.depthAt(2000, 0) == -7);
    assert(workingMesh.depthAt(9999, 1500) == -27);
    assert(workingMesh.depthAt(9999, 9999) == -37);

    // An invalid point-scan correction leaves every coordinate and depth untouched.
    constexpr unsigned shapeWords = (COMPENSATION_MESH_MAX_X-1) * (COMPENSATION_MESH_MAX_Y-1)
        + COMPENSATION_MESH_MAX_X-1 + COMPENSATION_MESH_MAX_Y-1;
    uint16_t originalShape[shapeWords];
    for (unsigned i=0; i<shapeWords; ++i) originalShape[i]=workingMesh.profileWord(i);
    const auto unchangedShape=[&] {
        assert(workingMesh.reliefSteps()==36);
        for (unsigned i=0; i<shapeWords; ++i) assert(workingMesh.profileWord(i)==originalShape[i]);
    };
    for (long delta : {-32732L, 32768L, 2147483647L, -2147483647L - 1}) {
        assert(workingMesh.applyZOffset(delta, 500).overflow);
        assert(workingMesh.highestZSteps() == -1 && workingMesh.lowestZSteps() == -37);
        for (uint8_t x = 1; x <= workingMesh.maxIndex(X_AXIS); ++x)
            for (uint8_t y = 1; y <= workingMesh.maxIndex(Y_AXIS); ++y)
                assert(workingMesh.entry(x, y) == -(1 + 6 * (x - 1) + 4 * (y - 1)));
    }
    assert(workingMesh.applyZOffset(502,500).tooHigh && workingMesh.entry(1,1)==-1);
    unchangedShape();
    assert(!workingMesh.applyZOffset(-32731,500).overflow && workingMesh.lowestZSteps()==INT16_MIN);
    unchangedShape();
    assert(!workingMesh.applyZOffset(33000,500).tooHigh && workingMesh.highestZSteps()==268);
    unchangedShape();
    assert(!workingMesh.applyZOffset(-269,500).overflow && workingMesh.highestZSteps()==-1);
    unchangedShape();

    storeMesh(COMPENSATION_MESH_MAX_X, 2);
    assert(!workingMesh.reload() && payloadReads == 0 && !workingMesh.entry(0, 0));
    storeMesh(2, COMPENSATION_MESH_MAX_Y);
    assert(!workingMesh.reload() && payloadReads == 0 && !workingMesh.entry(0, 0));
    storeMesh(2, 1);
    assert(!workingMesh.reload() && payloadReads == 0);
    // A new global header can coexist with old slots after another slot is saved.
    for (uint16_t oldFormat : {7, 8}) {
        storeMesh(2, 2);
        storeWord(BedMesh::Storage::globalFormatAddress, oldFormat);
        storeWord(sector, oldFormat);
        storeWord(payload, oldFormat);
        assert(!workingMesh.reload() && !workingMesh.available() && payloadReads == 0);
        storeWord(BedMesh::Storage::globalFormatAddress, 9);
        assert(!workingMesh.reload() && !workingMesh.available() && payloadReads == 0);
    }
    storeMesh(2, 2);
    // Format 9 ignores reserved bytes, including the former resolution word.
    storeWord(sector + 6, 32);
    readFailure = sector + 7;
    storeWord(payload + 2 * (1 * 3 + 1), INT16_MIN);
    storeWord(payload + 2 * (2 * 3 + 2), INT16_MAX);
    assert(workingMesh.reload());
    assert(workingMesh.entry(1, 1) == INT16_MIN && workingMesh.entry(2, 2) == INT16_MAX);
    readFailure = -1;
    storeMesh(2, 2);
    assert(workingMesh.reload());
    readFailure = payload + 7;
    assert(!workingMesh.reload() && !workingMesh.entry(0, 0));
    readFailure = -1;
    assert(workingMesh.reload());
    storeWord(payload, BedMesh::Storage::formatVersion - 1);
    assert(!workingMesh.reload() && !workingMesh.entry(0, 0));

    // Restore a valid prior image after the deliberate format corruption.
    // The following raw-grid edits must not change its persistent bytes.
    storeMesh(2, 2);
    assert(workingMesh.reload() && workingMesh.available());

    // Full raw capacity, no padding, and both formerly fabricated margins.
    Printer::setAxisLengthMm(X_AXIS, 51);
    Printer::setAxisLengthMm(Y_AXIS, 41);
    acquireGrid(COMPENSATION_MESH_MAX_X - 1, COMPENSATION_MESH_MAX_Y - 1);
    assert(workingMesh.prepareGrid() == 0);
    assert(workingMesh.maxIndex(X_AXIS) == COMPENSATION_MESH_MAX_X - 1);
    assert(workingMesh.maxIndex(Y_AXIS) == COMPENSATION_MESH_MAX_Y - 1);
    assert(workingMesh.entry(1,0) == 10 && workingMesh.entry(0,1) == 10);
    assert(workingMesh.entry(5,0) == 50 && workingMesh.entry(0,4) == 40);

    // One real support is no longer expanded into an artificial rectangle.
    acquireGrid(1,3);
    assert(workingMesh.prepareGrid()!=0 && !workingMesh.available());
    acquireGrid(3,1);
    assert(workingMesh.prepareGrid()!=0 && !workingMesh.available());

    // A zero contact is valid, an unmeasured/missing cell is not.
    acquireGrid(COMPENSATION_MESH_MAX_X - 2, COMPENSATION_MESH_MAX_Y - 2);
    const short validDepth = workingMesh.entry(2, 2);
    workingMesh.recordScanPoint(2, 2, workingMesh.entry(0, 2), BedMesh::missingScanPoint);
    assert(workingMesh.prepareGrid() != 0);
    assert(workingMesh.entry(0, 0) == BedMesh::scanGridMarker && !workingMesh.available());
    assert(workingMesh.entry(2, 2) == BedMesh::missingScanPoint);
    workingMesh.recordScanPoint(2, 2, workingMesh.entry(0, 2), validDepth);
    workingMesh.recordScanPoint(1, 1, workingMesh.entry(0, 1), 0);
    assert(workingMesh.prepareGrid() == 0);
    assert(workingMesh.entry(0, 0) == BedMesh::Storage::formatVersion);
    assert(workingMesh.maxIndex(X_AXIS) == COMPENSATION_MESH_MAX_X - 2);
    assert(workingMesh.maxIndex(Y_AXIS) == COMPENSATION_MESH_MAX_Y - 2);
    assert(workingMesh.entry(1,1)==0);

    Printer::blockAll=true;
    const unsigned beforeTerminal=writes;
    assert(!workingMesh.saveScannedGrid() && writes==beforeTerminal);
    Printer::blockAll=false;
    assert(workingMesh.reload() && workingMesh.available());
    assert(workingMesh.maxIndex(X_AXIS)==2 && workingMesh.maxIndex(Y_AXIS)==2
        && workingMesh.entry(2,2)==-11);
    // Reconstruct the candidate after the terminal simulation cleared RAM.
    acquireGrid(COMPENSATION_MESH_MAX_X - 2, COMPENSATION_MESH_MAX_Y - 2);
    assert(workingMesh.prepareGrid()==0);
    assert(workingMesh.saveScannedGrid());
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector) == BedMesh::Storage::formatVersion);
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + BedMesh::Storage::dimensionXOffset) == workingMesh.maxIndex(X_AXIS));
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + 4) == workingMesh.maxIndex(Y_AXIS));
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + 6) == 32);
    unsigned offset = payload;
    for (unsigned x = 0; x <= workingMesh.maxIndex(X_AXIS); ++x)
        for (unsigned y = 0; y <= workingMesh.maxIndex(Y_AXIS); ++y) {
            const uint16_t word = static_cast<uint16_t>(workingMesh.entry(x, y));
            assert(eeprom[offset++] == (word >> 8));
            assert(eeprom[offset++] == (word & 0xff));
        }
    assert(workingMesh.reload() && workingMesh.entry(0, 3) == 30);

    const unsigned writesBefore = writes;
    scanning = true;
    assert(!workingMesh.foldManualOffset(1) && writes == writesBefore);
    assert(Com::lastLine == "Finish or cancel scan first");
    Com::lastLine.clear();
    assert(!workingMesh.selectSlot(2) && workingMesh.activeSlot() == 1 && writes == writesBefore);
    assert(Com::lastLine == "Finish or cancel scan first");
    scanning = false;
    workingMesh.clearWorking();
    assert(!workingMesh.foldManualOffset(1) && writes == writesBefore);
    assert(workingMesh.reload());
    assert(workingMesh.saveScannedGrid());
    writeFailure=payload+7;
    assert(!workingMesh.saveScannedGrid() && !workingMesh.available());
    writeFailure=-1;
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + 6) == 32);

    storeWord(BedMesh::Storage::activeSlotAddress, 1);
    writeProtected = true;
    assert(!workingMesh.selectSlot(2));
    workingMesh.restoreAtStartup(nullptr);
    assert(workingMesh.activeSlot() == 1);
    writeProtected = false;
    assert(workingMesh.selectSlot(2));
    workingMesh.restoreAtStartup(nullptr);
    assert(workingMesh.activeSlot() == 2);

    // Every eligible old sector must be invalidated before settings
    // acknowledgement, including inactive slots. Preserve unrelated words.
    for(unsigned slot=1;slot<=BedMesh::maxSlots;++slot) {
        storeWord(slot*BedMesh::Storage::sectorSize,BedMesh::Storage::formatVersion);
        storeWord(slot*BedMesh::Storage::sectorSize+2,0x1234);
    }
    writeProtected=true;
    assert(!workingMesh.invalidateAllStored(nullptr));
    writeProtected=false;
    writeFailure=3*BedMesh::Storage::sectorSize+1;
    assert(!workingMesh.invalidateAllStored(nullptr));
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,BedMesh::Storage::sectorSize)==0);
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,4*BedMesh::Storage::sectorSize)==BedMesh::Storage::formatVersion);
    writeFailure=-1;
    readFailure=5*BedMesh::Storage::sectorSize;
    assert(!workingMesh.invalidateAllStored(nullptr));
    readFailure=-1;
    assert(workingMesh.invalidateAllStored(nullptr));
    const auto cleanWrites=writes;
    assert(workingMesh.invalidateAllStored(nullptr) && writes==cleanWrites);
    for(unsigned slot=1;slot<=BedMesh::maxSlots;++slot) {
        assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,slot*BedMesh::Storage::sectorSize)==0);
        assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,slot*BedMesh::Storage::sectorSize+2)==0x1234);
    }
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,BedMesh::Storage::activeSlotAddress)==2);
}
