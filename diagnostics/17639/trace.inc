// Counters are active only between entry and return of lean_kernel_is_def_eq.
struct counters {
    bool active;
    int projs, path, zone, depth;
    unsigned long long whole, count[3][2], outer[3][2];
};
static thread_local counters probe;
extern "C" void p_begin() { probe = {}; probe.active = true; }
extern "C" void p_end() {
    probe.active = false;
    std::fprintf(stderr, "route,%d,%d,%llu", probe.projs, probe.path, probe.whole);
    for (int i = 0; i < 3; ++i)
        for (int k = 0; k < 2; ++k)
            std::fprintf(stderr, ",%llu,%llu", probe.count[i][k], probe.outer[i][k]);
    std::fprintf(stderr, "\n");
}
// Only time the outermost args/app helper within the current region.
struct measure {
    bool on;
    int k, z;
    uint64_t h;
    explicit measure(int kind) : on(probe.active), k(kind), z(probe.zone), h(0) {
        if (on) {
            ++probe.count[z][k];
            if (!probe.depth++) h = get_num_heartbeats();
        }
    }
    ~measure() {
        if (on && !--probe.depth) probe.outer[z][k] += get_num_heartbeats() - h;
    }
};
