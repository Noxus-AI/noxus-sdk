from __future__ import annotations

import uuid
from pathlib import Path

from noxus_sdk.plugins.validate import validate_plugin

_PLUGIN_SOURCE = """
from typing import ClassVar

from noxus_sdk.integrations.base import BaseCredentials, BaseIntegration
from noxus_sdk.ncl import Parameter
from noxus_sdk.plugins import BasePlugin, PluginConfiguration


class _Creds(BaseCredentials):
    type: ClassVar[str] = "{name}_creds"
    api_key: str = Parameter(default="")

    def is_ready(self) -> bool:
        return bool(self.api_key)


class _Integration(BaseIntegration[_Creds]):
    display_name = "Identifier Test"
    image = ""


class _Config(PluginConfiguration):
    pass


class IdentifierPlugin(BasePlugin[_Config]):
    name = "{name}"
    display_name = "Identifier"
    version = "0.0.1"
    description = "d"
    author = "t"
{identifier}
    def integrations(self) -> list[type[BaseIntegration]]:
        return [_Integration]
"""


def _validate(tmp_path: Path, identifier: str | None):
    name = f"identifier_{uuid.uuid4().hex[:8]}"
    package = tmp_path / name
    package.mkdir(parents=True)
    line = f'    identifier = "{identifier}"\n' if identifier is not None else ""
    (package / "__init__.py").write_text(
        _PLUGIN_SOURCE.format(name=name, identifier=line)
    )
    return validate_plugin(tmp_path)


def test_a_plugin_that_declares_an_identifier_has_the_same_id_everywhere(
    tmp_path: Path,
) -> None:
    first, result = _validate(tmp_path / "dev", "com.acme.weather")
    assert first is not None, result.errors
    second, result = _validate(tmp_path / "prod", "com.acme.weather")
    assert second is not None, result.errors

    assert first.identifier == "com.acme.weather"
    # Published: every install of this identifier already has this id.
    assert first.stable_id == uuid.UUID("fabfc2b0-a8fe-59a9-bd03-d7203d3a0446")
    assert second.stable_id == first.stable_id


def test_a_plugin_without_an_identifier_has_no_stable_id(tmp_path: Path) -> None:
    manifest, result = _validate(tmp_path, None)

    assert manifest is not None, result.errors
    assert manifest.identifier is None
    assert manifest.stable_id is None


def test_an_identifier_must_be_a_lowercase_dotted_name(tmp_path: Path) -> None:
    for bad in ("weather", "Com.Acme.Weather", "com acme.weather", "com..acme"):
        manifest, result = _validate(tmp_path / bad.replace(" ", "_"), bad)

        assert manifest is None, bad
        assert any("identifier" in e for e in result.errors), (bad, result.errors)
