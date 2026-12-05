int main(int argc, char** argv) {
    assert(argc == 3);
    unsigned amplitude = std::strtoul(argv[1], nullptr, 10);
    config.noiseAmplitude = amplitude;
    config.noiseBinMs = 73;
    config.seed = std::strtoul(argv[2], nullptr, 10);
    config.baselineDigits = 500;
    config.stiffnessDigitsPerUm = 65.536;
    plant = ScanDynamic::Plant(config, 0, truthUm);
    Printer::axisStepsPerMM[Z_AXIS] = 1280;
    Printer::axisStepsPerMM[X_AXIS] = Printer::axisStepsPerMM[Y_AXIS] = 5;
    scanSettings.fastApproachSteps = -25;
    scanSettings.slowRetreatSteps = 5;
    scanSettings.fastRetreatSteps = 256;
    scanSettings.maxTravelSteps = 1024;
    scanSettings.x.maxPositionSteps = scanSettings.y.maxPositionSteps = 1000;
    largeGrid = true;
    assert(workingMesh.selectSlot(2));
    int marks[10][10]{};
    Printer::strainGauge.begin(HAL::now);
    startHeatBedScan();
    assert(heatBedScanRunning());
    uint32_t dispatchAt = HAL::now;
    while (heatBedScanRunning() && elapsedUs < 14400000000ULL) {
        Printer::strainGauge.service(HAL::now, Calibration::scanPressure.conversionMode(HAL::now));
        const bool ready = !Calibration::scanSession.aborting() && Calibration::scanPressure.service(HAL::now);
        if (ready || int32_t(HAL::now-dispatchAt) >= 0) {
            dispatchAt = HAL::now+10;
            Calibration::tickHeatBedScan();
            assertGridPublication();
            if(workingMesh.format()==BedMesh::scanGridMarker) {
                for(int x=0;x<10;++x) for(int y=0;y<10;++y) {
                    const int mark = workingMesh.entry(x+2,y+2);
                    if(mark == BedMesh::missingScanPoint && !deferred[x][y]) {
                        deferred[x][y]=true; ++deferredCells;
                    }
                    if(publishedCells[x+2][y+2]) {
                        assert(mark != 0 && mark != BedMesh::missingScanPoint);
                        assert(!marks[x][y] || mark==marks[x][y]);
                        marks[x][y]=mark;
                    }
                }
            }
        }
        advanceUs(1000);
    }
    assert(conversions && !saturations && !errors);
    unsigned counted=0;
    for(auto& column:marks) for(int value:column) counted+=value!=0;
    assert(counted==clearedPublications);
    std::printf("{\"amplitude\":%u,\"seed\":%u,\"published_count\":%u,\"saved\":%d,"
                "\"observation_timeout\":%d,\"abort\":%u,\"retry_homes\":%u,\"deferred_cells\":%u,\"elapsed_ms\":%.3f,"
                "\"conversions\":%u,\"peak_force_digits\":%.6f,\"published\":[",
                amplitude, config.seed, counted, int(meshSaved), int(heatBedScanRunning()), unsigned(aborted), recoveryHoming,
                deferredCells, elapsedUs/1000., conversions, plant.peakForce());
    bool first=true;
    for(int x=0;x<10;++x) for(int y=0;y<10;++y) if(marks[x][y]) {
        std::printf("%s[%d,%d,%d]",first?"":",",x,y,marks[x][y]);
        first=false;
    }
    std::printf("],\"stored\":[");
    if(meshSaved) {
        assert(completed && !errors && saveAttempts==1 && storedMesh.available());
        for(int x=0;x<10;++x) for(int y=0;y<10;++y)
            std::printf("%s[%d,%d,%d]",(x||y)?",":"",x,y,int(storedMesh.entry(x+2,y+2)));
    } else assert(!storedMesh.available() && !completed);
    std::puts("]}");
}
