# Handheld Smart-Device Use in Children and Youth (0–15 Years): A Scoping Review

Scoping review and planned evidence synthesis on **handheld smart-device use versus non-use, delayed acquisition, and restrictions in children and youth (0–15 years)** across health, developmental, cognitive, academic, mental health, 24-hour movement, ophthalmological, musculoskeletal, and unintended/adverse outcomes, following **JBI scoping review methodology**, **PRISMA-ScR**, **PRISMA-S**, and **PRISMA-trAIce** (Protocol v1.5, OSF Registered).

**Reviewers:** Moiz Abbas Lodhger (Reviewer 1) & Ibrahim Adamali (Reviewer 2)  
**Target Local Path (Work PC & Personal Laptop):** `C:\Handheld-Smart-Device-Use-in-Children-and-Youth-0-15-Years-A-Scoping-Review` (strictly outside OneDrive)

---

## PRISMA-trAIce Human-Only Screening Guarantee

> **100% Human Screening & Extraction:** No AI, LLM, embedding model, or automated rule is ever used to predict, score, rank, or assign inclusion/exclusion decisions or extract study findings. Automation in `scripts/` is strictly limited to deterministic Rayyan export routing, Cohen's kappa inter-rater reliability calculation, conflict-sheet extraction, schema validation, PRISMA/evidence-gap figures, and GitHub synchronization.

---

## Repository Structure

```text
├── _DROP_HERE/                     # Drop Rayyan .zip/.csv/.ris/.nbib exports here
├── protocol/                       # Protocol v1.5, OSF registration fields, Gates 1–6 & codes
├── searches/                       # Raw database exports & search_log_summary.csv (n=6,914)
├── data/                           # Deduplication log, routing audit, data charting table
├── screening/
│   ├── Baseline/                   # Deduplicated unique records (n=5,976)
│   ├── Pilot/                      # Pilot calibration exports, kappa summary, conflict sheet
│   ├── Title_Abstract/             # Formal TiAb exports, kappa summary, conflict sheet
│   └── Full_Text/                  # Full-text decisions log (with approved Excl_* codes)
├── scripts/                        # Deterministic Python automation & silent background watcher
├── figures/                        # Auto-generated PRISMA-ScR flow diagram & Evidence Gap Map
├── manuscript/                     # PRISMA-ScR & PRISMA-trAIce checklists, submission zip
├── .github/workflows/              # GitHub Actions CI running integrity validation on push
├── PROGRESS_DASHBOARD.md           # Auto-updated live review status dashboard
├── setup_this_pc.bat               # 1-click zero-admin Windows setup (Work PC / Laptop)
└── sync_now.bat                    # Manual on-demand pipeline & GitHub sync fallback
```

---

## Daily Usage

1. Export citations/decisions from **Rayyan** (`.zip`, `.csv`, `.ris`, or `.nbib`).
2. Save or drag the export into the Desktop shortcut **`Drop Rayyan Exports Here`** (points to `_DROP_HERE/`).
3. Within **6 seconds**, the silent background watcher (`scripts/auto_watch.py`) automatically:
   - Classifies and routes the file (`00_auto_route.py`) with today's ISO date stamp (`_v2`/`_v3` on collision, never overwriting).
   - Computes inter-rater percent agreement, unweighted Cohen's kappa (95% CI), 3x3 confusion matrix, and updates conflict/consensus sheets while preserving human consensus cells (`01_screen_audit.py`).
   - Validates baseline uniqueness and schema codes (`02_validate_integrity.py`).
   - Refreshes `PROGRESS_DASHBOARD.md` and `figures/prisma_scr_flow_diagram.{png,svg}` (`03_build_outputs.py`).
   - Commits and pushes changes to GitHub (`run_all.py`).
4. When resolving conflicts in `*_conflicts_and_consensus.csv` or editing `fulltext_decisions_log.csv` / `data_charting_extraction.csv`, saving the CSV also triggers validation, dashboard refresh, and GitHub push automatically.
5. Need an immediate manual sync? Double-click **`sync_now.bat`**.
6. Ready for final OSF/journal submission? Run:
   ```bat
   C:\.venvs\handheld-scoping-review\Scripts\python.exe scripts\03_build_outputs.py --finalize
   ```

---

## 30-Second Setup on Personal Laptop (or New Windows PC)

1. Clone this repository directly to `C:\Handheld-Smart-Device-Use-in-Children-and-Youth-0-15-Years-A-Scoping-Review` (outside OneDrive).
2. Double-click **`setup_this_pc.bat`** (zero admin rights required).
   - Creates `C:\.venvs\handheld-scoping-review` (keeping package paths short under Windows 260-char limit) and installs `requirements.txt`.
   - Pins **`Drop Rayyan Exports Here`** on your Desktop.
   - Installs a silent `Startup` launcher (`HandheldReviewWatcher.vbs`) and starts background syncing (pulls GitHub every 10 minutes automatically).

---

## Project Timeline (4 December 2026 – 31 August 2027)

```mermaid
gantt
    title Handheld Smart-Device Scoping Review (0–15 Years) — Project Timeline
    dateFormat  YYYY-MM-DD
    axisFormat  %b '%y

    section 1. Search & Setup
    Database Searches (n=6,914)           :done,    s1, 2026-12-04, 2026-12-05
    Rayyan Deduplication (n=5,976)        :done,    s2, 2026-12-05, 2026-12-11
    Protocol v1.5 & GitHub Baseline       :done,    s3, 2026-12-10, 2026-12-12

    section 2. Pilot & OSF
    Blinded Pilot Screening (n=50)        :done,    p1, 2026-12-13, 2026-12-14
    Agreement Check & Debrief Call        :active,  p2, 2026-12-14, 2026-12-16
    Lock OSF Registration (CC-BY 4.0)     :milestone, p3, 2026-12-18, 0d

    section 3. Title & Abstract
    Dual T&A Screening (5,926 records)    :         ta1, 2026-12-19, 2027-02-20
    T&A Conflict Resolution & Adjudication:         ta2, 2027-02-21, 2027-02-28

    section 4. Full-Text Review
    Full-Text PDF Retrieval               :         ft1, 2027-03-01, 2027-03-14
    Dual Full-Text Screening              :         ft2, 2027-03-15, 2027-04-18
    FT Conflict Resolution & Adjudication :         ft3, 2027-04-19, 2027-04-25
    Preprint Pub Check & PRISMA Flow      :         ft4, 2027-04-26, 2027-05-09

    section 5. Charting & Synthesis
    Data Charting Pilot                   :         dc1, 2027-05-10, 2027-05-16
    Full Data Charting (S1 & S2)          :         dc2, 2027-05-17, 2027-06-20
    Verification & Evidence Synthesis     :         dc3, 2027-06-21, 2027-07-11

    section 6. Manuscript & Submission
    Drafting (PRISMA-ScR/S/trAIce)        :         m1, 2027-07-12, 2027-08-08
    Co-Author Review & Final Archive      :         m2, 2027-08-09, 2027-08-22
    Journal Submission                    :milestone, m3, 2027-08-31, 0d
```
