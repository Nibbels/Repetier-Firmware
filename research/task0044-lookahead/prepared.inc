// Host-only probe. Use real prepared profiles as storage inputs. No
// cross-axis energy transfer is assumed and no timer output is driven.
const auto bits44 = [](float f) {
    uint32_t v;
    static_assert(sizeof(v) == sizeof(f), "binary32");
    std::memcpy(&v,&f,sizeof(v));
    return v;
};
study::Scale scale44{};
for (unsigned a = 0; a < 4; ++a) scale44.mmPerStep[a] = Printer::mmPerStep(a);
for (bool allow : {false,true}) for (unsigned path = 0; path < 6; ++path) {
    const char* names[] = {"X16","X16/15","feeds","X+E","circle","circle+E"};
    study::CellStore<1,6> cells;
    study::CellStore<1,5> five;
    study::CellStore<1,3> three;
    unsigned tinyFive = 0, tinyThree = 0;
    unsigned head = 0, depth = 0, sent = 0;
    unsigned minimum = 48, maximum = 0, sum = 0, full = 0, wide = 0, compact = 0;
    const unsigned count = 2048;
    for (unsigned done = 0; done < count; ++done) {
        while (sent < count && depth < 48) {
            const unsigned j = sent;
            int32_t steps[4] = {16,0,0,0};
            if (path == 1) steps[0] -= j%2;
            if (path == 3) steps[3] = 1+j%2;
            if (path >= 4) {
                // A 512-chord closed polygon of radius 1304 fixture steps.
                const double angle = 6.2831853071795864769 / 512;
                steps[0] = std::lround(1304*std::cos(angle*(j+1))) -
                           std::lround(1304*std::cos(angle*j));
                steps[1] = std::lround(1304*std::sin(angle*(j+1))) -
                           std::lround(1304*std::sin(angle*j));
                if (path == 5) steps[3] = 1+j%2;
            }
            PrintLine m{};
            float distances[4];
            for (uint8_t a = 0; a < 4; ++a) {
                m.setAxisSteps(a,steps[a]);
                distances[a] = std::abs(steps[a])*Printer::mmPerStep(a);
            }
            m.setSegmentGeometry(distances,depth >= MOVE_CACHE_LOW);
            const float feed = path == 2 ? 100-j%5 : 100;
            assert(MotionPlanner::prepareCheckedMove(m,distances,feed,depth,true));
            const auto& g = m.lookahead;
            const auto& p = m.stepProfile;
            study::Prepared record{};
            for (unsigned a = 0; a < 4; ++a) record.delta[a] = m.delta[a];
            record.steps = m.stepsRemaining;
            record.primary = m.primaryAxis;
            record.direction = m.dir;
            record.flags = m.flags;
            record.join = m.joinFlags;
            record.task = m.task;
            record.peak = p.vMax;
            record.advance = p.advanceL;
            record.acceleration = g.accelerationPrim;
            record.distance = bits44(g.distance);
            record.fullSpeed = bits44(m.fullSpeed);
            record.xyzNorm = bits44(sqrtf(RMath::sqr(g.speedX)+RMath::sqr(g.speedY)+RMath::sqr(g.speedZ)));
            record.absE = bits44(fabsf(g.speedE));
            const unsigned i = (head + depth)%48;
            if (!cells.put(i,record,allow ? &scale44 : nullptr)) {
                assert(depth >= 24);
                break;
            }
            const auto check = [&](const study::Prepared& value) {
                for (unsigned a = 0; a < 4; ++a) assert(value.delta[a] == record.delta[a]);
                assert(value.primary == record.primary && value.direction == record.direction);
                assert(value.advance == record.advance && value.steps == record.steps);
                assert(value.fullSpeed == record.fullSpeed && value.xyzNorm == record.xyzNorm);
                assert(value.absE == record.absE && value.distance == record.distance);
                assert(value.acceleration == record.acceleration && value.peak == record.peak);
                assert(value.flags == record.flags && value.join == record.join);
                assert(value.junction == record.junction && value.task == record.task);
            };
            const auto decoded = cells.unpack(i,&scale44);
            check(decoded);
            if (allow) {
                assert(five.put(i,record,&scale44) && five.single(i));
                assert(three.put(i,record,&scale44) && three.single(i));
                tinyFive += five.compact(i);
                tinyThree += three.compact(i);
                check(five.unpack(i,&scale44));
                check(three.unpack(i,&scale44));
            }
            if (allow && path >= 4 && sent >= 512 && sent < 560) {
                // Capture only the 48 admitted moves, excluding rejected retries.
                std::printf("grid44 %s %u %u %u %u %u\n",names[path],unsigned(decoded.steps),
                            unsigned(bits44(distances[0])),unsigned(bits44(distances[1])),
                            unsigned(decoded.acceleration),unsigned(decoded.peak));
            }
            if (!cells.single(i)) ++wide;
            if (cells.compact(i)) ++compact;
            ++sent;
            ++depth;
        }
        assert(depth);
        if (done >= 512 && done < 1536) {
            sum += depth;
            if (minimum > depth) minimum = depth;
            if (maximum < depth) maximum = depth;
            if (depth == 48) ++full;
        }
        cells.drop(head);
        if (allow) {
            five.drop(head);
            three.drop(head);
        }
        head = (head+1)%48;
        --depth;
    }
    assert(sent == count && !depth && !cells.occupied());
    assert(!five.occupied() && !three.occupied());
    if (allow) std::printf("short %s keys 6/5/3 tiny %u/%u/%u of %u\n",
                           names[path],compact,tinyFive,tinyThree,count);
    if (path == 0) assert(minimum == 48);
    if (allow) assert(minimum == 48 && !wide && compact);
    if (!allow && path >= 4) assert(wide && maximum < 48);
    std::printf("prepared %-9s %s slots %u..%u avg %.2f full %u/1024 extended %u tiny %u\n",
                names[path],allow?"inline":"shared",minimum,maximum,sum/1024.,full,wide,compact);
}
