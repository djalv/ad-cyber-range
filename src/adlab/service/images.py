"""Use cases: the images, from the media to a recorded template, and their removal (ADR-0041)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from adlab.engine.images import (
    DeclaredImage,
    build_record,
    describe_next_revision,
    leave_by_hand,
    needs_new_base,
    plan_image,
)
from adlab.engine.installer import Action, Kind
from adlab.engine.logs import PRIVATE_DIR, PhaseLogs, SecretMask
from adlab.engine.ports import ImageBuild, Stage
from adlab.engine.runs import RunRegistry
from adlab.errors import CompileError, ImageError, InstallationError, RunError
from adlab.preflight import Verdict
from adlab.preflight.images import check_release, find_leftovers
from adlab.preflight.platform import PROBE_IMAGE
from adlab.providers.proxmox import build_api
from adlab.providers.proxmox_images import MEDIA_STORAGE, ProxmoxImages
from adlab.service.image_catalog import (
    list_records,
    load_definitions,
    mark_removed,
    save_record,
)
from adlab.service.scenarios import load_families, load_installation, load_scenario
from adlab.settings import images_dir, installation_path, runs_dir

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from adlab.engine.installer import Change
    from adlab.engine.ports import ControllerSurvey, HostNode, ImageBuilder, ImageHost
    from adlab.models import Installation
    from adlab.models.image import ImageRecord
    from adlab.models.installation import Node
    from adlab.service.steps import StepListener

LOAD_ENVIRONMENT = (
    "load the controller's environment (.env and adlab-secrets env) and run adlab install again"
)


@dataclass(frozen=True)
class ImageWorkshop:
    """Makes the templates that the installation file declares.

    Attributes:
        host: The node's media and templates, with an administrator's credentials.
        builder: Packer, with its own.
    """

    installation: Installation
    host: ImageHost
    builder: ImageBuilder
    controller: ControllerSurvey
    now: Callable[[], datetime] = lambda: datetime.now(UTC)

    def plan(
        self, node: HostNode | None, *, has_new_token: bool = False
    ) -> tuple[tuple[Change, ...], tuple[str, ...]]:
        """Compare the declared templates with the catalog and the node; change nothing.

        Args:
            node: The node as it was discovered; ``None`` if it was not.
            has_new_token: Whether the same plan gives the builder's token another secret, which
                this process does not have.

        Returns:
            What has to be done, and what the operator should know.

        Raises:
            ImageError: If the catalog cannot be read.
            ProviderError: If the node cannot be read.
        """
        declared = self._list_declared()
        changes = [change for image in declared if (change := plan_image(image, self.now()))]
        notes = [note for image in declared if (note := self._describe_expiry(image))]
        missing = {change.wanted.name for change in changes if change.action is Action.CREATE}
        builds = [image for image in declared if image.release in missing]
        common = self._find_common_obstacle(has_new_token=has_new_token) if builds else ""
        obstacles = dict.fromkeys(missing, common) if common else self._find_obstacles(builds, node)
        return (
            tuple(
                leave_by_hand(change, obstacles[change.wanted.name])
                if change.wanted.name in obstacles
                else change
                for change in changes
            ),
            tuple(notes),
        )

    def make(self, changes: Iterable[Change], on_step: StepListener | None = None) -> None:
        """Build and record what a plan says; what is by hand stays as it is.

        Args:
            changes: The plan's changes; only the images matter here.
            on_step: Called with a release and the name of each step that starts.

        Raises:
            ImageError: If a template may not be released; it stays, without a record.
            ProviderError: If a medium, Packer or the node fails. What was made stays, and the next
                plan goes on from there.
        """
        actions = {
            change.wanted.name: change.action
            for change in changes
            if change.wanted.kind is Kind.IMAGE and change.action is not Action.BY_HAND
        }
        images = [image for image in self._list_declared() if image.release in actions]
        builds = [image for image in images if actions[image.release] is Action.CREATE]
        say = on_step or (lambda _release, _step: None)
        self._verify_media(builds, say)
        for image in images:
            if image in builds:
                self._build(image, say)
            say(image.release, "checking and recording")
            self._record(image, is_new=image in builds)

    @property
    def _node(self) -> Node:
        name = self.installation.deployment.targets[0].node
        return next(node for node in self.installation.resources.nodes if node.name == name)

    def _list_declared(self) -> list[DeclaredImage]:
        node, definitions = self._node, load_definitions()
        records = {(record.node, record.vm_id): record for record in list_records()}
        ids = {image.value: vm_id for image, vm_id in node.templates.items()}
        ids[PROBE_IMAGE] = node.probe_template
        return [
            DeclaredImage(
                image=image,
                vm_id=vm_id,
                definition=definitions[image],
                record=records.get((node.name, vm_id)),
                template=self.host.find_template(node.name, vm_id),
                base=self.host.find_template(node.name, definitions[image].base_vm_id),
            )
            for image, vm_id in sorted(ids.items(), key=lambda item: item[1])
        ]

    def _describe_expiry(self, image: DeclaredImage) -> str:
        today = self.now().astimezone(UTC).date()
        finding = check_release(image.image, image.vm_id, image.record, image.template, today)
        if finding.verdict is not Verdict.WARN:
            return ""
        return f"{finding.detail}; {describe_next_revision(image)}"

    def _find_common_obstacle(self, *, has_new_token: bool) -> str:
        """Say why no build can start now; nothing if one may."""
        active = RunRegistry(runs_dir()).find_active()
        if active is not None:
            return f"destroy the run {active.run_id} first: a build needs its memory"
        if has_new_token:
            return f"PROXMOX_TOKEN gets a new secret: {LOAD_ENVIRONMENT}"
        missing = self.builder.list_obstacles()
        return f"{', '.join(missing)}: {LOAD_ENVIRONMENT}" if missing else ""

    def _find_obstacles(
        self, builds: Sequence[DeclaredImage], node: HostNode | None
    ) -> dict[str, str]:
        """Say why each build cannot start now, for those that cannot."""
        obstacles: dict[str, str] = {}
        if not builds:
            return obstacles
        media, written = self.host.list_media(self._node.name), 0
        for image in builds:
            reasons = [
                f"download it from {medium.page} and put it on the storage {MEDIA_STORAGE} of "
                f"{self._node.name} as {medium.name}"
                for medium in image.definition.media
                if medium.name not in media
            ]
            if shortage := self._find_shortage(node, written + image.definition.size_gb):
                reasons.append(shortage)
            if reasons:
                obstacles[image.release] = "; ".join(reasons)
            else:
                written += image.definition.size_gb
        return obstacles

    def _find_shortage(self, node: HostNode | None, written_gb: int) -> str:
        name = self.installation.deployment.targets[0].storage
        storage = next(
            (item for item in (node.storages if node else ()) if item.name == name), None
        )
        if storage is None:
            return f"nobody can tell what {name} has free"
        policy = self.installation.resources.storage_policy
        kept = storage.space.total_gb * policy.min_free_percent / 100
        if storage.space.free_gb - written_gb >= kept:
            return ""
        return (
            f"{name} has {storage.space.free_gb:.0f} GiB free, the builds write about "
            f"{written_gb}, and {policy.min_free_percent}% has to stay free"
        )

    def _verify_media(self, builds: Iterable[DeclaredImage], say: StepListener) -> None:
        verified = set()
        for image in builds:
            say(image.release, "verifying the media")
            for medium in image.definition.media:
                if medium.name not in verified:
                    self.host.verify_medium(self._node.name, medium)
                    verified.add(medium.name)

    def _build(self, image: DeclaredImage, say: StepListener) -> None:
        variables = {
            "proxmox_node": self._node.name,
            "base_vm_id": str(image.definition.base_vm_id),
            "vm_id": str(image.vm_id),
            "image_revision": image.revision,
            "winrm_allowed_from": str(self.controller.get_uplink().address),
            **{
                medium.variable: f"{MEDIA_STORAGE}:iso/{medium.name}"
                for medium in image.definition.media
            },
        }
        directory = images_dir() / "logs"
        directory.mkdir(mode=PRIVATE_DIR, parents=True, exist_ok=True)
        logs = PhaseLogs(directory, SecretMask(self.builder.list_secrets()))

        def run(stage: Stage) -> None:
            name = f"{image.release}-{stage}"
            say(image.release, f"building the {stage}, see {directory / name}.log")
            with logs.open(name) as log:
                self.builder.build(ImageBuild(image.definition.directory, stage, variables), log)

        if needs_new_base(image.base, self.now()):
            run(Stage.BASE)
            base_id = image.definition.base_vm_id
            # Asking now also keeps the administrator's session, which ends after two idle hours.
            if needs_new_base(self._find(base_id), self.now()):
                msg = f"{base_id} is not the base that was just built"
                raise ImageError(msg)
        run(Stage.RELEASE)

    def _record(self, image: DeclaredImage, *, is_new: bool) -> None:
        template = self._find(image.vm_id)
        if any(problem.startswith("net0") for problem in find_leftovers(template or {})):
            self.host.attach_to_lab(self._node.name, image.vm_id)
            template = self._find(image.vm_id)
        made = replace(image, template=template, base=self._find(image.definition.base_vm_id))
        storage = self.installation.deployment.targets[0].storage
        record = build_record(made, self._node.name, storage)
        if is_new:
            facts = {"code": self.builder.get_commit(), "license_accepted_at": self.now()}
            record = record.model_copy(update=facts)
        save_record(record)

    def _find(self, vm_id: int) -> dict[str, str] | None:
        template = self.host.find_template(self._node.name, vm_id)
        return None if template is None else dict(template)


@dataclass(frozen=True)
class ListedImage:
    """A release of the catalog and what it is for.

    Attributes:
        is_declared: Whether the installation file declares it, so that runs are made from it.
        families: The families whose machines use the image.
    """

    record: ImageRecord
    is_declared: bool
    families: tuple[str, ...]


def list_images() -> tuple[ListedImage, ...]:
    """List the releases of the image catalog.

    Returns:
        The releases, by name; the removed ones are among them.

    Raises:
        ImageError: If the catalog cannot be read.
        InstallationError: If the installation file is missing or invalid.
    """
    records = list_records()
    if not records:
        return ()
    nodes = load_installation(installation_path()).resources.nodes
    declared = {
        (node.name, vm_id)
        for node in nodes
        for vm_id in (*node.templates.values(), node.probe_template)
    }
    users = _list_users()
    return tuple(
        ListedImage(
            record=record,
            is_declared=(record.node, record.vm_id) in declared,
            families=tuple(users.get(record.image, ())),
        )
        for record in records
    )


def get_removable_image(release: str) -> ListedImage:
    """Find a release that nothing needs any more.

    Args:
        release: Its name, e.g. ``win11-ent-r001``.

    Returns:
        The release.

    Raises:
        ImageError: If the catalog has no such release, or it is removed already.
        InstallationError: If the installation file declares it.
        RunError: If there is a run, whose disks may be clones of it.
    """
    image = next((item for item in list_images() if item.record.release == release), None)
    if image is None:
        msg = f"{release} is not in the image catalog; `adlab images list` shows it"
        raise ImageError(msg)
    if image.record.removed_at is not None:
        msg = f"{release} was removed on {image.record.removed_at.date()}"
        raise ImageError(msg)
    if image.is_declared:
        msg = f"the installation file declares {release} ({image.record.vm_id}): runs need it"
        raise InstallationError(msg)
    active = RunRegistry(runs_dir()).find_active()
    if active is not None:
        msg = f"destroy the run {active.run_id} first: its disks may be clones of {release}"
        raise RunError(msg)
    return image


def remove_image(release: str, host: ImageHost | None = None) -> None:
    """Destroy the template of a release that nothing needs; its record stays.

    Args:
        release: Its name, e.g. ``win11-ent-r001``.
        host: The node's templates; the installation's own if ``None``.

    Raises:
        AdlabError: If something needs it, or the VM is not the recorded one; nothing was destroyed.
        ProviderError: If the node refuses.
    """
    with RunRegistry(runs_dir()).writing():
        record = get_removable_image(release).record
        host = host or build_image_host()
        template = host.find_template(record.node, record.vm_id)
        if template is not None:
            if template.get("name") != f"tpl-{release}" or template.get("template") != "1":
                msg = f"VM {record.vm_id} is {template.get('name')}, not the template of {release}"
                raise ImageError(msg)
            host.destroy_template(record.node, record.vm_id)
        mark_removed(record)


def build_image_host() -> ImageHost:
    """Build the adapter to the node's templates, with the engine's own token.

    Returns:
        The adapter.

    Raises:
        ProviderError: If the credentials are not in the environment.
    """
    return ProxmoxImages(build_api())


def _list_users() -> dict[str, list[str]]:
    users: dict[str, list[str]] = {}
    for family in load_families():
        try:
            _, definition = load_scenario(family.id)
        except CompileError:
            continue  # its topology is not built yet
        for image in {vm.template.value for vm in definition.vms.values()}:
            users.setdefault(image, []).append(family.id)
    return users
