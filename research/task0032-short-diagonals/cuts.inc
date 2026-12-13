int main() {
    unsigned checks=0,paths=0,joinsBraking=0;
    for (int kind=0;kind<6;++kind) for (int sign=0;sign<4;++sign) {
        std::vector<Chord> path;
        for (int i=0;i<37;++i) {
            int x=i%2 ? 6 : 5, y=11-x;
            if (kind==2 && i%4<2) x=y=(i%2 ? 6 : 5);
            if (kind==3 && i>=18) x=-x;
            if (kind==4 && i>=18) { x=-x; y=-y; }
            if (sign&1) x=-x;
            if (sign&2) y=-y;
            path.push_back({x,y,kind==0 ? 0 : i%2});
        }
        const Plan p={"mirror",path,60,kind==5 ? 2u : 1u};
        const auto total=countSteps(p);
        for (int mode : {0,2,4,7}) for (bool reduction : {false,true}) {
            studyMode=mode;
            reduceNow=reduction;
            crossings=joins=mirrors=triangles=0;
            const auto nominal=run(p,total,0);
            assert(reference.size()==total);
            if (kind<2) {
                assert(mirrors==(mode==0 ? 0u : mode==4 ? 35u : 36u));
                if (!reduction && mode!=4) assert(nominal==(mode ? 1214144 : 2056326));
            }
            if (kind==3 || kind==4)
                assert(mirrors==(mode==0 ? 0u : mode==4 ? 33u : 35u));
            for (unsigned cut=0;cut<total;++cut)
                for (unsigned cause=0;cause<3;++cause) {
                    run(p,cut,cause);
                    ++checks;
                }
            joinsBraking+=crossings;
            ++paths;
        }
    }
    std::printf("Prepared paths %u, armed cuts %u, braking crossings %u\n",paths,checks,joinsBraking);
}
