# Residual Forecast — Input Files

Plain-English reference for every input file the **ALFA** Residual Forecast process needs
(PV + CV vehicle types combined). For each file: what it is, what it's used for, a small sample
of its real contents, and its column layout. Everything below has been verified directly against
the files in [`python/sample_files/`](/python/sample_files).

See [alteryx-to-airflow-migration-research.md](alteryx-to-airflow-migration-research.md) for the
full technical research (joins, DAG design, open questions) this file was distilled from.

**Total required (current): 8 files, all available.** A 9th file (GDMS Options Maturity Report)
was originally required but has since been **confirmed obsolete by the business** (see item 2
below) — it is documented here for historical context but is no longer part of the required
input set.

---

## 1. Forecast Parameters.xlsx

**Used by:** Both PV and CV
**What it is:** The "control panel" of the whole forecast — a handful of business rates that get
applied to every vehicle downstream (handback %, expense %, auction assumptions), plus a table
that fixes inconsistent model-name spelling.

**Sheet `Sheet1`** — one row of constants for this run:
| `<=24Exp` | `25-36Exp` | `37-48Exp` | `Auction Performance` | `Auction Costs` | `Amber HB Rate` | `Red HB Rate` |
|---|---|---|---|---|---|---|
| 0.6 | 0.55 | 0.4 | 0.993 | 221 | 0.17 | 0.42 |

*In plain English*: contracts aged ≤24 months are expected to realize 60% of value; 25-36
months → 55%; 37-48 months → 40%. Auctions typically achieve 99.3% of book value, with a £221
flat cost. Amber-rated accounts have a 17% handback rate, Red-rated accounts 42%.

**Sheet `Lookups`** — model-name standardization table (33 rows):
| `ModelInput` | `rEPORTModel` |
|---|---|
| B-MAX | B-MAX |
| ECO SPORT | ECOSPORT |
| ECOSPORT | ECOSPORT |

*In plain English*: fixes spelling so "ECO SPORT" and "ECOSPORT" don't get counted as two
different models.

---

## 2. GDMS Options Maturity Report ✅ CONFIRMED OBSOLETE — no longer required

**Expected filename:** `GDMS Request 6913- UK Options Maturity Rpt.xlsx`
**Used by:** Previously both PV and CV — **now neither.**

> ✅ **RESOLVED (business email, September 2026):** *"If so, the part of the flow that uses the
> GDMS Request 6913 - UK Options Maturity Rpt.xlsx report is now obsolete and no longer
> required."* This was previously our one genuinely missing input file. It is no longer required
> at all — the whole branch of the workflow that consumed it should **not** be ported to Python.

**What it used to be for (kept here for historical context only — do not implement this logic):**
A report from the GDMS (Global Data Management Service) team, split across sheets `Diesel
Report`, `Petrol Report`, and `Combined`. The `Combined` sheet supplied, per maturity month, an
**originally-scheduled** maturity count broken into 3 age-at-maturity buckets (`<=24` months,
`25-36` months, `37-48` months) plus a `Total`. Tracing the exact calculation showed the pipeline
used this to detect **early settlements**:

```
GDMS "Total" (originally scheduled to mature this month, by age bucket)
        │
        ├─ Base Expected Maturities = <=24bucket×60% + 25-36bucket×55% + 37-48bucket×40%
        │  (the 60%/55%/40% weights come from Forecast Parameters.xlsx, file 1 above)
        ▼
   compared against  →  "outstanding accounts" (our OWN live count, computed by the
                          workflow itself from the Extract + TCM files — no external
                          file needed for this half)
        ▼
Early Sett perc = if outstanding accounts < Base Expected Maturities
                  then 1
                  else Base Expected Maturities / outstanding accounts
        ▼
adj HBCount ES  = Handback Count  × Early Sett perc   ┐
adj Loss amt ES = Handback amount × Early Sett perc   ┴──► fed into the FINAL report
```

*In plain English*: the workflow used to compare "how many contracts are currently still on the
book due to mature this month" against "how many were originally scheduled to mature this
month" (a number that, unlike a live extract, could include contracts that already left the book
early). The gap between those two numbers scaled down the handback/loss figures before they
reached the final report.

### ⚠️ Pending decision — what replaces `adj HBCount ES` / `adj Loss amt ES`?

Since `Early Sett perc` fed directly into the two fields that actually land in the final
`Residual Report.xlsx`, removing this branch changes what those final columns contain. **This
codebase's current interim assumption** (pending SME sign-off) is to use `Handback Count` /
`Handback amount` **directly, unadjusted** — equivalent to treating `Early Sett perc` as always
`1`, which happens to already be the Alteryx formula's own fallback branch. This was chosen as
the simplest, most conservative interpretation of "obsolete" (i.e. drop the adjustment entirely,
don't invent a replacement), but it has **not** been confirmed by an SME as the final intended
behaviour — flagged as an open question in the research doc (§7, item 8).


---

## 3. LPS Header.xlsx

**Used by:** Both PV and CV
**What it is:** A clean, ordered list of 26 column names, applied *positionally* to relabel the
Extract file (item 7 below) — not a data file, just a label list.

**Sheet `Sheet1`** (26 rows):
```
PROPOSAL, MANUFACTURER, MODEL, DERIVATIVE, ENGINESIZE, DOORS, TRANSMISSION,
ENGINETYPE, BODYSTYLE, REGNO, REGDATE, MATURITYDATE, PUCHASEDATE, OFPBALLOON,
NEWUSED, ANNUALMILES, CTERM, INITIALMILES, MODELYEAR, CAPID, DLRCODE, DLRNAME,
RECEIVEDT, CREATEDT, PROGNUM, CRPROGNAME
```

*In plain English*: the Extract file's own header row is messy (has stray padding spaces baked
in). Column 1 of the Extract always gets relabeled `PROPOSAL`, column 2 always `MANUFACTURER`,
and so on — purely by position, regardless of what the Extract file's own header text says.

---

## 4. CPRVAL ASCII File Names.xlsx

**Used by:** Both PV and CV
**What it is:** Column-name definitions for the CAP **Black Book** valuation CSV (the raw CAP
data file itself has no header row — this file supplies the names).

**Sheet `Sheet1`** (41 fields):
```
CAPCODE1, CAPCODE2, CAPID, Field4, REGYear, Plate, ListPrice,
Mile1, Trade1, Clean1, Avg1, Poor1,   (repeats for bands 2 through 6)
...
Mile6, Trade6, Clean6, Avg6, Poor6,
Field36, Field40, Field37, *Unknown
```

*In plain English*: 6 mileage "bands," and for each band, 4 valuation grades — `Trade` (trade
price), `Clean` (clean condition), `Avg` (average condition), `Poor` (poor condition). This is
the mileage-bracket pricing data the forecast interpolates between.

---

## 5. CPRRVN ASCII File Names.xlsx

**Used by:** Both PV and CV
**What it is:** Column-name definitions for the CAP **New Gold Book** CSV (residual value trend
data for new-registered vehicles). 237 fields — but mostly generic placeholders.

**Sheet `Sheet1`** (pattern):
```
CAPCODE1, CAPCODE2, CAPID, Field4, Field5, Field6 ... Field232, Field233,
ListPrice, Field235, Field236, *Unknown
```

*In plain English*: only `CAPCODE1/2`, `CAPID`, and `ListPrice` have real names — the other ~230
columns are just unnamed `FieldN` placeholders.

> 💬 **Note (not missing, but incomplete):** unlike file 6 below (CPRRVU), this file is largely
> undocumented — an SME needs to identify which specific `FieldN` columns are actually used by
> the forecast before this data source can be properly mapped in Python.

---

## 6. CPRRVU ASCII File Names.xlsx

**Used by:** Both PV and CV
**What it is:** Column-name definitions for the CAP **Used Gold Book** CSV (residual value trend
data for used vehicles). 217 fields, fully and clearly named.

**Sheet `Sheet1`** (pattern, repeats for 14 mileage bands):
```
CAPCODE1, CAPCODE2, CAPID, REGYear, Plate,
MILE1TRMBASE, MILE1TRM6, MILE1TRM12, MILE1TRM18, MILE1TRM24, MILE1TRM30,
MILE1TRM36, MILE1TRM42, MILE1TRM48, MILE1TRM54, MILE1TRM60, MILE1TRM66,
MILE1TRM72, MILE1TRM78, MILE1TRM84,
  ... (same pattern for MILE2 through MILE14) ...
Field_38, *Unknown
```

*In plain English*: 14 mileage bands, and for each band, the projected value at 15 points in
time — today (`BASE`), then every 6 months out to 7 years (`TRM6` ... `TRM84`). A full residual
value decay curve per mileage band.

---

## 7. Alfa Extract FORMATTED June 26.xlsx

**Used by:** **Both PV and CV — this is ONE shared file, not two separate ones.**
**What it is:** The core vehicle/contract portfolio extract — one row per financed vehicle
(the "LPS Report" input). 45,398 rows.

**Raw header row** (31 columns — note the padding spaces, which is exactly why file 3 above
exists to relabel it):
```
PROPOSAL, MANUFACTURER, MODEL, DERIVATIVE, ENGINESIZE, DOORS, TRANSMISSION,
ENGINETYPE, BODYSTYLE, REGNO, REGDATE, MATURITYDATE, PUCHASEDATE, OFPBALLOON,
NEWUSED, ANNUALMILES, CTERM, INITIALMILES, MODELYEAR, CAP ID, DLRCODE, DLRNAME,
RECEIVEDT, CREATEDT, PROGNUM, CRPROGNAME, 0080_series, 0020_modelcode,
0001_productcode, 0001_product, 0080_entitywers
```

**Sample row:**
| PROPOSAL | MANUFACTURER | MODEL | REGDATE | MATURITYDATE | OFPBALLOON | NEWUSED | CAP ID |
|---|---|---|---|---|---|---|---|
| 27700 | Ford | Transit Custom | 2025-12-30 | 2029-01-27 | 14260 | N | 57918 |

*In plain English*: one financed Transit Custom van — registered 30-Dec-2025, matures
27-Jan-2029, guaranteed balloon value £14,260, new (`N`). `CAP ID` (`57918`) is the join key used
to attach CAP valuation data (files 4/5/6).

> 💬 **Important clarification — this file is used by BOTH PV and CV, it is not PV-only.**
> The sheet contains a genuine mix of passenger models (Puma, Kuga, Focus, Capri, Mustang) and
> commercial models (Transit Custom, Ranger, Tourneo Custom) together in the same rows. The PV
> vs CV split does **not** happen by filtering this file — it happens later, when this Extract is
> joined against whichever TCM file (item 8 or 9 below) matches the run's vehicle type. Only
> Extract rows whose account number matches a row in that TCM file survive into the analysis —
> the join itself is the segment filter. There is no separate "CV extract" file.

---

## 8. TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx

**Used by:** PV only
**What it is:** The "MIS Report" — a second, richer view of the same PV contracts, from a
different internal system (MIS) than the Extract file. 20,198 rows.

**Header** (row 2 of the sheet — row 1 is just a title), 30 columns:
```
Finance Company, Model, Model Derivative, Transmission Type, Body Type, Fuel Type,
Number of Doors, Vehicle Model Year, Registration Plate, Registration Date,
New Used Indicator, Edited Account Number (LA), Residual Value - Original,
Mileage Allowed, Original Mileage, Miles Driven, Term in Months - Original,
Maturity Month - Current, Maturity Date - Current, Maturity Year - Current,
Purchase Date, Gross Receivable, Supplying Dealer Code (LA),
Supplying Dealer Name (MIS), Count of MIS Account Numbers, ASSET_TYPE_CD,
Market, Vehicle Model (LA), Vehicle Identification Number (VIN), Asset Type
```

**Sample row:**
| Finance Company | Model | Fuel Type | Edited Account Number (LA) | Residual Value - Original | Term in Months | Maturity Date - Current |
|---|---|---|---|---|---|---|
| Ford Credit Europe | Capri | Pure Electric | 24460 | 24008 | 27 | 2028-04-01 |

*In plain English*: `Edited Account Number (LA)` (`24460`) is the join key that matches this
row back to the Extract file's `PROPOSAL` field. Because this file only contains PV accounts,
joining the shared Extract against it naturally keeps only the PV vehicles for this run.

---

## 9. TCM Information for Residual Risk Forecasting - CV_ALFA June 26.xlsx

**Used by:** CV only
**What it is:** The commercial-vehicle equivalent of file 8 — identical 30-column structure,
much smaller portfolio (1,894 rows vs PV's 20,198 — commercial vehicles are a much smaller book).

**Sample row:**
| Model | Body Type | Fuel Type | Edited Account Number (LA) | Residual Value - Original | Term in Months | Maturity Date - Current |
|---|---|---|---|---|---|---|
| Camper | Camper | Diesel | 9690 | 32517 | 49 | 2029-09-15 |

*In plain English*: same idea as file 8, but for CV contracts. Joining the shared Extract
against this file naturally keeps only the CV vehicles for this run.

> 💬 **Data-quality note:** `Asset Type` reads `"Car"` even for this Camper conversion — worth
> flagging to an SME as a possible upstream data-quality quirk, though it may simply be how CAP
> itself classifies it.

---

## Quick reference table

| # | File | Used by | Status |
|---|---|---|---|
| 1 | Forecast Parameters.xlsx | PV + CV | ✅ Available |
| 2 | GDMS Request 6913- UK Options Maturity Rpt.xlsx | PV + CV | ⚠️ **MISSING** |
| 3 | LPS Header.xlsx | PV + CV | ✅ Available |
| 4 | CPRVAL ASCII File Names.xlsx | PV + CV | ✅ Available |
| 5 | CPRRVN ASCII File Names.xlsx | PV + CV | ✅ Available (mostly undocumented columns) |
| 6 | CPRRVU ASCII File Names.xlsx | PV + CV | ✅ Available |
| 7 | Alfa Extract FORMATTED June 26.xlsx | PV + CV (shared) | ✅ Available |
| 8 | TCM Information ... Car_ALFA June 26.xlsx | PV only | ✅ Available |
| 9 | TCM Information ... CV_ALFA June 26.xlsx | CV only | ✅ Available |

## How the files connect

```
Alfa Extract (file 7, shared)  ──PROPOSAL = Edited Account Number──►  TCM file (file 8 or 9)
        │                                                                   (segment filter)
        └──CAP ID──► CPRVAL (4) / CPRRVN (5) / CPRRVU (6)  [valuation + trend data]

Forecast Parameters (file 1)   ──► rates & model-name lookups applied throughout
LPS Header (file 3)             ──► relabels the raw Extract file's columns first
GDMS Options Maturity (file 2)  ──► maturity volumes by model/month  ⚠️ not yet available
```
