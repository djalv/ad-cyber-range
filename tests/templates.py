"""The templates of an imaginary node, as Proxmox describes them, and their catalog records."""

from datetime import UTC, date, datetime

from adlab.models.image import ImageRecord, Source, name_release
from adlab.preflight.images import compute_fingerprint
from adlab.service.image_catalog import save_record

NAMES = {9001: "ws2022-core", 9011: "win11-ent", 9021: "probe-debian"}
BUILT = {
    9000: "2026-11-29T05:18:54Z",
    9001: "2026-11-29T06:25:54Z",
    9010: "2026-11-29T15:14:55Z",
    9011: "2026-11-29T17:17:55Z",
    9021: "2026-11-29T21:33:44Z",
}


def describe_windows(vm_id, name, disk_gb):
    """A Windows template; a base stays on the build network and has no cloud-init drive."""
    is_base = vm_id % 10 == 0
    mac = f"02:00:00:00:{vm_id // 100}:{vm_id % 100:02}"
    release = {
        "ide0": f"local-lvm:vm-{vm_id}-cloudinit,media=cdrom",
        "net0": f"virtio={mac},bridge=vmbr1,firewall=0,link_down=1",
        "tags": " ",
    }
    return {
        "agent": "1",
        "bios": "ovmf",
        "boot": "order=scsi0",
        "cores": "2",
        "cpu": "x86-64-v2-AES",
        "description": f"{name}. Built by Packer on {BUILT.get(vm_id, '')}; see packer/BUILDS.md.",
        "digest": "0" * 40,
        "efidisk0": f"local-lvm:base-{vm_id}-disk-0,efitype=4m,pre-enrolled-keys=1,size=4M",
        "machine": "q35",
        "memory": "4096",
        "name": name,
        "net0": f"virtio={mac},bridge=vmbr0",
        "ostype": "win11",
        "scsi0": f"local-lvm:base-{vm_id}-disk-1,discard=on,size={disk_gb}G,ssd=1",
        "scsihw": "virtio-scsi-single",
        "template": "1",
        "vmgenid": f"00000000-0000-4000-8000-00000000{vm_id}",
        **({} if is_base else release),
    }


TEMPLATES = {
    9000: describe_windows(9000, "tpl-ws2022-core-base", 40),
    9001: describe_windows(9001, "tpl-ws2022-core-r001", 40),
    9010: describe_windows(9010, "tpl-win11-ent-base", 64),
    9011: describe_windows(9011, "tpl-win11-ent-r001", 64),
    9021: {
        "agent": "enabled=1",
        "boot": "order=scsi0",
        "ciupgrade": "0",
        "cores": "1",
        "description": f"Linux probe. r001, built {BUILT[9021]} by scripts/build-probe-template.sh",
        "digest": "0" * 40,
        "ide2": "local-lvm:vm-9021-cloudinit,media=cdrom",
        "ipconfig0": "ip=dhcp",
        "memory": "512",
        "name": "tpl-probe-debian-r001",
        "net0": "virtio=02:00:00:00:90:21,bridge=vmbr1,firewall=0,link_down=1",
        "ostype": "l26",
        "scsi0": "local-lvm:base-9021-disk-0,discard=on,size=3G,ssd=1",
        "template": "1",
        "vmgenid": "00000000-0000-4000-8000-000000009021",
    },
}


def make_record(vm_id, **changes):
    """The catalog's record of one of the templates above."""
    settings = TEMPLATES[vm_id]
    fields = {
        "release": name_release(NAMES[vm_id], vm_id),
        "node": "pve01",
        "vm_id": vm_id,
        "storage": "local-lvm",
        "built_at": datetime.fromisoformat(BUILT[vm_id]).astimezone(UTC),
        "base_built_at": BUILT.get(vm_id - vm_id % 10),
        "fingerprint": compute_fingerprint(settings),
        "sources": (Source(name="media.iso", digest=f"sha256:{'a' * 64}"),),
        **changes,
    }
    return ImageRecord(**fields)


def record_templates():
    """Fill the installation's catalog; no test depends on the day it runs."""
    for vm_id, evaluation_end in ((9001, None), (9011, date(2099, 1, 1)), (9021, None)):
        save_record(make_record(vm_id, evaluation_end=evaluation_end))
