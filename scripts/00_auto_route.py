"""00_auto_route.py - Rayyan Drop-Zone Router (_DROP_HERE -> structured folders).

Scans _DROP_HERE/ for .zip, .csv, .ris, and .nbib exports, classifies each file by
headers and row counts, routes with ISO date stamps (_v2/_v3 on same-day collision),
verifies destination non-emptiness before deleting source files, and logs every move
in data/file_routing_audit.csv.
"""

from __future__ import annotations

import csv
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_utils import (  # noqa: E402
    REPO_ROOT,
    append_routing_audit,
    parse_rayyan_notes,
    today_iso,
    utc_now_iso,
    versioned_dest_path,
)

IGNORED_NAMES = {".gitkeep"}
IGNORED_SUFFIXES = {".crdownload", ".part", ".tmp"}
SUPPORTED_DIRECT_SUFFIXES = {".csv", ".ris", ".nbib"}


def _is_ignored(path: Path) -> bool:
    name = path.name
    if name in IGNORED_NAMES or name.startswith("~$") or name.startswith("."):
        return True
    if path.suffix.lower() in IGNORED_SUFFIXES:
        return True
    return False


def _count_ris_records(path: Path) -> int:
    count = 0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("TY  -"):
                count += 1
    return count


def _count_nbib_records(path: Path) -> int:
    count = 0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("PMID-") or line.startswith("OWN -"):
                if line.startswith("PMID-"):
                    count += 1
    return count


def _classify_csv(path: Path) -> tuple[str, int, Path, str]:
    """Return (classification, row_count, target_dir, target_stem)."""
    date_str = today_iso()
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        header_set = set(headers)

        # Rayyan customizations log schema
        if {"created_at", "user_id", "article_id", "key", "value"}.issubset(header_set):
            row_count = sum(1 for _ in reader)
            return (
                "customizations_log",
                row_count,
                REPO_ROOT / "screening" / "Pilot",
                f"customizations_log_{date_str}",
            )

        # Rayyan article export schema (baseline or unblinded screening)
        if "key" in header_set and "title" in header_set and "notes" in header_set:
            row_count = 0
            inclusion_rows = 0
            for row in reader:
                row_count += 1
                if "RAYYAN-INCLUSION:" in (row.get("notes") or ""):
                    parsed = parse_rayyan_notes(row.get("notes"))
                    if parsed["has_inclusion_tag"]:
                        inclusion_rows += 1

            if inclusion_rows == 0 and row_count >= 4500:
                return (
                    "baseline_citations",
                    row_count,
                    REPO_ROOT / "screening" / "Baseline",
                    f"deduplicated_{row_count}_{date_str}",
                )
            if inclusion_rows > 0 and 15 <= row_count <= 100:
                return (
                    "pilot_unblinded",
                    row_count,
                    REPO_ROOT / "screening" / "Pilot",
                    f"pilot_raw_unblinded_{date_str}",
                )
            if inclusion_rows > 0 and row_count > 100:
                return (
                    "tiab_unblinded",
                    row_count,
                    REPO_ROOT / "screening" / "Title_Abstract",
                    f"tiab_raw_unblinded_{date_str}",
                )
            return (
                f"unrecognized_rayyan_csv_rows={row_count}_incl={inclusion_rows}",
                row_count,
                REPO_ROOT / "_DROP_HERE" / "_NEEDS_REVIEW",
                path.stem,
            )

        row_count = sum(1 for _ in reader)
        return (
            "unrecognized_csv",
            row_count,
            REPO_ROOT / "_DROP_HERE" / "_NEEDS_REVIEW",
            path.stem,
        )


def _classify_file(path: Path) -> tuple[str, int, Path, str]:
    suffix = path.suffix.lower()
    date_str = today_iso()
    if suffix == ".csv":
        return _classify_csv(path)
    if suffix == ".ris":
        count = _count_ris_records(path)
        if 5000 <= count <= 6500:
            return (
                "baseline_ris",
                count,
                REPO_ROOT / "screening" / "Baseline",
                f"deduplicated_{count}_{date_str}",
            )
        return (
            "unrecognized_ris",
            count,
            REPO_ROOT / "_DROP_HERE" / "_NEEDS_REVIEW",
            path.stem,
        )
    if suffix == ".nbib":
        count = _count_nbib_records(path)
        if 5000 <= count <= 6500:
            return (
                "baseline_nbib",
                count,
                REPO_ROOT / "screening" / "Baseline",
                f"deduplicated_{count}_{date_str}",
            )
        return (
            "unrecognized_nbib",
            count,
            REPO_ROOT / "_DROP_HERE" / "_NEEDS_REVIEW",
            path.stem,
        )
    return (
        "unrecognized_file",
        0,
        REPO_ROOT / "_DROP_HERE" / "_NEEDS_REVIEW",
        path.stem,
    )


def _route_single_file(src_path: Path, logical_source: str, audit_rows: list[dict]) -> Path:
    classification, row_count, dest_dir, dest_stem = _classify_file(src_path)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = versioned_dest_path(dest_dir, dest_stem, src_path.suffix.lower())
    shutil.copy2(src_path, dest_path)

    if not dest_path.exists() or dest_path.stat().st_size == 0:
        raise RuntimeError(f"Failed verification after copying {src_path} -> {dest_path}")

    rel_dest = dest_path.relative_to(REPO_ROOT).as_posix()
    action = "quarantined_needs_review" if "_NEEDS_REVIEW" in rel_dest else "routed"
    audit_rows.append(
        {
            "timestamp_utc": utc_now_iso(),
            "source_path": logical_source,
            "destination_path": rel_dest,
            "classification": classification,
            "row_count": row_count,
            "action": action,
            "notes": "",
        }
    )
    print(f"[00_auto_route] {action}: {logical_source} -> {rel_dest} ({classification}, rows={row_count})")
    return dest_path


def run_routing(repo_root: Path = REPO_ROOT) -> int:
    drop_dir = repo_root / "_DROP_HERE"
    drop_dir.mkdir(parents=True, exist_ok=True)

    audit_rows: list[dict] = []
    routed_count = 0

    for item in sorted(drop_dir.iterdir()):
        if item.name == "_NEEDS_REVIEW" or item.is_dir():
            continue
        if _is_ignored(item):
            continue

        suffix = item.suffix.lower()
        logical_src = item.relative_to(repo_root).as_posix()

        if suffix == ".zip":
            verified_dests: list[Path] = []
            with tempfile.TemporaryDirectory(prefix="rayyan_zip_") as tmp_dir:
                tmp_path = Path(tmp_dir)
                try:
                    with zipfile.ZipFile(item, "r") as zf:
                        zf.extractall(tmp_path)
                except zipfile.BadZipFile as exc:
                    dest_dir = drop_dir / "_NEEDS_REVIEW"
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    dest_path = versioned_dest_path(dest_dir, item.stem, suffix)
                    shutil.copy2(item, dest_path)
                    audit_rows.append(
                        {
                            "timestamp_utc": utc_now_iso(),
                            "source_path": logical_src,
                            "destination_path": dest_path.relative_to(repo_root).as_posix(),
                            "classification": "bad_zip",
                            "row_count": 0,
                            "action": "quarantined_needs_review",
                            "notes": str(exc),
                        }
                    )
                    if dest_path.exists() and dest_path.stat().st_size > 0:
                        item.unlink()
                    continue

                extracted_files = [
                    p for p in sorted(tmp_path.rglob("*")) if p.is_file() and not _is_ignored(p)
                ]
                if not extracted_files:
                    dest_dir = drop_dir / "_NEEDS_REVIEW"
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    dest_path = versioned_dest_path(dest_dir, item.stem, suffix)
                    shutil.copy2(item, dest_path)
                    audit_rows.append(
                        {
                            "timestamp_utc": utc_now_iso(),
                            "source_path": logical_src,
                            "destination_path": dest_path.relative_to(repo_root).as_posix(),
                            "classification": "empty_zip",
                            "row_count": 0,
                            "action": "quarantined_needs_review",
                            "notes": "ZIP contained no routable files",
                        }
                    )
                    verified_dests.append(dest_path)
                else:
                    for ef in extracted_files:
                        inner_rel = ef.relative_to(tmp_path).as_posix()
                        dest = _route_single_file(ef, f"{logical_src}!/{inner_rel}", audit_rows)
                        verified_dests.append(dest)
                        routed_count += 1

            if verified_dests and all(p.exists() and p.stat().st_size > 0 for p in verified_dests):
                item.unlink()

        elif suffix in SUPPORTED_DIRECT_SUFFIXES:
            dest = _route_single_file(item, logical_src, audit_rows)
            if dest.exists() and dest.stat().st_size > 0:
                item.unlink()
                routed_count += 1
        else:
            dest = _route_single_file(item, logical_src, audit_rows)
            if dest.exists() and dest.stat().st_size > 0:
                item.unlink()
                routed_count += 1

    append_routing_audit(audit_rows, repo_root=repo_root)
    if routed_count == 0 and not audit_rows:
        print("[00_auto_route] No new files in _DROP_HERE/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_routing())
