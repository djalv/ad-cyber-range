"""Unit tests for names derived from a seed."""

import re

import pytest

from adlab.engine.naming import COMPANY_WORDS, domain_name, netbios_name

LABEL = re.compile(r"^[a-z][a-z0-9-]{2,14}$")


def test_the_same_seed_gives_the_same_domain():
    assert domain_name(82914) == domain_name(82914)


def test_ad01_seed_is_pinned():
    # AD-01's manifest seed; changing the derivation would rename every existing run's domain.
    assert domain_name(82914) == "polaris.test"


def test_seeds_spread_over_the_word_list():
    names = {domain_name(seed) for seed in range(2000)}
    assert len(names) == len(COMPANY_WORDS)


def test_every_word_is_a_valid_single_label():
    assert len(set(COMPANY_WORDS)) == len(COMPANY_WORDS)
    assert all(LABEL.match(word) for word in COMPANY_WORDS)


def test_domains_sit_under_the_reserved_test_tld():
    assert all(domain_name(seed).endswith(".test") for seed in range(100))


def test_negative_seed_is_refused():
    with pytest.raises(ValueError, match="non-negative"):
        domain_name(-1)


def test_netbios_name_is_the_first_label_in_capitals():
    assert netbios_name("helios.test") == "HELIOS"


def test_netbios_name_longer_than_15_is_refused():
    with pytest.raises(ValueError, match="15"):
        netbios_name("averyveryverylongname.test")
