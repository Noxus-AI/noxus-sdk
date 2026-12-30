"""Shared export/import wire helpers.

Knowledge bases, workflows and agents all export and import the same way, so the
format literals and the request shaping live here rather than three times over.
"""

from __future__ import annotations

from typing import Any, Literal

# "auto" exports the legacy base64 bundle (back-compat with existing pipelines)
# and, on import, detects the format from the payload. "v4" is plaintext
# multi-doc YAML (.nx); "v3" is base64 explicitly.
ExportFormat = Literal["auto", "v3", "v4"]

ImportMode = Literal["clone", "version", "replace"]


def import_body(
    definition: str | bytes,
    version: ExportFormat,
    keep_table_rows: list[str] | None = None,
    table_targets: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Bundles come back from ``export`` as bytes; accept them without ceremony.

    ``keep_table_rows`` names tables of the bundle, by their id in it, whose
    matching table in the workspace keeps its rows. ``table_targets`` maps a
    bundle table its dashboards read to a workspace table they read instead."""
    body: dict[str, Any] = {
        "definition": definition.decode()
        if isinstance(definition, bytes)
        else definition,
        "version": version,
    }
    if keep_table_rows:
        body["keep_table_rows"] = keep_table_rows
    if table_targets:
        body["table_targets"] = table_targets
    return body


def import_params(
    mode: ImportMode,
    activate: bool,
    dry_run: bool,
    accept_table_changes: bool = False,
) -> dict[str, Any]:
    """``accept_table_changes`` applies an import that drops or retypes columns,
    or replaces rows, of tables the workspace already has. Off, such an import
    fails and names the changes; a dry run shows them too."""
    params: dict[str, Any] = {"mode": mode, "activate": activate, "dry_run": dry_run}
    if accept_table_changes:
        params["accept_table_changes"] = True
    return params
