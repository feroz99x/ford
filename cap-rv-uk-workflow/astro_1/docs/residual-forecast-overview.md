# UK Residual Forecast — Architecture Overview

**Purpose:** How the pipeline is built and how data flows — in the same order as the code.  
**Not here:** file paths → `input-files.md` · business terms → `residual-forecast-business-guide.md` · one account walkthrough → `example.md`

---

## What we ship

Every month, **two Excel files** land in GCS:

| Output | Columns | Contents |
|--------|---------|----------|
| `PV Analysed Accounts ALL.xlsx` | 49 | LPS PV rows + ALFA PV rows |
| `CV Analysed Accounts ALL.xlsx` | 51 | LPS CV rows + ALFA CV rows (ALFA/combined layout) |

Each row answers three questions: **value at maturity** (`ForecastValue`), **equity vs balloon** (`P/L`), **traffic light** (`G` / `A` / `R`).

---

## Code layout

All logic lives under `include/residualforecast/`:

```text
include/residualforecast/
├── gcp_config.py              buckets, paths, month/CAP helpers, env config
├── utils.py                   Excel read/write helpers
├── schemas/
│   ├── PV_ANALYSED_ACCOUNTS.yaml    49-column contract
│   └── CV_ANALYSED_ACCOUNTS.yaml    51-column contract
└── operators/
    ├── data_prep_operators.py   Steps 0–4 (stage, read, join, CAP, P/L)
    └── data_load_operators.py   Steps 5–6 (format, combine, write GCS)

dags/residual_forecast.py        Airflow DAG (3 tasks)
```

---

## Airflow DAG

**Schedule:** 1st of each month, 09:00 UK · **Forecast month** = calendar month that just closed (run on 1 Sep → `2026-08`).

```mermaid
flowchart LR
    subgraph DAG["residual_forecast_dag"]
        S[stage_inputs]
        PV[pv_forecast]
        CV[cv_forecast]
    end
    S --> PV
    S --> CV
    PV --> O1["PV Analysed Accounts ALL.xlsx"]
    CV --> O2["CV Analysed Accounts ALL.xlsx"]
```

| Task | Callable | What it does |
|------|----------|--------------|
| `stage_inputs` | `stage_monthly_inputs` | Copy ALFA + TCM **if** `copy_inputs: true`; else skip |
| `pv_forecast` | `run_vehicle_forecast(PV)` | LPS + ALFA in memory → one PV ALL file |
| `cv_forecast` | `run_vehicle_forecast(CV)` | LPS + ALFA in memory → one CV ALL file |

---

## Pipeline (Steps 0 → 6)

Same order as `data_prep_operators.py` → `data_load_operators.py`:

```mermaid
flowchart TB
    subgraph S0["Step 0 — stage_inputs"]
        A0[ALFA CSV + TCM from upstream buckets]
        A0 --> B0[input bucket inputs/YYYY-MM/]
    end
    subgraph S1["Step 1 — read_inputs"]
        B0 --> C1[Extract + TCM + Forecast Parameters + LPS Header]
    end
    subgraph S2["Step 2 — join_extract_tcm"]
        C1 --> D2[Inner join on account · filter NEWUSED≠T]
    end
    subgraph S3["Step 3 — attach_cap_valuation"]
        D2 --> E3[CAP lookup → ForecastValue]
    end
    subgraph S4["Step 4 — apply_forecast_pl"]
        E3 --> F4[Forecast96 · P/L · Status · Status2]
    end
    subgraph S56["Steps 5–6 — write_combined_report"]
        F4 --> G5[format to YAML schema]
        G5 --> H6[LPS ∪ ALFA → GCS combined/]
    end
```

> Steps 1–6 run **four times in memory** per forecast task (LPS PV, ALFA PV or LPS CV, ALFA CV), but only **one combined file** is written per vehicle type.

---

## Step 0 — Stage inputs

| `copy_inputs` | Behaviour |
|---------------|-----------|
| `false` *(default)* | **Verify only** — checks config + all ALFA/LPS monthly files exist in GCS |
| `true` | Copy ALFA CSV → Excel, copy 4 TCM files, verify LPS Extract exists |

Set via Airflow Variable `residual_forecast_config`. LPS Extract is **always manual** upload.

Static config (once): `config/Forecast Parameters.xlsx`, `config/LPS Header.xlsx`.

---

## Step 1 — Read & standardise

**Module:** `read_inputs` → `standardize_inputs`

```text
  config/LPS Header.xlsx          Extract (messy headers)
         │                              │
         └──── rename cols 1–26 ────────┘
                        │
              Forecast Parameters (rates + model lookup)
                        │
                   TCM workbook (PV or CV file picks the slice)
```

- **LPS Extract:** 26 columns, all renamed from header file.
- **ALFA Extract:** 31 columns — first 26 renamed, **27–31 kept** (CV product codes).

---

## Step 2 — Join extract + TCM

**Module:** `join_extract_tcm`

```text
  Extract.PROPOSAL  ═══  TCM."Edited Account Number (LA)"
              │                    │
              └──── inner join ────┘
                        │
              drop NEWUSED = 'T'
              model lookup (MODEL → report name)
              derive Mnth, MonthstoMaturity, ProjectedMileage, plates
```

**Benchmark date** = last day of month before forecast month (`2026-06` forecast → `2026-05-31`).

---

## Step 3 — CAP valuation

**Module:** `attach_cap_valuation` · CAP from `gs://…-artifacts/{YYYY-MM}-01/{product_id}/`

```mermaid
flowchart TD
    M{Months to maturity?}
    M -->|"< 12"| BB[Black Book blend with Used Gold @ 12m]
    M -->|"≥ 12"| P{On current plate?}
    P -->|yes| NG[New Gold]
    P -->|no| UG[Used Gold]
```

| Book | PV ID | CV ID |
|------|-------|-------|
| Used Gold | 1242 | 1359 |
| New Gold | 1204 | 1206 |
| Black Book | 1324 | 1202 |

Lookup keys: `CAPID`, plate era, term (6-month bands + interpolation), mileage (rounded up to 1,000).

**Output:** `ForecastValue`

---

## Step 4 — Forecast P/L

**Module:** `apply_forecast_pl`

| # | Column | Formula |
|---|--------|---------|
| 1 | `Forecast96` | `ForecastValue × Auction Performance` |
| 2 | `P/L` | `Forecast96 − balloon` *(TCM residual; extract `OFPBALLOON` kept on row)* |
| 3 | `AfterCharges` | `P/L − Auction Costs` |
| 4 | `Status` | `G` ≥ 0 · `A` ≥ −£1k · `R` below · blank if no forecast |
| 5 | `Status2` | P/L stepped by £250, capped ±£1k |

Rates from Forecast Parameters (typical: **0.993**, **£221**).

---

## Steps 5–6 — Format, combine, write

**Module:** `write_combined_report` / `run_vehicle_forecast`

```text
  LPS segment (formatted)  ──┐
                             ├── concat (LPS first) ──► YAML columns ──► GCS
  ALFA segment (formatted) ──┘

  outputs/{YYYY-MM}/combined/
      PV Analysed Accounts ALL.xlsx
      CV Analysed Accounts ALL.xlsx
```

**Quality gate:** `min_forecast_populated_pct` (default **100**) — task fails if coverage is below threshold. Override in `residual_forecast_config` for dev (e.g. `99`).

---

## One account (compressed)

```text
Extract + TCM  →  join  →  CAP curve  →  ForecastValue
                                              ↓
                                    Forecast96, P/L, Status
                                              ↓
                                    row in ALL.xlsx (Accounts sheet)
```

Worked numbers: see `example.md`.

---

## Runtime config

| Setting | Default | Where |
|---------|---------|--------|
| Input / output buckets | dev TG buckets | `gcp_config.py` |
| `copy_inputs` | `false` | `residual_forecast_config` variable |
| `min_forecast_populated_pct` | `100` | `residual_forecast_config` variable |
| Forecast month | previous calendar month | `closed_forecast_month` or DAG conf `forecast_month` |
| CAP date | `{forecast-month}-01` | `cap_date_from_month` or DAG conf `cap_date` |
| GCP project | `ml-cap-rv-uk-i-d-400` | `residual_forecast_config` |

**Manual trigger example:** `{"forecast_month": "2026-06"}` — optional `cap_date` if CAP folder differs.

### First GCS dev run checklist

1. Upload inputs to `gs://…-input/residual-forecast/inputs/{month}/` + `config/`
2. Confirm CAP at `gs://…-artifacts/{month}-01/{product_id}/` (6 products per PV/CV)
3. Set Airflow Variable `residual_forecast_config` (example):

```json
{
  "copy_inputs": false,
  "min_forecast_populated_pct": 100
}
```

4. Trigger DAG with conf `{"forecast_month": "2026-06"}` if not running on the 1st
5. Expect outputs:

```text
gs://…-output/residual-forecast/outputs/{month}/combined/PV Analysed Accounts ALL.xlsx
gs://…-output/residual-forecast/outputs/{month}/combined/CV Analysed Accounts ALL.xlsx
```

---

## The four docs

| Doc | Read for… |
|-----|-----------|
| **residual-forecast-overview.md** *(this)* | Architecture & pipeline flow |
| **input-files.md** | Buckets, paths, file names, CAP products |
| **residual-forecast-business-guide.md** | Ford Options, balloons, business language |
| **example.md** | One fictional account, every formula |

---

*Matches `astro_1` — operators layout, two combined outputs, YAML schemas.*
