"""An imitation of the gateway: OPNsense's saved objects, and what pf made of them."""

import json
from dataclasses import replace
from pathlib import Path

from adlab.engine.gateway_policy import TUNNEL_GROUP, WAYS, render_rule
from adlab.engine.gateway_state import LoadedRule
from adlab.engine.installer import Action, Kind
from adlab.networking.gateway_ssh import parse_state

FIXTURE = Path(__file__).parent / "fixtures/opnsense/gateway-state.json"


def read_fixture():
    """Load what the real gateway answered on 2026-12-29, with other addresses and keys."""
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


class Interrupted(BaseException):
    """The controller, or the connection, died here."""


class FakeGateway:
    """Keeps what is saved apart from what is loaded, and can die between any two steps."""

    def __init__(self, answer=None):
        self.state = parse_state(json.dumps(answer or read_fixture()))
        self.saved = {"1700000000.0001": self.state.items}
        self.revision = "1700000000.0001"
        self.timer = None
        self.dies_at = None
        self.steps = []
        self.breaks_rules = False
        self.numbers = iter(range(1, 1000))

    # What `adlab gateway` calls.

    def read(self):
        self._step("read")
        return self.state

    def get_revision(self):
        self._step("revision")
        return self.revision

    def fetch_config(self):
        self._step("fetch")
        return "<opnsense/>\n"

    def write(self, changes):
        self._write(changes)

    def apply(self, changes, savepoint=""):
        self._empty_tables()
        self._stop_timer(savepoint)
        self._write(changes)
        self._load(savepoint)
        self._empty_tables()
        return self.revision

    def confirm(self, savepoint):
        self._step("confirm")
        assert self.timer == savepoint
        self.timer = None

    def restore(self, revision):
        self._empty_tables()
        self._stop_timer("")
        self._step("restore")
        self._save(self.saved[revision])
        self._load("")
        self._empty_tables()

    # What happens inside.

    def _step(self, name):
        if len(self.steps) == self.dies_at:
            raise Interrupted
        self.steps.append(name)

    def _write(self, changes):
        if not changes:
            return
        self._step("save")
        items = {item.ref: item for item in self.state.items}
        for change in changes:
            wanted, ref = change.wanted, change.found.ref if change.found else ""
            if change.action is Action.REMOVE:
                del items[ref]
                continue
            ref = ref or f"new-{next(self.numbers)}"
            unnamed = {"enabled": "0"} if wanted.kind is Kind.PEER else {}
            old = change.found.values if change.found else unnamed
            values = {**old, **wanted.values}
            items[ref] = replace(wanted, values=values, ref=ref)
        self._save(tuple(items.values()))

    def _save(self, items):
        self.state = replace(self.state, items=items)
        self.revision = f"17000000{len(self.saved):02}.5"
        self.saved[self.revision] = items

    def _stop_timer(self, savepoint):
        if not savepoint:
            self._step("stop timer")
            self.timer = None

    def _load(self, savepoint):
        if savepoint:
            self._step("timer")
            assert self.timer is None, "OPNsense runs one timer at a time"
            self.timer = savepoint
        self._step("load")
        self.load_rules()

    def load_rules(self):
        """Make pf's rules from the saved ones, as `configctl filter reload` does."""
        rules = [item for item in self.state.items if item.kind is Kind.RULE]
        ours = [
            LoadedRule(line, rule.ref)
            for rule in sorted(rules, key=lambda rule: int(rule.values["sequence"]))
            if rule.values["enabled"] == "1"
            for line in render_rule(rule.values, "vtnet0")
        ]
        refs = {item.ref for items in self.saved.values() for item in items}
        others = [rule for rule in self.state.rules if rule.label not in refs]
        if self.breaks_rules:
            ours = ours[1:]
        aliases = [item for item in self.state.items if item.kind is Kind.ALIAS]
        tables = {
            alias.name: frozenset(alias.values["content"].split())
            for alias in aliases
            if alias.values["type"] != "port"
        }
        devices = {
            name: replace(device, groups=device.groups | {"LAB"})
            if name.startswith("vtnet1_vlan")
            else device
            for name, device in self.state.devices.items()
        }
        devices["wg0"] = replace(
            self.state.devices.get("wg0", devices["vtnet1_vlan10"]),
            addresses=frozenset({"10.220.0.1"}),
            groups=frozenset({"wg", TUNNEL_GROUP}),
        )
        self.state = replace(
            self.state, rules=(*others, *ours), tables=tables, devices=devices, listeners=()
        )

    def _empty_tables(self):
        self._step("empty")
        self.fill_tables(**dict.fromkeys(WAYS, ()))

    def fill_tables(self, **tables):
        """Let somebody in, as the engine does."""
        tables = {name: frozenset(entries) for name, entries in tables.items()}
        self.state = replace(self.state, tables={**self.state.tables, **tables})

    def run_out_of_time(self):
        """Do what OPNsense's rollback timer does when nobody confirms: only the rules go back."""
        if self.timer:
            old = [item for item in self.saved[self.timer] if item.kind is Kind.RULE]
            rest = [item for item in self.state.items if item.kind is not Kind.RULE]
            self.timer = None
            self._save((*rest, *old))
            self.load_rules()
