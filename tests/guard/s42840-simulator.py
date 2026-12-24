# section 42840
FAMILY = "simulator"
lease_write_label = "simulator: the lease read writes nothing: a dead lease is refused and sim-lease's files keep their bytes"
if os.name != "nt":
    register_simulator_boot_cases()
    register_simulator_hold_cases()
    register_simulator_bypass_cases()
    # LOG_CHECKS_EXTRA joined LOG_CHECKS above this section, so the override checks join LOG_CHECKS here.
    for sim_timed in (False, True):
        sim_label = ("simulator: an owner override lifts a raw boot until it ends (a timed override)"
                     if sim_timed else
                     "simulator: an owner override lifts a raw boot once (a one-act override)")
        LOG_FAMILY[sim_label] = FAMILY
        LOG_CHECKS = LOG_CHECKS + ((sim_label, sim_bypass_override_check(sim_timed)),)
    sim_route_label = "simulator: an owner override lifts a test of a shut-down device (simulator-boot-route)"
    LOG_FAMILY[sim_route_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((sim_route_label, sim_route_override_check()),)
    sim_lease_label = "simulator: an owner override lifts an MCP launch of a shut-down device (simulator-boot-lease)"
    LOG_FAMILY[sim_lease_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((sim_lease_label, sim_lease_override_check()),)
    lease_dead_case, lease_ps_counts = register_simulator_lease_cases()
    LOG_FAMILY[lease_write_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((lease_write_label, lease_no_write_check(lease_dead_case)),)
    for ps_count_label, ps_count_check in lease_ps_counts:
        LOG_FAMILY[ps_count_label] = FAMILY
        LOG_CHECKS = LOG_CHECKS + ((ps_count_label, ps_count_check),)
    lease_ps_label = "simulator: the lease fixtures' fake ps answers each named pid's start and no other"
    LOG_FAMILY[lease_ps_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((lease_ps_label, lease_fake_ps_check()),)
else:
    skip_case("section 42840 (simulator): the boot, hold, bypass, route, lease and fake-ps cases, which need the POSIX fakes", NO_SIMULATOR)
    # NAMED_FIXTURELESS (section 44100) names these four, so each has a row of its own here.
    for sim_label in (lease_write_label, LEASE_NAME_DUO, LEASE_NAME_DOUBLE, LEASE_NAME_PRO):
        skip_case(sim_label, NO_SIMULATOR)

