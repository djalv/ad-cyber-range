"""Admission: what a run needs against what its node can give now (ADR-0033)."""

import pytest

from adlab.engine.capacity import (
    Demand,
    NodeCapacity,
    add_released,
    find_shortages,
    get_disk_reserve,
)
from adlab.models.installation import StoragePolicy

POLICY = StoragePolicy()
# pve01 with the gateway and the controller up, and nothing else (2026-12-27).
IDLE = NodeCapacity(
    node="pve01",
    total_memory_mb=15914,
    free_memory_mb=12046,
    total_disk_gb=130.3,
    free_disk_gb=70.1,
)
AD_01 = Demand(node="pve01", memory_mb=8704, disks_gb=(50, 60, 64))


def shortages(demand=AD_01, capacity=IDLE, policy=POLICY):
    return find_shortages(demand, capacity, policy)


def changed(**fields):
    return IDLE.model_copy(update=fields)


def test_run_fits_on_an_idle_node():
    assert shortages() == ()


def test_memory_that_something_else_uses_is_not_given_twice():
    (problem,) = shortages(capacity=changed(free_memory_mb=9000))

    # 9000 MiB, less a tenth of the node's 15914 that always stays free.
    assert problem == (
        "pve01: not enough memory now: the run needs 8704 MiB and the node can give 7409, "
        "1295 MiB short"
    )


def test_disks_leave_a_fifth_of_the_storage_free():
    (problem,) = shortages(capacity=changed(free_disk_gb=50))

    assert problem == (
        "pve01: not enough storage now: 3 disks may take 27.0 GiB and 26.1 must stay free, "
        "of 50.0 GiB free: 3.1 GiB short"
    )


def test_disk_never_takes_more_than_its_own_size():
    small = Demand(node="pve01", memory_mb=512, disks_gb=(3, 50))

    assert get_disk_reserve(small, POLICY) == 12


def test_policy_can_reserve_whole_disks():
    whole = StoragePolicy(growth_gb=64, min_free_percent=20)

    (problem,) = shortages(policy=whole)

    assert "3 disks may take 174.0 GiB" in problem


def test_policy_can_keep_more_of_the_storage_free():
    (problem,) = shortages(policy=StoragePolicy(min_free_percent=40))

    assert "52.1 must stay free" in problem


def test_both_shortages_are_named():
    assert len(shortages(capacity=changed(free_memory_mb=0, free_disk_gb=0))) == 2


# What a run gives back when it is destroyed: at most what was reserved for it, and at most what
# the node lost since.


def test_run_that_goes_away_gives_back_what_it_took():
    now = changed(free_memory_mb=3342, free_disk_gb=57)

    after = add_released(now, before=IDLE, memory_mb=8704, disk_gb=27)

    assert after.free_memory_mb == 12046
    assert after.free_disk_gb == pytest.approx(70.1)


def test_run_whose_vms_never_existed_gives_nothing_back():
    assert add_released(IDLE, before=IDLE, memory_mb=8704, disk_gb=27) == IDLE


def test_what_others_took_since_is_not_given_back():
    now = changed(free_memory_mb=1000, free_disk_gb=10)

    after = add_released(now, before=IDLE, memory_mb=8704, disk_gb=27)

    assert after.free_memory_mb == 9704
    assert after.free_disk_gb == 37


def test_node_with_more_room_than_before_keeps_it():
    now = changed(free_memory_mb=13000, free_disk_gb=80)

    assert add_released(now, before=IDLE, memory_mb=8704, disk_gb=27) == now
