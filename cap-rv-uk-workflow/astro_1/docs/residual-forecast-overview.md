# UK Residual Forecast — Architecture Overview

**Scope:** Alteryx → Python / Airflow migration  
**Status:** Part 1 complete (ALFA read + standardise). LPS inputs — *yet to study*.

---

## 1. Process architecture

ALFA and LPS are portfolio **segments** (not brands). Each segment runs twice — **PV** (passenger) and **CV** (commercial). Each process writes one segment report; LPS + ALFA are then combined per vehicle type.

```

PASSENGER (PV)
══════════════════════════════════════════════════════

   ┌─────────────────────┐         ┌─────────────────────┐
   │        LPS          │    +    │        ALFA         │
   │     (planned)       │         │    (in build)       │
   └──────────┬──────────┘         └──────────┬──────────┘
              │  Read → Calculate → Write      │
              ▼                                ▼
   ┌─────────────────────┐         ┌─────────────────────┐
   │ Analysed Accounts   │         │ Analysed Accounts   │
   │      .xlsx          │         │      .xlsx          │
   └──────────┬──────────┘         └──────────┬──────────┘
              └──────────────┬─────────────────┘
                             ▼
              ┌────────────────────────────────┐
              │ PV Analysed Accounts ALL.xlsx  │
              │      combine LPS + ALFA        │
              └────────────────────────────────┘

COMMERCIAL (CV)
══════════════════════════════════════════════════════

   ┌─────────────────────┐         ┌─────────────────────┐
   │        LPS          │    +    │        ALFA         │
   │     (planned)       │         │    (in build)       │
   └──────────┬──────────┘         └──────────┬──────────┘
              │  Read → Calculate → Write      │
              ▼                                ▼
   ┌─────────────────────┐         ┌─────────────────────┐
   │ CV Analysed Accts   │         │ CV Analysed Accts   │
   │      .xlsx          │         │      .xlsx          │
   └──────────┬──────────┘         └──────────┬──────────┘
              └──────────────┬─────────────────┘
                             ▼
              ┌────────────────────────────────┐
              │ CV Analysed Accounts ALL.xlsx  │
              │      combine LPS + ALFA        │
              └────────────────────────────────┘

```

| Process | Vehicle | Segment filter (TCM file) | Segment report | Combined into |
|---------|---------|---------------------------|----------------|---------------|
| **ALFA PV** | Passenger | `Car_ALFA` TCM | `Analysed Accounts.xlsx` | PV Analysed Accounts ALL.xlsx |
| **ALFA CV** | Commercial | `CV_ALFA` TCM | `CV Analysed Accounts.xlsx` | CV Analysed Accounts ALL.xlsx |
| **LPS PV** | Passenger | `Car` TCM | `Analysed Accounts.xlsx` | ↑ |
| **LPS CV** | Commercial | `CV` TCM | `CV Analysed Accounts.xlsx` | ↑ |

Each process produces **one** account-level Excel file (sheet: `Accounts`).  
Combined ALL files = LPS + ALFA appended (manual today → will be automated in Airflow).

PV and CV **never** merge with each other — only LPS + ALFA combine within the same vehicle type.

**Not in scope:** GDMS / `Residual Report.xlsx` — confirmed obsolete.

---

## 2. Platform architecture

Residual forecast scope only — Excel in, reports out via Airflow. CAP ingestion / BigQuery are **out of scope** for this pipeline.

```

              PLATFORM (residual forecast only)

        ┌───────────────────────────┐
        │  GCS · Excel inputs       │
        │  residual-forecast/inputs │
        └─────────────┬─────────────┘
                      ▼
        ┌───────────────────────────┐
        │  Airflow                │
        │  residual_forecast_dag  │
        │   ├── pv   └── cv       │
        └─────────────┬─────────────┘
                      ▼
        ┌───────────────────────────┐
        │  GCS · Report outputs     │
        │  residual-forecast/outputs│
        └───────────────────────────┘

```

| Layer | Role |
|-------|------|
| **GCS** | Store monthly Excel inputs and final output reports |
| **Airflow** | Orchestrate read → transform → forecast → write (one DAG, PV + CV branches) |

**Bucket:** `prj-ml-cap-rv-uk-d-dev-ml-cap-rv-uk` — all paths configured in the DAG.

---

## 3. Input files — ALFA (detailed)

### Shared by ALFA PV and ALFA CV (8 files per run)

| Type | File name | Purpose |
|------|-----------|---------|
| Static | `Forecast Parameters.xlsx` | Rates + model lookup (`Sheet1`, `Lookups`) |
| Static | `LPS Header.xlsx` | Column names for the extract file |
| Static | `CPRVAL ASCII File Names.xlsx` | Valuation curve column schema |
| Static | `CPRRVN ASCII File Names.xlsx` | New vehicle curve column schema |
| Static | `CPRRVU ASCII File Names.xlsx` | Used vehicle curve column schema |
| Monthly | `Alfa Extract*.xlsx` | Portfolio extract (**one file** — PV + CV mixed) |
| Monthly | `TCM Information … - Car_ALFA*.xlsx` | MIS/TCM — **PV segment filter** |
| Monthly | `TCM Information … - CV_ALFA*.xlsx` | MIS/TCM — **CV segment filter** |

**GCS location (Excel):**  
`gs://prj-ml-cap-rv-uk-d-dev-ml-cap-rv-uk/residual-forecast/inputs/<run-date>/`

---

## 4. Input files — LPS

| Status | Notes |
|--------|-------|
| **Yet to study** | Expected: `LPS Extract.xlsx` + `Car` / `CV` TCM files (non-ALFA naming). Same static config files as ALFA. |

---

## 5. Pipeline steps

```

              PIPELINE STEPS

        ┌───────────────────────────┐
        │ ① Read & standardise DONE │
        └─────────────┬─────────────┘
                      ▼
        ┌───────────────────────────┐
        │ ② Join extract + TCM      │
        └─────────────┬─────────────┘
                      ▼
        ┌───────────────────────────┐
        │ ③ Attach valuation curves │
        └─────────────┬─────────────┘
                      ▼
        ┌───────────────────────────┐
        │ ④ Forecast P/L + status   │
        └─────────────┬─────────────┘
                      ▼
        ┌───────────────────────────┐
        │ ⑤ Write segment report    │
        └─────────────┬─────────────┘
                      ▼
        ┌───────────────────────────┐
        │ ⑥ Combine LPS + ALFA      │
        └───────────────────────────┘

```

| Step | What it does | Status |
|------|----------------|--------|
| **1 — Read & standardise** | Load extract, TCM, Forecast Parameters, and ASCII schema files from GCS.<br>Apply LPS Header to rename extract columns; clean TCM dates/keys; parse rates and model lookups. | **Complete** |
| **2 — Join extract to TCM** | Match accounts on `PROPOSAL` = Account No. — TCM file defines segment and vehicle type.<br>Apply model-name lookup; exclude `NewUsed = T`; derive months-to-maturity and projected mileage. | Planned |
| **3 — Attach valuation curves** | Join book values to each account on `CAPID`, reg year, plate, and term.<br>Select curve by months-to-maturity; interpolate across mileage bands to get forecast book value. | Planned |
| **4 — Forecast P/L & status** | `ForecastValue` = book value × auction performance rate, minus refurb/auction charge.<br>`P/L` = ForecastValue − OFP balloon; compute `AfterCharges`; assign `Status` (G / A / R). | Planned |
| **5 — Write segment report** | Export one account-level Excel per segment × vehicle type (sheet `Accounts`).<br>Upload to GCS — `Analysed Accounts.xlsx` (PV) or `CV Analysed Accounts.xlsx` (CV). | Planned |
| **6 — Combine segments** | After LPS and ALFA finish for the same vehicle type, append segment reports into one ALL file.<br>PV and CV stay separate — two final deliverables. | Planned |

---

## 6. Outputs

### Stage 1 — segment reports

| Process | Segment report | Sheet |
|---------|----------------|-------|
| ALFA · PV | `Analysed Accounts.xlsx` | Accounts |
| ALFA · CV | `CV Analysed Accounts.xlsx` | Accounts |
| LPS · PV | `Analysed Accounts.xlsx` | Accounts |
| LPS · CV | `CV Analysed Accounts.xlsx` | Accounts |

### Stage 2 — combined deliverables

| Vehicle type | Segments combined | Final report |
|--------------|-------------------|--------------|
| Passenger (PV) | LPS + ALFA | `PV Analysed Accounts ALL.xlsx` |
| Commercial (CV) | LPS + ALFA | `CV Analysed Accounts ALL.xlsx` |

Key output columns: `PROPOSAL`, `CAPID`, `ForecastValue`, `Forecast96`, `P/L`, `AfterCharges`, `Status`, `MatMnth`.
