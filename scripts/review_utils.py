"""Shared helpers for the Handheld Smart-Device Scoping Review pipeline.

Strictly deterministic utilities (PRISMA-trAIce compliant: zero AI/LLM screening).
"""

from __future__ import annotations

import csv
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
OFFICIAL_TITLE = "Handheld Smart-Device Use in Children and Youth (0–15 Years): A Scoping Review"

REVIEWER_1_KEYS = ("Moiz", "Moiz Abbas Lodhger")
REVIEWER_2_KEYS = ("Ibrahim", "Ibrahim Adamali")
VALID_DECISIONS = ("Included", "Excluded", "Maybe")

_RAYYAN_SECTION_RE = re.compile(
    r"(?:^|\s\|\s)(RAYYAN-INCLUSION|RAYYAN-EXCLUSION-REASONS|RAYYAN-LABELS|USER-NOTES):"
)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 Z format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_now_str() -> str:
    """Return current local timestamp string."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_iso() -> str:
    """Return today's local date in YYYY-MM-DD format."""
    return datetime.now().strftime("%Y-%m-%d")


def versioned_dest_path(target_dir: Path, stem: str, suffix: str) -> Path:
    """Return a non-overwriting destination path using _v2/_v3 if needed."""
    candidate = target_dir / f"{stem}{suffix}"
    if not candidate.exists():
        return candidate
    idx = 2
    while True:
        candidate = target_dir / f"{stem}_v{idx}{suffix}"
        if not candidate.exists():
            return candidate
        idx += 1


def parse_ruby_hash(raw: str) -> dict[str, Any]:
    """Parse Rayyan's Ruby-style hash string (e.g. {\"Moiz\"=>\"Excluded\"}) safely."""
    text = raw.strip()
    if not text or not text.startswith("{"):
        return {}
    out: list[str] = []
    in_str = False
    escape = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            i += 1
        else:
            if ch == '"':
                in_str = True
                out.append(ch)
                i += 1
            elif ch == "=" and i + 1 < n and text[i + 1] == ">":
                out.append(":")
                i += 2
            else:
                out.append(ch)
                i += 1
    json_candidate = "".join(out)
    try:
        parsed = json.loads(json_candidate)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def normalize_decision(value: Any) -> str:
    """Normalize a Rayyan decision value to Included/Excluded/Maybe/Pending."""
    if not isinstance(value, str):
        return "Pending"
    cleaned = value.strip().lower()
    if cleaned in ("included", "include"):
        return "Included"
    if cleaned in ("excluded", "exclude"):
        return "Excluded"
    if cleaned in ("maybe", "undecided"):
        return "Maybe"
    return "Pending"


def _pick_reviewer_value(mapping: dict[str, Any], keys: tuple[str, ...]) -> Any:
    """Look up a reviewer in a dictionary using exact or case-insensitive prefix match."""
    for key in keys:
        if key in mapping:
            return mapping[key]
    lower_map = {str(k).strip().lower(): v for k, v in mapping.items()}
    for key in keys:
        if key.lower() in lower_map:
            return lower_map[key.lower()]
    for k_low, val in lower_map.items():
        if any(key.lower() in k_low for key in keys):
            return val
    return None


def parse_rayyan_notes(notes_str: str | None) -> dict[str, Any]:
    """Parse Rayyan's `notes` column into structured reviewer decisions, reasons, and labels."""
    text = notes_str or ""
    matches = list(_RAYYAN_SECTION_RE.finditer(text))
    sections: dict[str, str] = {}
    for idx, match in enumerate(matches):
        name = match.group(1)
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        sections[name] = text[start:end].strip()

    inclusion_map = parse_ruby_hash(sections.get("RAYYAN-INCLUSION", ""))
    user_notes_map = parse_ruby_hash(sections.get("USER-NOTES", ""))

    rev1_dec = normalize_decision(_pick_reviewer_value(inclusion_map, REVIEWER_1_KEYS))
    rev2_dec = normalize_decision(_pick_reviewer_value(inclusion_map, REVIEWER_2_KEYS))

    excl_raw = sections.get("RAYYAN-EXCLUSION-REASONS", "")
    exclusion_reasons = [x.strip() for x in excl_raw.split(",") if x.strip()]

    labels_raw = sections.get("RAYYAN-LABELS", "")
    labels = [x.strip() for x in labels_raw.split(",") if x.strip()]

    rev1_notes_raw = _pick_reviewer_value(user_notes_map, REVIEWER_1_KEYS) or []
    rev2_notes_raw = _pick_reviewer_value(user_notes_map, REVIEWER_2_KEYS) or []
    rev1_notes = [str(x).strip() for x in rev1_notes_raw] if isinstance(rev1_notes_raw, list) else [str(rev1_notes_raw).strip()]
    rev2_notes = [str(x).strip() for x in rev2_notes_raw] if isinstance(rev2_notes_raw, list) else [str(rev2_notes_raw).strip()]

    def _format_reasons_labels(decision: str, notes: list[str]) -> str:
        parts: list[str] = []
        if decision == "Excluded" and exclusion_reasons:
            parts.append("Rayyan-Excl: " + "; ".join(exclusion_reasons))
        if decision in ("Included", "Maybe") and labels:
            parts.append("Labels: " + "; ".join(labels))
        if notes:
            parts.append("Notes: " + "; ".join(n for n in notes if n))
        return " | ".join(parts)

    return {
        "rev1_decision": rev1_dec,
        "rev2_decision": rev2_dec,
        "exclusion_reasons": exclusion_reasons,
        "labels": labels,
        "rev1_notes": rev1_notes,
        "rev2_notes": rev2_notes,
        "rev1_reasons_labels": _format_reasons_labels(rev1_dec, rev1_notes),
        "rev2_reasons_labels": _format_reasons_labels(rev2_dec, rev2_notes),
        "has_inclusion_tag": "RAYYAN-INCLUSION" in sections,
    }


def append_routing_audit(rows: list[dict[str, Any]], repo_root: Path = REPO_ROOT) -> None:
    """Append file-routing audit records to data/file_routing_audit.csv."""
    if not rows:
        return
    audit_path = repo_root / "data" / "file_routing_audit.csv"
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "timestamp_utc",
        "source_path",
        "destination_path",
        "classification",
        "row_count",
        "action",
        "notes",
    ]
    write_header = not audit_path.exists() or audit_path.stat().st_size == 0
    with audit_path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def find_latest_dated_file(directory: Path, pattern: str) -> Path | None:
    """Find the most recent file matching glob pattern, preferring YYYY-MM-DD(_vN) ordering."""
    if not directory.exists():
        return None
    candidates = [p for p in directory.glob(pattern) if p.is_file()]
    if not candidates:
        return None

    def _sort_key(path: Path) -> tuple[str, int, float]:
        match = re.search(r"(\d{4}-\d{2}-\d{2})(?:_v(\d+))?", path.stem)
        date_part = match.group(1) if match else "0000-00-00"
        ver_part = int(match.group(2)) if (match and match.group(2)) else 1
        return (date_part, ver_part, path.stat().st_mtime)

    return max(candidates, key=_sort_key)


def run_git(
    args: list[str],
    repo_root: Path = REPO_ROOT,
    timeout: int = 120,
) -> subprocess.CompletedProcess[str]:
    """Run a git command safely without interactive prompts."""
    cmd = ["git"]
    if os.environ.get("GIT_SSL_CAINFO") or os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY"):
        cmd.extend(["-c", "http.sslBackend=openssl"])
    cmd.extend(args)

    env = os.environ.copy()
    env.setdefault("GIT_TERMINAL_PROMPT", "0")
    env.setdefault("GCM_INTERACTIVE", "never")

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        cmd,
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=creationflags,
    )
