"""Names derived from a scenario's seed (spec §4): the same seed always gives the same names.

A run's Active Directory domain is a fictitious company under the reserved ``.test`` TLD
(RFC 2606), so it can never collide with a real domain or leak to a real resolver.
"""

from __future__ import annotations

import hashlib

# Fictitious company names: common words, lowercase, single DNS labels of 3-15 characters (a
# NetBIOS domain name is at most 15). Appending changes no existing seed's name; reordering does.
COMPANY_WORDS = (
    "aldebaran",
    "altair",
    "andromeda",
    "aquila",
    "auriga",
    "boreas",
    "callisto",
    "capella",
    "carina",
    "castor",
    "cygnus",
    "deneb",
    "draco",
    "eridanus",
    "helios",
    "hydrus",
    "kepler",
    "lyra",
    "meridian",
    "nimbus",
    "norma",
    "pegasus",
    "perseus",
    "phoenix",
    "polaris",
    "procyon",
    "rigel",
    "selene",
    "sirius",
    "tucana",
    "vega",
    "zephyr",
)
TLD = "test"


def stable_index(seed: int, purpose: str, size: int) -> int:
    """Derive an index from a seed: the same on every platform and Python version.

    Args:
        seed: The scenario manifest's seed.
        purpose: What the index chooses, so that two choices do not move together.
        size: Number of options.

    Returns:
        An index from 0 to ``size - 1``.
    """
    digest = hashlib.sha256(f"{purpose}:{seed}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % size


def domain_name(seed: int) -> str:
    """The run's Active Directory DNS domain for a seed, e.g. ``helios.test``.

    Args:
        seed: The scenario manifest's seed (non-negative).

    Returns:
        A fictitious domain under ``.test``.

    Raises:
        ValueError: If the seed is negative.
    """
    if seed < 0:
        msg = f"seed must be non-negative, got {seed}"
        raise ValueError(msg)
    return f"{COMPANY_WORDS[stable_index(seed, 'domain', len(COMPANY_WORDS))]}.{TLD}"


def netbios_name(domain: str) -> str:
    """The NetBIOS name of a domain: its first label in capitals (at most 15 characters).

    Args:
        domain: A DNS domain name such as ``helios.test``.

    Returns:
        The NetBIOS domain name, e.g. ``HELIOS``.

    Raises:
        ValueError: If the first label is longer than 15 characters.
    """
    label = domain.split(".", 1)[0].upper()
    if len(label) > 15:  # noqa: PLR2004 (the NetBIOS limit)
        msg = f"the first label of {domain!r} is longer than a NetBIOS name allows (15)"
        raise ValueError(msg)
    return label
