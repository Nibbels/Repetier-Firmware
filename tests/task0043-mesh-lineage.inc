// Task0043 actual measured-profile interpolation and Z publication chronology.
// A small valid profile is provided in memory. EEPROM/CRC, XY timing and
// physical force response are outside this fixture, not replaced by it.
#include "BedMesh.h"
#define COMPENSATION_MESH_MAX_X 4
#define COMPENSATION_MESH_MAX_Y 4
#include "BedMeshState.h"
#include "BedMeshInterpolation.h"
#include "BedMeshProfileGrid.h"
#undef COMPENSATION_MESH_MAX_X
#undef COMPENSATION_MESH_MAX_Y
#include <cstring>
namespace {
WorkingBedMesh lineageMesh{};
}
#include "mesh-clear.inc"
