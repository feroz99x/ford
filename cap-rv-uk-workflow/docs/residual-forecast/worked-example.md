# Residual Forecast — Worked Example (Dummy Data Walkthrough)

> This is **not real data** — every number below is made up for illustration only. The goal is
> to show, in plain English, how the 9 input files connect together and what role each one
> plays, by following **one single made-up vehicle contract** through the process step by step.
> For the full technical detail, see [input-files.md](input-files.md) and
> [alteryx-to-airflow-migration-research.md](alteryx-to-airflow-migration-research.md).

---

## Meet our example vehicle

Let's invent one financed Ford Puma and follow it through every file:

| Detail | Value |
|---|---|
| Account Number | **55001** |
| Model | Puma |
| CAP ID (industry vehicle code) | **90045** |
| Registration Date | 1 Jan 2024 |
| Contract Term | 36 months |
| Annual Mileage Allowance | 10,000 miles/year |
| Total Allowed Mileage | 30,000 miles (10,000 × 3 years) |
| Maturity Date (contract end) | 1 Jan 2027 |
| Guaranteed Value at signing (OFP/Balloon) | £9,000 |

This is the vehicle whose story we'll follow through all 9 files.

---

## Step 1 — The Extract file: "here's the vehicle"

**File:** `Alfa Extract FORMATTED June 26.xlsx`

This is where our vehicle first appears — one row per financed vehicle:

| PROPOSAL | MODEL | REGDATE | MATURITYDATE | ANNUALMILES | CTERM | CAP ID | OFPBALLOON |
|---|---|---|---|---|---|---|---|
| 55001 | Puma | 2024-01-01 | 2027-01-01 | 10000 | 36 | 90045 | 9000 |

*In plain English*: this says "contract #55001 is a Puma, registered Jan 2024, due to end Jan
2027, allowed 10,000 miles/year over 36 months, and its unique vehicle code is 90045."

---

## Step 2 — LPS Header file: "here's what each column means"

**File:** `LPS Header.xlsx`

This isn't data about our vehicle — it's a name tag list:
```
PROPOSAL, MANUFACTURER, MODEL, DERIVATIVE, ... , CAP ID, ...
```
*In plain English*: the raw Extract file's own column headers are messy (extra spaces, etc.),
so this file just relabels column 1 as `PROPOSAL`, column 2 as `MANUFACTURER`, and so on — by
position. Nothing changes about our vehicle's data, it just gets clean labels.

---

## Step 3 — The TCM/MIS file: "here's more detail on the same contract"

**File:** `TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx`

A second system has its own record of the same contract:

| Edited Account Number (LA) | Model | Fuel Type | Residual Value - Original | Mileage Allowed | Term | Maturity Date - Current | Asset Type |
|---|---|---|---|---|---|---|---|
| 55001 | Puma | Petrol | 9000 | 30000 | 36 | 2027-01-01 | Car |

### 🔗 JOIN #1 happens here
The Extract's `PROPOSAL` (**55001**) is matched against this file's `Edited Account Number (LA)`
(**55001**) — same number, so these two rows get **stitched together into one combined record**:

```
Combined record so far:
  Account: 55001 | Model: Puma | Fuel: Petrol | CAP ID: 90045
  Term: 36 months | Mileage allowed: 30,000 | Guaranteed value: £9,000
  Maturity: 1 Jan 2027 | Asset Type: Car
```

---

## Step 4 — The CAP valuation file: "here's what the vehicle is actually worth"

**Files:** `CPRVAL ASCII File Names.xlsx` (gives the column names) + the actual CAP pricing data
(a separate CSV, loaded from GCS — see the "ASCII File Names" files for how columns are named)

Made-up CAP pricing data for a Puma (CAP ID 90045), at different mileage points:

| CAPID | Mile1 | Trade1 | Mile2 | Trade2 | Mile3 | Trade3 | Mile4 | Trade4 |
|---|---|---|---|---|---|---|---|---|
| 90045 | 10,000 | £8,500 | 20,000 | £7,200 | 30,000 | £6,000 | 40,000 | £5,000 |

*In plain English*: this says "a Puma worth £8,500 at 10k miles is only worth £6,000 by the time
it's done 30k miles — the more it's driven, the less it's worth."

### 🔗 JOIN #2 happens here
Our combined record's `CAP ID` (**90045**) is matched against this file's `CAPID` (**90045**) —
same code, so the valuation data gets attached too.

Since our vehicle's **allowed mileage is exactly 30,000**, it lines up exactly with `Mile3` —
so its **market value at maturity = £6,000**.

```
Combined record now:
  Account: 55001 | Model: Puma | Guaranteed value: £9,000 | Market value at maturity: £6,000
```

*(If the mileage didn't land exactly on one of these bands — say 25,000 miles — the workflow
would blend between the two nearest bands, e.g. halfway between Mile2's £7,200 and Mile3's
£6,000 → about £6,600. This blending is called "interpolation.")*

---

## Step 5 — Forecast Parameters: "here are the business rules to apply"

**File:** `Forecast Parameters.xlsx`

| `<=24Exp` | `25-36Exp` | `37-48Exp` | `Auction Performance` | `Auction Costs` | `Amber HB Rate` | `Red HB Rate` |
|---|---|---|---|---|---|---|
| 60% | 55% | 40% | 99% | £200 | 15% | 40% |

*In plain English*: our vehicle's term is 36 months, which falls in the "25-36" bucket → apply
the **55%** rate. Also, if our account is flagged "Amber" risk status, use the **15%** handback
rate below.

---

## Step 6 — The GDMS Maturity Report: "how many similar contracts are actually maturing?"

**File:** `GDMS Request 6913- UK Options Maturity Rpt.xlsx` — ⚠️ *(this is the file that's still
missing — showing dummy numbers here just to complete the picture)*

| Maturity Month | Total scheduled to mature | <=24mo bucket | 25-36mo bucket | 37-48mo bucket |
|---|---|---|---|---|
| Jan 2027 | 120 | 20 | 70 | 30 |

Meanwhile, the workflow separately counts **how many Puma contracts are still actually on our
books** maturing that same month, from our own Extract+TCM data — say that's **96** contracts.

*In plain English*: GDMS says 120 contracts were *originally* scheduled to mature in Jan 2027,
but only 96 are still on the book today. That means **24 contracts already left early**
(customers settled early, sold the vehicle, etc.) — this ratio (96/120 ≈ 80%) is called the
**early settlement adjustment**, and it scales down the expected handback numbers, because you
can't have a vehicle handed back if the contract already ended early.

---

## Step 7 — Putting it all together: the forecast for our vehicle

Now everything gets combined into a simple loss calculation:

```
Guaranteed value (customer's contracted price)   =  £9,000
Market value at maturity (from CAP data)          =  £6,000
                                                     ─────────
Potential loss if handed back                     =  £3,000

Handback probability (Amber account, from Forecast Parameters)  =  15%
Early settlement adjustment (from GDMS comparison)                =  80%

Expected loss for this vehicle
  = £3,000  ×  15%  ×  80%
  = £360
```

*In plain English*: because the vehicle is now only worth £6,000 but the customer's contract
guarantees them £9,000, there's a £3,000 gap. Not every customer in this situation hands the
vehicle back (only ~15% typically do, if Amber-rated), and some contracts settle early before
even reaching this point (~20% do, per the GDMS comparison) — so after adjusting for both of
those, the expected loss FCE should plan for on this one vehicle is about **£360**.

Multiply this same calculation across **every vehicle in the portfolio**, and you get the total
expected residual value risk for the month — which is exactly what `Residual Report.xlsx`
(the final output) contains.

---

## Quick recap — how the files connect

```
Extract (file 7)  ──Account Number──►  TCM/MIS file (file 8, PV or file 9, CV)
      │                                        │
      │                                   (also acts as the PV/CV segment filter)
      │
      └──CAP ID──►  CAP valuation data (file 4/5/6 give the column names)
                          │
                          ▼
                 Market value at this vehicle's mileage

Forecast Parameters (file 1)  ──► rates applied to every vehicle
GDMS Maturity Report (file 2) ──► early-settlement adjustment ⚠️ still missing
LPS Header (file 3)           ──► relabels the Extract's columns (step 0, before anything else)
```

That's the whole shape of it — one vehicle, two joins (Account Number, then CAP ID), a
mileage-based valuation lookup, and a handful of rate multipliers — repeated across the entire
portfolio to produce the monthly forecast.
