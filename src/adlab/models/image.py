"""Images: how each one is made (``packer/images.yaml``) and the record of every release.

A release, such as ``win11-ent-r001``, is immutable: another build is another revision, under
another VM ID. The records of an installation are its image catalog (ADR-0041).
"""

from __future__ import annotations

from datetime import date  # pydantic needs the type at run time
from typing import Annotated

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from adlab.models.installation import (
    FIRST_TEMPLATE_ID,
    LAST_TEMPLATE_ID,
    TEMPLATE_ID_BLOCK,
    ReleaseTemplate,
)

IMAGE_PATTERN = r"[a-z][a-z0-9-]*[a-z0-9]"

ImageName = Annotated[str, StringConstraints(pattern=rf"^{IMAGE_PATTERN}$")]
ReleaseName = Annotated[str, StringConstraints(pattern=rf"^{IMAGE_PATTERN}-r00[1-9]$")]
Digest = Annotated[str, StringConstraints(pattern=r"^(sha256:[0-9a-f]{64}|sha512:[0-9a-f]{128})$")]


def name_release(image: str, vm_id: int) -> str:
    """Name the release a VM ID stands for: the last digit is the revision.

    Args:
        image: The image, e.g. ``win11-ent``.
        vm_id: The template's VM ID, e.g. 9012.

    Returns:
        The release, e.g. ``win11-ent-r002``.
    """
    return f"{image}-r{vm_id % TEMPLATE_ID_BLOCK:03d}"


class Source(BaseModel):
    """A file an image was made from."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    digest: Digest


class Medium(Source):
    """A file an image is made from, which the operator downloads: nothing here redistributes it.

    Attributes:
        name: What it must be called on the node's storage.
        page: Where its publisher offers it.
        variable: The Packer variable that takes it.
    """

    page: str = Field(pattern=r"^https://")
    variable: str = ""


class License(BaseModel):
    """The terms the operator accepts before a build uses the media."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    page: str = Field(pattern=r"^https://")


class ImageDefinition(BaseModel):
    """How an image is made.

    Attributes:
        base_vm_id: The updated base's VM ID; its releases take the nine that follow.
        directory: Its Packer definition, below ``packer/``.
        script: What makes it on the node instead, by hand, when Packer cannot.
        size_gb: What a build writes to the storage, in GiB: the base and the release.
        evaluation_days: How long the media's evaluation lasts from the base's installation, when a
            clone keeps counting; ``None`` if a clone never stops for that.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    title: str = Field(min_length=1)
    base_vm_id: int = Field(
        ge=FIRST_TEMPLATE_ID - 1, le=LAST_TEMPLATE_ID, multiple_of=TEMPLATE_ID_BLOCK
    )
    directory: str = ""
    script: str = ""
    size_gb: int = Field(ge=1)
    media: tuple[Medium, ...] = Field(min_length=1)
    license: License | None = None
    evaluation_days: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _is_made_in_one_way(self) -> ImageDefinition:
        if bool(self.directory) is bool(self.script):
            msg = "an image has either a Packer directory or a script"
            raise ValueError(msg)
        return self


class ImageDefinitions(BaseModel):
    """The whole ``packer/images.yaml`` document."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int = Field(ge=1, le=1)
    images: dict[ImageName, ImageDefinition] = Field(min_length=1)


class ImageRecord(BaseModel):
    """A release and the template that holds it on a node.

    Attributes:
        fingerprint: SHA-256 of the template's settings, which nobody may change afterwards.
        code: The repository's commit it was built from; empty if nobody knows.
        base_built_at: When its base was installed, which is where an evaluation starts.
        evaluation_end: From this day on, no run may be made from it.
        license_accepted_at: When the operator accepted the media's terms for this build.
        removed_at: When its template was destroyed. The record stays: the name is never reused.
        details: What else is worth knowing, for ``packer/BUILDS.md``.
        notes: How it was verified, in Markdown.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    release: ReleaseName
    node: str = Field(min_length=1)
    vm_id: ReleaseTemplate
    storage: str = Field(min_length=1)
    built_at: AwareDatetime
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    sources: tuple[Source, ...] = Field(min_length=1)
    code: str = ""
    base_built_at: AwareDatetime | None = None
    evaluation_end: date | None = None
    license_accepted_at: AwareDatetime | None = None
    removed_at: AwareDatetime | None = None
    details: dict[str, str] = {}
    notes: str = ""

    @property
    def image(self) -> str:
        """The image it is a release of."""
        return self.release.rpartition("-")[0]

    @model_validator(mode="after")
    def _id_says_the_revision(self) -> ImageRecord:
        if name_release(self.image, self.vm_id) != self.release:
            msg = f"{self.release} cannot be VM {self.vm_id}: its last digit is the revision"
            raise ValueError(msg)
        return self
