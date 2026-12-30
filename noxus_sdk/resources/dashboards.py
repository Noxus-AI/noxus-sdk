"""Dashboard export and import.

    bundle = client.dashboards.export(dashboard_id)
    definition_only = client.dashboards.export(dashboard_id, include_table_rows=False)
    client.dashboards.import_(bundle, table_targets={file_table_id: my_table_id})

A dashboard exports as a .nx file (YAML): the widgets of one of its versions
(``version_id``, the current one when omitted) and, unless
``include_dependencies`` is false, the workspace tables they read, with their
rows unless ``include_table_rows`` is false.
"""

from __future__ import annotations

from typing import Any

from noxus_sdk.resources._exports import (
    ExportFormat,
    ImportMode,
    import_body,
    import_params,
)
from noxus_sdk.resources.base import BaseService


def _export_params(
    version_id: str | None, include_dependencies: bool, include_table_rows: bool
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "include_dependencies": include_dependencies,
        "include_table_rows": include_table_rows,
    }
    if version_id:
        params["version_id"] = version_id
    return params


class DashboardService(BaseService[dict]):
    def export_preview(
        self,
        dashboard_id: str,
        *,
        version_id: str | None = None,
        include_dependencies: bool = True,
        include_table_rows: bool = True,
    ) -> dict:
        """What ``export`` would carry, and any warnings, without producing it."""
        return self.client.get(
            f"/v1/dashboards/{dashboard_id}/export/preview",
            params=_export_params(version_id, include_dependencies, include_table_rows),
        )

    async def aexport_preview(
        self,
        dashboard_id: str,
        *,
        version_id: str | None = None,
        include_dependencies: bool = True,
        include_table_rows: bool = True,
    ) -> dict:
        return await self.client.aget(
            f"/v1/dashboards/{dashboard_id}/export/preview",
            params=_export_params(version_id, include_dependencies, include_table_rows),
        )

    def export(
        self,
        dashboard_id: str,
        *,
        version_id: str | None = None,
        include_dependencies: bool = True,
        include_table_rows: bool = True,
    ) -> bytes:
        """Export a dashboard as a .nx file (YAML)."""
        return self.client._request(
            "POST",
            f"/v1/dashboards/{dashboard_id}/export",
            params=_export_params(version_id, include_dependencies, include_table_rows),
        ).content

    async def aexport(
        self,
        dashboard_id: str,
        *,
        version_id: str | None = None,
        include_dependencies: bool = True,
        include_table_rows: bool = True,
    ) -> bytes:
        response = await self.client._arequest(
            "POST",
            f"/v1/dashboards/{dashboard_id}/export",
            params=_export_params(version_id, include_dependencies, include_table_rows),
        )
        return response.content

    def import_(
        self,
        definition: str | bytes,
        *,
        version: ExportFormat = "auto",
        mode: ImportMode = "clone",
        dry_run: bool = False,
        table_targets: dict[str, str] | None = None,
        keep_table_rows: list[str] | None = None,
        accept_table_changes: bool = False,
    ) -> list[dict]:
        """Import a dashboard file. ``table_targets`` maps a table of the file,
        by its id in it, to a workspace table the dashboard reads instead, as
        it is; that table needs every column the dashboard reads.
        ``keep_table_rows`` names tables of the file whose matching workspace
        table keeps its rows."""
        return self.client.post(
            "/v1/workflows/import",
            import_body(definition, version, keep_table_rows, table_targets),
            params=import_params(mode, False, dry_run, accept_table_changes),
        )

    async def aimport_(
        self,
        definition: str | bytes,
        *,
        version: ExportFormat = "auto",
        mode: ImportMode = "clone",
        dry_run: bool = False,
        table_targets: dict[str, str] | None = None,
        keep_table_rows: list[str] | None = None,
        accept_table_changes: bool = False,
    ) -> list[dict]:
        return await self.client.apost(
            "/v1/workflows/import",
            import_body(definition, version, keep_table_rows, table_targets),
            params=import_params(mode, False, dry_run, accept_table_changes),
        )
