# Eligibility Gates, Streams, Age Strata, and Rayyan Codes (Protocol v1.5 / OSF)

**Official Study Title:** Handheld Smart-Device Use in Children and Youth (0–15 Years): A Scoping Review  
**Reviewers:** Moiz Abbas Lodhger (Reviewer 1) & Ibrahim Adamali (Reviewer 2)

---

## 1. Sequential Screening Gates (Gates 1–6)

Apply Gates 1–6 sequentially. Any uncertainty at Title/Abstract screening defaults to `Maybe` so the record advances to Full-Text screening.

1. **Gate 1 — Language (`Excl_Language_NonEnglish`):**  
   - *Include:* English-language records.  
   - *Exclude:* Non-English records (no language filter was applied at database search; excluded transparently during screening).
2. **Gate 2 — Publication Type, Study Design & Sample Size (`Excl_PubType_Design`, `Excl_SampleSize_Under30`):**  
   - *Include:* Empirical primary quantitative studies—RCTs, cluster-RCTs, quasi-experimental policy evaluations (DiD, ITS, controlled before-and-after), natural experiments, and prospective or analytical observational cohorts with `n >= 30`. Institutional grey literature (ERIC) and preprints (The Lens) are included and flagged for peer-review verification prior to manuscript submission.  
   - *Exclude:* Case reports, letters, editorials, opinion pieces, conference abstracts without full text, narrative reviews, systematic reviews/meta-analyses (retain for backward/forward citation chasing only), qualitative studies lacking quantitative empirical outcome comparisons (`Excl_PubType_Design`), or analytical samples with `n < 30` (`Excl_SampleSize_Under30`).
3. **Gate 3 — Population (`Excl_Pop_Age`, `Excl_Pop_Clinical`):**  
   - *Include:* General-population infants, children, and youth aged **0–15.99 years**. Mixed-age cohorts spanning >=16 years are included **only** if 0–15 data are disaggregated or sample mean/median age is `<= 15.0` years.  
   - *Exclude:* Samples restricted to >=16 years or un-disaggregated cohorts with mean/median age `> 15.0` years (`Excl_Pop_Age`); clinical cohorts exclusively recruited based on severe baseline neurological or psychiatric diagnoses (`Excl_Pop_Clinical`).
4. **Gate 4 — Target Handheld Smart Devices (`Excl_Device_NonHandheld`):**  
   - *Include:* Portable handheld smart devices—specifically **smartphones**, **internet-enabled tablets**, and **handheld portable gaming consoles**—whose exposure/restriction can be isolated.  
   - *Exclude:* Studies evaluating only television, desktop computers, or stationary laptops, or composite screen-time measures where handheld smart-device exposure cannot be disaggregated (`Excl_Device_NonHandheld`).
5. **Gate 5 — Required Two-Stream Exposure/Restriction Comparator (`Excl_Comparator_HighVsLow`):**  
   - *Include:* Studies featuring a genuine non-exposure, delayed acquisition, or structural restriction comparator under either methodological stream:  
     - `Observational` (**Stream 1**): Non-owners vs. owners; zero/near-zero exposure (operationalised for ages 0–5 as `<= 15 min/week` incidental screen visibility) vs. exposed; or delayed vs. early age of initial acquisition.  
     - `Intervention_Policy` (**Stream 2**): Structured digital detoxes / abstinence trials, domestic/home screen-free rules, **Tier 1** classroom-only ("off-and-away") school limits, or **Tier 2** bell-to-bell locked pouch/locker/statutory school bans.  
   - *Exclude:* Generic correlational studies comparing only "high vs. low" daily screen-time duration without a genuine abstinence, non-ownership, zero-use, delayed-acquisition, or restriction/ban comparator (`Excl_Comparator_HighVsLow`).
6. **Gate 6 — Empirical Outcomes & Full-Text Availability (`Excl_No_Empirical_Outcome`, `Excl_FullText_Unavailable`):**  
   - *Include:* Empirical measurement of at least one eligible outcome domain: early childhood development (language/speech, motor milestones, early cognition/EF, socio-emotional, sleep); neurocognition/academic attainment; mental health/psychosocial well-being; 24-hour movement behaviours (MVPA, sedentary time, sleep); adiposity/cardiometabolic markers; ophthalmological outcomes (myopia, asthenopia, dry eye); musculoskeletal outcomes (neck/shoulder/back/wrist/thumb strain); or documented unintended/adverse effects of restriction.  
   - *Exclude:* Studies lacking empirical outcome comparisons (e.g., prevalence-only, mHealth text-message delivery trials where the phone is merely a reminder vehicle, usability/feasibility without target health/developmental outcome) (`Excl_No_Empirical_Outcome`); or full-text manuscripts unobtainable after institutional retrieval and two author-contact attempts (`Excl_FullText_Unavailable`).

---

## 2. Canonical Methodological Streams

- `Observational` (Rayyan label: `S1_Observational`)
- `Intervention_Policy` (Rayyan label: `S2_Intervention_Policy`)

---

## 3. Canonical Developmental Age Strata

Per the locked OSF Registration (`osf.io-Add New Registration.pdf`) and active Rayyan labels (aligned with Protocol v1.5 0–15.99 year scope; note early protocol prose listed 6–11 / 12–15 while operational Rayyan/OSF strata use 6–10 / 11–15):

- `0-5` — Early Childhood (0–5 years; Rayyan label: `Age_0-5`)
- `6-10` — Middle Childhood (6–10 years; Rayyan label: `Age_6-10`)
- `11-15` — Early Adolescence (11–15 years; Rayyan label: `Age_11-15`)
- `Mixed_0-15` — Multi-stratum cohort spanning >=2 bands within 0–15 years (Rayyan label: `Age_Mixed_CheckFT`)

---

## 4. Standardized Rayyan Exclusion Codes

| Code | Gate | Description |
| :--- | :--- | :--- |
| `Excl_Language_NonEnglish` | Gate 1 | Full text / record not in English |
| `Excl_PubType_Design` | Gate 2 | Non-eligible publication type or study design (review, editorial, abstract-only, qualitative-only) |
| `Excl_SampleSize_Under30` | Gate 2 | Analytical sample size `n < 30` |
| `Excl_Pop_Age` | Gate 3 | Sample age >=16 years without disaggregated 0–15 data (or mean/median age >15.0) |
| `Excl_Pop_Clinical` | Gate 3 | Clinical cohort restricted to severe baseline neurological or psychiatric diagnosis |
| `Excl_Device_NonHandheld` | Gate 4 | Non-handheld devices only (TV, desktop, laptop) or un-disaggregated composite screen time |
| `Excl_Comparator_HighVsLow` | Gate 5 | Generic high-vs-low screen-time duration without non-use, non-ownership, delay, or ban comparator |
| `Excl_No_Empirical_Outcome` | Gate 6 | No eligible empirical health, developmental, academic, or unintended-effect outcome |
| `Excl_FullText_Unavailable` | Gate 6 | Full text could not be retrieved (used at Full-Text stage only) |
| `Excl_Duplicate` | Admin | Residual duplicate identified after initial Rayyan deduplication |
