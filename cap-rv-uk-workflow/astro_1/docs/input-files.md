# Residual Forecast — Input Files (Fileset 1)

**Scope:** The three files that describe **portfolio contract data** before TCM, CAP, or forecast logic.

**Sample month:** June 2026 (`ford/sample_files/`).

| # | File | Role |
|---|------|------|
| 1 | `LPS Header.xlsx` | Clean column names (26 labels) |
| 2 | `LPS Extract.xlsx` | LPS segment contracts (26 columns) |
| 3 | `Alfa Extract*.xlsx` | ALFA segment contracts (31 columns; first 26 same layout) |

---

## Fileset 1 — How the three fit together

```text
                    ┌─────────────────────────┐
                    │   LPS Header.xlsx       │
                    │   26 name labels        │
                    │   (static, shared)      │
                    └───────────┬─────────────┘
                                │
              positional rename (column 1 → name 1, etc.)
                                │
         ┌──────────────────────┴──────────────────────┐
         │                                             │
         ▼                                             ▼
┌─────────────────────┐                   ┌─────────────────────────────┐
│  LPS Extract.xlsx   │                   │  Alfa Extract*.xlsx           │
│  26 columns         │                   │  31 columns                 │
│  LPS portfolio      │                   │  ALFA portfolio             │
│  nothing dropped    │                   │  last 5 columns ignored     │
└─────────────────────┘                   └─────────────────────────────┘
```

**Both extracts** use **LPS Header** the same way. The only difference is Alfa has **5 extra columns at the end**.

---

## 1. LPS Header.xlsx

### What it is

A small **reference file** — not contract data. One column (`Name`) with **26 row labels** in a fixed order.

### File facts (June sample)

| Property | Value |
|----------|-------|
| Path | `sample_files/LPS Header.xlsx` |
| Sheet | `Sheet1` |
| Size | 26 rows × 1 column |
| Changes monthly? | **No** (static) |
| Used by | **LPS Extract** and **Alfa Extract** |

### All 26 column names (in order)

| # | Name | Simple meaning |
|---|------|----------------|
| 1 | PROPOSAL | Contract / account ID (join key to TCM) |
| 2 | MANUFACTURER | Make (e.g. Ford) |
| 3 | MODEL | Model name |
| 4 | DERIVATIVE | Full trim / spec text |
| 5 | ENGINESIZE | Engine size |
| 6 | DOORS | Door count |
| 7 | TRANSMISSION | Gearbox |
| 8 | ENGINETYPE | Engine description |
| 9 | BODYSTYLE | Body type |
| 10 | REGNO | Registration plate |
| 11 | REGDATE | Registration date |
| 12 | MATURITYDATE | Contract end date |
| 13 | PUCHASEDATE | Purchase date (typo kept from source) |
| 14 | OFPBALLOON | Balloon / guaranteed final value (OFP) |
| 15 | NEWUSED | New or used (`N` / `U`) |
| 16 | ANNUALMILES | Annual mileage allowance |
| 17 | CTERM | Contract term (months) |
| 18 | INITIALMILES | Miles at start |
| 19 | MODELYEAR | Model year |
| 20 | CAPID | CAP valuation code (join key to CAP data) |
| 21 | DLRCODE | Dealer code |
| 22 | DLRNAME | Dealer name |
| 23 | RECEIVEDT | Record received date |
| 24 | CREATEDT | Record created date |
| 25 | PROGNUM | Finance programme code |
| 26 | CRPROGNAME | Programme description |

### Why it exists

Raw extracts use **messy headers** (extra spaces, inconsistent spelling):

| Position | Raw header in extract | After LPS Header |
|----------|------------------------|------------------|
| 1 | `'   PROPOSAL  '` | `PROPOSAL` |
| 20 | `'CAP ID'` | `CAPID` |

LPS Header gives **one stable name list** for the pipeline.

### Naming note

Despite the name **“LPS Header”**, it is **not** LPS-only. It is shared by **both** LPS and ALFA extracts.

---

## 2. LPS Extract.xlsx

### What it is

Monthly export of **LPS segment** finance contracts — one row per contract.

### File facts (June sample)

| Property | Value |
|----------|-------|
| Path | `sample_files/LPS Extract.xlsx` |
| Columns | **26** (matches LPS Header exactly) |
| Segment | **LPS** (not ALFA) |
| Changes monthly? | **Yes** |

### Column layout

```text
LPS Extract (26 columns)
┌────┬────┬────┬─────┬─────┐
│ 1  │ 2  │ 3  │ ... │ 26  │
└────┴────┴────┴─────┴─────┘
  ↓    ↓    ↓          ↓
LPS Header names 1–26

Result: 26 clean columns. Nothing dropped.
```

### Example row (illustrative)

| PROPOSAL | MANUFACTURER | MODEL | MATURITYDATE | OFPBALLOON | CAPID |
|---------:|-------------|-------|--------------|------------|------:|
| 3346310 | FORD | Transit Custom | (contract date) | (balloon £) | (CAP code) |

- **PROPOSAL** — account number
- **OFPBALLOON** — agreed balloon at contract end (not money Ford pays the customer on return)
- **CAPID** — link to CAP market valuations (used in a later step)

### What happens in code

1. Read LPS Header → 26 names
2. Read LPS Extract
3. Rename column 1 → `PROPOSAL`, column 2 → `MANUFACTURER`, … column 26 → `CRPROGNAME`
4. All 26 columns kept

---

## 3. Alfa Extract*.xlsx

### What it is

Monthly export of **ALFA segment** finance contracts — one row per contract.

**One file holds both passenger (PV) and commercial (CV) vehicles.** PV/CV split happens later via the TCM join, not by splitting this file.

### File facts (June sample)

| Property | Value |
|----------|-------|
| Path | `sample_files/Alfa Extract FORMATTED June 26.xlsx` |
| Glob in pipeline | `Alfa Extract*.xlsx` |
| Rows (June) | **45,397** |
| Columns | **31** (26 standard + **5 extra**) |
| Segment | **ALFA** |
| Changes monthly? | **Yes** |

### Column layout

```text
Alfa Extract (31 columns)
┌────┬────┬────┬─────┬─────┬────┬────┬────┬────┬────┐
│ 1  │ 2  │ 3  │ ... │ 26  │ 27 │ 28 │ 29 │ 30 │ 31 │
└────┴────┴────┴─────┴─────┴────┴────┴────┴────┴────┘
  ↓    ↓    ↓          ↓      ✗    ✗    ✗    ✗    ✗
LPS Header (26 names only)     dropped — not used in forecast

Extra columns 27–31 (June sample):
  0080_series
  0020_modelcode
  0001_productcode
  0001_product
  0080_entitywers
```

**Important:** There is **no gap in the middle**. Positions **1–26** match LPS Extract. Alfa only adds **5 columns on the right**.

### Example row — account 27700 (Transit Custom)

| Field | Value |
|-------|-------|
| PROPOSAL | 27700 |
| MANUFACTURER | Ford |
| MODEL | Transit Custom |
| MATURITYDATE | 2029-01-27 |
| OFPBALLOON | £14,260 |
| ANNUALMILES | 36,000 |
| CTERM | 37 months |
| CAPID | 57918 |
| NEWUSED | N |

### What happens in code

1. Read LPS Header → 26 names
2. Read Alfa Extract (31 columns)
3. Take **first 26 columns only**
4. Rename by position (same as LPS)
5. Ignore columns 27–31

---

## Why LPS Header for BOTH extracts?

### Short answer

**Both** LPS and Alfa exports use the **same messy header style** for the **first 26 columns**. LPS Header cleans those names for **both** files. Alfa just has **5 extra columns** that we drop.

### Side-by-side

| | LPS Extract | Alfa Extract |
|---|-------------|--------------|
| Total columns in file | 26 | 31 |
| Uses LPS Header? | **Yes** | **Yes** |
| Columns renamed | 26 | 26 |
| Columns dropped | 0 | 5 (end only) |
| `PROPOSAL` position | column 1 | column 1 |
| `CAPID` position | column 20 | column 20 |
| First 3 raw headers | Same padded text | Same padded text |

### How we map (not by name — by position)

We do **not** search the file for “CAP ID”. We use **slot numbers**:

```text
File column 1  →  LPS Header row 1  →  PROPOSAL
File column 2  →  LPS Header row 2  →  MANUFACTURER
...
File column 26 →  LPS Header row 26 →  CRPROGNAME
```

Like **26 envelopes in a row**: slot 1 is always PROPOSAL, slot 20 is always CAPID.

### Why not skip LPS Header for LPS Extract?

LPS Extract already has **26** columns, but headers are still ugly:

```text
'   PROPOSAL  '     →  PROPOSAL
'CAP ID'            →  CAPID
```

So **both** segments need the same cleanup step.

### Python reference

Logic lives in `astro_1/include/residualforecast/schemas.py`:

- `lps_header_names()` — read the 26 labels
- `standardize_extract()` — first `min(26, file_cols)` columns, rename by position

---

## Fileset 1 — Quick reference

| File | Segment | Cols in file | Cols used | Static? |
|------|---------|--------------|-----------|---------|
| LPS Header | Both | 1 (26 names) | 26 names | Yes |
| LPS Extract | LPS | 26 | 26 | No |
| Alfa Extract | ALFA | 31 | 26 | No |

**Next fileset (not covered here):** TCM files, Forecast Parameters, CAP ASCII name files.

---

*Source: June 2026 sample files + Alteryx workflows `Residual Forecast v03 … PVs ALFA.yxwz` / `v04 … CV ALFA.yxwz`.*
