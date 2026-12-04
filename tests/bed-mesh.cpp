#include <cassert>
#include <cstdint>
#include <cstring>
#include "TwiTransfer.h"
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
enum { EEPROM_FORMAT = 9, EEPROM_DELAY = 10, I2C_ADDRESS_EXTERNAL_EEPROM = 0x50 };
enum { EEPROM_OFFSET_HEADER_FORMAT = 0, EEPROM_OFFSET_SECTOR_FORMAT = 0,
       EEPROM_OFFSET_DIMENSION_X = 2, EEPROM_OFFSET_DIMENSION_Y = 4,
       EEPROM_OFFSET_MESH_START = 28,
       EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MESH = 4, EEPROM_MAX_HEAT_BED_SECTORS = 9 };
#define PSTR(text) text

constexpr unsigned int EEPROM_SECTOR_SIZE = 128;
constexpr unsigned int COMPENSATION_MESH_SIZE = COMPENSATION_MESH_MAX_X * COMPENSATION_MESH_MAX_Y * 2;
constexpr unsigned int sector = EEPROM_SECTOR_SIZE;
constexpr unsigned int payload = sector + EEPROM_OFFSET_MESH_START;
uint8_t eeprom[(EEPROM_MAX_HEAT_BED_SECTORS+1)*EEPROM_SECTOR_SIZE]{};
unsigned address = 0;
int readFailure = -1;
int writeFailure = -1;
unsigned payloadReads = 0;
unsigned progressCalls = 0;
void meshProgress() { ++progressCalls; assert(payloadReads == progressCalls * 2); }
unsigned writes = 0;
bool writeProtected = false;
bool scanning = false;
int32_t savedManualOffset = 0;
unsigned offsetSaveAttempts = 0;
bool offsetSaveFails = false;

namespace HAL {
uint32_t timeInMilliseconds() { return 0; }
void delayMilliseconds(unsigned int) {}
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
void disableCMPnow(bool wait) { assert(wait); }
}
namespace Com {
constexpr const char* tError = "error";
std::string line, lastLine;
void println() { lastLine = line; line.clear(); }
void printF(const char* text) { line += text; }
void printFLN(const char* text) { printF(text); println(); }
template<typename... T> void printF(T...) {}
template<typename... T> void printFLN(T...) {}
}
enum { Processing };
namespace GCodeInput {
void keepAlive(int state) { assert(state == Processing); }
}
bool isAnyScanRunning() { return scanning; }

void TwiTransfer::finishActive() {}

bool TwiTransfer::write(uint8_t device, const uint8_t* bytes, uint8_t length, uint32_t) {
    assert(device == I2C_ADDRESS_EXTERNAL_EEPROM && (length == 2 || length == 3));
    address = (unsigned(bytes[0]) << 8) | bytes[1];
    assert(address < sizeof(eeprom));
    state_ = State::Done;
    if (length == 3) {
        ++writes;
        if (int(address) == writeFailure)
            state_ = State::Error;
        else if (!writeProtected)
            eeprom[address] = bytes[2];
    }
    return true;
}

bool TwiTransfer::read(uint8_t device, uint8_t length, uint32_t) {
    assert(device == I2C_ADDRESS_EXTERNAL_EEPROM && length == 1);
    if (address >= payload)
        ++payloadReads;
    state_ = int(address) == readFailure ? State::Error : State::Done;
    bytes_[0] = eeprom[address];
    return true;
}

bool TwiTransfer::wait() { return succeeded(); }

void restoreDefaultScanParameters() {}

struct GCode {
    float Z;
    int32_t S;
    bool zPresent;
    bool rPresent;
    bool ePresent;
    enum { M = 3902 };
    bool hasR() const { return rPresent; }
    bool hasE() const { return ePresent; }
    bool hasZ() const { return zPresent; }
    bool hasS() const { return S != 0; }
};

namespace GCodeCommands {
unsigned syntaxErrors = 0;
void showInvalidSyntax(unsigned int command) {
    assert(command == 3902);
    ++syntaxErrors;
}
}

namespace Calibration {
const ScanSettings& probeSettings() {
    static const ScanSettings settings(5.0f);
    return settings;
}
}

bool EEPROM::storeManualZOffset(bool meshSaved) {
    assert(meshSaved && eeprom[sector + 1] == EEPROM_FORMAT);
    ++offsetSaveAttempts;
    if (offsetSaveFails)
        return false;
    savedManualOffset = Printer::zOffset.manualMicrometers();
    return true;
}

long getZMeshDepth_CurrentXY();
#include "bed-mesh-firmware.inc"
long getZMeshDepth_CurrentXY() { return workingMesh.depthAt(0, 0); }

void storeWord(unsigned offset, uint16_t value) {
    eeprom[offset] = value >> 8;
    eeprom[offset + 1] = value;
}

void storeMesh(unsigned lastX, unsigned lastY) {
    storeWord(EEPROM_OFFSET_HEADER_FORMAT, EEPROM_FORMAT);
    storeWord(sector + EEPROM_OFFSET_SECTOR_FORMAT, EEPROM_FORMAT);
    storeWord(sector + EEPROM_OFFSET_DIMENSION_X, lastX);
    storeWord(sector + EEPROM_OFFSET_DIMENSION_Y, lastY);
    unsigned offset = payload;
    for (unsigned x = 0; x <= lastX; ++x) {
        for (unsigned y = 0; y <= lastY; ++y) {
            int16_t value;
            if (!x && !y)
                value = EEPROM_FORMAT;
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

static void saveMeshOffsetTransfer() {
    storeMesh(2, 2);
    assert(workingMesh.reload());
    const short storedDepth = workingMesh.entry(2, 2);
    auto& offset = Printer::zOffset;
    savedManualOffset = -150;
    offset.setManualMicrometers(savedManualOffset, Printer::stepsPerMm(Z_AXIS));
    const unsigned beforeRetired = writes;
    for (bool repair : {false, true}) {
        for (bool withTransferAndSave : {false, true}) {
            GCode retired{0.0f, withTransferAndSave ? 1 : 0, withTransferAndSave, repair, !repair};
            const unsigned beforeErrors = GCodeCommands::syntaxErrors;
            GCodeCommands::Calibration::adjustBedMesh(&retired);
            assert(GCodeCommands::syntaxErrors == beforeErrors + 1);
            assert(workingMesh.entry(2, 2) == storedDepth && !workingMesh.hasUnsavedChanges());
            assert(!offset.meshTransferPending() && offset.manualMicrometers() == -150);
            assert(writes == beforeRetired && savedManualOffset == -150 && offsetSaveAttempts == 0);
        }
    }

    GCode transfer{0.0f, 0, true, false, false};
    GCodeCommands::Calibration::adjustBedMesh(&transfer);
    assert(offset.meshTransferPending() && offset.manualMicrometers() == 0);
    assert(workingMesh.entry(2, 2) == storedDepth - 15);
    assert(savedManualOffset == -150 && offsetSaveAttempts == 0);

    // Discarding the working mesh restores the original manual offset.
    assert(workingMesh.reload());
    assert(!offset.meshTransferPending() && offset.manualMicrometers() == -150);
    assert(workingMesh.entry(2, 2) == storedDepth);
    GCodeCommands::Calibration::adjustBedMesh(&transfer);

    const unsigned beforeWrongSlot = writes;
    assert(!workingMesh.saveSlot(2) && writes == beforeWrongSlot);
    writeFailure = payload + 7;
    assert(!workingMesh.saveSlot(workingMesh.activeSlot()));
    assert(savedManualOffset == -150 && offsetSaveAttempts == 0);
    assert(offset.meshTransferPending() && workingMesh.hasUnsavedChanges());
    writeFailure = -1;

    // The internal write runs only after the external sector is committed.
    offsetSaveFails = true;
    assert(!workingMesh.saveSlot(workingMesh.activeSlot()));
    assert(savedManualOffset == -150 && offsetSaveAttempts == 1);
    assert(offset.meshTransferPending() && workingMesh.hasUnsavedChanges());
    offsetSaveFails = false;
    GCode save{0.0f, 1, false, false, false};
    GCodeCommands::Calibration::adjustBedMesh(&save);
    assert(Com::lastLine == "M3902: Save OK");
    assert(savedManualOffset == 0 && offsetSaveAttempts == 2);
    assert(!offset.meshTransferPending() && !workingMesh.hasUnsavedChanges());
    assert(workingMesh.reload());
    assert(workingMesh.entry(2, 2) == storedDepth - 15);
    assert(workingMesh.saveSlot(workingMesh.activeSlot()) && offsetSaveAttempts == 2);

    // A transfer with an unrepresentable result leaves both stores alone.
    workingMesh.recordScanPoint(2, 2, workingMesh.entry(0, 2), INT16_MIN);
    offset.setManualMicrometers(-150, Printer::stepsPerMm(Z_AXIS));
    const unsigned beforeRejectedTransfer = writes;
    transfer.S = 1;
    GCodeCommands::Calibration::adjustBedMesh(&transfer);
    assert(!offset.meshTransferPending() && offset.manualMicrometers() == -150);
    assert(workingMesh.entry(2, 2) == INT16_MIN && writes == beforeRejectedTransfer);
    assert(savedManualOffset == 0 && offsetSaveAttempts == 2);
    offset.setManualMicrometers(0, Printer::stepsPerMm(Z_AXIS));
}

int main() {
    wideGeometry();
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

    // Final padded-grid acceptance must repeat the same calibrated check.
    storeMesh(2, 2);
    assert(workingMesh.reload());
    Printer::axisStepsPerMM[X_AXIS] = 0.01f;
    workingMesh.beginScanGrid();
    assert(workingMesh.prepareGrid() != 0 && !workingMesh.entry(0, 0));
    Printer::axisStepsPerMM[X_AXIS] = 100.0f;

    storeMesh(COMPENSATION_MESH_MAX_X - 1, COMPENSATION_MESH_MAX_Y - 1);
    workingMesh.finishZOffset();
    assert(workingMesh.reload(meshProgress));
    assert(progressCalls == COMPENSATION_MESH_MAX_X * COMPENSATION_MESH_MAX_Y);
    assert(workingMesh.entry(0, 0) == EEPROM_FORMAT && workingMesh.entry(1, 1) == -1);
    assert(workingMesh.highestZSteps() == -1 && workingMesh.lowestZSteps() == -37 && !workingMesh.hasUnsavedChanges());
    assert(workingMesh.maxIndex(X_AXIS) == COMPENSATION_MESH_MAX_X - 1);
    assert(workingMesh.maxIndex(Y_AXIS) == COMPENSATION_MESH_MAX_Y - 1);
    assert(workingMesh.depthAt(0, 0) == -1);
    assert(workingMesh.depthAt(1000, 1000) == -1);
    assert(workingMesh.depthAt(1500, 1500) == -6);
    assert(workingMesh.depthAt(2000, 0) == -7);
    assert(workingMesh.depthAt(9999, 1500) == -27);
    assert(workingMesh.depthAt(9999, 9999) == -37);

    assert(workingMesh.alignThermalDepth(-20));
    assert(workingMesh.highestZSteps() == -20 && workingMesh.lowestZSteps() == -56);
    assert(workingMesh.depthAt(1500, 1500) == -25 && !workingMesh.hasUnsavedChanges());

    short beforeShift[COMPENSATION_MESH_MAX_X][COMPENSATION_MESH_MAX_Y];
    const auto rememberCells = [&] {
        for (uint8_t x = 0; x < COMPENSATION_MESH_MAX_X; ++x)
            for (uint8_t y = 0; y < COMPENSATION_MESH_MAX_Y; ++y)
                beforeShift[x][y] = workingMesh.entry(x, y);
    };
    const auto expectUnchangedCells = [&] {
        for (uint8_t x = 0; x < COMPENSATION_MESH_MAX_X; ++x)
            for (uint8_t y = 0; y < COMPENSATION_MESH_MAX_Y; ++y)
                assert(beforeShift[x][y] == workingMesh.entry(x, y));
    };
    rememberCells();
    for (long rejected : {-32769L, -32768L, 32767L, 32768L, 2147483647L, -2147483647L - 1}) {
        assert(!workingMesh.alignThermalDepth(rejected));
        expectUnchangedCells();
        assert(workingMesh.highestZSteps() == -20 && workingMesh.lowestZSteps() == -56);
    }
    assert(workingMesh.alignThermalDepth(-32732));
    assert(workingMesh.highestZSteps() == -32732 && workingMesh.lowestZSteps() == INT16_MIN);
    // The difference between representable contacts can exceed INT16_MAX.
    assert(workingMesh.alignThermalDepth(32766));
    assert(workingMesh.highestZSteps() == 32766 && workingMesh.lowestZSteps() == 32730);
    assert(workingMesh.alignThermalDepth(-20));
    expectUnchangedCells();

    // The measured contact may fit while a higher neighboring cell would overflow.
    workingMesh.recordScanPoint(1, 1, workingMesh.entry(0, 1), -56);
    workingMesh.recordScanPoint(2, 1, workingMesh.entry(0, 1), -20);
    workingMesh.updateExtents();
    rememberCells();
    assert(!workingMesh.alignThermalDepth(32766));
    expectUnchangedCells();
    assert(workingMesh.highestZSteps() == -20 && workingMesh.lowestZSteps() == -56);

    // Shifting and saving can still be combined in one command.
    GCode shiftAndSave{-0.1f, workingMesh.activeSlot(), true, false, false};
    GCodeCommands::Calibration::adjustBedMesh(&shiftAndSave);
    assert(Com::lastLine == "M3902: Save OK" && !workingMesh.hasUnsavedChanges());
    assert(workingMesh.reload());
    assert(workingMesh.entry(1, 1) == beforeShift[1][1] - 10);
    assert(workingMesh.entry(1, 0) == 10 && workingMesh.entry(0, 1) == 10);
    assert(workingMesh.highestZSteps() == -30 && workingMesh.lowestZSteps() == -66);

    storeMesh(COMPENSATION_MESH_MAX_X, 2);
    assert(!workingMesh.reload() && payloadReads == 0 && !workingMesh.entry(0, 0));
    storeMesh(2, COMPENSATION_MESH_MAX_Y);
    assert(!workingMesh.reload() && payloadReads == 0 && !workingMesh.entry(0, 0));
    storeMesh(2, 1);
    assert(!workingMesh.reload() && payloadReads == 0);
    // A new global header can coexist with old slots after another slot is saved.
    for (uint16_t oldFormat : {7, 8}) {
        storeMesh(2, 2);
        storeWord(EEPROM_OFFSET_HEADER_FORMAT, oldFormat);
        storeWord(sector + EEPROM_OFFSET_SECTOR_FORMAT, oldFormat);
        storeWord(payload, oldFormat);
        assert(!workingMesh.reload() && !workingMesh.available() && payloadReads == 0);
        storeWord(EEPROM_OFFSET_HEADER_FORMAT, 9);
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
    storeWord(payload, EEPROM_FORMAT - 1);
    assert(!workingMesh.reload() && !workingMesh.entry(0, 0));

    storeMesh(COMPENSATION_MESH_MAX_X - 1, COMPENSATION_MESH_MAX_Y - 1);
    assert(workingMesh.reload());
    Printer::setAxisLengthMm(X_AXIS, 51);
    workingMesh.beginScanGrid();
    assert(workingMesh.prepareGrid() != 0 && workingMesh.entry(1, 0) == 10);
    Printer::setAxisLengthMm(X_AXIS, 50);
    Printer::setAxisLengthMm(Y_AXIS, 41);
    assert(workingMesh.prepareGrid() != 0 && workingMesh.entry(0, 1) == 10);

    storeMesh(COMPENSATION_MESH_MAX_X - 2, COMPENSATION_MESH_MAX_Y - 2);
    assert(workingMesh.reload());
    workingMesh.beginScanGrid();
    const short validDepth = workingMesh.entry(2, 2);
    workingMesh.recordScanPoint(2, 2, workingMesh.entry(0, 2), BedMesh::missingScanPoint);
    assert(workingMesh.prepareGrid() != 0);
    assert(workingMesh.entry(0, 0) == BedMesh::scanGridMarker && !workingMesh.available());
    assert(workingMesh.entry(2, 2) == BedMesh::missingScanPoint);
    workingMesh.recordScanPoint(2, 2, workingMesh.entry(0, 2), validDepth);
    assert(workingMesh.prepareGrid() == 0);
    assert(workingMesh.entry(0, 0) == EEPROM_FORMAT);
    assert(workingMesh.maxIndex(X_AXIS) == COMPENSATION_MESH_MAX_X - 1);
    assert(workingMesh.maxIndex(Y_AXIS) == COMPENSATION_MESH_MAX_Y - 1);
    assert(workingMesh.entry(1, 0) == 0 && workingMesh.entry(0, 1) == 0);
    assert(workingMesh.entry(5, 0) == 50 && workingMesh.entry(0, 4) == 41);
    assert(workingMesh.entry(5, 4) == workingMesh.entry(4, 3));

    workingMesh.finishZOffset();
    writeProtected = true;
    assert(!workingMesh.saveSlot(1));
    assert(workingMesh.hasUnsavedChanges() && ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector) == EEPROM_FORMAT);
    writeProtected = false;
    writeFailure = payload + 7;
    assert(!workingMesh.saveSlot(1));
    assert(workingMesh.hasUnsavedChanges() && ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector) == 0);
    writeFailure = -1;
    assert(workingMesh.saveSlot(2) && workingMesh.hasUnsavedChanges());
    assert(workingMesh.saveSlot(workingMesh.activeSlot()) && !workingMesh.hasUnsavedChanges());
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector) == EEPROM_FORMAT);
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + EEPROM_OFFSET_DIMENSION_X) == workingMesh.maxIndex(X_AXIS));
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + EEPROM_OFFSET_DIMENSION_Y) == workingMesh.maxIndex(Y_AXIS));
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + 6) == 32);
    unsigned offset = payload;
    for (unsigned x = 0; x <= workingMesh.maxIndex(X_AXIS); ++x)
        for (unsigned y = 0; y <= workingMesh.maxIndex(Y_AXIS); ++y) {
            const uint16_t word = static_cast<uint16_t>(workingMesh.entry(x, y));
            assert(eeprom[offset++] == (word >> 8));
            assert(eeprom[offset++] == (word & 0xff));
        }
    assert(workingMesh.reload() && workingMesh.entry(0, 4) == 41);

    const unsigned writesBefore = writes;
    scanning = true;
    assert(!workingMesh.saveSlot(1) && writes == writesBefore);
    assert(Com::lastLine == "Finish or cancel scan first");
    Com::lastLine.clear();
    assert(!workingMesh.selectSlot(2) && workingMesh.activeSlot() == 1 && writes == writesBefore);
    assert(Com::lastLine == "Finish or cancel scan first");
    scanning = false;
    workingMesh.clearWorking();
    assert(!workingMesh.saveSlot(1) && writes == writesBefore);
    assert(workingMesh.reload());
    assert(workingMesh.saveScannedGrid() && !workingMesh.hasUnsavedChanges());
    assert(workingMesh.clearSlot(1) && !workingMesh.reload());
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM, sector + 6) == 32);

    storeWord(EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MESH, 1);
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
    for(unsigned slot=1;slot<=EEPROM_MAX_HEAT_BED_SECTORS;++slot) {
        storeWord(slot*EEPROM_SECTOR_SIZE,EEPROM_FORMAT);
        storeWord(slot*EEPROM_SECTOR_SIZE+2,0x1234);
    }
    writeProtected=true;
    assert(!workingMesh.invalidateAllStored(nullptr));
    writeProtected=false;
    writeFailure=3*EEPROM_SECTOR_SIZE+1;
    assert(!workingMesh.invalidateAllStored(nullptr));
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,EEPROM_SECTOR_SIZE)==0);
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,4*EEPROM_SECTOR_SIZE)==EEPROM_FORMAT);
    writeFailure=-1;
    readFailure=5*EEPROM_SECTOR_SIZE;
    assert(!workingMesh.invalidateAllStored(nullptr));
    readFailure=-1;
    assert(workingMesh.invalidateAllStored(nullptr));
    const auto cleanWrites=writes;
    assert(workingMesh.invalidateAllStored(nullptr) && writes==cleanWrites);
    for(unsigned slot=1;slot<=EEPROM_MAX_HEAT_BED_SECTORS;++slot) {
        assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,slot*EEPROM_SECTOR_SIZE)==0);
        assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,slot*EEPROM_SECTOR_SIZE+2)==0x1234);
    }
    assert(ExternalEeprom::readWord(I2C_ADDRESS_EXTERNAL_EEPROM,EEPROM_OFFSET_ACTIVE_HEAT_BED_Z_MESH)==2);
}
