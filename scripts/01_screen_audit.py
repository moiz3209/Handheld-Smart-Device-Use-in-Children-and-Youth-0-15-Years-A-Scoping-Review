"""01_screen_audit.py - Pilot & Title/Abstract Kappa + Conflict Extractor.

Strictly analytical (PRISMA-trAIce compliant: parses human Rayyan decisions only).
Computes percent agreement, unweighted Cohen's kappa with analytical 95% CI,
3x3 confusion matrix, and exports conflict/consensus sheets while preserving
any human-entered consensus cells across reruns.
"""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import cohen_kappa_score, confusion_matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_utils import (  # noqa: E402
    REPO_ROOT,
    VALID_DECISIONS,
    find_latest_dated_file,
    local_now_str,
    parse_rayyan_notes,
)

CONFLICT_COLUMNS = [
    "record_id",
    "title",
    "year",
    "rev1_decision",
    "rev2_decision",
    "rev1_reasons_labels",
    "rev2_reasons_labels",
    "consensus_decision",
    "final_exclusion_code",
    "resolution_note",
]

PRESERVED_HUMAN_COLUMNS = (
    "consensus_decision",
    "final_exclusion_code",
    "resolution_note",
)


def _fleiss_cohen_everitt_se(cm: np.ndarray, kappa: float) -> float:
    """Analytical large-sample standard error for unweighted Cohen's kappa (Fleiss et al., 1969)."""
    n = float(cm.sum())
    if n <= 1:
        return 0.0
    p = cm / n
    row_m = p.sum(axis=1)
    col_m = p.sum(axis=0)
    pe = float(np.sum(row_m * col_m))
    denom = 1.0 - pe
    if denom <= 1e-12:
        return 0.0

    k = cm.shape[0]
    term1 = 0.0
    term2 = 0.0
    for i in range(k):
        term1 += p[i, i] * ((1.0 - (row_m[i] + col_m[i]) * (1.0 - kappa)) ** 2)
        for j in range(k):
            if i != j:
                term2 += p[i, j] * (((col_m[i] + row_m[j]) * (1.0 - kappa)) ** 2)

    term3 = (kappa - pe * (1.0 - kappa)) ** 2
    var = max(0.0, (term1 + term2 - term3) / (n * (denom ** 2)))
    return math.sqrt(var)


def _interpret_kappa(kappa: float) -> str:
    if kappa < 0:
        return "Poor (<0.00)"
    if kappa <= 0.20:
        return "Slight (0.00–0.20)"
    if kappa <= 0.40:
        return "Fair (0.21–0.40)"
    if kappa <= 0.60:
        return "Moderate (0.41–0.60)"
    if kappa <= 0.80:
        return "Substantial (0.61–0.80)"
    return "Almost Perfect (0.81–1.00)"


def _format_year(raw_year: str | None) -> str:
    val = (raw_year or "").strip()
    if val.endswith(".0"):
        val = val[:-2]
    return val


def _load_existing_consensus(path: Path) -> dict[str, dict[str, str]]:
    """Read existing human consensus entries keyed by record_id so they are never lost."""
    if not path.exists():
        return {}
    preserved: dict[str, dict[str, str]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rid = (row.get("record_id") or "").strip()
            if not rid:
                continue
            preserved[rid] = {col: (row.get(col) or "") for col in PRESERVED_HUMAN_COLUMNS}
    return preserved


def audit_stage(stage_label: str, input_csv: Path, output_prefix: str) -> dict:
    """Audit a single screening stage CSV and write summary + conflict sheet."""
    with input_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    parsed_records = []
    for row in rows:
        parsed = parse_rayyan_notes(row.get("notes"))
        parsed_records.append(
            {
                "record_id": (row.get("key") or "").strip(),
                "title": (row.get("title") or "").strip(),
                "year": _format_year(row.get("year")),
                **parsed,
            }
        )

    dual = [
        r
        for r in parsed_records
        if r["rev1_decision"] in VALID_DECISIONS and r["rev2_decision"] in VALID_DECISIONS
    ]
    pending = len(parsed_records) - len(dual)

    y1 = [r["rev1_decision"] for r in dual]
    y2 = [r["rev2_decision"] for r in dual]

    if dual:
        agree_count = sum(1 for a, b in zip(y1, y2) if a == b)
        pct_agree = 100.0 * agree_count / len(dual)
        cm = confusion_matrix(y1, y2, labels=list(VALID_DECISIONS))
        kappa = float(cohen_kappa_score(y1, y2, labels=list(VALID_DECISIONS)))
        se = _fleiss_cohen_everitt_se(cm, kappa)
        ci_low = max(-1.0, kappa - 1.96 * se)
        ci_high = min(1.0, kappa + 1.96 * se)

        # Supplementary binary metrics: (Included/Maybe) vs Excluded
        y1_bin = ["Advance" if d in ("Included", "Maybe") else "Excluded" for d in y1]
        y2_bin = ["Advance" if d in ("Included", "Maybe") else "Excluded" for d in y2]
        bin_agree = 100.0 * sum(1 for a, b in zip(y1_bin, y2_bin) if a == b) / len(dual)
        cm_bin = confusion_matrix(y1_bin, y2_bin, labels=["Advance", "Excluded"])
        kappa_bin = float(cohen_kappa_score(y1_bin, y2_bin, labels=["Advance", "Excluded"]))
        se_bin = _fleiss_cohen_everitt_se(cm_bin, kappa_bin)
        ci_bin_low = max(-1.0, kappa_bin - 1.96 * se_bin)
        ci_bin_high = min(1.0, kappa_bin + 1.96 * se_bin)
    else:
        agree_count = 0
        pct_agree = 0.0
        cm = np.zeros((3, 3), dtype=int)
        kappa = 0.0
        se = 0.0
        ci_low = 0.0
        ci_high = 0.0
        bin_agree = 0.0
        kappa_bin = 0.0
        ci_bin_low = 0.0
        ci_bin_high = 0.0

    # Extract conflicts (any disagreement OR any Maybe needing resolution)
    conflict_rows = [
        r
        for r in parsed_records
        if (
            r["rev1_decision"] in VALID_DECISIONS
            and r["rev2_decision"] in VALID_DECISIONS
            and (
                r["rev1_decision"] != r["rev2_decision"]
                or r["rev1_decision"] == "Maybe"
                or r["rev2_decision"] == "Maybe"
            )
        )
    ]

    out_dir = input_csv.parent
    conflicts_csv = out_dir / f"{output_prefix}_conflicts_and_consensus.csv"
    existing = _load_existing_consensus(conflicts_csv)

    resolved_count = 0
    with conflicts_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CONFLICT_COLUMNS)
        writer.writeheader()
        for r in conflict_rows:
            prev = existing.get(r["record_id"], {})
            consensus_val = prev.get("consensus_decision", "")
            if consensus_val.strip():
                resolved_count += 1
            writer.writerow(
                {
                    "record_id": r["record_id"],
                    "title": r["title"],
                    "year": r["year"],
                    "rev1_decision": r["rev1_decision"],
                    "rev2_decision": r["rev2_decision"],
                    "rev1_reasons_labels": r["rev1_reasons_labels"],
                    "rev2_reasons_labels": r["rev2_reasons_labels"],
                    "consensus_decision": consensus_val,
                    "final_exclusion_code": prev.get("final_exclusion_code", ""),
                    "resolution_note": prev.get("resolution_note", ""),
                }
            )

    summary_txt = out_dir / f"{output_prefix}_agreement_summary.txt"
    lines = [
        f"Stage: {stage_label}",
        f"Source File: {input_csv.relative_to(REPO_ROOT).as_posix()}",
        f"Generated At: {local_now_str()}",
        f"Total Records in Export: {len(parsed_records)}",
        f"Dual-Screened Records: {len(dual)}",
        f"Pending / Single-Reviewer Records: {pending}",
        f"Exact 3-Class Agreements: {agree_count} / {len(dual)} ({pct_agree:.2f}%)",
        f"Unweighted Cohen's Kappa (3-class): {kappa:.4f} (95% CI: {ci_low:.4f} to {ci_high:.4f}, SE={se:.4f}) [{_interpret_kappa(kappa)}]",
        f"Binary Advance (Include/Maybe) vs Exclude Agreement: {bin_agree:.2f}% | Kappa={kappa_bin:.4f} (95% CI: {ci_bin_low:.4f} to {ci_bin_high:.4f})",
        f"Conflicts / Maybe Items Extracted: {len(conflict_rows)} (Resolved in CSV: {resolved_count}, Open: {len(conflict_rows) - resolved_count})",
        "",
        "3x3 Confusion Matrix (Rows = Moiz [Rev1], Cols = Ibrahim [Rev2]):",
        f"{'':12s} {'Included':>10s} {'Excluded':>10s} {'Maybe':>10s}",
    ]
    for idx, label in enumerate(VALID_DECISIONS):
        lines.append(f"{label:12s} {cm[idx, 0]:10d} {cm[idx, 1]:10d} {cm[idx, 2]:10d}")

    summary_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"[01_screen_audit] {stage_label}: n={len(dual)}, agree={pct_agree:.2f}%, "
        f"kappa={kappa:.4f} (95% CI {ci_low:.4f}..{ci_high:.4f}), conflicts={len(conflict_rows)}"
    )

    return {
        "stage": stage_label,
        "source_file": input_csv.relative_to(REPO_ROOT).as_posix(),
        "total_records": len(parsed_records),
        "dual_screened": len(dual),
        "pending": pending,
        "agree_count": agree_count,
        "percent_agreement": round(pct_agree, 2),
        "kappa": round(kappa, 4),
        "kappa_ci_low": round(ci_low, 4),
        "kappa_ci_high": round(ci_high, 4),
        "conflicts_total": len(conflict_rows),
        "conflicts_resolved": resolved_count,
        "conflicts_open": len(conflict_rows) - resolved_count,
        "conflicts_file": conflicts_csv.relative_to(REPO_ROOT).as_posix(),
        "summary_file": summary_txt.relative_to(REPO_ROOT).as_posix(),
    }


def run_screen_audit(repo_root: Path = REPO_ROOT) -> int:
    pilot_csv = find_latest_dated_file(repo_root / "screening" / "Pilot", "pilot_raw_unblinded_*.csv")
    if pilot_csv:
        audit_stage("Pilot Calibration", pilot_csv, "pilot")
    else:
        print("[01_screen_audit] No pilot_raw_unblinded_*.csv found.")

    tiab_csv = find_latest_dated_file(repo_root / "screening" / "Title_Abstract", "tiab_raw_unblinded_*.csv")
    if tiab_csv:
        audit_stage("Title & Abstract", tiab_csv, "tiab")
    else:
        print("[01_screen_audit] No tiab_raw_unblinded_*.csv present yet (skipping TiAb audit).")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_screen_audit())
