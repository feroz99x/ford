# Alteryx → Airflow Migration: Research Findings

> **Status: Research/discovery notes, not a design spec.** This document exists because no
> formal KT/runbook for the Alteryx Residual Forecast process could be found. It captures what
> was learned by directly inspecting the two `.yxwz` workflow files and the sample files in
> [`python/sample_files/`](/python/sample_files), plus the one piece of related documentation
> that does exist (`UK_RV_Return_Loss_Correlation_Model_Documentation_2024_Draft_V2.docx`).
> Several open questions remain — see [Section 7](#7-open-questions-needing-sme-confirmation).

> **Implementation status:** **Step 1 (read input files from GCS) is built.** See
> [Section 11](#11-step-1-implementation-built) for what was created, how it behaves, and the
> two file gaps it will report at runtime.

---

## ⚠️ Important correction to a prior assumption

Earlier analysis of the PV workflow assumed **"ALFA" referred to the Alfa Romeo vehicle
brand** (because of the `MANUFACTURER`/`Alfa_Sales_...` naming). **This is incorrect.**

Direct inspection of the sample data shows every "Alfa"-labelled file contains **Ford-brand
vehicles** (Transit Custom, Focus, Mustang, Fiesta, Ranger, etc.) — the same brand as the
non-"Alfa" files. `Finance Company` is `Ford Credit Europe` in every TCM file, ALFA or not.

**"ALFA" and "LPS" are two different internal data segments/source feeds, not brands.** They
appear to represent two different origination or portfolio segments processed through the
*same* Alteryx workflow template, using different input files. This single correction changes
how the "4 run types" should be understood — see Section 1.

---

## 1) The 4 run types, decoded

| Run type | Vehicle type | Segment | Alteryx template used |
|---|---|---|---|
| **ALFA PV** | Passenger (PV) | ALFA | `Residual Forecast v03 JUNE 2026 PVs ALFA.yxwz` |
| **ALFA CV** | Commercial (CV) | ALFA | `Residual Forecast v04 June 2026 CV ALFA.yxwz` |
| **LPS PV** | Passenger (PV) | LPS (default/other segment) | **Same v03 template**, run with different browsed input files |
| **LPS CV** | Commercial (CV) | LPS (default/other segment) | **Same v04 template**, run with different browsed input files |

**Key insight:** there are only **2 Alteryx workflow files**, not 4. Each one is a template
that gets run **twice** — once pointed at the "ALFA" segment's input files, once at the "LPS"
segment's input files — via the interactive `Select LPS Report` / `Select MIS Report` file
browse prompts. The workflow itself has no built-in concept of "ALFA vs LPS"; that distinction
exists entirely in **which files a human browses to** at runtime, and in how they
manually rename the output files afterward.

Evidence for this:
- The **input file column layout is identical** between `Alfa Extract FORMATTED June 26.xlsx`
  and `LPS Extract.xlsx` (both: `PROPOSAL, MANUFACTURER, MODEL, DERIVATIVE, ENGINESIZE, DOORS,
  TRANSMISSION, ENGINETYPE, BODYSTYLE, REGNO, REGDATE, MATURITYDATE, PUCHASEDATE, OFPBALLOON,
  NEWUSED, ANNUALMILES, CTERM, INITIALMILES, MODELYEAR, CAP ID/CAPID`) — they are two
  interchangeable choices for the same "Select LPS Report" input slot.
- The FileBrowse prompt is literally labelled **"Select LPS Report"** in the workflow — meaning
  the *file role* itself is generically called "LPS Report" regardless of which segment you feed
  it. "LPS" is the name Alteryx gives to this input role.
- Sample TCM/MIS files come in matching ALFA/non-ALFA pairs with near-identical column layouts:
  `TCM Information for Residual Risk Forecasting - Car June 26.xlsx` (title: *"Cars PV"*) vs.
  `TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx` (title: *"ALFA - Cars
  PV"*) — and the CV equivalents (`CV June 26.xlsx` / `CV_ALFA June 26.xlsx`).

---

## 2) Comparing the two Alteryx templates (PV vs CV)

A full line-by-line diff was run between the two `.yxwz` files. They are **285 tools / 312
connections each** — structurally identical except for a small, specific set of changes:

| What changed | PV (`v03`) | CV (`v04`) |
|---|---|---|
| Output file names | `Residual Report.xlsx`, `Analysed Accounts.xlsx` | `CV Residual Report.xlsx`, `CV Analysed Accounts.xlsx` |
| Default MIS/TCM file | `...Car_ALFA June 26.xlsx` | `...CV_ALFA June 26.xlsx` |
| CAP **valuation** filter (both the Directory-scan path *and* the ASCII-index path) | `CPRVAL` (Car Black Book) | `LPRVAL` (Red Book **LCV**) |
| CAP **new/used trend** filter — Directory-scan path (`Contains([Field1], code)`) | `CPRRVN` / `CPRRVU` | `LPRRVN` / `LPRRVU` |
| CAP **new/used trend** filter — ASCII-index path (`Left([CAPCode1],6) = code`) | `CPRRVN` / `CPRRVU` | **`CPRRVN` / `CPRRVU` (unchanged — still Car codes!)** |
| A field-selection tool near the MIS input | Selects `CREATEDT`, `PROGNUM`, `F27` | Selects `MANUFACTURER`, `MODEL`, `DERIVATIVE`, `TRANSMISSION`, `ENGINETYPE`, `BODYSTYLE`, `NEWUSED` |

### 🔴 Likely bug found: inconsistent CV valuation codes

The CV workflow correctly switches the **valuation** lookup to the LCV product (`LPRVAL`) via
both code paths, and switches the **Directory-scan** based new/used lookups to `LPRRVN`/`LPRRVU`.
**However, the *other* new/used lookup path (matching against the "ASCII File Names" index
files) was left unchanged at `CPRRVN`/`CPRRVU`** — i.e. still pointing at **car** data, not LCV
data, in the CV workflow. This strongly looks like a leftover from cloning the PV workflow to
build the CV one, where two of the four CAP-code references were updated and two were missed.

**This must be confirmed with an SME before migration** — either:
- (a) it's a genuine bug, and the "Python truth" should use `LPRRVN`/`LPRRVU` consistently for
  CV, or
- (b) it's intentional (e.g., no separate LCV "Gold Book" product is subscribed, so car-based
  New/Used trend data is deliberately used as a proxy for commercial vehicles), in which case
  this must be preserved and clearly commented in the new code, not "fixed" by accident.

---

## 3) What the "ASCII File Names.xlsx" files actually are

Earlier documentation (the workflow readme) described `CPRRVN/CPRRVU/CPRVAL ASCII File
Names.xlsx` as "an index of which CAP files to load." **This was also incorrect.**

Inspecting the actual file contents shows each one is a **single-column list of field names**
(`CAPCODE1, CAPCODE2, CAPID, Field4, REGYear, Plate, ListPrice, Mile1, Trade1, Clean1, Avg1,
Poor1, Mile2, ...`). These are **schema/column-name definitions**, applied *positionally* to
label the raw, headerless CAP CSV files — using the exact same "Dynamic Rename by position"
pattern documented earlier for `LPS Header.xlsx` + the Alfa/LPS Extract.

**This directly parallels something that already exists in the Airflow project**: the YAML
schema baselines in [`astro/include/schemas/`](/astro/include/schemas) (`CPRVAL.yaml`,
`CPRRVN.yaml`, `CPRRVU.yaml`) serve the *exact same purpose* — labelling the same headerless CAP
CSVs — just with different field names than Alteryx uses (e.g. Alteryx's `Mile1/Trade1/Clean1`
vs the YAML's `Mileage1/Retail1/Clean1`). The field *count and structure* line up closely (CAP
code + ID + 6 repeating mileage-band blocks), just named differently.

**Migration implication**: since the CAP CSVs are **already being loaded into BigQuery** (see
the earlier architecture discussion — `car_black_book`, `car_new_gold_book`,
`car_used_gold_book` tables) with clean, YAML-defined column names, the new Python/Airflow
pipeline likely does **not** need to recreate Alteryx's "ASCII File Names" schema files at all —
it can just read the already-labelled BigQuery tables directly. A field **name mapping table**
(Alteryx name → BigQuery/YAML name) would need to be produced once, by comparing the two
schemas field-by-field.

---

## 4) The "Analysed Accounts" output files and the missing "combine" step

Sample outputs found:

| File | Rows (Accounts sheet) | What it appears to be |
|---|---|---|
| `CV Analysed Accounts ALFA.xlsx` | 1,805 | Output of the ALFA-segment CV run |
| `CV Analysed Accounts LPS.xlsx` | 2,994 | Output of the LPS-segment CV run |
| `CV Analysed Accounts ALL.xlsx` | 4,794 | **Looks like ALFA + LPS combined** (1,805 + 2,994 ≈ 4,799, close to 4,794 — small gap likely from de-dup or timing) |
| `PV Analysed Accounts LPS CORRECTED FINAL.xlsx` | 88,773 | Output of the LPS-segment PV run — note the **"CORRECTED FINAL"** suffix, implying manual post-processing/correction happens after the Alteryx run |

**This confirms there is a manual "combine ALFA + LPS" step that happens outside of Alteryx**
(no `ALL`-producing tool exists in either `.yxwz` file). This is presumably a manual
copy/paste-and-append in Excel today. **The Python/Airflow migration should build this
combination step explicitly** rather than leave it as a manual task, since it's clearly a
required part of the real production process.

The `"CORRECTED FINAL"` suffix on the PV/LPS output also hints that **manual data-quality fixes
are applied by a human after the Alteryx run finishes** — the nature of these corrections is
currently unknown and should be asked about directly (see open questions).

---

## 5) Full input file inventory (from sample_files, mapped to role)

| Sample file | Role in workflow | Notes |
|---|---|---|
| `Alfa Extract FORMATTED June 26.xlsx` | "LPS Report" input — **ALFA segment** | 45,398 rows, headerless-style raw headers with padding |
| `LPS Extract.xlsx` | "LPS Report" input — **LPS segment** | 195,361 rows — much larger than the ALFA extract; identical column layout |
| `TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx` | "MIS Report" input — **ALFA PV** | 20,198 rows |
| `TCM Information for Residual Risk Forecasting - Car June 26.xlsx` | "MIS Report" input — **LPS PV** | 90,062 rows |
| `TCM Information for Residual Risk Forecasting - CV_ALFA June 26.xlsx` | "MIS Report" input — **ALFA CV** | not sampled in detail, but present |
| `TCM Information for Residual Risk Forecasting - CV June 26.xlsx` | "MIS Report" input — **LPS CV** | 3,607 rows |
| `Forecast Parameters.xlsx` (Sheet1 + Lookups) | Shared reference rates + model-name lookup table | Identical role across all 4 run types |
| `LPS Header.xlsx` | Column-name list for the Extract file (both ALFA & LPS) | 27 field names |
| `CPRVAL / CPRRVN / CPRRVU ASCII File Names.xlsx` | Column-name lists for the headerless CAP CSVs | See Section 3 — functionally mirrors the `astro/include/schemas/*.yaml` baselines |
| `GDMS Request 6913- UK Options Maturity Rpt.xlsx` (not in samples, referenced in workflow) | Early-settlement baseline by month (NOT a simple maturity count — see §5a) | Sourced from the GDMS team per the Word doc |
| `UK_RV_Return_Loss_Correlation_Model_Documentation_2024_Draft_V2.docx` | **Not** documentation of this Alteryx process | See Section 6 — it documents a *different*, related model |

### 5a) What the GDMS file is actually used for (traced from the exact formula chain)

A natural question: since every contract already has a `Maturity Date` in the Extract/TCM
files, couldn't "how many vehicles are maturing per month" just be counted from data we already
have? Tracing Join `ToolID=446`/`448` and Formula `ToolID=447` shows the answer is **partially
yes, but the GDMS file itself is not redundant**:

- The workflow *does* independently compute a live count of currently-outstanding accounts per
  maturity month from our own Extract + TCM data (a `Summarize` producing `outstanding
  accounts`) — no external file needed for that half.
- The GDMS `Combined` sheet supplies a *different* number: `Total`, split into 3 age-at-maturity
  buckets (`<=24`, `25-36`, `37-48` months), representing the **originally scheduled** maturity
  population for that month — weighted by the `<=24Exp`/`25-36Exp`/`37-48Exp` rates from
  `Forecast Parameters.xlsx` into a `Base Expected Maturities` figure.
- These two numbers are joined and compared: `Early Sett perc = Base Expected Maturities /
  outstanding accounts` (capped at 1). This measures **early settlement** — contracts that were
  originally scheduled to mature that month but have already left the book early (settled,
  sold, etc.) and are therefore invisible to a live-extract count.

**This is why the GDMS file can't simply be replaced by counting our own `Maturity Date`
column**: a live extract only shows what's *currently* on the book, but the GDMS baseline
necessarily includes contracts that have already exited — information a current-state snapshot
structurally cannot contain. See
[input-files.md](input-files.md#2-gdms-options-maturity-report-️-missing) for the full
walkthrough. **Open question for an SME** (added to Section 7): confirm GDMS is genuinely the
only available source for this baseline, or whether an internal full-history extract (including
closed/settled accounts) could substitute for it.

**Correction (superseded a prior note in this section)**: an earlier version of this document
claimed "no ALFA-branded Extract file exists for the CV run" and treated the CV extract as
missing. That was wrong. Tracing the workflow XML confirmed **ToolID 455 ("Select LPS Report")
points at the identical `Alfa Extract FORMATTED June 26.xlsx` path in BOTH the PV and CV
`.yxwz` files** — this is not a stale cached default, it is the same file used intentionally by
both. The sample data itself confirms this: the sheet contains a mix of passenger models (Puma,
Kuga, Focus, Capri, Mustang) and commercial models (Transit Custom, Ranger, Tourneo Custom)
together in the same rows. See Section 10 for the full mechanism (the PV/CV split happens via
the JOIN against each workflow's own TCM file, not via a separate extract file). **There is no
missing CV extract file** — only the GDMS Options Maturity report remains genuinely missing.

(By the same logic, `LPS Extract.xlsx` — 195,361 rows — is very likely the equivalent shared
extract for the **LPS** segment, i.e. also used by both LPS PV and LPS CV runs, though this has
not yet been independently confirmed against the LPS-segment workflow files since LPS is
currently out of scope per the user's request to focus on ALFA only.)

---

## 6) What the Word document actually documents (and what it doesn't)

`UK_RV_Return_Loss_Correlation_Model_Documentation_2024_Draft_V2.docx` was fully read. It is
**not** a KT document for the Alteryx Residual Forecast process. It documents a **separate,
upstream statistical model**:

- **"RV Return Loss Correlation Model"** — a SAS/Excel-based regression model built by GDIA
  Credit Analytics, using ~16 years (2008–2024) of UK vehicle-return history.
- It estimates the *relationship* between residual-value drops and vehicle return rates, and
  feeds that curve into FCE's **ICAAP Pillar 2 capital risk assessment** — a different,
  upstream/parallel consumer of RV data, not the same thing as the monthly Alteryx forecast.
- It confirms terminology used elsewhere: **GDMS** = Global Data Management Service (the team
  providing the Options Maturity report), **TCM** = the contract type referenced in "TCM
  Information for Residual Risk Forecasting" files, **OFP** = Option Final Payment, **GFV** =
  Guaranteed Future Value.
- A text search for "Alteryx", "Residual Forecast", "handback", "CPRVAL", "CPRRVN" inside this
  document returned **zero matches** — confirming it has no direct connection to the workflow
  being migrated.

**Net effect: there is a genuine, confirmed KT gap.** No document currently explains the
Alteryx Residual Forecast process itself — its logic had to be reverse-engineered directly from
the `.yxwz` XML, which is exactly what the [workflow readme](/docs/residual-forecast/pv-alfa-workflow-readme.md)
and this document do.

---

## 7) Open questions needing SME confirmation

1. **Is the CV workflow's `CPRRVN`/`CPRRVU` (car-code) reference for New/Used trend data
   intentional, or a copy-paste bug from cloning the PV template?** (Section 2)
2. **What exactly does "CORRECTED FINAL" mean** on `PV Analysed Accounts LPS CORRECTED
   FINAL.xlsx` — what manual corrections are applied after the Alteryx run, and by whom?
3. **Is the ALFA vs. LPS "combine into ALL" step performed for PV too**, or only for CV? (Only
   a CV `ALL` sample was provided.)
4. **What are "ALFA" and "LPS" in business terms?** (e.g., different funding entities, different
   dealer channels, different original finance products?) — needed so the migrated pipeline's
   naming/config makes sense to the business, not just to engineers.
5. ~~Where does the ALFA-segment CV extract file come from~~ — **RESOLVED, retracted**: there is
   no separate CV extract file. Confirmed by tracing the workflow XML that `Alfa Extract
   FORMATTED June 26.xlsx` is used identically by both the PV and CV workflows (same file path
   in both `.yxwz` files); the PV/CV split happens via the JOIN against each workflow's own TCM
   file (Section 10), not via a separate extract file.
6. **Field-name mapping between Alteryx's CAP schema files and the BigQuery YAML schemas**
   (Section 3) needs to be built and confirmed — e.g. is `Mile1` always exactly `Mileage1`?
7. **`CPRRVN ASCII File Names.xlsx` (CAP New Gold Book) is largely undocumented**: 230 of its
   237 columns are generic `Field4`...`Field233` placeholders with no real business name — unlike
   `CPRRVU ASCII File Names.xlsx` (CAP Used Gold Book), which is fully and clearly named
   end-to-end (`MILE1TRMBASE`, `MILE1TRM6`, ... `MILE14TRM84`). An SME needs to identify which
   specific `FieldN` columns in the New Gold Book file are actually consumed by the forecast
   before this data source can be properly mapped in Python.
8. **Is GDMS genuinely the only source for the early-settlement baseline** (`Total` /
   `<=24`/`25-36`/`37-48` on the `Combined` sheet — see Section 5a)? Confirmed by tracing the
   formula chain that this figure represents the *originally scheduled* maturity population
   (including contracts that have since left the book early), which a live Extract/TCM snapshot
   structurally cannot reconstruct on its own. Worth asking whether an internal full-history
   extract (including closed/settled accounts) could substitute for the GDMS report, or whether
   GDMS is truly the only available source.

---

## 8) How this affects the migration plan

- The new pipeline needs **one parameterized DAG per vehicle type (PV, CV)**, each runnable
  with a **segment parameter (ALFA / LPS)** — directly analogous to the existing
  `product_id` `Param` pattern already used in
  [`cap_historic_backfill.py`](/astro/dags/cap_historic_backfill.py).
- A **combine step** (ALFA output + LPS output → `ALL`) should be built as an explicit pipeline
  task rather than left as a manual step.
- CAP reference data (valuation + new/used trend) can likely be sourced **directly from the
  existing BigQuery tables** instead of re-implementing Alteryx's CSV-folder-scan +
  schema-file-rename logic — pending the field-name mapping exercise in Section 3.
- The CV-specific `CPRRVN`/`CPRRVU` vs `LPRRVN`/`LPRRVU` discrepancy (Section 2) must be
  resolved with an SME **before** writing the Python equivalent, so it isn't silently
  "corrected" (or silently preserved as a bug) without a decision being made.

---

## 9) DAG structure recommendation (final): 1 DAG, 4 configs, via nested TaskGroups

Two earlier options were considered and superseded by a better one after discussion:

1. ~~1 DAG per segment (ALFA / LPS)~~ — ❌ rejected. ALFA vs LPS is a pure *configuration*
   difference (which extract/TCM file to load — see Section 1), not a logic difference.
   Splitting DAGs here duplicates the entire task graph for no benefit.
2. ~~2 DAGs per vehicle type (PV / CV), each mapped over segment~~ — a reasonable first cut, but
   superseded by option 3 below, which keeps the same independence with less file/boilerplate
   duplication.
3. **✅ Final recommendation: 1 DAG (`residual_forecast_dag`) covering all 4 combinations
   (PV-ALFA, PV-LPS, CV-ALFA, CV-LPS), using nested `TaskGroup`s — one per vehicle type — each
   internally mapped over the 2 segments.**

### Why one DAG is safe here (precedent already exists)

[`cap_data_ingestion.py`](/astro/dags/cap_data_ingestion.py) already runs **8 heterogeneous CAP
products** through one DAG via `PythonOperator.partial(...).expand(op_kwargs=[...])`. Since the
two Alteryx workflows are structurally identical (285 tools / 312 connections, same tool types —
only config differs), 4 residual-forecast combinations fit the same proven pattern.

### The one risk to design around: PV/CV should not block each other

CAP ingestion deliberately makes its 8 products all-or-nothing (staging→main only proceeds if
all 8 succeed) — appropriate for one atomic monthly CAP refresh. Residual forecasting is
different: **a CV data problem should not block the PV report from completing** (different
portfolios, different stakeholders, different review timelines). A single flat `.expand()` over
all 4 configs risks entangling PV/CV success and complicates the "combine ALFA+LPS" step (it
would need extra logic to separate its own mapped results by vehicle type before merging).

**Fix — nest two `TaskGroup`s (`pv`, `cv`) inside one DAG, each with its own 2-item
`.expand()` over segments, with no dependency edge between the two groups:**

```python
@dag(...)
def residual_forecast_dag():

    with TaskGroup("pv") as pv_group:
        pv_tasks = PythonOperator.partial(
            task_id="run_forecast",
            python_callable=run_residual_forecast_segment,
            map_index_template="{{ task.op_kwargs['segment'] }}",
        ).expand(op_kwargs=[
            {"vehicle_type": "PV", "segment": "ALFA"},
            {"vehicle_type": "PV", "segment": "LPS"},
        ])
        combine_pv = PythonOperator(task_id="combine_segments", python_callable=combine_outputs,
                                     op_kwargs={"vehicle_type": "PV"})
        pv_tasks >> combine_pv

    with TaskGroup("cv") as cv_group:
        cv_tasks = PythonOperator.partial(
            task_id="run_forecast",
            python_callable=run_residual_forecast_segment,
            map_index_template="{{ task.op_kwargs['segment'] }}",
        ).expand(op_kwargs=[
            {"vehicle_type": "CV", "segment": "ALFA"},
            {"vehicle_type": "CV", "segment": "LPS"},
        ])
        combine_cv = PythonOperator(task_id="combine_segments", python_callable=combine_outputs,
                                     op_kwargs={"vehicle_type": "CV"})
        cv_tasks >> combine_cv

    # No dependency edge between pv_group and cv_group — they run independently in parallel.
    send_email = PythonOperator(task_id="send_completion_email",
                                 python_callable=send_completion_email, trigger_rule="all_done")
    [pv_group, cv_group] >> send_email
```

```
pv.run_forecast[ALFA]  ─┐
                          ├──► pv.combine_segments ──┐
pv.run_forecast[LPS]   ─┘                            │
                                                       ├──► send_completion_email
cv.run_forecast[ALFA]  ─┐                            │
                          ├──► cv.combine_segments ──┘
cv.run_forecast[LPS]   ─┘
```

This nested-`TaskGroup` design gives:
- One DAG file, one set of `default_args`/callbacks/schedule (matches the "less duplication"
  motivation for combining into one DAG)
- One consolidated success/failure email covering all 4 runs (matches the existing
  `send_completion_email` philosophy)
- **PV and CV remain fully failure-independent** (no shared `trigger_rule="all_success"` gate
  between them)
- Each `combine_segments` task only ever sees its own vehicle type's 2 segment outputs — no
  extra filtering logic needed, unlike a flat 4-item `.expand()`
- **Automates the currently-manual "combine ALFA + LPS into ALL" step** identified in Section 4
  for both vehicle types, not just one
- The `Param`/`enum` pattern from
  [`cap_historic_backfill.py`](/astro/dags/cap_historic_backfill.py) can still be layered on top
  if a manual single-segment re-run capability is needed later (e.g., re-running only ALFA after
  a data fix).

---

## 10) ALFA-only file manifest (PV + CV), with availability confirmed

> **Correction applied**: an earlier version of this section listed 10 required files and
> claimed a separate "ALFA-segment CV extract" file was missing. That was wrong — see the
> callout below the table. The extract file is **shared** by PV and CV; there is no separate CV
> extract. The manifest below (9 files) is the corrected, current version.

Scope narrowed to the ALFA segment only (LPS segment deferred). This is the definitive,
verified list of every distinct named input file referenced by the two ALFA workflows
(`Residual Forecast v03 JUNE 2026 PVs ALFA.yxwz` and `Residual Forecast v04 June 2026 CV
ALFA.yxwz`), cross-checked against `sample_files/` by both filename **and** full-content search
(searched for "GDMS", "Maturity", "Options" across every file's actual contents, not just
filenames).

| # | File | Used by | Role | Sample available? |
|---|---|---|---|---|
| 1 | `Forecast Parameters.xlsx` (Sheet1 + Lookups) | Both PV & CV | Rates + model-name lookup table | ✅ Yes |
| 2 | `GDMS Request 6913- UK Options Maturity Rpt.xlsx` (Diesel/Petrol/Combined sheets) | Both PV & CV | Early-settlement baseline by month, not a simple maturity count — see §5a | ❌ **MISSING** — confirmed absent by full-content search, not just filename |
| 3 | `LPS Header.xlsx` | Both PV & CV | Column-name list for the extract file | ✅ Yes |
| 4 | `CPRVAL ASCII File Names.xlsx` | Both PV & CV | Schema/column-name list for CAP valuation CSV | ✅ Yes |
| 5 | `CPRRVN ASCII File Names.xlsx` | Both PV & CV | Schema list for CAP New Gold Book CSV | ✅ Yes |
| 6 | `CPRRVU ASCII File Names.xlsx` | Both PV & CV | Schema list for CAP Used Gold Book CSV | ✅ Yes |
| 7 | `Alfa Extract FORMATTED June 26.xlsx` | **Both PV & CV (shared — not PV-only)** | "LPS Report" — vehicle/contract extract, contains a mix of both segments' vehicles | ✅ Yes |
| 8 | `TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx` | PV only | "MIS Report" — also the PV segment filter (see below) | ✅ Yes |
| 9 | `TCM Information for Residual Risk Forecasting - CV_ALFA June 26.xlsx` | CV only | "MIS Report" — also the CV segment filter (see below) | ✅ Yes |

**Result: 9 distinct named Excel files required, 8 available, only 1 missing** (row 2 above).

### ⚠️ Correction: the extract file is shared — how the PV/CV split actually works

Tracing the workflow XML byte-for-byte confirmed **ToolID 455 ("Select LPS Report") points at
the identical `Alfa Extract FORMATTED June 26.xlsx` file path in BOTH the PV and CV `.yxwz`
files** — same sheet name, same everything. This is not a stale cached default from cloning; it
is used intentionally and identically by both workflows. Confirmed further by sampling the
file's actual contents: the single sheet contains passenger models (Puma, Kuga, Focus, Capri,
Mustang, Explorer EV) mixed together with commercial models (Transit Custom, Ranger, Tourneo
Custom, Transit Courier, Camper) in the same rows — it is genuinely one combined portfolio.

**The PV/CV split happens at the JOIN, not at the file level.** Tracing Join `ToolID=10` in both
workflows shows the identical structure:

```
Extract (ALL vehicles, PV+CV mixed)  ──Left: PROPOSAL────┐
                                                            ├─ JOIN ─"Join" (matched) ──► main analysis
Segment-specific TCM file            ──Right: Account No.─┘        "Right" (unmatched TCM) ──► "Accounts not analysed" report
```

- The **PV** workflow joins the shared Extract against the `Car_ALFA` TCM file (20,198 rows —
  PV accounts only).
- The **CV** workflow joins the *same* shared Extract against the `CV_ALFA` TCM file (1,894 rows
  — CV accounts only).

Only Extract rows whose `PROPOSAL` matches an account number present in that run's TCM file
survive into the `"Join"` (matched) output that feeds the main analysis. A Transit Custom van in
the Extract simply has no match in the PV run's `Car_ALFA` TCM file, so it silently drops out of
the PV analysis — while the same row *does* match in the CV run's `CV_ALFA` TCM file. **The join
itself is the segment filter.** There is no separate CV extract file, and there never was one to
source.

Not counted in the 9 above (not a manual Excel file, already automated elsewhere): the raw CAP
CSVs (`CPRVAL.Jun.csv`, `CPRRVN.Jun.csv`, `CPRRVU.Jun.csv` for PV; `LPRVAL.Jun.csv` +
the still-open `CPRRVN`/`CPRRVU` vs `LPRRVN`/`LPRRVU` question for CV, per Section 2). This data
is already landed in BigQuery by the existing `cap_data_ingestion_dag` — no sample file sourcing
needed, only a "read from BigQuery" step in the new pipeline.

### Recommended Step 1 for the new DAG

Use this table directly as a config-driven "validate required inputs are present" first task —
mirroring the existing `PRODUCT_CONFIG` dict pattern in
[`include/constants.py`](/astro/include/constants.py) and the `validate_new_data` gating task
already used in `cap_data_ingestion_dag`:

```python
ALFA_INPUT_FILES = {
    "forecast_parameters":   {"used_by": ["PV", "CV"], "sheets": ["Sheet1", "Lookups"]},
    "gdms_options_maturity": {"used_by": ["PV", "CV"], "sheets": ["Diesel Report", "Petrol Report", "Combined"]},
    "lps_header":            {"used_by": ["PV", "CV"]},
    "cprval_ascii_names":    {"used_by": ["PV", "CV"]},
    "cprrvn_ascii_names":    {"used_by": ["PV", "CV"]},
    "cprrvu_ascii_names":    {"used_by": ["PV", "CV"]},
    "extract":               {"used_by": ["PV", "CV"]},  # SHARED — same file, both segments
    "tcm_car_alfa":          {"used_by": ["PV"]},
    "tcm_cv_alfa":           {"used_by": ["CV"]},
}
```

The first real task in the new DAG should confirm each required file exists (once uploaded to
GCS) before anything downstream runs, gating the pipeline the same way `validate_new_data` gates
`cap_data_ingestion_dag` today.


---

## 11) Step 1 implementation (built)

The first pipeline step — **read & validate all required input files from GCS** — has been
implemented under `astro/`, following the existing CAP-ingestion conventions (config-driven
manifest, injectable GCS client, XCom-safe metadata, custom exception codes, Fluent-Bit sleep).

> **Correction applied (post-build)**: the manifest originally modelled a separate
> `extract_pv` / `extract_cv` pair. That was wrong — see Section 10's correction. The manifest
> now has a single shared `extract` key (`used_by: [PV, CV]`), and the file count below is
> corrected to 9 required / 8 available / 1 missing.

### Files created

| File | Purpose |
|---|---|
| `astro/include/residual_forecast/input_config.py` | The ALFA PV+CV input-file manifest (9 files): filename glob patterns, which vehicle types use each, per-sheet header rows, and `AVAILABLE` vs `NEEDS_SOURCING` status. Plus GCS bucket/project/run-date defaults. Pure data + `required_files()` — no heavy imports. |
| `astro/include/residual_forecast/exceptions.py` | RF-prefixed exception codes (`RF-1000` missing input, `RF-1001` unreadable, `RF-4000` bad config) mirroring the CAP exception shape. |
| `astro/include/residual_forecast/gcs_reader.py` | Lists the run-date folder, matches each required file by glob, reads configured sheets into DataFrames (pandas imported lazily), and returns `(dataframes, manifest)` + `classify_manifest()`. GCS + pandas calls isolated for testing. |
| `astro/plugins/residual_forecast/read_inputs_operator.py` | Step-1 task callable: resolves bucket/project (Variable override → defaults), reads inputs, logs a readable summary, pushes compact manifest/summary to XCom, and gates the task. |
| `astro/dags/residual_forecast.py` | The DAG. Nested `pv` / `cv` `TaskGroup`s (failure-independent per §9), each running `read_inputs` for now; later steps hang off these. `run_date_prefix` is a DAG Param. |
| `astro/tests/test_residual_forecast_read_inputs.py` | 15 unit tests (manifest resolution, blob matching, read orchestration, operator gating) — all passing, no pandas/GCS needed. |
| `astro/requirements.txt` | Added `openpyxl==3.1.5` (pandas' xlsx engine; pandas itself ships in astro-runtime). |

### Runtime behaviour / gating

- **Fails the task** (non-retryable `RF-1000`) if an `AVAILABLE` file is genuinely missing, or
  (`RF-1001`) if a found file cannot be parsed — so real problems stop the run.
- **Warns loudly but does NOT fail** for the one known `NEEDS_SOURCING` gap, so the business
  can be asked to supply it without blocking everything else:
  1. `gdms_options_maturity` — GDMS UK Options Maturity report (used by both PV and CV)
- The `extract` file (shared by both PV and CV — see Section 10) is validated once per vehicle
  type's `read_inputs` task, since each `TaskGroup` reads it independently; both reads point at
  the same underlying GCS object.
- The large extract/TCM DataFrames are **not** pushed to XCom (only compact per-file metadata:
  found/missing/unreadable + sheet row/col/column info).

### GCS location (dev)

`gs://prj-ml-cap-rv-uk-d-dev-ml-cap-rv-uk/<run_date_prefix>/...` (project `ml-cap-rv-uk-i-d-400`),
overridable via the `residual_forecast_config` Airflow Variable
(`{"bucket": "...", "project_id": "..."}`). Default `run_date_prefix` is `2026-07-01`.

### ⚠️ Items to confirm before / during deployment

- **Provide the 1 missing file** (or confirm its real GCS name): the GDMS Options Maturity
  report.
- **`residual_forecast_config` Variable** (and the GCS/BQ connection/permissions for this new
  bucket) will need to exist in the target Astro environment — same secret-backed pattern as
  the CAP flow's `astro-cap-rv-uk-workflow` Variable.
- **Header rows for the GDMS sheets** are currently `None` (raw read) because no sample exists;
  set them once a sample is available.
