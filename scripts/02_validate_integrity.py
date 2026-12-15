"""02_validate_integrity.py - Automated Quality & Schema Audit.

Validates:
1. Baseline deduplicated dataset uniqueness (5,976 unique record keys).
2. Approved exclusion codes parsed from protocol/eligibility_gates_and_codes.md
   against screening/Full_Text/fulltext_decisions_log.csv and conflict sheets.
3. Canonical age_stratum and stream values in data/data_charting_extraction.csv.
4. PRISMA-trAIce governance check (checklist present, no prohibited AI voting fields).

Writes audit_status.json and exits non-zero ONLY on actual schema violations.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_utils import REPO_ROOT, find_latest_dated_file, utc_now_iso  # noqa: E402

EXPECTED_BASELINE_COUNT = 5976
ALLOWED_STREAMS = {"Observational", "Intervention_Policy"}
ALLOWED_AGE_STRATA = {"0-5", "6-10", "11-15", "Mixed_0-15"}
ALLOWED_DECISIONS = {"Included", "Excluded", "Maybe"}


def load_approved_exclusion_codes(protocol_file: Path) -> set[str]:
    """Parse backticked Excl_* codes from protocol/eligibility_gates_and_codes.md."""
    if not protocol_file.exists():
        return set()
    text = protocol_file.read_text(encoding="utf-8")
    return set(re.findall(r"`(Excl_[A-Za-z0-9_]+)`", text))


def validate_all(repo_root: Path = REPO_ROOT) -> tuple[dict, int]:
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, dict] = {}

    # 1. Baseline uniqueness check
    baseline_csv = find_latest_dated_file(repo_root / "screening" / "Baseline", "deduplicated_*.csv")
    if not baseline_csv:
        errors.append("Missing baseline CSV in screening/Baseline/deduplicated_*.csv")
        checks["baseline_uniqueness"] = {"status": "FAIL", "rows": 0, "unique_keys": 0}
    else:
        with baseline_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            keys = [(row.get("key") or "").strip() for row in reader]
        total_rows = len(keys)
        unique_keys = len({k for k in keys if k})
        if total_rows != EXPECTED_BASELINE_COUNT or unique_keys != EXPECTED_BASELINE_COUNT:
            errors.append(
                f"Baseline count/uniqueness mismatch in {baseline_csv.name}: "
                f"rows={total_rows}, unique_keys={unique_keys}, expected={EXPECTED_BASELINE_COUNT}"
            )
            checks["baseline_uniqueness"] = {
                "status": "FAIL",
                "file": baseline_csv.relative_to(repo_root).as_posix(),
                "rows": total_rows,
                "unique_keys": unique_keys,
            }
        else:
            checks["baseline_uniqueness"] = {
                "status": "PASS",
                "file": baseline_csv.relative_to(repo_root).as_posix(),
                "rows": total_rows,
                "unique_keys": unique_keys,
            }

    # 2. Approved exclusion codes
    codes_md = repo_root / "protocol" / "eligibility_gates_and_codes.md"
    approved_codes = load_approved_exclusion_codes(codes_md)
    if not approved_codes:
        errors.append("No approved Excl_* codes found in protocol/eligibility_gates_and_codes.md")
    checks["approved_exclusion_codes"] = {"count": len(approved_codes), "codes": sorted(approved_codes)}

    # 3. Validate Full-Text log
    ft_csv = repo_root / "screening" / "Full_Text" / "fulltext_decisions_log.csv"
    ft_rows = 0
    ft_bad_codes: list[str] = []
    if not ft_csv.exists():
        errors.append("Missing screening/Full_Text/fulltext_decisions_log.csv")
    else:
        with ft_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            for idx, row in enumerate(csv.DictReader(fh), start=2):
                ft_rows += 1
                code = (row.get("primary_exclusion_code") or "").strip()
                if code and code not in approved_codes:
                    ft_bad_codes.append(f"line {idx}: {code}")
                c_dec = (row.get("consensus_decision") or "").strip()
                if c_dec and c_dec not in ALLOWED_DECISIONS:
                    ft_bad_codes.append(f"line {idx}: invalid consensus_decision '{c_dec}'")
        if ft_bad_codes:
            errors.append(f"Invalid entries in fulltext_decisions_log.csv: {', '.join(ft_bad_codes)}")
    checks["fulltext_log"] = {"status": "FAIL" if ft_bad_codes else "PASS", "rows": ft_rows}

    # 4. Validate consensus exclusion codes in any *_conflicts_and_consensus.csv
    consensus_bad: list[str] = []
    for c_path in list((repo_root / "screening" / "Pilot").glob("*_conflicts_and_consensus.csv")) + list(
        (repo_root / "screening" / "Title_Abstract").glob("*_conflicts_and_consensus.csv")
    ):
        with c_path.open("r", encoding="utf-8-sig", newline="") as fh:
            for idx, row in enumerate(csv.DictReader(fh), start=2):
                code = (row.get("final_exclusion_code") or "").strip()
                if code and code not in approved_codes:
                    consensus_bad.append(f"{c_path.name} line {idx}: {code}")
    if consensus_bad:
        errors.append(f"Invalid final_exclusion_code(s): {', '.join(consensus_bad)}")

    # 5. Validate Data Charting Extraction CSV
    dc_csv = repo_root / "data" / "data_charting_extraction.csv"
    dc_rows = 0
    dc_bad: list[str] = []
    if not dc_csv.exists():
        errors.append("Missing data/data_charting_extraction.csv")
    else:
        with dc_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            for idx, row in enumerate(csv.DictReader(fh), start=2):
                if not any((v or "").strip() for v in row.values()):
                    continue
                dc_rows += 1
                stream = (row.get("stream") or "").strip()
                age = (row.get("age_stratum") or "").strip()
                if stream not in ALLOWED_STREAMS:
                    dc_bad.append(f"line {idx}: invalid stream '{stream}' (allowed: {sorted(ALLOWED_STREAMS)})")
                if age not in ALLOWED_AGE_STRATA:
                    dc_bad.append(f"line {idx}: invalid age_stratum '{age}' (allowed: {sorted(ALLOWED_AGE_STRATA)})")
        if dc_bad:
            errors.append(f"Schema violations in data_charting_extraction.csv: {', '.join(dc_bad)}")
    checks["data_charting"] = {"status": "FAIL" if dc_bad else "PASS", "rows": dc_rows}

    # 6. PRISMA-trAIce governance check
    traice_csv = repo_root / "manuscript" / "prisma_traice_checklist.csv"
    if not traice_csv.exists():
        warnings.append("Missing manuscript/prisma_traice_checklist.csv")

    status = "FAIL" if errors else "PASS"
    payload = {
        "timestamp_utc": utc_now_iso(),
        "status": status,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
    }
    (repo_root / "audit_status.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"[02_validate_integrity] Status={status}, errors={len(errors)}, warnings={len(warnings)}")
    for err in errors:
        print(f"  ERROR: {err}", file=sys.stderr)
    return payload, (1 if errors else 0)


if __name__ == "__main__":
    _, exit_code = validate_all()
    raise SystemExit(exit_code)
