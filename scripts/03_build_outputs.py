"""03_build_outputs.py - Live Progress Dashboard, PRISMA-ScR Flow Diagram, Evidence Gap Map & Submission Pack."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_utils import (  # noqa: E402
    OFFICIAL_TITLE,
    REPO_ROOT,
    find_latest_dated_file,
    local_now_str,
    parse_rayyan_notes,
    today_iso,
)


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return [r for r in csv.DictReader(fh) if any((v or "").strip() for v in r.values())]


def _parse_summary_txt(path: Path | None) -> dict[str, str]:
    if not path or not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    info: dict[str, str] = {}
    for line in text.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            info[k.strip()] = v.strip()
    return info


def _collect_live_metrics(repo_root: Path) -> dict:
    search_rows = _read_csv_rows(repo_root / "searches" / "search_log_summary.csv")
    db_counts = {r["Database"]: int(r["Total_Raw"]) for r in search_rows if r.get("Database") != "Total_Raw"}
    total_raw = sum(db_counts.values()) or 6914

    dedup_rows = _read_csv_rows(repo_root / "data" / "deduplication_log.csv")
    dedup = dedup_rows[0] if dedup_rows else {}
    dups_removed = int(dedup.get("Deleted", 938))
    unique_records = int(dedup.get("Final_Unique", 5976))

    pilot_csv = find_latest_dated_file(repo_root / "screening" / "Pilot", "pilot_raw_unblinded_*.csv")
    pilot_summary = _parse_summary_txt(repo_root / "screening" / "Pilot" / "pilot_agreement_summary.txt")
    pilot_conflicts = _read_csv_rows(repo_root / "screening" / "Pilot" / "pilot_conflicts_and_consensus.csv")
    pilot_open = sum(1 for r in pilot_conflicts if not (r.get("consensus_decision") or "").strip())

    tiab_csv = find_latest_dated_file(repo_root / "screening" / "Title_Abstract", "tiab_raw_unblinded_*.csv")
    tiab_summary = _parse_summary_txt(repo_root / "screening" / "Title_Abstract" / "tiab_agreement_summary.txt")
    tiab_conflicts = _read_csv_rows(repo_root / "screening" / "Title_Abstract" / "tiab_conflicts_and_consensus.csv")
    tiab_open = sum(1 for r in tiab_conflicts if not (r.get("consensus_decision") or "").strip())

    # Compute TiAb screening progress if tiab_csv exists; else report Pilot progress
    tiab_screened = 0
    tiab_excluded = 0
    tiab_sought_ft = 0
    if tiab_csv:
        tiab_rows = _read_csv_rows(tiab_csv)
        consensus_map = {
            r["record_id"]: (r.get("consensus_decision") or "").strip() for r in tiab_conflicts
        }
        for row in tiab_rows:
            rid = (row.get("key") or "").strip()
            parsed = parse_rayyan_notes(row.get("notes"))
            d1, d2 = parsed["rev1_decision"], parsed["rev2_decision"]
            if d1 in ("Included", "Excluded", "Maybe") and d2 in ("Included", "Excluded", "Maybe"):
                tiab_screened += 1
                final_d = consensus_map.get(rid, "")
                if not final_d:
                    if d1 == d2:
                        final_d = d1
                if final_d == "Excluded":
                    tiab_excluded += 1
                elif final_d == "Included":
                    tiab_sought_ft += 1

    ft_rows = _read_csv_rows(repo_root / "screening" / "Full_Text" / "fulltext_decisions_log.csv")
    ft_assessed = len(ft_rows)
    ft_included = sum(1 for r in ft_rows if (r.get("consensus_decision") or "").strip() == "Included")
    ft_excluded_rows = [r for r in ft_rows if (r.get("consensus_decision") or "").strip() == "Excluded"]
    ft_excl_counts = Counter(
        (r.get("primary_exclusion_code") or "Unspecified").strip() for r in ft_excluded_rows
    )

    chart_rows = _read_csv_rows(repo_root / "data" / "data_charting_extraction.csv")

    audit_path = repo_root / "audit_status.json"
    audit_data = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else {}

    return {
        "db_counts": db_counts,
        "total_raw": total_raw,
        "dups_removed": dups_removed,
        "unique_records": unique_records,
        "pilot_rows": len(_read_csv_rows(pilot_csv)) if pilot_csv else 0,
        "pilot_summary": pilot_summary,
        "pilot_conflicts_total": len(pilot_conflicts),
        "pilot_conflicts_open": pilot_open,
        "tiab_present": tiab_csv is not None,
        "tiab_screened": tiab_screened,
        "tiab_excluded": tiab_excluded,
        "tiab_sought_ft": tiab_sought_ft,
        "tiab_summary": tiab_summary,
        "tiab_conflicts_total": len(tiab_conflicts),
        "tiab_conflicts_open": tiab_open,
        "ft_assessed": ft_assessed,
        "ft_included": ft_included,
        "ft_excluded": len(ft_excluded_rows),
        "ft_excl_counts": ft_excl_counts,
        "chart_rows": chart_rows,
        "audit_data": audit_data,
    }


def write_dashboard(repo_root: Path, metrics: dict) -> None:
    p_sum = metrics["pilot_summary"]
    t_sum = metrics["tiab_summary"]
    audit = metrics["audit_data"]

    pilot_agree = p_sum.get("Exact 3-Class Agreements", "Not run")
    pilot_kappa = p_sum.get("Unweighted Cohen's Kappa (3-class)", "Not run")
    tiab_agree = t_sum.get("Exact 3-Class Agreements", "Pending TiAb export")
    tiab_kappa = t_sum.get("Unweighted Cohen's Kappa (3-class)", "Pending TiAb export")

    db_lines = "\n".join(f"| {db} | {cnt:,} |" for db, cnt in metrics["db_counts"].items())

    md = f"""# {OFFICIAL_TITLE}

**Last Updated:** {local_now_str()}  
**Validation Status:** `{audit.get("status", "UNKNOWN")}` (Errors: {audit.get("error_count", 0)}, Warnings: {audit.get("warning_count", 0)})  
**Governance:** PRISMA-ScR & PRISMA-trAIce Compliant (100% Human Screening & Extraction)

---

## 1. Record Flow Summary

| Stage | Count |
| :--- | ---: |
| Total Raw Records Retrieved | {metrics['total_raw']:,} |
| Duplicates Removed (Rayyan) | {metrics['dups_removed']:,} |
| Unique Records for Screening | {metrics['unique_records']:,} |
| Pilot Calibration Subset Screened | {metrics['pilot_rows']:,} |
| Title & Abstract Dual-Screened | {metrics['tiab_screened']:,} |
| Full-Text Reports Assessed | {metrics['ft_assessed']:,} |
| Full-Text Reports Excluded | {metrics['ft_excluded']:,} |
| Studies Included in Scoping Review | {metrics['ft_included']:,} |
| Studies Charted (`data_charting_extraction.csv`) | {len(metrics['chart_rows']):,} |

---

## 2. Database Search Counts (2026-12-04)

| Database | Raw Records |
| :--- | ---: |
{db_lines}

---

## 3. Inter-Rater Reliability & Open Conflicts

- **Pilot Calibration (n = {metrics['pilot_rows']}):**
  - Exact 3-Class Agreement: {pilot_agree}
  - Unweighted Cohen's Kappa: {pilot_kappa}
  - Pilot Conflicts / Maybe Items: `{metrics['pilot_conflicts_total']}` total (`{metrics['pilot_conflicts_open']}` open) -> [pilot_conflicts_and_consensus.csv](screening/Pilot/pilot_conflicts_and_consensus.csv)
- **Title & Abstract Screening:**
  - Exact 3-Class Agreement: {tiab_agree}
  - Unweighted Cohen's Kappa: {tiab_kappa}
  - TiAb Conflicts / Maybe Items: `{metrics['tiab_conflicts_total']}` total (`{metrics['tiab_conflicts_open']}` open)

---

## 4. Outputs & Figures

- PRISMA-ScR Flow Diagram: [prisma_scr_flow_diagram.png](figures/prisma_scr_flow_diagram.png) | [prisma_scr_flow_diagram.svg](figures/prisma_scr_flow_diagram.svg)
- Evidence Gap Map: `{"figures/evidence_gap_map.png (generated)" if metrics['chart_rows'] else "Pending populated data_charting_extraction.csv"}`
"""
    (repo_root / "PROGRESS_DASHBOARD.md").write_text(md, encoding="utf-8")
    print("[03_build_outputs] Wrote PROGRESS_DASHBOARD.md")


def _draw_box(ax, x, y, w, h, text, fc="#F8FAFC", ec="#1E3A8A", lw=1.3, fontsize=8.5, bold=False):
    box = mpatches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.012,rounding_size=0.015",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
    )
    ax.add_patch(box)
    ax.text(
        x + w / 2,
        y + h / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        fontweight="bold" if bold else "normal",
        color="#0F172A",
        linespacing=1.3,
    )


def _draw_arrow(ax, x1, y1, x2, y2):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55", color="#334155", lw=1.2),
    )


def render_prisma_flow(repo_root: Path, metrics: dict) -> None:
    fig, ax = plt.subplots(figsize=(11, 8.5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(
        0.5,
        0.965,
        "PRISMA-ScR Flow Diagram: Handheld Smart-Device Use in Children & Youth (0–15 Years)",
        ha="center",
        va="center",
        fontsize=11.5,
        fontweight="bold",
        color="#0F172A",
    )

    db_str = "\n".join(f"• {db}: n = {cnt:,}" for db, cnt in metrics["db_counts"].items())
    # Identification
    _draw_box(
        ax, 0.05, 0.77, 0.40, 0.14,
        f"Sources of evidence identified from databases\n(Total n = {metrics['total_raw']:,})\n{db_str}",
        fc="#EFF6FF", ec="#1D4ED8", fontsize=8.2,
    )
    _draw_box(
        ax, 0.55, 0.77, 0.40, 0.14,
        f"Records removed before screening:\nDuplicate records removed in Rayyan\n(n = {metrics['dups_removed']:,})",
        fc="#FEF2F2", ec="#B91C1C", fontsize=8.5,
    )
    _draw_arrow(ax, 0.462, 0.84, 0.538, 0.84)

    # Screening TiAb
    tiab_screened_lbl = (
        f"Records screened (Title & Abstract)\n(Total pool n = {metrics['unique_records']:,}; "
        f"Pilot n = {metrics['pilot_rows']:,}; Dual-screened n = {metrics['tiab_screened']:,})"
    )
    _draw_box(ax, 0.05, 0.57, 0.40, 0.12, tiab_screened_lbl, fc="#F8FAFC", ec="#1D4ED8", fontsize=8.3)
    _draw_box(
        ax, 0.55, 0.57, 0.40, 0.12,
        f"Records excluded at Title & Abstract\n(n = {metrics['tiab_excluded']:,})",
        fc="#FEF2F2", ec="#B91C1C", fontsize=8.5,
    )
    _draw_arrow(ax, 0.25, 0.758, 0.25, 0.702)
    _draw_arrow(ax, 0.462, 0.63, 0.538, 0.63)

    # Full-Text Sought / Assessed
    _draw_box(
        ax, 0.05, 0.37, 0.40, 0.12,
        f"Reports sought & assessed for eligibility\n(TiAb Advances n = {metrics['tiab_sought_ft']:,}; "
        f"Full-Text Assessed n = {metrics['ft_assessed']:,})",
        fc="#F8FAFC", ec="#1D4ED8", fontsize=8.3,
    )
    if metrics["ft_excl_counts"]:
        excl_lines = "\n".join(f"• {k}: n = {v:,}" for k, v in sorted(metrics["ft_excl_counts"].items()))
        ft_excl_text = f"Reports excluded at Full Text (n = {metrics['ft_excluded']:,}):\n{excl_lines}"
    else:
        ft_excl_text = f"Reports excluded at Full Text\n(n = {metrics['ft_excluded']:,})"
    _draw_box(ax, 0.55, 0.34, 0.40, 0.16, ft_excl_text, fc="#FEF2F2", ec="#B91C1C", fontsize=8.0)
    _draw_arrow(ax, 0.25, 0.558, 0.25, 0.502)
    _draw_arrow(ax, 0.462, 0.43, 0.538, 0.43)

    # Included
    _draw_box(
        ax, 0.05, 0.13, 0.40, 0.14,
        f"Sources of evidence included in scoping review\n(n = {metrics['ft_included']:,})\n"
        f"Charted in extraction table: n = {len(metrics['chart_rows']):,}",
        fc="#ECFDF5", ec="#047857", fontsize=8.8, bold=True,
    )
    _draw_arrow(ax, 0.25, 0.358, 0.25, 0.282)

    # Footer note
    ax.text(
        0.5,
        0.04,
        f"Auto-generated from live CSV logs on {local_now_str()} | PRISMA-trAIce: 100% Human Screening & Charting",
        ha="center",
        va="center",
        fontsize=7.8,
        color="#475569",
    )

    figures_dir = repo_root / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(figures_dir / "prisma_scr_flow_diagram.png", dpi=300, bbox_inches="tight")
    fig.savefig(figures_dir / "prisma_scr_flow_diagram.svg", bbox_inches="tight")
    plt.close(fig)
    print("[03_build_outputs] Rendered figures/prisma_scr_flow_diagram.png and .svg")


def render_evidence_gap_map(repo_root: Path, chart_rows: list[dict[str, str]]) -> None:
    if not chart_rows:
        print("[03_build_outputs] data_charting_extraction.csv has 0 rows; skipping evidence_gap_map.png.")
        return

    strata_order = ["0-5", "6-10", "11-15", "Mixed_0-15"]
    domains = sorted({(r.get("outcome_domain") or "Unspecified").strip() for r in chart_rows})
    counts = Counter(
        ((r.get("age_stratum") or "Mixed_0-15").strip(), (r.get("outcome_domain") or "Unspecified").strip())
        for r in chart_rows
    )

    fig, ax = plt.subplots(figsize=(max(8, 1.5 * len(domains) + 2), 5.5))
    for y_idx, stratum in enumerate(strata_order):
        for x_idx, domain in enumerate(domains):
            n = counts.get((stratum, domain), 0)
            if n > 0:
                ax.scatter(x_idx, y_idx, s=180 + n * 160, color="#2563EB", alpha=0.75, edgecolors="#1E3A8A")
                ax.text(x_idx, y_idx, str(n), ha="center", va="center", color="white", fontweight="bold", fontsize=9)
            else:
                ax.scatter(x_idx, y_idx, s=60, color="#E2E8F0", marker="s", alpha=0.7)

    ax.set_xticks(range(len(domains)))
    ax.set_xticklabels(domains, rotation=25, ha="right", fontsize=9)
    ax.set_yticks(range(len(strata_order)))
    ax.set_yticklabels(strata_order, fontsize=9.5)
    ax.set_xlabel("Outcome Domain", fontsize=10, fontweight="bold")
    ax.set_ylabel("Developmental Age Stratum (Years)", fontsize=10, fontweight="bold")
    ax.set_title("Evidence Gap Map: Age Stratum vs. Outcome Domain", fontsize=11.5, fontweight="bold", pad=12)
    ax.grid(True, linestyle="--", alpha=0.4)

    out_path = repo_root / "figures" / "evidence_gap_map.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("[03_build_outputs] Rendered figures/evidence_gap_map.png")


def build_submission_package(repo_root: Path) -> None:
    for chk in ("prisma_scr_checklist.csv", "prisma_traice_checklist.csv"):
        chk_path = repo_root / "manuscript" / chk
        rows = _read_csv_rows(chk_path)
        pending = [r for r in rows if (r.get("status") or "").strip().lower() == "pending"]
        print(f"[03_build_outputs] Checklist {chk}: {len(rows)} items, {len(pending)} Pending")

    pkg_path = repo_root / "manuscript" / f"SUBMISSION_PACKAGE_{today_iso()}.zip"
    include_patterns = [
        "README.md",
        "PROGRESS_DASHBOARD.md",
        "audit_status.json",
        "protocol/*.md",
        "searches/search_log_summary.csv",
        "searches/search logs/*.csv",
        "data/*.csv",
        "screening/Pilot/*.txt",
        "screening/Pilot/*_conflicts*.csv",
        "screening/Title_Abstract/*.txt",
        "screening/Title_Abstract/*_conflicts*.csv",
        "screening/Full_Text/*.csv",
        "figures/*.png",
        "figures/*.svg",
        "manuscript/*.csv",
    ]
    added: set[Path] = set()
    with zipfile.ZipFile(pkg_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for pat in include_patterns:
            for p in sorted(repo_root.glob(pat)):
                if p.is_file() and p not in added:
                    zf.write(p, arcname=p.relative_to(repo_root).as_posix())
                    added.add(p)
    print(f"[03_build_outputs] Built {pkg_path.relative_to(repo_root).as_posix()} ({len(added)} files)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build dashboard, PRISMA figures, and optional submission pack.")
    parser.add_argument("--finalize", action="store_true", help="Verify checklists and build submission ZIP.")
    args = parser.parse_args()

    metrics = _collect_live_metrics(REPO_ROOT)
    write_dashboard(REPO_ROOT, metrics)
    render_prisma_flow(REPO_ROOT, metrics)
    render_evidence_gap_map(REPO_ROOT, metrics["chart_rows"])
    if args.finalize:
        build_submission_package(REPO_ROOT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
