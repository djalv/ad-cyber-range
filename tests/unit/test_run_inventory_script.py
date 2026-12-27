"""The run inventory writer: the connection it describes must work under delegation.

`terraform/stacks/run/inventory.py` writes the run's Ansible inventory from the Terraform
outputs. Ansible keeps the ORIGINAL host's ``inventory_hostname`` when a task is delegated
(``ansible/vars/manager.py``, ``get_delegated_vars_and_hostname``), so a connection variable that
goes through ``inventory_hostname`` connects to the delegated host with the original host's
password: a role delegating from ``app01`` to ``dc01`` was UNREACHABLE for that reason.
"""

import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

SCRIPT = Path(__file__).resolve().parents[2] / "terraform" / "stacks" / "run" / "inventory.py"
PASSWORDS = {"dc01": "pw-dc01", "app01": "pw-app01", "ws01": "pw-ws01"}
VMS = [
    ("dc01", "10.29.30.10", "dc"),
    ("app01", "10.29.20.10", "app"),
    ("ws01", "10.29.10.10", "workstation"),
]


def _outputs():
    """The Terraform outputs of an AD-01 run, as ``terraform output -json`` prints them."""
    vms = {
        name: {
            "ip": ip,
            "vm_id": 101 + index,
            "node": "pve01",
            "role": role,
            "os_family": "windows",
        }
        for index, (name, ip, role) in enumerate(VMS)
    }
    return {
        "vms": {"value": vms},
        "run_id": {"value": "lab-local-01-ad01-0001"},
        "dns_domain": {"value": "polaris.test"},
        "bootstrap_passwords": {"value": PASSWORDS},
        "dsrm_password": {"value": "dsrm"},
    }


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    """The run directory the script wrote the two files into."""
    directory = tmp_path_factory.mktemp("run")
    subprocess.run(  # noqa: S603  # fixed argv, no shell
        [sys.executable, str(SCRIPT), str(directory)],
        input=json.dumps(_outputs()),
        capture_output=True,
        text=True,
        check=True,
    )
    return directory


def _windows_hosts(run_dir):
    """The Windows hosts' blocks of the inventory."""
    inventory = yaml.safe_load((run_dir / "inventory.yml").read_text(encoding="utf-8"))
    return inventory["all"]["children"]["windows"]["hosts"]


class _UnsafeLoader(yaml.SafeLoader):
    """Reads ``credentials.yml``: its scalars carry the ``!unsafe`` tag."""


def _construct_unsafe(loader: yaml.SafeLoader, node: yaml.nodes.ScalarNode) -> str:
    """The scalar under an ``!unsafe`` tag."""
    return str(loader.construct_scalar(node))


_UnsafeLoader.add_constructor("!unsafe", _construct_unsafe)


def test_each_host_references_its_own_password(run_dir):
    """The password reference is keyed by the host's own name, so delegation connects right."""
    hosts = _windows_hosts(run_dir)
    for name in PASSWORDS:
        assert hosts[name]["ansible_password"] == f"{{{{ adlab_admin_passwords['{name}'] }}}}"


def test_nothing_in_the_inventory_goes_through_inventory_hostname(run_dir):
    """No variable may depend on inventory_hostname: under delegation it names the wrong host."""
    text = (run_dir / "inventory.yml").read_text(encoding="utf-8")
    assert "inventory_hostname" not in text


def test_the_inventory_holds_no_password_and_the_credentials_file_is_private(run_dir):
    """The reference keeps the secret in the owner-only credentials file."""
    inventory_text = (run_dir / "inventory.yml").read_text(encoding="utf-8")
    credentials_path = run_dir / "secrets" / "credentials.yml"
    credentials_text = credentials_path.read_text(encoding="utf-8")
    # SafeLoader subclass: the file this project just wrote carries only its own !unsafe scalars.
    credentials = yaml.load(credentials_text, Loader=_UnsafeLoader)  # noqa: S506
    assert all(password not in inventory_text for password in PASSWORDS.values())
    assert credentials["adlab_admin_passwords"] == PASSWORDS
    assert stat.S_IMODE(credentials_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(credentials_path.parent.stat().st_mode) == 0o700
