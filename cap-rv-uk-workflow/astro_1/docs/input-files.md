# Residual Forecast — Input & Output Files

**Purpose:** Single reference for **where files come from**, **where they land in GCS**, and **what each file is for**.

**Related docs:**
- `residual-forecast-overview.md` — architecture & pipeline flow
- `residual-forecast-business-guide.md` — business context
- `example.md` — one account walkthrough

**Forecast month example:** `2026-09` → folder `inputs/2026-09/`

---

## 1. GCS buckets (dev defaults)

| Bucket role | Dev bucket name | Used for |
|-------------|-----------------|----------|
| **Input (drop zone)** | `prj-ml-cap-rv-uk-d-tg-rv-fr-inv-input` | Extract team drops ALFA + LPS at **bucket root** only |
| **Output (working + reports)** | `prj-ml-cap-rv-uk-d-tg-rv-fr-inv-output` | Staged config + inputs, forecast reads here, Analysed Accounts reports |
| **CAP artifacts** | `prj-ml-cap-rv-uk-dev-artifacts` | Monthly CAP valuation CSVs (`{YYYY-MM}-01/{product_id}/`) |
| **ALFA extract (upstream)** | `1360-alfa-sales` | Raw ALFA sales CSV |
| **TCM (upstream)** | `1213-tcm-info-pv-cv` | Raw TCM Excel files |

Override via Airflow Variable `residual_forecast_config` (JSON).

**Manual pickup (not GCS):** `\\DUN91a0016\proj\FTP\LPSREPORTS` — business sometimes collects LPS files here before upload.

---

## 2. Output bucket layout (forecast working area)

All paths below are under:

`gs://<output-bucket>/residual-forecast/`

Extract team drops files at **`gs://<input-bucket>/`** root; Step 0 copies them here when `copy_inputs: true`.

```text
residual-forecast/
├── config/                          ← static (upload once)
│   ├── Forecast Parameters.xlsx
│   └── LPS Header.xlsx
│
└── inputs/{YYYY-MM}/
    ├── alfa/                          ← ALFA monthly files
    │   ├── Alfa Extract {Month} {YY}.xlsx
    │   ├── TCM Information … - Car_ALFA {Month} {YY}.xlsx
    │   └── TCM Information … - CV_ALFA {Month} {YY}.xlsx
    │
    └── lps/                           ← LPS monthly files
        ├── LPS Extract {Month} {YY}.xlsx
        ├── TCM Information … - Car {Month} {YY}.xlsx
        └── TCM Information … - CV {Month} {YY}.xlsx
```

---

## 3. Complete input file list

### 3.1 Static config (both segments, both vehicle types)

| File | Source today | Copied to (input bucket) | Changes monthly? | Purpose |
|------|--------------|--------------------------|------------------|---------|
| `Forecast Parameters.xlsx` | Manual upload / existing GCS config | `residual-forecast/config/Forecast Parameters.xlsx` | No | Auction rates (`Sheet1`) + model name lookups (`Lookups`) |
| `LPS Header.xlsx` | Manual upload / existing GCS config | `residual-forecast/config/LPS Header.xlsx` | No | 26 clean column names applied to both extracts |

**Sheets used:**
- `Forecast Parameters.xlsx` → `Sheet1` (rates), `Lookups` (model mapping)
- `LPS Header.xlsx` → `Sheet1` (one column, 26 row labels)

---

### 3.2 ALFA segment — monthly

| File | Upstream source | Staging (Step 0) | Final path in input bucket |
|------|-----------------|------------------|----------------------------|
| ALFA extract | `gs://1360-alfa-sales/Alfa_Sales*.csv` | CSV → Excel conversion | `inputs/{month}/alfa/Alfa Extract {Month} {YY}.xlsx` |
| TCM — PV (Car_ALFA) | `gs://1213-tcm-info-pv-cv/*Car_ALFA*` | Copy + rename | `inputs/{month}/alfa/TCM Information for Residual Risk Forecasting - Car_ALFA {Month} {YY}.xlsx` |
| TCM — CV (CV_ALFA) | `gs://1213-tcm-info-pv-cv/*CV_ALFA*` | Copy + rename | `inputs/{month}/alfa/TCM Information for Residual Risk Forecasting - CV_ALFA {Month} {YY}.xlsx` |

**ALFA extract columns:** 31 total
- Columns 1–26 → renamed using LPS Header (same as LPS Extract)
- Columns 27–31 → kept as-is (product metadata for CV output):

| Col | Name |
|-----|------|
| 27 | `0080_series` |
| 28 | `0020_modelcode` |
| 29 | `0001_productcode` |
| 30 | `0001_product` |
| 31 | `0080_entitywers` |

**One ALFA extract file** contains both PV and CV vehicles. PV vs CV split happens when joining to the correct TCM file.

---

### 3.3 LPS segment — monthly

| File | Upstream source | Staging (Step 0) | Final path in input bucket |
|------|-----------------|------------------|----------------------------|
| LPS extract | Manual / network share (`\\DUN91a0016\proj\FTP\LPSREPORTS`) or pre-uploaded | **Verified only** (not auto-copied) | `inputs/{month}/lps/LPS Extract {Month} {YY}.xlsx` |
| TCM — PV (Car) | `gs://1213-tcm-info-pv-cv/*Car*` (not ALFA) | Copy + rename | `inputs/{month}/lps/TCM Information for Residual Risk Forecasting - Car {Month} {YY}.xlsx` |
| TCM — CV | `gs://1213-tcm-info-pv-cv/*CV*` (not ALFA) | Copy + rename | `inputs/{month}/lps/TCM Information for Residual Risk Forecasting - CV {Month} {YY}.xlsx` |

**LPS extract columns:** 26 — all renamed via LPS Header. No extra tail columns.

---

### 3.4 CAP valuation files (not in input bucket)

CAP books are read from the **CAP ingestion bucket**, not copied into the input bucket.

| Vehicle | Book type | Product ID | File code | Example path |
|---------|-----------|------------|-----------|--------------|
| **PV** | Black Book | 1324 | CPRVAL | `gs://prj-ml-cap-rv-uk-dev-artifacts/{cap_date}/1324/*_CPRVAL*.csv` |
| **PV** | New Gold | 1204 | CPRRVN | `gs://<cap-bucket>/{cap_date}/1204/*_CPRRVN*.csv` |
| **PV** | Used Gold | 1242 | CPRRVU | `gs://<cap-bucket>/{cap_date}/1242/*_CPRRVU*.csv` |
| **CV** | Black Book | 1202 | LPRVAL | `gs://<cap-bucket>/{cap_date}/1202/*_LPRVAL*.csv` |
| **CV** | New Gold | 1206 | LPRRVN | `gs://<cap-bucket>/{cap_date}/1206/*_LPRRVN*.csv` |
| **CV** | Used Gold | 1359 | LPRRVU | `gs://<cap-bucket>/{cap_date}/1359/*_LPRRVU*.csv` |

Each product folder also has a matching `*.schema.csv` (column names).  
`cap_date` defaults to the 1st of the forecast month (e.g. `2026-09-01`).

**Local dev:** pass DAG param `cap_dir` pointing at a `capfiles/` folder instead of GCS.

---

## 4. Which files are used per run?

Each Airflow branch reads **static config** + **one segment folder** + **vehicle-specific TCM**:

| Run | Segment folder | Extract | TCM file (PV) | TCM file (CV) |
|-----|----------------|---------|---------------|---------------|
| ALFA PV | `inputs/{month}/alfa/` | `Alfa Extract*.xlsx` | `*Car_ALFA*.xlsx` | — |
| ALFA CV | `inputs/{month}/alfa/` | `Alfa Extract*.xlsx` | — | `*CV_ALFA*.xlsx` |
| LPS PV | `inputs/{month}/lps/` | `LPS Extract*.xlsx` | `*Car*.xlsx` (not ALFA) | — |
| LPS CV | `inputs/{month}/lps/` | `LPS Extract*.xlsx` | — | `*CV*.xlsx` (not ALFA) |

Plus for every run: `config/Forecast Parameters.xlsx`, `config/LPS Header.xlsx`, and CAP books for that month.

---

## 5. LPS Header — the 26 extract column names

Applied **by position** to columns 1–26 of both extracts (not by searching header text):

| # | Name | Meaning |
|---|------|---------|
| 1 | PROPOSAL | Account ID — join key to TCM |
| 2 | MANUFACTURER | Make |
| 3 | MODEL | Model |
| 4 | DERIVATIVE | Trim / spec |
| 5–9 | ENGINESIZE … BODYSTYLE | Vehicle details |
| 10 | REGNO | Registration number |
| 11 | REGDATE | Registration date |
| 12 | MATURITYDATE | Contract end date |
| 13 | PUCHASEDATE | Purchase date |
| 14 | OFPBALLOON | Balloon / GFV |
| 15 | NEWUSED | N / U / T |
| 16 | ANNUALMILES | Annual mileage allowance |
| 17 | CTERM | Contract term (months) |
| 18 | INITIALMILES | Starting mileage |
| 19 | MODELYEAR | Model year |
| 20 | CAPID | CAP valuation code |
| 21–26 | DLRCODE … CRPROGNAME | Dealer / programme |

Column 20 raw header is often `CAP ID` → renamed to `CAPID`.

---

## 6. Output files (output bucket)

All paths under: `gs://<output-bucket>/residual-forecast/outputs/{YYYY-MM}/`

### 6.1 Combined reports (deliverables)

The DAG writes **two** Excel files per month. Segment runs (LPS + ALFA) happen in memory; only the combined ALL files are uploaded.

| Vehicle | Filename | GCS path | Contents |
|---------|----------|----------|----------|
| PV | `PV Analysed Accounts ALL.xlsx` | `outputs/{month}/combined/PV Analysed Accounts ALL.xlsx` | LPS PV rows + ALFA PV rows (49 columns) |
| CV | `CV Analysed Accounts ALL.xlsx` | `outputs/{month}/combined/CV Analysed Accounts ALL.xlsx` | LPS CV rows + ALFA CV rows (51 columns, ALFA layout) |

Sheet name: **`Accounts`**. CV ALL uses the ALFA/combined column layout; LPS CV-only tail columns are not included.

### 6.3 Key output columns

`PROPOSAL`, `CAPID`, `MonthstoMaturity`, `Plate`, `ForecastValue`, `Forecast96`, `P/L`, `AfterCharges`, `Status`, `Status2`, `MatMnth`, `OFPBALLOON`

---

## 7. Staging task summary (`stage_inputs`)

| Action | Source | Destination |
|--------|--------|-------------|
| Convert + copy | `gs://1360-alfa-sales/Alfa_Sales*.csv` | `inputs/{month}/alfa/Alfa Extract*.xlsx` |
| Copy | `gs://1213-tcm-info-pv-cv/` (4 TCM files) | `inputs/{month}/alfa/` and `inputs/{month}/lps/` |
| Verify only | LPS Extract already in input bucket | `inputs/{month}/lps/LPS Extract*.xlsx` |

**Dev default:** `copy_inputs` is **off** — `stage_inputs` **verifies** config + monthly files exist (no copy). Set `"copy_inputs": true` in Airflow Variable `residual_forecast_config` to copy from ALFA/TCM upstream buckets.

**Other variable keys:** `min_forecast_populated_pct` (default `100`), `email_to` (notification recipients, e.g. `"you@ford.com"`). SMTP settings come from the shared secret Variable `astro-cap-rv-uk-workflow`. **Manual DAG conf:** `{"forecast_month": "2026-06"}` optional `cap_date`.

---

## 8. Local sample files

For development / tests: `ford/sample_files/`

| Sample file | Mirrors production path |
|-------------|----------------------|
| `Forecast Parameters.xlsx` | `config/Forecast Parameters.xlsx` |
| `LPS Header.xlsx` | `config/LPS Header.xlsx` |
| `Alfa Extract FORMATTED June 26.xlsx` | `inputs/2026-06/alfa/Alfa Extract*.xlsx` |
| `LPS Extract.xlsx` | `inputs/2026-06/lps/LPS Extract*.xlsx` |
| `TCM Information … - Car_ALFA June 26.xlsx` | `inputs/2026-06/alfa/` |
| `TCM Information … - CV_ALFA June 26.xlsx` | `inputs/2026-06/alfa/` |
| `TCM Information … - Car June 26.xlsx` | `inputs/2026-06/lps/` |
| `TCM Information … - CV June 26.xlsx` | `inputs/2026-06/lps/` |
| `capfiles/*.csv` | CAP ingestion bucket (local dev) |
| `CV Analysed Accounts ALFA.xlsx` | Reference output for validation |

---

*Code: `gcp_config.py`, `operators/data_prep_operators.py` (stage + read), `operators/data_load_operators.py` (write), `schemas/*.yaml`.*
