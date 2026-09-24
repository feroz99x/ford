# Residual Forecast — Team Demo Script

**Audience:** Mixed (business + engineering) · **Duration:** ~25–30 minutes  
**DAG:** `residual_forecast_dag` · **Code:** `astro_1/`

---

## 0. Opening (2 min) — set the scene

**Say:**

> We're migrating the UK Residual Forecast from Alteryx to Airflow on Astronomer. Today I'll show the new DAG, what goes in, what comes out, and how it fits with our existing CAP ingestion pipeline.

**One-liner outcome:**

> Every month we produce **two Excel files** — one for **Passenger Vehicles (PV)** and one for **Commercial Vehicles (CV)** — with forecast value, P/L, and traffic-light status per account.

---

## 1. Big picture — two pipelines in this repo (3 min)

**Show:** repo root `cap-rv-uk-workflow/`

| Folder | What it is |
|--------|------------|
| **`astro/`** | **Residual forecast** — reads Excel inputs + CAP books → writes Analysed Accounts (`residual_forecast_dag`) |
| **`docs/`** | Architecture, migration research, business docs |
| **`python/`** | Legacy Alteryx reference material |

**Say:**

> CAP ingestion is the **upstream** monthly feed. Residual forecast **consumes** those CAP CSVs from GCS — it doesn't re-download from CAP.

```mermaid
flowchart LR
    CAP[CAP HPI API] --> ING[cap_data_ingestion_dag]
    ING --> ART[(CAP artifacts bucket)]
    EXCEL[Excel inputs bucket] --> RF[residual_forecast_dag]
    ART --> RF
    RF --> OUT[(Output bucket)]
```

---

## 2. Start in Airflow UI (3 min)

**Navigate to:** DAGs → **`residual_forecast_dag`** (tag: `residual_forecast`)

**Point out:**

| Setting | Value |
|---------|--------|
| **Schedule** | 1st of each month, 09:00 UK |
| **Forecast month** | Previous calendar month (run on 1 Sep → forecast `2026-08`) |
| **CAP date** | `{forecast_month}-01` (e.g. `2026-08-01`) |

**Show the graph:**

```
stage_inputs  →  pv_forecast
              →  cv_forecast
```

**Say:**

> Three tasks. Stage inputs first, then PV and CV run **in parallel** — a CV failure doesn't block PV.

**For the live demo:** Trigger manually with config:

```json
{"forecast_month": "2026-08"}
```

(Optional: `"cap_date": "2026-08-01"` if CAP folder date differs.)

---

## 3. Task 1 — `stage_inputs` (4 min)

**What it does (Step 0):**

- Checks that monthly files exist in the **input bucket**
- If `copy_inputs: true` in Airflow Variable `residual_forecast_config`, it **copies** ALFA CSV + TCM files from upstream buckets into the input bucket
- **Default (`copy_inputs: false`):** verify only — no copy

**Show in GCS** — input bucket  
`gs://prj-ml-cap-rv-uk-d-tg-rv-fr-inv-input/residual-forecast/`

```text
config/
  Forecast Parameters.xlsx    ← rates + model lookups (static)
  LPS Header.xlsx             ← 26 column names (static)

inputs/2026-08/
  alfa/
    Alfa Extract August 26.xlsx
    TCM … Car_ALFA …
    TCM … CV_ALFA …
  lps/
    LPS Extract August 26.xlsx
    TCM … Car …
    TCM … CV …
```

**Say:**

> **ALFA** and **LPS** are two business segments. Same extract structure, different TCM files. **PV vs CV** is decided by which TCM file we join to — not separate extract files.

**Upstream sources (if asked):**

| File | Upstream bucket |
|------|-----------------|
| ALFA CSV | `1360-alfa-sales` |
| TCM workbooks | `1213-tcm-info-pv-cv` |
| LPS Extract | Manual upload (FTP path in docs) |

---

## 4. Tasks 2 & 3 — `pv_forecast` / `cv_forecast` (8 min)

**Say:**

> Each task runs the **full pipeline in memory** for one vehicle type and writes **one combined Excel file**.

### Internal steps (Steps 1–6)

Walk through in order — match task logs if the run is live:

| Step | Module | What happens |
|------|--------|--------------|
| **1. Read** | `read_inputs` | Load Extract, TCM, Forecast Parameters, LPS Header from GCS |
| **2. Join** | `join_extract_tcm` | Inner join on account ID; drop `NEWUSED = T`; apply model lookup |
| **3. CAP valuation** | `attach_cap_valuation` | Lookup CAP books → `ForecastValue` |
| **4. P/L & status** | `apply_forecast_pl` | Forecast96, P/L, Status (G/A/R) |
| **5. Format** | `format_analysed_accounts` | Map to 49 (PV) or 51 (CV) column YAML schema |
| **6. Write** | `write_combined_report` | Combine LPS + ALFA rows → upload Excel to GCS |

**Say:**

> Steps 1–6 run **twice per task** — once for LPS, once for ALFA — then we **stack** the rows into one 'ALL' file.

### CAP inputs (show in GCS)

`gs://prj-ml-cap-rv-uk-dev-artifacts/2026-08-01/`

| Vehicle | Black Book | New Gold | Used Gold |
|---------|------------|----------|-----------|
| **PV** | `1324/CPRVAL.*.csv` | `1204/CPRRVN.*.csv` | `1242/CPRRVU.*.csv` |
| **CV** | `1202/LPRVAL.*.csv` | `1206/LPRRVN.*.csv` | `1359/LPRRVU.*.csv` |

**Say:**

> These come from **`cap_data_ingestion_dag`**. Residual forecast reads them at runtime — they're not copied into the input bucket.

### Logs to highlight (if run succeeded)

Look for lines like:

```text
[PV] Loading CAP books from gs://.../2026-08-01/
[CAP] Reading gs://.../CPRVAL.Aug.csv
[PV/lps] Starting segment pipeline...
[PV/lps] Joined portfolio: X rows
[PV] wrote N rows → gs://.../PV Analysed Accounts ALL.xlsx
```

**Optional — join warnings (normal):**

> Large unmatched extract counts are expected — extract is the full portfolio; TCM is only the accounts we forecast for that segment/vehicle type.

---

## 5. Outputs (3 min)

**Show:** output bucket  
`gs://prj-ml-cap-rv-uk-d-tg-rv-fr-inv-output/residual-forecast/outputs/2026-08/combined/`

| File | Rows | Columns |
|------|------|---------|
| `PV Analysed Accounts ALL.xlsx` | LPS PV + ALFA PV | 49 |
| `CV Analysed Accounts ALL.xlsx` | LPS CV + ALFA CV | 51 |

**Say each row answers:**

1. **ForecastValue** — estimated value at maturity
2. **P/L** — equity vs balloon
3. **Status** — G / A / R traffic light

Open one file briefly — sheet **`Accounts`**.

---

## 6. Code walkthrough (5 min) — for engineers

**Open in IDE:** `astro_1/`

```text
dags/residual_forecast.py              ← 3 Airflow tasks only
include/residualforecast/
  gcp_config.py                        ← buckets, paths, env config
  operators/
    data_prep_operators.py             ← Steps 0–4 (read, join, CAP, P/L)
    data_load_operators.py             ← Steps 5–6 (format, combine, write)
  schemas/
    PV_ANALYSED_ACCOUNTS.yaml          ← output column contract
    CV_ANALYSED_ACCOUNTS.yaml
tests/residualforecast/                ← unit + local pipeline tests
```

**Say:**

> DAG file stays thin — all logic is in `include/`. Config-driven file lists in `gcp_config.py`. Output shape is locked by YAML schemas so we can diff against Alteryx.

**Config:** Airflow Variable **`residual_forecast_config`** (JSON):

```json
{
  "input_bucket": "...",
  "output_bucket": "...",
  "cap_bucket": "...",
  "copy_inputs": false,
  "min_forecast_populated_pct": 100
}
```

**Resource note:** forecast tasks request **4 Gi RAM** — three large CAP CSVs loaded into pandas.

---

## 7. Relation to Alteryx (2 min)

**Say:**

> Previously: separate Alteryx workflows for PV ALFA, CV ALFA, etc., manual file handling. Now: **one DAG**, shared Python modules, GCS-native I/O, same business logic ported step-by-step.

**Reference docs** (don't deep-dive unless asked):

- `residual-forecast-overview.md` — architecture
- `input-files.md` — every input/output path
- `docs/residual-forecast/alteryx-to-airflow-migration-research.md` — migration notes

---

## 8. Demo checklist (before the meeting)

- [ ] Successful DAG run for `2026-08` (or your demo month)
- [ ] Input bucket folders open in GCS console
- [ ] CAP artifacts folder open (`2026-08-01/1324`, `1202`, etc.)
- [ ] Output Excel files downloaded or open in browser
- [ ] Airflow Grid view showing green `stage_inputs`, `pv_forecast`, `cv_forecast`
- [ ] One task log tab open with CAP + join progress lines

---

## 9. Likely Q&A — short answers

| Question | Answer |
|----------|--------|
| What if CAP ingestion hasn't run? | Forecast fails — no CAP CSVs under `{cap_date}/{product_id}/` |
| PV vs CV difference? | Different TCM files + different CAP product IDs (1324 vs 1202, etc.) |
| Why parallel PV/CV tasks? | Isolation — one branch failing doesn't block the other |
| Where's BigQuery? | CAP ingestion loads BQ; forecast reads **GCS CSVs** directly today |
| How do we test locally? | `pytest tests/residualforecast/` + `local_reader.py` with dummy fixtures |
| What's `astro` vs `astro_1`? | `astro` = CAP ingestion; `astro_1` = residual forecast (may merge on deploy) |

---

## 10. Suggested demo flow (click order)

1. **Repo README + folder structure** (1 min)
2. **Airflow** — open `residual_forecast_dag`, show graph + schedule (2 min)
3. **GCS input bucket** — config + `inputs/2026-08/alfa` & `lps` (3 min)
4. **GCS CAP bucket** — one product folder e.g. `1324/CPRVAL.Aug.csv` (2 min)
5. **Trigger or show last run** — Grid view, click `pv_forecast` → Logs (5 min)
6. **GCS output** — open `PV Analysed Accounts ALL.xlsx` (3 min)
7. **Quick code peek** — `residual_forecast.py` → `write_combined_report` (3 min)
8. **Q&A**

---

## Related documentation

| Doc | Purpose |
|-----|---------|
| [residual-forecast-overview.md](residual-forecast-overview.md) | Architecture & pipeline flow |
| [input-files.md](input-files.md) | GCS paths, buckets, file list |
| [residual-forecast-business-guide.md](residual-forecast-business-guide.md) | Business terms |
| [example.md](example.md) | Single-account walkthrough |
