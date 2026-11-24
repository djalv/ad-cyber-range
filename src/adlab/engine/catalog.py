"""Load and query the scenario catalog (``scenarios/catalog.yaml``)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
CATALOG_PATH = REPO_ROOT / "scenarios" / "catalog.yaml"


@dataclass(frozen=True)
class Family:
    id: str
    codename: str
    level: str
    vms: int
    theme: str
    status: str

    @property
    def manifest_dir(self) -> Path:
        return REPO_ROOT / "scenarios" / f"{self.id}-{self.codename.lower()}"


@lru_cache(maxsize=1)
def load_catalog(path: Path | None = None) -> list[Family]:
    p = path or CATALOG_PATH
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    families = [
        Family(
            id=item["id"],
            codename=item["codename"],
            level=item["level"],
            vms=int(item["vms"]),
            theme=item["theme"],
            status=item.get("status", "planned"),
        )
        for item in data["families"]
    ]
    return families


def get_family(scenario_id: str) -> Family | None:
    return next((f for f in load_catalog() if f.id == scenario_id), None)
