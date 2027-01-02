"""What may leave the controller, for a person or a program that helps the operator (ADR-0055).

Everything that comes from outside is data: a log, a provider's message, a resource's name. The
sanitizer looks for what must not leave by its value and by its shape, and replaces it. What it lets
through is one short line.
"""

from __future__ import annotations

import hmac
import re
from hashlib import sha256
from ipaddress import ip_interface
from typing import TYPE_CHECKING

from adlab.engine.logs import MASK, SecretMask

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

MAX_INPUT = 64 * 1024  # characters of a text that are read at all
MAX_TEXT = 500
PSEUDONYM_DIGITS = 8

# A private key, a Kerberos ticket or an NT hash. The run's own passwords are looked for by value,
# so that a report may still talk about passwords.
SECRET_SHAPES = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY"
    r"|\$krb5"
    r"|(?-i:\bdo[G-L][A-Za-z0-9+/]{40})"  # a ticket file (KRB-CRED) in base64
    r"|(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])",
    re.IGNORECASE,
)
# A Kerberos key is as long as a file's SHA-256, which a report may cite: only its label tells.
KEY_LABEL = re.compile(r"aes[-_ ]?(?:128|256)", re.IGNORECASE)
KEY_DIGITS = re.compile(r"[0-9a-f]{32}", re.IGNORECASE)
# What is left out whatever else the text says. The name stays, if there is one: it says what was
# there.
_SECRETS = tuple(
    re.compile(pattern, flags)
    for pattern, flags in (
        # Up to the text's end if the key was cut.
        (r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-*|$)", 0),
        (r"\$krb5\S*", re.IGNORECASE),
        (r"\bdo[G-L][A-Za-z0-9+/=]{40,}", 0),
        (r"(?P<name>aes[-_ ]?(?:128|256)[^\s:=]*[\s:=]+)[0-9a-f]{32,}", re.IGNORECASE),
        (r"\beyJ[\w-]{8,}\.[\w-]+\.[\w-]+", 0),  # a web token (JWT)
        (r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bsk-[\w-]{16,}|\bgh[pousr]_\w{20,}", 0),
        (r"\bAGE-SECRET-KEY-\w+", re.IGNORECASE),
        # The user and the password of an address, which may hold an @ or a / of its own.
        (r"(?P<name>://)\S+(?=@)", 0),
        # These may be several words, and nobody can tell where they end.
        (r"(?P<name>(?:authorization|pass[-_ ]?phrase)s?[\"']?\s*[:=]\s*)\S.*", re.IGNORECASE),
        (
            r"(?P<name>(?:pass(?:word|wd)|pwd|secret|token|credential"
            r"|(?:api|private|preshared)[-_]?key)s?[\"']?\s*[:=]\s*(?:bearer\s+|basic\s+)?)"
            r"(?:\"(?:[^\"\\]|\\.)*(?:\"|$)|'[^']*(?:'|$)|[^\s\"']\S*)",
            re.IGNORECASE,
        ),
        (r"(?<![\w+/])[A-Za-z0-9+/]{43}=(?![\w+/=])", 0),  # a key of WireGuard, public ones too
        (r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b", re.IGNORECASE),  # Proxmox' tokens
        (r"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])", re.IGNORECASE),
        (r"\bCR-[0-9A-F]{12}\b", 0),  # what the target document of a run carries
    )
)
# A text that holds one of these is a private document or quotes one: none of it leaves.
_DOCUMENTS = {
    "VPN profile": re.compile(r"\[(?:Interface|Peer)\]"),
    "Terraform state": re.compile(r"\"(?:terraform_version|lineage)\"\s*:"),
    "answer key": re.compile(r"\bartifact_ids\b|\"seed\"\s*:"),
    "list of identities": re.compile(r"\"(?:sam|display_name)\"\s*:"),
}
_PERSON = re.compile(r"(?<![\w.+-])(?!root@)[\w.+-]+@(?:pam\b|[\w-]+(?:\.[\w-]+)+)")
_HOME = re.compile(r"(?<=/home/)[^/\s]+|(?<=Users[\\/])[^\\/\s]+")
_URL_HOST = re.compile(r"(?<=://)[A-Za-z0-9.-]+")
_ADDRESSES = (
    re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?:/\d{1,2})?(?!\w|\.\d)"),
    re.compile(
        r"(?<![\w:.])(?:[0-9a-f]{0,4}:){2,7}[0-9a-f]{0,4}(?:/\d{1,3})?(?!\w|:[0-9a-f:])", re.I
    ),
)
_MAC = re.compile(r"(?<![\w:])(?:[0-9a-f]{2}:){5}[0-9a-f]{2}(?!\w|:[0-9a-f]{2}\b)", re.IGNORECASE)
# A host of a home network, by the endings such networks use. Any other name looks like a file's.
_LOCAL_NAME = re.compile(
    r"(?<![\w.-])(?:[\w-]+\.)+(?:lan|local|home|internal|localdomain|home\.arpa)(?![.-]?\w)",
    re.IGNORECASE,
)


def looks_secret(line: str) -> bool:
    """Tell whether a line looks like it holds a hash, a ticket or a key.

    Args:
        line: The line.

    Returns:
        Whether it does. A password has no shape: the run's own are looked for by value.
    """
    label = KEY_LABEL.search(line)
    has_key = label is not None and KEY_DIGITS.search(line, label.end()) is not None
    return has_key or SECRET_SHAPES.search(line) is not None


class Sanitizer:
    """Takes out of a text what must not leave the controller.

    Secrets become ``********``. An address, and a person's or a host's name, becomes a pseudonym,
    which is the same wherever it appears in this installation.
    """

    def __init__(
        self, key: bytes, secrets: Iterable[str] = (), aliases: Mapping[str, str] | None = None
    ) -> None:
        """Prepare it for an installation.

        Args:
            key: What the pseudonyms are made with. Whoever has it can find an address by trying
                all of them, so it stays on the controller.
            secrets: The secrets that are known by value.
            aliases: The names that are known, and what stands for each of them.
        """
        self._key = key
        self._mask = SecretMask(_join_line(secret) for secret in secrets)
        self._aliases = {name.casefold(): alias for name, alias in (aliases or {}).items() if name}
        # The longest first: a full name contains the short one.
        names = sorted(self._aliases, key=len, reverse=True)
        self._names = re.compile(
            rf"(?<!\w)(?:{'|'.join(map(re.escape, names))})(?!\w)" if names else r"(?!)",
            re.IGNORECASE,
        )

    def apply(self, text: str) -> str:
        """Clean a text.

        Args:
            text: The text, from anywhere.

        Returns:
            One printable line of at most ``MAX_TEXT`` characters.
        """
        line = _join_line(text[:MAX_INPUT])
        for kind, mark in _DOCUMENTS.items():
            if mark.search(line):
                return f"[a {kind} was left out]"
        line = self._hide_names(self._hide_secrets(line))
        if len(text) > MAX_INPUT:
            # The cut may have gone through a secret, whose first half nothing recognizes.
            line = f"{line.rpartition(' ')[0]} …"
        return line if len(line) <= MAX_TEXT else f"{line[: MAX_TEXT - 1]}…"

    def _hide_secrets(self, line: str) -> str:
        line = self._mask.apply(line)
        for shape in _SECRETS:
            line = shape.sub(lambda found: f"{found.groupdict().get('name') or ''}{MASK}", line)
        return line

    def _hide_names(self, line: str) -> str:
        line = self._names.sub(lambda found: self._aliases[found[0].casefold()], line)
        line = _PERSON.sub(lambda found: self._name("person", found[0]), line)
        line = _HOME.sub(self._hide_home, line)
        line = _URL_HOST.sub(self._hide_host, line)
        line = _LOCAL_NAME.sub(lambda found: self._name("host", found[0]), line)
        line = _MAC.sub(lambda found: self._name("address", found[0]), line)
        for shape in _ADDRESSES:
            line = shape.sub(self._hide_address, line)
        return line

    def _hide_home(self, found: re.Match[str]) -> str:
        return found[0] if self._is_alias(found[0]) else self._name("person", found[0])

    def _hide_host(self, found: re.Match[str]) -> str:
        hidden = self._hide_address(found)
        is_named = hidden != found[0] or self._is_alias(found[0])
        return hidden if is_named else self._name("host", found[0])

    def _is_alias(self, name: str) -> bool:
        return name in self._aliases.values()

    def _hide_address(self, found: re.Match[str]) -> str:
        text, colon = found[0], ""
        if text.endswith(":") and not _is_address(text):
            text, colon = text[:-1], ":"  # the sentence's, not the address'
        if not _is_address(text):
            return found[0]  # a time, or the number of a version
        address = ip_interface(text)
        is_host = address.network.prefixlen == address.max_prefixlen
        return self._name("address" if is_host else "network", str(address)) + colon

    def _name(self, kind: str, value: str) -> str:
        digest = hmac.new(self._key, f"{kind}:{value.casefold()}".encode(), sha256).hexdigest()
        return f"{kind}-{digest[:PSEUDONYM_DIGITS]}"


def _is_address(text: str) -> bool:
    try:
        ip_interface(text)
    except ValueError:
        return False
    return True


def _join_line(text: str) -> str:
    """Make one line of a text, without the characters that nobody sees."""
    spaced = "".join(" " if char.isspace() else char for char in text)
    return " ".join("".join(char for char in spaced if char.isprintable()).split())
