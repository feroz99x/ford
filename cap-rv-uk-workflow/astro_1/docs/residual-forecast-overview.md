# UK Residual Forecast — Pipeline Overview

**Purpose:** Step-by-step explanation of what the pipeline does, in order.  
**For file paths and bucket names** → see `input-files.md`.  
**For business background** → see `residual-forecast-business-guide.md` (unchanged).

**Status:** Steps 0–6 implemented in `residual_forecast_dag` (ALFA + LPS × PV + CV).

---

## 1. What we are building

Each month we produce **account-level forecast reports** showing:
- What each car is worth at contract end (`ForecastValue`)
- Whether the customer is in equity or shortfall vs the balloon (`P/L`)
- A traffic-light status (`G` / `A` / `R`)

We run **four calculations** (ALFA PV, ALFA CV, LPS PV, LPS CV), then **combine** LPS + ALFA into one file per vehicle type.

```text
                    ALFA                          LPS
                      │                             │
          ┌───────────┴───────────┐     ┌───────────┴───────────┐
          ▼                       ▼     ▼                       ▼
       ALFA PV                 ALFA CV  LPS PV                 LPS CV
          │                       │     │                       │
          └───────────┬───────────┘     └───────────┬───────────┘
                      ▼                             ▼
           PV Analysed Accounts ALL      CV Analysed Accounts ALL
```

---

## 2. The seven pipeline steps

```text
 Step 0   Stage inputs        Copy upstream files into input bucket
   │
 Step 1   Read & standardise  Load Excel + clean column names
   │
 Step 2   Join extract + TCM  Match accounts, filter, derive dates/mileage
   │
 Step 3   CAP valuation       Look up book value per account → ForecastValue
   │
 Step 4   Forecast P/L        Apply rates, compute P/L and status
   │
 Step 5   Write segment report  Excel per segment (ALFA or LPS)
   │
 Step 6   Combine segments    LPS + ALFA → ALL file
```

---

## Step 0 — Stage inputs

**What:** Copy monthly files from upstream buckets into our **input bucket** folder structure.

| Source | Destination |
|--------|-------------|
| `gs://1360-alfa-sales/Alfa_Sales*.csv` | `inputs/{month}/alfa/Alfa Extract*.xlsx` (CSV converted to Excel) |
| `gs://1213-tcm-info-pv-cv/` (TCM files) | `inputs/{month}/alfa/` and `inputs/{month}/lps/` |
| LPS Extract | **Already in** `inputs/{month}/lps/` — task only checks it exists |

Static files (`Forecast Parameters`, `LPS Header`) live in `config/` and are uploaded once.

---

## Step 1 — Read & standardise

**What:** Load all Excel files for one segment + vehicle type from GCS.

### 1a. LPS Header → extract column names

Raw extract files have messy headers (`'   PROPOSAL  '`, `'CAP ID'`).  
**LPS Header.xlsx** is a list of **26 clean names in fixed order**.

We rename extract columns **by position**:

```text
Extract column 1  →  LPS Header name 1  →  PROPOSAL
Extract column 2  →  LPS Header name 2  →  MANUFACTURER
...
Extract column 20 →  LPS Header name 20 →  CAPID
```

- **LPS Extract:** 26 columns → all renamed.
- **Alfa Extract:** 31 columns → first 26 renamed, **columns 27–31 kept** (product codes for CV output).

### 1b. Forecast Parameters

**Forecast Parameters.xlsx** provides two things:

| Sheet | Used for |
|-------|----------|
| `Sheet1` | `Auction Performance` (0.993), `Auction Costs` (£221), etc. |
| `Lookups` | Map extract `MODEL` → report model name (`ModelInput` → `rEPORTModel`) |

These rates are applied in Step 4.

### 1c. TCM file

The TCM Excel file is loaded (header on row 2). It brings MIS fields such as:
- `Edited Account Number (LA)` — account key
- `Residual Value - Original` — balloon from TCM
- `Fuel Type`, `Registration Date`, `Vehicle Model (LA)`, VIN, etc.

**Which TCM file** decides PV vs CV and ALFA vs LPS (see `input-files.md`).

---

## Step 2 — Join extract + TCM

**What:** Build one portfolio table per segment × vehicle type.

### 2a. Join keys

```text
Extract.PROPOSAL  =  TCM."Edited Account Number (LA)"
```

- **Inner join** — only accounts in **both** extract and TCM are kept.
- The TCM file **is** the segment filter (e.g. `Car_ALFA` TCM → ALFA passenger cars only).

### 2b. Filters & lookups

1. Drop rows where `NEWUSED = 'T'` (trade-ins).
2. Join **model lookup** from Forecast Parameters (`MODEL` → `rEPORTModel`).
3. Deduplicate extract accounts (keep first).

### 2c. Derived timing fields

Using **benchmark month** = last day of the month **before** the forecast month  
(e.g. forecast `2026-06` → benchmark `2026-05-31`):

| Field | How calculated |
|-------|----------------|
| `Mnth` | Benchmark month-end |
| `MatMnth` | Maturity date (month-end) |
| `MonthstoMaturity` | Whole months from `Mnth` to maturity |
| `CurrentAgeMnths` | Whole months from reg date to `Mnth` |
| `ProjectedMileage` | Initial miles + (annual miles ÷ 12) × months to maturity |

**Plate logic (Step 3 prep):**
- `Plate` / `RegYear` from car `REGDATE`
- `CurrentPlate` from benchmark `Mnth`
- Compare → decide New Gold vs Used Gold vs Black Book blend

---

## Step 3 — CAP valuation → `ForecastValue`

**What:** For each account, look up the CAP market value at contract maturity.

### 3a. Three CAP book types (per vehicle type)

| Book | PV product | CV product | When used |
|------|------------|------------|-----------|
| **Used Gold** | CPRRVU (1242) | LPRRVU (1359) | Months to maturity ≥ 12, car plate ≠ current plate |
| **New Gold** | CPRRVN (1204) | LPRRVN (1206) | Months to maturity ≥ 12, car plate = current plate |
| **Black Book** | CPRVAL (1324) | LPRVAL (1202) | Months to maturity < 12 (blended with Used Gold 12m) |

CAP files are **headerless CSVs** in the CAP ingestion bucket. Column names come from companion `*.schema.csv` files.

### 3b. How we look up a value

For each account we use:

| Key | Source |
|-----|--------|
| `CAPID` | Extract |
| `RegYear` + `Plate` | From `REGDATE` (UK plate rules) |
| Term | Rounded to nearest 6 months (up/down for interpolation) |
| Mileage | `testtotalallowed` — projected mileage rounded up to 1,000 |

**Interpolation:** If months-to-maturity falls between two 6-month term points, we blend the two CAP values. Same for mileage bands.

**Black blend (< 12 months):**  
`ForecastValue = UsedGold(12m) × (months/12) + BlackBook × (1 − months/12)`

**Output column:** `ForecastValue` — forecast CAP book value at maturity.

---

## Step 4 — Forecast P/L & status

**What:** Turn `ForecastValue` into business outcomes using rates from Forecast Parameters.

### 4a. Formulas (in order)

| Step | Column | Formula |
|------|--------|---------|
| 1 | `Forecast96` | `ForecastValue × Auction Performance` (0.993) |
| 2 | `P/L` | `Forecast96 − balloon` |
| 3 | `AfterCharges` | `P/L − Auction Costs` (£221) |
| 4 | `Status` | `G` if P/L ≥ 0, `A` if P/L ≥ −£1,000, else `R` |
| 5 | `Status2` | `floor(P/L ÷ 250) × 250`, capped at ±£1,000 |

**Balloon** = `Residual Value - Original` from TCM (falls back to `OFPBALLOON` from extract if needed).

### 4b. Rates applied to every row

| Parameter | Typical value | Source |
|-----------|---------------|--------|
| Auction Performance | 0.993 | Forecast Parameters `Sheet1` |
| Auction Costs | 221 | Forecast Parameters `Sheet1` |

---

## Step 5 — Write segment report

**What:** Export the portfolio to Excel — sheet **`Accounts`**, 51 columns (CV) or 46 (PV LPS).

| Segment | Vehicle | Output file |
|---------|---------|-------------|
| ALFA | PV | `Analysed Accounts.xlsx` |
| ALFA | CV | `CV Analysed Accounts.xlsx` |
| LPS | PV | `Analysed Accounts.xlsx` |
| LPS | CV | `CV Analysed Accounts.xlsx` |

Uploaded to: `gs://<output-bucket>/residual-forecast/outputs/{month}/{alfa|lps}/`

---

## Step 6 — Combine LPS + ALFA

**What:** Append ALFA rows after LPS rows for the same vehicle type.

| Vehicle | Output file | Path |
|---------|-------------|------|
| PV | `PV Analysed Accounts ALL.xlsx` | `outputs/{month}/combined/` |
| CV | `CV Analysed Accounts ALL.xlsx` | `outputs/{month}/combined/` |

PV and CV are **never** merged with each other.

---

## 3. End-to-end data flow (one account)

Example: ALFA CV account `36297`

```text
1. Alfa Extract row          PROPOSAL=36297, CAPID=62011, REGDATE, OFPBALLOON, …
         +
2. TCM CV_ALFA row           Account match, Residual Value, Fuel Type, VIN, …
         ↓ join (Step 2)
3. Portfolio row             MonthstoMaturity=48, Plate=26, ProjectedMileage, …
         +
4. CAP Used Gold curve       Lookup CAPID 62011, term, mileage, plate
         ↓ (Step 3)
5. ForecastValue             e.g. £8,145
         ↓ (Step 4)
6. Forecast96 = 8145 × 0.993 = £8,087.99
   P/L         = 8087.99 − 7267  = £820.99
   AfterCharges= 820.99 − 221    = £599.99
   Status      = G
   Status2     = floor(820.99/250)×250 = £750
         ↓ (Step 5)
7. Row in CV Analysed Accounts ALFA.xlsx
```

---

## 4. Airflow DAG structure (5 tasks)

```text
copy_inputs  (only when copy_required=true)
    ├── alfa_pv  ──► lps_pv  (also writes PV Analysed Accounts ALL)
    └── alfa_cv  ──► lps_cv  (also writes CV Analysed Accounts ALL)
```

Each segment task runs the full pipeline in `pipeline.py` (read → join → CAP → P/L → write).

**DAG params:** `forecast_month`, `cap_date`, `copy_required`, `cap_dir` (local dev), `local_output_dir`

---

## 5. The three docs to read

| Doc | Read this for… |
|-----|----------------|
| **input-files.md** | Every input/output file, source path, GCS destination |
| **residual-forecast-overview.md** (this file) | Pipeline steps and calculations |
| **residual-forecast-business-guide.md** | Why we forecast, balloons, equity, business terms |

---

## 6. Code map

| Step | Module |
|------|--------|
| 0 | `stage_inputs.py` |
| 1 | `read_inputs.py`, `schemas.py` |
| 2 | `join_portfolio.py`, `plate.py` |
| 3 | `cap_valuation.py`, `read_cap.py`, `cap_curves.py` |
| 4 | `forecast_pl.py` |
| 5 | `write_report.py`, `output_schema.py` |
| 6 | `combine_segments.py` |
| DAG / orchestration | `dags/residual_forecast.py`, `pipeline.py` |

---

*Last updated to match astro_1 implementation (Steps 0–6, LPS Header tail columns, Status2 floor).*
