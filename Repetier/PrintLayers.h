#ifndef PRINT_LAYERS_H
#define PRINT_LAYERS_H

#include <stdint.h>

// Layer detection and fade boundaries in nominal planned Z steps.
// The foreground compares these boundaries with the executing nominal Z.
class PrintLayers {
public:
    struct PlannedMove {
        int32_t zSteps;
        bool movesZ;
        bool movesXY;
        bool positiveExtrusion;
    };

    // Before the first confirmed near-bed model layer, track the bed
    // fully through one calibrated millimeter. This is not a learned layer.
    constexpr explicit PrintLayers(float stepsPerMm)
        : fadeStartSteps_(int32_t(stepsPerMm)) {}
    PrintLayers(const PrintLayers&) = delete;
    PrintLayers& operator=(const PrintLayers&) = delete;

    int32_t currentLayerSteps() const { return currentLayerSteps_; }
    int32_t previousLayerSteps() const { return previousLayerSteps_; }
    int32_t fadeStartSteps() const { return fadeStartSteps_; }
    // Valid matrix extrema are signed16; the near-bed start is <65536.
    // Derive the end from the CURRENT relief, never keep a stale span.
    static constexpr int32_t fadeMultiplier = 20;
    int32_t fadeEndSteps(int32_t matrixMaxSteps, int16_t matrixMinSteps) const {
        return fadeStartSteps_ + (matrixMaxSteps > matrixMinSteps
            ? (matrixMaxSteps - matrixMinSteps) * fadeMultiplier : 0);
    }

    void recordPlannedMove(const PlannedMove& move, float stepsPerMm) {
        // Returning to the current layer cancels a pending Z hop.
        if (move.movesZ)
            pendingLayerSteps_ = move.zSteps == currentLayerSteps_ ? 0 : move.zSteps;
        if (!move.positiveExtrusion)
            return;

        int32_t layerSteps = pendingLayerSteps_;
        // The first XY extrusion can share the height of the prime.
        if (!layerSteps && !currentLayerSteps_ && move.movesXY && move.zSteps > 0)
            layerSteps = move.zSteps;
        pendingLayerSteps_ = 0;
        if (!layerSteps)
            return;

        previousLayerSteps_ = currentLayerSteps_;
        currentLayerSteps_ = layerSteps;
        if (layerSteps > 0 && layerSteps < stepsPerMm) {
            // A descent within the first millimeter can begin a new object.
            if (previousLayerSteps_ > layerSteps)
                previousLayerSteps_ = 0;
            if (!previousLayerSteps_)
                fadeStartSteps_ = layerSteps;
        }
    }

    // Caller converts the validated calibration outside IRQ masks.
    void resetTracking(int32_t calibratedOneMM) {
        pendingLayerSteps_ = 0;
        clearConfirmedLayers(calibratedOneMM);
    }

    void clearConfirmedLayers(int32_t calibratedOneMM) {
        currentLayerSteps_ = 0;
        previousLayerSteps_ = 0;
        fadeStartSteps_ = calibratedOneMM;
    }

private:

    int32_t pendingLayerSteps_ = 0;
    int32_t currentLayerSteps_ = 0;
    int32_t previousLayerSteps_ = 0;
    int32_t fadeStartSteps_;
};

#endif // PRINT_LAYERS_H
