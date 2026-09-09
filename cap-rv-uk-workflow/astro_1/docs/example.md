# Worked Example — One Contract End to End

**Fictional account:** 100001 (dummy values for illustration only)  
**Run:** ALFA Passenger (PV) — June 2026 forecast

> **Who this is for:** Someone who needs to explain the forecast without a technical background. After reading this, you should be able to explain **which CAP file we use**, **how we look up the value**, and **every important calculation** on the way to the final Excel row.

**Related docs:**
- `residual-forecast-business-guide.md` — balloons, handback, Ford risk
- `input-files.md` — file paths and bucket layout
- `residual-forecast-overview.md` — full pipeline

---

## 1. The story in one sentence

We estimate what the car will be worth at contract end (`ForecastValue`), compare that to the agreed balloon payment, and assign a traffic-light **Status** (Green / Amber / Red).

---

## 2. Dummy inputs for account 100001

All numbers below are **made up** for teaching purposes.

### From Alfa Extract (after LPS Header rename)

| Field | Dummy value |
|-------|-------------|
| PROPOSAL (account) | 100001 |
| CAPID | 50000 |
| REGDATE | 15 March 2024 |
| MATURITYDATE | 31 May 2030 |
| ANNUALMILES | 12,000 |
| INITIALMILES | 5,000 |
| CTERM (contract term) | 48 months |
| NEWUSED | U (used) |
| OFPBALLOON | £11,500 |

### From TCM (after join)

| Field | Dummy value |
|-------|-------------|
| Residual Value - Original (balloon for P/L) | **£12,000** |
| Fuel Type | Petrol |
| VIN | ABCD1234… |

> **Note:** P/L uses the **TCM balloon** (£12,000), not necessarily the extract `OFPBALLOON` (£11,500).

### From Forecast Parameters (same on every account)

| Setting | Value |
|---------|-------|
| Auction Performance | 0.993 (99.3%) |
| Auction Costs | £221 |

### Forecast month

| Setting | Value |
|---------|-------|
| Forecast month | June 2026 |
| Benchmark date (`Mnth`) | **31 May 2026** (last day of month before forecast) |

---

## 3. Step 2 calculations (before CAP)

These must be done **before** we can pick a CAP file or look up a value.

### 3a. Join extract + TCM

```
PROPOSAL (100001)  =  Edited Account Number (LA) (100001)
```

- Inner join — account must exist in **both** files
- Remove rows where `NEWUSED = T` (trade-in)

### 3b. Timing fields

| Field | Formula | Dummy result |
|-------|---------|--------------|
| **Mnth** | Last day of month before forecast month | **31 May 2026** |
| **MatMnth** | `MATURITYDATE` rounded to month-end | **31 May 2030** |
| **MonthstoMaturity** | Whole months from `Mnth` → maturity | **48 months** |
| **CurrentAgeMnths** | Whole months from `REGDATE` → `Mnth` | **26 months** |

### 3c. Plate codes (UK rules)

From **car registration date** (15 March 2024):

| Field | Dummy result |
|-------|--------------|
| RegYear | 2024 |
| RegMonth | 3 |
| **Plate** | **24** (CAP plate code for “24” plate era) |

From **benchmark date** (`Mnth` = 31 May 2026):

| Field | Dummy result |
|-------|--------------|
| CurrentRegYear | 2026 |
| **CurrentPlate** | **26** (current plate era in May 2026) |

**On current plate?**  
Car plate **24** ≠ current plate **26** → **No** → car is on an **older** plate era.

### 3d. Projected mileage at maturity (`testtotalallowed`)

```
Step 1 — raw projected miles
  = (ANNUALMILES ÷ 12) × CTERM + starting miles
  = (12,000 ÷ 12) × 48 + 5,000
  = 1,000 × 48 + 5,000
  = 53,000 miles

Step 2 — round UP to nearest 1,000
  testtotalallowed = 53,000 miles
```

*(For brand-new cars `NEWUSED = N`, starting miles are treated as 0 in this formula.)*

### 3e. Term bands for CAP lookup (6-month steps)

CAP curves are published every **6 months** (6, 12, 18, 24 …).  
We round the months-to-maturity to the nearest 6-month boundaries:

| Field | Rule for 48 months | Dummy result |
|-------|-------------------|--------------|
| **remaining6monthsrounddown** | Floor to 6-month step (6→12 special rule) | **48** |
| **remaining6monthsroundup** | Ceil to 6-month step (6→12 special rule) | **48** |

When both are **48**, no term blending is needed.  
**Example if months = 47:** rounddown = **42**, roundup = **48** → we look up both terms and blend.

---

## 4. How we choose the CAP file (New Gold vs Used Gold vs Black Book)

CAP publishes **three book types** per vehicle category. We pick **one path per account**.

### 4a. The six CAP files (PV vs CV)

| Book | Passenger (PV) | Commercial (CV) | File code |
|------|----------------|-----------------|-----------|
| **Black Book** | Product 1324 | Product 1202 | CPRVAL / LPRVAL |
| **New Gold** | Product 1204 | Product 1206 | CPRRVN / LPRRVN |
| **Used Gold** | Product 1242 | Product 1359 | CPRRVU / LPRRVU |

Account 100001 is **PV**, so if we need Used Gold we read product **1242**.

### 4b. Decision tree (this is the rule)

```text
                    MonthstoMaturity
                           │
           ┌───────────────┼───────────────┐
           │               │               │
      LESS than 12    12 or MORE      12 or MORE
           │               │               │
           ▼               ▼               ▼
    BLACK BOOK         Car plate      Car plate
    + USED GOLD        SAME as        DIFFERENT from
    (blended)          current        current plate
                       plate era      era
                           │               │
                           ▼               ▼
                      NEW GOLD         USED GOLD
```

**In plain English:**

| Condition | CAP book used |
|-----------|---------------|
| **Less than 12 months** to maturity | **Blend** Black Book + Used Gold (12-month Used Gold value) |
| **12+ months** AND car is on the **current** plate era | **New Gold** |
| **12+ months** AND car is on an **older** plate era | **Used Gold** |

### 4c. Account 100001 — which book?

| Check | Value | Result |
|-------|-------|--------|
| MonthstoMaturity | 48 | ≥ 12 ✓ |
| Car plate vs current plate | 24 vs 26 | **Different** |
| **→ Valuation branch** | | **Used Gold** (product 1242) |

---

## 5. Three mini-examples — CAP file selection only

These show **only** how we pick the file. Values are dummy.

### Example A — Used Gold (same as account 100001)

| Input | Value |
|-------|-------|
| Months to maturity | 48 |
| Car plate | 24 |
| Current plate | 26 |
| **Book chosen** | **Used Gold** |

### Example B — New Gold

| Input | Value |
|-------|-------|
| Months to maturity | 24 |
| Car registered | March 2026 → plate **26** |
| Current plate (May 2026) | **26** |
| Plates match? | **Yes** |
| **Book chosen** | **New Gold** (product 1204 for PV) |

### Example C — Black Book blend (short maturity)

| Input | Value |
|-------|-------|
| Months to maturity | **8** |
| **Book chosen** | **Black blend** (not a single file) |

**Blend formula:**

```
ForecastValue = UsedGold(at 12 months) × (months ÷ 12)
              + BlackBook(at 0 months) × (1 − months ÷ 12)

Dummy:
  Used Gold @ 12m = £14,000
  Black Book @ 0m = £13,200
  Months = 8

  ForecastValue = £14,000 × (8÷12) + £13,200 × (4÷12)
                = £14,000 × 0.667 + £13,200 × 0.333
                = £9,333 + £4,396
                = £13,729
```

---

## 6. Step 3 — CAP lookup for account 100001 (Used Gold)

### 6a. Lookup keys

| Key | Dummy value | Source |
|-----|-------------|--------|
| CAPID | 50000 | Extract |
| RegYear | 2024 | Calculated from REGDATE |
| Plate | 24 | Calculated from REGDATE |
| Term | 48 months | 6-month band |
| Mileage | 53,000 | `testtotalallowed` |

### 6b. Read the Used Gold curve

Open **CPRRVU** (PV Used Gold). Find the row for CAPID 50000, plate era 24, term 48, mileage 53,000.

**If exact mileage is not in the table**, interpolate between the nearest mileage bands:

```text
Example: CAP has values at 50,000 and 60,000 miles

  At 50,000 mi → £14,800
  At 60,000 mi → £14,200

  Target 53,000 mi:
    weight = (53,000 − 50,000) ÷ (60,000 − 50,000) = 0.30
    Value  = £14,800 + 0.30 × (£14,200 − £14,800)
           = £14,800 − £180
           = £14,620
```

**If term rounddown ≠ roundup** (e.g. 47 months → 42 and 48), interpolate between the two term values the same way.

### 6c. Result

| Column | Dummy value |
|--------|-------------|
| **ForecastValue** | **£15,000** |

> `ForecastValue` comes from **CAP**, not from TCM. TCM only supplies the balloon for the next step.

---

## 7. Step 4 — P/L calculations (all five formulas)

Using dummy **ForecastValue = £15,000** and **TCM balloon = £12,000**.

### Formula 1 — Forecast96 (auction-adjusted value)

```
Forecast96 = ForecastValue × Auction Performance
           = £15,000 × 0.993
           = £14,895.00
```

### Formula 2 — P/L (equity vs balloon)

```
P/L = Forecast96 − Balloon
    = £14,895.00 − £12,000.00
    = £2,895.00
```

| P/L | Meaning |
|-----|---------|
| **Positive** (+£2,895) | Car worth more than balloon → **equity** |
| **Negative** | Car worth less than balloon → Ford **risk** on handback |

### Formula 3 — AfterCharges

```
AfterCharges = P/L − Auction Costs
             = £2,895.00 − £221.00
             = £2,674.00
```

### Formula 4 — Status (traffic light)

| Rule | This account |
|------|--------------|
| P/L ≥ £0 | → **G** (Green) |
| P/L ≥ −£1,000 (but below £0) | → **A** (Amber) |
| P/L < −£1,000 | → **R** (Red) |

**P/L = +£2,895 → Status = G**

### Formula 5 — Status2 (P/L band)

```
Status2 = floor(P/L ÷ 250) × 250, capped between −£1,000 and +£1,000

  floor(2,895 ÷ 250) = floor(11.58) = 11
  11 × 250 = £2,750
  Cap at +£1,000 → Status2 = £1,000
```

---

## 8. Summary table — account 100001 (dummy)

| Column | Value | Input or calculated? |
|--------|-------|----------------------|
| PROPOSAL | 100001 | Input (extract) |
| CAPID | 50000 | Input (extract) |
| Mnth | 31 May 2026 | Calculated |
| MonthstoMaturity | 48 | Calculated |
| Plate | 24 | Calculated |
| CurrentPlate | 26 | Calculated |
| Valuation branch | Used Gold | Calculated (decision tree) |
| testtotalallowed | 53,000 mi | Calculated |
| **ForecastValue** | **£15,000** | **CAP lookup** |
| **Forecast96** | **£14,895** | Calculated |
| **P/L** | **+£2,895** | Calculated |
| **AfterCharges** | **£2,674** | Calculated |
| **Status** | **G** | Calculated |
| **Status2** | **£1,000** | Calculated (capped) |
| Balloon (TCM) | £12,000 | Input (TCM) |

---

## 9. End-to-end flow (whiteboard)

```text
┌──────────────┐     ┌──────────────┐
│ Alfa Extract │     │  TCM file    │
│ Acct 100001  │     │ Balloon £12k │
│ CAPID 50000  │     │              │
└──────┬───────┘     └──────┬───────┘
       │       JOIN         │
       └─────────┬──────────┘
                 ▼
    ┌────────────────────────────┐
    │ MonthstoMaturity = 48      │
    │ Plate 24 ≠ Current 26      │
    │ Miles at maturity = 53,000 │
    │ → USE USED GOLD (1242)     │
    └─────────────┬──────────────┘
                  ▼
    ┌────────────────────────────┐
    │ CAP lookup CAPID 50000     │
    │ term 48, miles 53,000      │
    │ (+ interpolate if needed)  │
    └─────────────┬──────────────┘
                  ▼
           ForecastValue £15,000
                  │
           × 0.993
                  ▼
           Forecast96 £14,895
                  │
           − £12,000 balloon
                  ▼
              P/L +£2,895  →  Status G
                  │
           − £221 costs
                  ▼
         AfterCharges £2,674
                  ▼
      Row in Analysed Accounts.xlsx
```

---

## 10. Checklist — do not skip these calculations

Use this when explaining or reviewing an account:

| # | Calculation | Done in step |
|---|-------------|--------------|
| 1 | Join extract + TCM on account number | 2 |
| 2 | `Mnth` (benchmark month-end) | 2 |
| 3 | `MonthstoMaturity` | 2 |
| 4 | `Plate` / `RegYear` from REGDATE | 3 prep |
| 5 | `CurrentPlate` from Mnth | 3 prep |
| 6 | **Pick CAP book** (New / Used / Black blend) | 3 |
| 7 | `testtotalallowed` (mileage rounded up to 1,000) | 3 prep |
| 8 | Term rounddown / roundup (6-month bands) | 3 |
| 9 | CAP curve lookup (+ mileage interpolation) | 3 |
| 10 | Term interpolation (if rounddown ≠ roundup) | 3 |
| 11 | Black blend (if months < 12) | 3 |
| 12 | **`ForecastValue`** | 3 |
| 13 | **`Forecast96`** = ForecastValue × 0.993 | 4 |
| 14 | **`P/L`** = Forecast96 − TCM balloon | 4 |
| 15 | **`AfterCharges`** = P/L − 221 | 4 |
| 16 | **`Status`** G / A / R | 4 |
| 17 | **`Status2`** floor to £250 bands, cap ±£1,000 | 4 |

---

## 11. Status examples (dummy P/L values)

| Forecast96 | Balloon | P/L | Status | Why |
|------------|---------|-----|--------|-----|
| £14,895 | £12,000 | +£2,895 | **G** | In equity |
| £12,100 | £12,000 | +£100 | **G** | Just in equity |
| £11,800 | £12,000 | −£200 | **A** | Slightly underwater (above −£1,000) |
| £10,500 | £12,000 | −£1,500 | **R** | Clearly underwater |

---

## 12. How to explain in a meeting (30 seconds)

> “For account 100001 we joined Alfa to TCM. The contract has **48 months** left. The car is on plate era **24** but the current era is **26**, so we use the **Used Gold** CAP book. We look up CAPID 50000 at 48 months and 53,000 miles and get **£15,000**. After the 99.3% auction factor that’s **£14,895**. The balloon is **£12,000**, so we’re **£2,895 in equity — Green**. After £221 selling costs, **£2,674** net.”

---

## 13. Related docs

| Doc | Use when… |
|-----|-----------|
| `residual-forecast-business-guide.md` | Business context |
| `input-files.md` | File paths and CAP product IDs |
| `residual-forecast-overview.md` | Architecture & pipeline flow |
| `example.md` (this file) | One account with dummy numbers |

---

*All account numbers and monetary values in this document are fictional examples for training purposes.*
