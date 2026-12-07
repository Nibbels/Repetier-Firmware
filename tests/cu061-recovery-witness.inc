// CU-061 characterization of schema 5's ACTUAL independent block recovery.
// The old representation is internally consistent: each E block has its own
// mode. The arithmetic projection demonstrates why simply deleting E1 MODE
// and retaining the existing independent recovery policy is not sufficient.
// This is NOT a claimed failure of the old representation or new acceptance.
static void cu061IndependentRecovery(FactoryDefaults& defaults) {
    constexpr uint8_t stockMode = 5, changedMode = 6; // independent 32/64 oracle
    constexpr float base0 = 321.0f, base1 = 417.0f;
    uint8_t data[MaxPayload];
    assert(defaults(Extruder0Motion,data,length(Extruder0Motion)));
    BlockDecoder d0(Extruder0Motion,data,length(Extruder0Motion));
    const float factory0 = d0.f32(Field::F_E0_STEPS_PER_MM);
    assert(d0.u8(Field::F_RF_MICRO_STEPS_E0) == stockMode);
    assert(defaults(Extruder1Motion,data,length(Extruder1Motion)));
    BlockDecoder d1(Extruder1Motion,data,length(Extruder1Motion));
    const float factory1 = d1.f32(Field::F_E1_STEPS_PER_MM);
    assert(d1.u8(Field::F_RF_MICRO_STEPS_E1) == stockMode);
    for (uint8_t bad : {uint8_t(Extruder0Motion),uint8_t(Extruder1Motion)}) {
        bool busy = false;
        BusyDevice dev(busy);
        Session<BusyDevice> s(dev,busy,configuredProfile());
        Inspection state;
        assert(s.restore(defaults,state) == Result::Ok);
        assert(s.acknowledge(AllAlerts) == Result::Ok);
        assert(s.commission(90) == Result::Ok);
        const Patch edits[] = {
            Patch::real(Field::F_E0_STEPS_PER_MM,base0*2),
            Patch::byte(Field::F_RF_MICRO_STEPS_E0,changedMode),
#if NUM_EXTRUDER > 1
            Patch::real(Field::F_E1_STEPS_PER_MM,base1*2),
#endif
            Patch::byte(Field::F_RF_MICRO_STEPS_E1,changedMode)
        };
        assert(s.patch(edits,sizeof(edits)/sizeof(edits[0])) == Result::Ok);
        const auto before = dev.bytes;
        // An independent one-bit payload fault, not a torn group update.
        // Leave the stored block CRC/master alone. No fixture changes to
        // recovery or validBlock: both are the maintained implementation.
        dev.bytes[address(bad)+PayloadOffset] ^= 1;
        unsigned loadedBlocks = 0;
        auto consume = [&](uint8_t id,const uint8_t* bytes,uint8_t n,uint32_t) {
            assert(validBlock(id,bytes,n));
            ++loadedBlocks;
            return true;
        };
        assert(s.load(consume,state) == Result::NeedsRecovery && !loadedBlocks);
        assert(state.invalid == blockBit(bad) && !state.uncertain && state.masterValid);
        assert(s.restore(defaults,state) == Result::Ok);
        assert(state.clean && state.masterValid && !state.invalid && !state.uncertain);
        assert(state.alerts == blockBit(bad));
        for (uint16_t pos=0; pos<before.size(); ++pos)
            if (blockOf(pos) != Admin && blockOf(pos) != bad)
                assert(dev.bytes[pos] == before[pos]);
        assert(s.load(consume,state) == Result::Ok && loadedBlocks == Last);
        uint32_t alerts = AllAlerts;
        assert(s.read(Extruder0Motion,data,length(Extruder0Motion),alerts) == Result::Ok);
        BlockDecoder e0(Extruder0Motion,data,length(Extruder0Motion));
        const float steps0 = e0.f32(Field::F_E0_STEPS_PER_MM);
        const uint8_t mode0 = e0.u8(Field::F_RF_MICRO_STEPS_E0);
        assert(s.read(Extruder1Motion,data,length(Extruder1Motion),alerts) == Result::Ok);
        BlockDecoder e1(Extruder1Motion,data,length(Extruder1Motion));
        const float steps1 = e1.f32(Field::F_E1_STEPS_PER_MM);
        const uint8_t mode1 = e1.u8(Field::F_RF_MICRO_STEPS_E1);
        assert(mode0 == (bad == Extruder0Motion ? stockMode : changedMode));
        assert(mode1 == (bad == Extruder1Motion ? stockMode : changedMode));
        assert(steps0 == (bad == Extruder0Motion ? factory0 : base0*2));
        assert(s.read(BedSafety,data,1,alerts) == Result::Ok && data[0] == 90);
        // Current ordinary acknowledgement permits the repaired image;
        // merely relying on its alert would not fix a shared-mode schema.
        assert(s.acknowledge(AllAlerts) == Result::Ok);
        auto inspectOnly = [](uint8_t,const uint8_t*,uint8_t,uint32_t){return true;};
        assert(s.load(inspectOnly,state) == Result::Ok);
        assert(!state.alerts);
#if NUM_EXTRUDER > 1
        assert(steps1 == (bad == Extruder1Motion ? factory1 : base1*2));
        const float independentCalibration = bad == Extruder1Motion ? factory1 : base1;
        const float requiredForSharedMode0 = independentCalibration*(mode0 == changedMode ? 2 : 1);
        const float projectedTravelRatio = steps1 / requiredForSharedMode0;
        assert(projectedTravelRatio == (bad == Extruder0Motion ? 2.0f : 0.5f));
        std::printf("CU061 old independent recovery block %u: MODE E0=%u E1=%u; "
                    "naive shared E0-mode E1 travel ratio %.1f, cutoff 90 preserved\n",
                    unsigned(bad),unsigned(mode0),unsigned(mode1),double(projectedTravelRatio));
#else
        (void)base1;
        assert(factory1 == 0 && steps1 == 0); // absent tool, not a second calibration
        std::printf("CU061 single-tool block %u: absent E1 mode can differ (%u/%u), no E1 steps\n",
                    unsigned(bad),unsigned(mode0),unsigned(mode1));
#endif
    }
}
