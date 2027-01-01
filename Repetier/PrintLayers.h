#pragma once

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
    // Valid mesh extrema are signed16; the near-bed start is <65536.
    // Derive the end from the CURRENT relief, never keep a stale span.
    static constexpr int32_t fadeMultiplier = 20;
    int32_t fadeEndSteps(int32_t meshMaxSteps, int16_t meshMinSteps) const {
        return fadeStartSteps_ + (meshMaxSteps > meshMinSteps
            ? (meshMaxSteps - meshMinSteps) * fadeMultiplier : 0);
    }

    // Only a new confirmed layer needs to check the current mesh relief.
    bool recordPlannedMove(const PlannedMove& move, float stepsPerMm) {
        // Returning to the current layer cancels a pending Z hop.
        if (move.movesZ)
            pendingLayerSteps_ = move.zSteps == currentLayerSteps_ ? 0 : move.zSteps;
        // A stationary unretract during a hop must leave the candidate
        // pending until a deposition path confirms it or Z returns.
        if (!move.positiveExtrusion || !move.movesXY)
            return false;

        int32_t layerSteps = pendingLayerSteps_;
        // The first XY extrusion can share the height of the prime.
        if (!layerSteps && !currentLayerSteps_ && move.zSteps > 0)
            layerSteps = move.zSteps;
        pendingLayerSteps_ = 0;
        if (!layerSteps)
            return false;

        if (layerSteps < currentLayerSteps_)
            clearFadeCrossing();
        previousLayerSteps_ = currentLayerSteps_;
        currentLayerSteps_ = layerSteps;
        if (layerSteps > 0 && layerSteps < stepsPerMm) {
            // A descent within the first millimeter can begin a new object.
            if (previousLayerSteps_ > layerSteps)
                previousLayerSteps_ = 0;
            if (!previousLayerSteps_)
                fadeStartSteps_ = layerSteps;
        }
        return true;
    }

    // A rising sequence crosses the upper fade boundary only once.
    // Further planning must not overwrite that layer's overlap.
    void rememberFadeCrossing(int32_t end) {
        if (fadeStartSteps_ < end && previousLayerSteps_ < end && end <= currentLayerSteps_) {
            crossingPreviousSteps_ = previousLayerSteps_;
            crossingCurrentSteps_ = currentLayerSteps_;
        }
    }

    struct LayerPair { int32_t previous, current; };
    LayerPair forCompensation(int32_t z, int32_t end) const {
        if (z >= end && end > fadeStartSteps_) {
            // Include the portion of a rising XYZ path above the boundary.
            if (crossingPreviousSteps_ < end && z <= crossingCurrentSteps_)
                return {crossingPreviousSteps_, crossingCurrentSteps_};
            if (z > currentLayerSteps_)
                return {};
        }
        return {previousLayerSteps_, currentLayerSteps_};
    }

    // Caller converts the validated calibration outside IRQ masks.
    void resetTracking(int32_t calibratedOneMM) {
        pendingLayerSteps_ = 0;
        clearConfirmedLayers(calibratedOneMM);
    }

    void clearConfirmedLayers(int32_t calibratedOneMM) {
        clearFadeCrossing();
        currentLayerSteps_ = 0;
        previousLayerSteps_ = 0;
        fadeStartSteps_ = calibratedOneMM;
    }

private:
    void clearFadeCrossing() {
        crossingPreviousSteps_ = 0;
        crossingCurrentSteps_ = 0;
    }

    int32_t pendingLayerSteps_ = 0;
    int32_t currentLayerSteps_ = 0;
    int32_t previousLayerSteps_ = 0;
    int32_t fadeStartSteps_;
    int32_t crossingPreviousSteps_ = 0;
    int32_t crossingCurrentSteps_ = 0;
};

