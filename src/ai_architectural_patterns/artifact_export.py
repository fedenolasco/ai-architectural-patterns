"""Shared pattern artifact export helpers.

This module defines a small internal exporter API that example scripts can use
to write canonical JSON artifacts, embeddable HTML fragments, and an optional
mirrored copy into a separately configured target repository.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from html import escape
from pathlib import Path, PurePosixPath
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOCAL_DIR = REPO_ROOT / "artifacts"


@dataclass(frozen=True)
class PatternArtifact:
    pattern_id: str
    pattern_title: str
    stage_id: int
    stage_title: str
    source_pattern_path: str
    example_entrypoint: str
    summary: str
    sections: list[dict[str, Any]]
    query: str | None = None
    artifact_version: str | None = None
    visible_version_label: str | None = None
    generated_at_utc: str | None = None
    snapshot_kind: str = "curated-demo"
    source_repo: str = "ai-architectural-patterns"
    live_repo_url: str | None = None


def _env_flag(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off", ""}


def _resolve_dir_from_env(name: str, default: Path) -> Path:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return Path(value)


def _resolve_optional_dir_from_env(name: str) -> Path | None:
    value = os.getenv(name)
    if value is None or not value.strip():
        return None
    return Path(value)


def _timestamp_now() -> datetime:
    return datetime.now(UTC)


def _artifact_version(now: datetime) -> str:
    configured = os.getenv("PATTERN_ARTIFACTS_VERSION")
    if configured:
        return configured.strip()
    return now.strftime("%Y.%m.%d")


def _visible_version_label(version: str) -> str:
    return f"Pattern Artifact v{version}"


def _timestamp_filename(now: datetime) -> str:
    return now.strftime("%Y-%m-%dT%H%M%SZ")


def _normalize_live_repo_url(pattern_path: str, explicit_url: str | None) -> str | None:
    if explicit_url:
        return explicit_url
    base = os.getenv("PATTERN_ARTIFACTS_LIVE_REPO_BASE_URL", "").strip().rstrip("/")
    if not base:
        return None
    return f"{base}/{pattern_path.strip('/')}"


def canonical_pattern_id_from_source_path(source_pattern_path: str) -> str:
    normalized_path = source_pattern_path.replace("\\", "/").strip()
    leaf = PurePosixPath(normalized_path.rstrip("/")).name
    if not leaf:
        raise ValueError("source_pattern_path must point to a pattern folder")

    match = re.match(r"^\d+-(.+)$", leaf)
    return match.group(1) if match else leaf


def validate_pattern_artifact(artifact: PatternArtifact) -> None:
    canonical_pattern_id = canonical_pattern_id_from_source_path(artifact.source_pattern_path)
    if artifact.pattern_id != canonical_pattern_id:
        raise ValueError(
            "pattern_id must match the folder-derived slug from source_pattern_path: "
            f"expected '{canonical_pattern_id}', got '{artifact.pattern_id}'"
        )


def _artifact_to_dict(artifact: PatternArtifact) -> dict[str, Any]:
    validate_pattern_artifact(artifact)
    now = _timestamp_now()
    version = artifact.artifact_version or _artifact_version(now)
    generated_at = artifact.generated_at_utc or now.strftime("%Y-%m-%dT%H:%M:%SZ")
    visible_label = artifact.visible_version_label or _visible_version_label(version)
    payload = asdict(artifact)
    payload["artifact_version"] = version
    payload["generated_at_utc"] = generated_at
    payload["visible_version_label"] = visible_label
    payload["live_repo_url"] = _normalize_live_repo_url(artifact.source_pattern_path, artifact.live_repo_url)
    return payload


def _render_section(section: dict[str, Any]) -> str:
    section_type = section.get("type", "text")
    title = escape(str(section.get("title", "")))
    parts = ["<section class=\"pattern-artifact__section\">"]
    if title:
        parts.append(f"<h5 class=\"pattern-artifact__section-title\">{title}</h5>")

    if section_type == "table":
        columns = [escape(str(column)) for column in section.get("columns", [])]
        rows = section.get("rows", [])
        parts.append("<div class=\"pattern-artifact__table-wrap\"><table><thead><tr>")
        for column in columns:
            parts.append(f"<th>{column}</th>")
        parts.append("</tr></thead><tbody>")
        for row in rows:
            parts.append("<tr>")
            for cell in row:
                parts.append(f"<td>{escape(str(cell))}</td>")
            parts.append("</tr>")
        parts.append("</tbody></table></div>")
    elif section_type == "callout":
        parts.append(f"<div class=\"pattern-artifact__callout\">{escape(str(section.get('content', '')))}</div>")
    elif section_type == "key_value":
        items = section.get("items", [])
        parts.append("<dl class=\"pattern-artifact__key-values\">")
        for item in items:
            key = escape(str(item.get("key", "")))
            value = escape(str(item.get("value", "")))
            parts.append(f"<div><dt>{key}</dt><dd>{value}</dd></div>")
        parts.append("</dl>")
    else:
        parts.append(f"<pre class=\"pattern-artifact__text\">{escape(str(section.get('content', '')))}</pre>")

    parts.append("</section>")
    return "".join(parts)


def render_pattern_artifact_html(payload: dict[str, Any]) -> str:
    title = escape(str(payload["pattern_title"]))
    summary = escape(str(payload.get("summary", "")))
    version = escape(str(payload["visible_version_label"]))
    generated_at = escape(str(payload["generated_at_utc"]))
    live_repo_url = payload.get("live_repo_url")

    parts = [
        f"<section class=\"pattern-artifact\" data-pattern-id=\"{escape(str(payload['pattern_id']))}\">",
        "<header class=\"pattern-artifact__header\">",
        f"<div><h4 class=\"pattern-artifact__title\">{title}</h4><p class=\"pattern-artifact__summary\">{summary}</p></div>",
        f"<div class=\"pattern-artifact__meta\"><span>{version}</span><span>{generated_at}</span></div>",
        "</header>",
    ]
    for section in payload.get("sections", []):
        parts.append(_render_section(section))
    if live_repo_url:
        parts.append(
            "<footer class=\"pattern-artifact__footer\">"
            f"<a href=\"{escape(str(live_repo_url))}\" target=\"_blank\" rel=\"noreferrer\">Open full runnable pattern</a>"
            "</footer>"
        )
    parts.append("</section>")
    return "".join(parts)


def _replace_directory_tree(source_dir: Path, destination_dir: Path) -> None:
    if destination_dir.exists():
        shutil.rmtree(destination_dir)
    shutil.copytree(source_dir, destination_dir)


def _sync_portfolio_artifact_tree(local_root: Path, portfolio_root: Path) -> None:
    portfolio_root.mkdir(parents=True, exist_ok=True)
    source_directories = [entry for entry in local_root.iterdir() if entry.is_dir()]
    source_names = {entry.name for entry in source_directories}

    for source_dir in source_directories:
        _replace_directory_tree(source_dir, portfolio_root / source_dir.name)

    for destination_dir in portfolio_root.iterdir():
        if destination_dir.is_dir() and destination_dir.name not in source_names:
            shutil.rmtree(destination_dir)


def export_pattern_artifact(
    artifact: PatternArtifact,
    *,
    write_json: bool = True,
    write_html: bool = True,
    copy_to_portfolio: bool | None = None,
) -> dict[str, str]:
    if not _env_flag("PATTERN_ARTIFACTS_ENABLED", True):
        return {}

    payload = _artifact_to_dict(artifact)
    now = _timestamp_now()
    timestamp_name = _timestamp_filename(now)
    local_root = _resolve_dir_from_env("PATTERN_ARTIFACTS_LOCAL_DIR", DEFAULT_LOCAL_DIR)
    local_base = local_root / payload["pattern_id"]
    local_base.mkdir(parents=True, exist_ok=True)

    output_paths: dict[str, str] = {}

    if write_json:
        latest_json = local_base / "latest.json"
        versioned_json = local_base / f"{timestamp_name}.json"
        json_text = json.dumps(payload, indent=2, ensure_ascii=True)
        latest_json.write_text(json_text + "\n", encoding="utf-8")
        versioned_json.write_text(json_text + "\n", encoding="utf-8")
        output_paths["local_json"] = str(latest_json)
        output_paths["local_json_versioned"] = str(versioned_json)

    html_text = ""
    if write_html:
        html_text = render_pattern_artifact_html(payload)
        latest_html = local_base / "latest.html"
        versioned_html = local_base / f"{timestamp_name}.html"
        latest_html.write_text(html_text, encoding="utf-8")
        versioned_html.write_text(html_text, encoding="utf-8")
        output_paths["local_html"] = str(latest_html)
        output_paths["local_html_versioned"] = str(versioned_html)

    should_copy = copy_to_portfolio if copy_to_portfolio is not None else _env_flag("PATTERN_ARTIFACTS_COPY_TO_PORTFOLIO", True)
    if should_copy:
        portfolio_root = _resolve_optional_dir_from_env("PATTERN_ARTIFACTS_PORTFOLIO_DIR")
        if portfolio_root is None:
            return output_paths
        portfolio_base = portfolio_root / payload["pattern_id"]
        try:
            _sync_portfolio_artifact_tree(local_root, portfolio_root)
            if write_json and "local_json" in output_paths:
                output_paths["portfolio_json"] = str(portfolio_base / "latest.json")
            if write_html and "local_html" in output_paths:
                output_paths["portfolio_html"] = str(portfolio_base / "latest.html")
        except OSError as exc:
            print(f"Pattern artifact mirror warning: {exc}")

    return output_paths