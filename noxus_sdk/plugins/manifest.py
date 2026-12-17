from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field

from noxus_sdk.datasources.schemas import DatasourceDefinition
from noxus_sdk.integrations.schemas import IntegrationDefinition
from noxus_sdk.nodes.schemas import NodeDefinition
from noxus_sdk.plugins.types import PluginCategory
from noxus_sdk.triggers.schemas import TriggerDefinition

if TYPE_CHECKING:
    from pathlib import Path


MANIFEST_FILENAME = "manifest.json"

# Published: every plugin installed with an identifier has an id derived from
# it, so changing this moves every such plugin to a new id.
PLUGIN_ID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://noxus.ai/plugins")


class PluginSandboxSettings(BaseModel):
    """The part of a manifest read before the sandbox exists, so only ever
    from manifest.json, never from the plugin class."""

    # Sandbox budget for the plugin's warm worker, in manager slots (one slot =
    # 1/8 CPU core + 256 MiB). Plugins are light, so one by default.
    execution_slots: int = Field(default=1, ge=1)

    # Optional shell command the platform runs inside the plugin's sandbox
    # once at provision time, after the dependency install (e.g. installing
    # system packages or CLI tools the nodes shell out to). Non-zero exit
    # fails the install. Must be idempotent: re-provisioning re-runs it.
    setup_command: str | None = None


class PluginManifest(PluginSandboxSettings):
    """Complete plugin specification combining manifest and spec"""

    # Core plugin metadata
    name: str
    display_name: str
    version: str
    description: str
    category: PluginCategory = PluginCategory.OTHER
    author: str

    # A globally unique, reverse-domain name ("com.acme.weather"). With one, the
    # plugin is installed under the same id in every environment, so a flow
    # that references it works wherever the plugin is installed.
    identifier: str | None = Field(
        default=None,
        max_length=255,
        pattern=r"^[a-z0-9_-]+(\.[a-z0-9_-]+)+$",
    )

    # pyproject [project].dependencies, captured at manifest generation so the
    # platform can display what a plugin installs.
    dependencies: list[str] = []

    # Configuration
    config: dict

    # Execution configuration
    execution: Literal["runtime", "docker", "remote"] = "runtime"
    image: str | None = None
    endpoint: str | None = None

    # Plugin components. V1 and V2 nodes are kept as separate entities: a V1
    # node renders/wires with edge connectors, a V2 node with bindable config
    # fields — the platform backs each with a different generic executor.
    nodes: list[NodeDefinition] = []
    nodes_v2: list[NodeDefinition] = []
    integrations: list[IntegrationDefinition] = []
    triggers: list[TriggerDefinition] = []
    datasources: list[DatasourceDefinition] = []

    @property
    def stable_id(self) -> uuid.UUID | None:
        if self.identifier is None:
            return None
        return uuid.uuid5(PLUGIN_ID_NAMESPACE, self.identifier)

    @classmethod
    def from_file(cls, file_path: Path) -> PluginManifest:
        """Load plugin manifest from a file"""
        with open(file_path) as f:
            return cls.model_validate_json(f.read())

    def with_sandbox_settings_of(
        self, settings: PluginSandboxSettings
    ) -> PluginManifest:
        return self.model_copy(
            update={
                "execution_slots": settings.execution_slots,
                "setup_command": settings.setup_command,
            }
        )
