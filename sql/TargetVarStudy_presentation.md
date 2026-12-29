# Target variable study — presentation notes

Read this with the SQL open. Line numbers are from the files as they stand now. If a line moves after an edit, search for the column name.

Study query: `sql/TargetVarStudy_Sample_AllApps_select.sql`  
Income query: `sql/income_pred.sql`  
Dashboard project: `powerbi/TargetVarStudy.pbip`

The study table is `ml-cap-rv-uk-i-d-400.targetvar_pbi.TargetVarStudy_Sample_AllApps`. The income table is `ml-cap-rv-uk-i-d-400.targetvar_pbi.income_predictors`. Prod project `ford-79452ee0d901173f33b139b6` is read only.

---

## 1. Where the study table is written

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`  
**Lines:** 1–17

I cannot create tables in prod, so the query writes the dashboard table in `ml-cap-rv-uk-i-d-400.targetvar_pbi`. Line 17 is the `CREATE OR REPLACE`. After any query change, this script has to be run again, then the report refreshed.

---

## 2. Purchased changed to a decimal number

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`  
**Line:** 49

`purchased` is still 1 when `purc_dt` is present and 0 when it is null. The type is now `FLOAT64` instead of a whole number.

```sql
CAST(CASE WHEN f.purc_dt IS NULL THEN 0 ELSE 1 END AS FLOAT64) AS purchased,
```

**Dashboard model:** `powerbi/TargetVarStudy.SemanticModel/definition/tables/Applications.tmdl`  
**Lines:** 110–111, and the Power Query type list on line 1153

The model column `purchased` is `double`, which is Decimal number in Power BI. The measures still count a purchase when `purchased = 1`. That comparison still works.

---

## 3. Offer LTV

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`  
**Lines:** 54–59

`offer_LTV` is original finance amount divided by the offer wholesale amount. It is null unless both amounts are greater than zero.

```sql
CASE
  WHEN t.whsl_nb_am > 0
   AND f.orig_fin_am > 0
  THEN f.orig_fin_am / t.whsl_nb_am
  ELSE NULL
END AS offer_LTV,
```

This sits on `LatestOffering`, so it comes through to the final result with `offer.*`.

---

## 4. CPO indicator

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`  
**Line:** 62

The latest offer term contributes `t.cpo_in` from `ford-79452ee0d901173f33b139b6.zedph1rv.zedv221_offering_term`. It is on `LatestOffering`, so the final select picks it up with the offer columns.

---

## 5. Branch name

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`  
**Lines:** 118–142

`porigbr` is still the decision branch code. `branch_nm` is the name used on the dashboard. Region is not on the table.

| Line | Code | Name |
| --- | --- | --- |
| 120 | `DD` | Dallas |
| 121 | `DR` | Houston |
| 122 | `EK` | Kansas City |
| 123 | `CE` | Memphis |
| 124 | `CF` | Atlanta |
| 125 | `CH` | Charlotte |
| 126 | `CC` | Orlando |
| 127 | `JT` | Washington DC |
| 128 | `JK` | Boston |
| 129 | `JQ` | New York |
| 130 | `BA` | Philadelphia |
| 131 | `BP` | Pittsburgh |
| 132 | `AC` | Chicago |
| 133 | `AE` | Detroit |
| 134 | `AD` | Cincinnati |
| 135 | `EA` | Twin Cities |
| 136 | `EQ` | Denver |
| 137 | `NA` | Los Angeles |
| 138 | `FP` | Phoenix |
| 139 | `FK` | San Francisco |
| 140 | `FS` | Seattle |
| 141 | anything else | the branch code itself |

`2A`, `2B`, and `2L` were given only a Canada region. Region is ignored for now, so those codes stay as the code in `branch_nm`.

**Model:** `Applications.tmdl` lines 69–73 add the `branch_nm` column.

---

## 6. Canada added with USA

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`

| Line | What changed |
| --- | --- |
| 240 | Latest decision keeps `cntry_cd` of `USA` or `CAN`. |
| 289 | Score attributes keep the same two countries. |
| 539 | The final offer-decision filter keeps the same two countries. |

If only line 240 had changed, Canada applications would still be dropped at line 539, or they would lose score fields at line 289.

---

## 7. Vehicle model

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`

The booked vehicle is read once from `ford-79452ee0d901173f33b139b6.zedph1rv.zedv017_pre_vehicle`, keyed on `cust_acct_nb`.

| Lines | What is there |
| --- | --- |
| 349–351 | Raw columns `FCVEH_MDL_CD`, `FCVEH_MDL_ABBR_DS`, `FCVEH_MAKE_ABBR_DS`. |
| 352–361 | `vehicle_model`, grouped from `FCVEH_MDL_ABBR_DS`. |
| 404–416 | The vehicle subquery and the join on `cust_acct_nb`. |

`FCVEH_MDL_ABBR_DS` is the vehicle model. The groups are:

| Lines | Raw abbreviation | `vehicle_model` |
| --- | --- | --- |
| 353 | `FUSION`, `FOCUS` | `Fusion/Focus` |
| 354 | `MAVRCK`, `MAVERC`, `MAVERI` | `MAVERICK` |
| 355 | `MUSTAN`, `MUSTG` | `MUSTANG` |
| 356 | `NAUT`, `NAUTIL` | `NAUTILUS` |
| 357 | `NAVIGA`, `NAVIG` | `NAVIGATOR` |
| 358 | `RANGR`, `RANGER` | `RANGER` |
| 359 | `T150`, `T250`, `T350`, `T350HD`, `TRAN C` | `Txxx/TRAN C` |
| 360 | any other value | the raw abbreviation |

Applications that were not purchased have no booked vehicle, so these columns are null for them.

**Model:** `Applications.tmdl` lines 751–755 add `vehicle_model`.

---

## 8. Collections dates, no longer null

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`  
**Lines:** 432–445, join at 573–574, month counts at 555–557 and 560–562

`firstdqs` reads `ford-f37698d86dd9a2ef9fd3aaee.zgrpu3rv.zgrv500_coll_scoring_base_na`. It keeps `akey` starting with `48063` and contract date inside the study window, one row per `edw_acct_nb`.

The table now carries `contract_date`, `first31dq_date`, `first61dq_date`, `first91dq_date`, the three month counts, `MonthsToRepo`, `effective_term`, and `MonthsToPayoff`. These were null while the old `rahul_test` table was unavailable.

---

## 9. GAP premium

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`  
**Lines:** 447–496, final column at 563, join at 579

`prem_gap` comes from charge codes 73 and 74.

- Lines 447–466: `gap_293` from `zedv293_acct_charge_addon`.
- Lines 468–487: `gap_209` from `zedv209_loan_charge`.
- Lines 489–496: if the addon premium is not zero, use it. Otherwise use the loan-charge premium.

The join is on `cust_acct_nb`. Unpurchased applications have no customer account on this row, so `prem_gap` is null for them.

---

## 10. Approved changed to a decimal number

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`  
**Lines:** 529–532

`approved` is still 1 when the credit decision is Approve or the application was purchased, otherwise 0. The type is now `FLOAT64`.

**Model:** `Applications.tmdl` lines 423–424, and the Power Query type list on line 1153. The model column is `double`.

Approval Rate on the dashboard does not use this flag. It uses `credit_decision = "Approve"`.

---

## 11. Final select

**File:** `sql/TargetVarStudy_Sample_AllApps_select.sql`  
**Lines:** 548–580

`od.*` already includes `purchased`, `offer_LTV`, `cpo_in`, `branch_nm`, and `approved`. `purch.*` includes the vehicle model columns. Line 563 adds `prem_gap`.

---

## 12. Dashboard changes

These are in the local Power BI project. The formatted file on the other machine does not pick them up until the same filter changes are made there.

### Branch filter uses the name

| Page | File | Lines |
| --- | --- | --- |
| Vintage Rates | `powerbi/TargetVarStudy.Report/definition/pages/4f9a1c2e7b6d8a0135f2/visuals/a1000000000000000038/visual.json` | 26 and 29 |
| Rates by Segment | `.../pages/8c3e5a7d1b9f2046e6a8/visuals/b2000000000000000038/visual.json` | 26 and 29 |
| Early DQ | `.../pages/c3d4e5f6a7b890123456/visuals/c3000000000000000038/visual.json` | 26 and 29 |

The slicer field is `Applications.branch_nm`. The header still says Branch.

### Sample removed, Vehicle Model added

The Sample slicer was changed to Vehicle Model, so the filter rail keeps the same place.

| Page | File | Lines |
| --- | --- | --- |
| Vintage Rates | `.../pages/4f9a1c2e7b6d8a0135f2/visuals/a1000000000000000039/visual.json` | 26–32 |
| Rates by Segment | `.../pages/8c3e5a7d1b9f2046e6a8/visuals/b2000000000000000039/visual.json` | 26–32 |
| Early DQ | `.../pages/c3d4e5f6a7b890123456/visuals/c3000000000000000039/visual.json` | 26–32 |

Line 26 is `vehicle_model`. Line 32 is the display name `Vehicle Model`.

`vehicle_model` and `branch_nm` stay blank on the report until the study table is rebuilt and the report is refreshed.

---

## 13. Income table — what I did, and how it can fit the dashboard

This is the part I would say out loud.

I built the income table in the same dataset as the study, because I cannot write to prod. The script is `sql/income_pred.sql`. It used to create two staging tables and then a final table. I combined those steps into one query. Line 11 writes `ml-cap-rv-uk-i-d-400.targetvar_pbi.income_predictors`. `income_pred1` and `income_pred2` are now CTEs. They are not saved as tables.

### What the query does

**Lines 12–46, applicant and decision.**  
I read current USA applicant rows from `zedv222_applicant` and join the current decision on applicant number. I keep offers from 1 January 2019, income period monthly, weekly, or yearly, and age present. Line 19 marks income verified when verified monthly income is greater than zero. Lines 20–25 turn stated gross income into a monthly amount: monthly stays as is, yearly is divided by 12, weekly is multiplied by 52 and divided by 12. That monthly stated amount is `income_target`.

**Lines 48–127, bureau and score.**  
I read current USA, non-commercial score rows and join the two score tables on offer number. This half adds FICO bands, tier, payment-to-income bands, and LTV bands.

**Lines 129–168, the table I would use.**  
I join the applicant half to the score half on offer number and keep stated monthly income from 1,000 through 55,000.

The fields for the dashboard are:

| Line | Field | Meaning in this query |
| --- | --- | --- |
| 139 | `verified_ind` | 1 when verified monthly income is greater than zero. |
| 140 | `income_amtoverstated` | Stated monthly income minus verified monthly income. |
| 141–144 | `income_pctoverstated` | Stated divided by verified, minus 1. Positive means overstated. Negative means understated. Null when verified income is missing or zero. |
| 145–149 | `overstated_25pct` | 1 when stated income is more than 25 percent above verified income. |
| 150–154 | `overstated_50pct` | 1 when stated income is more than 50 percent above verified income. |

There is no 5 percent flag on this table.

### How I would put it on the dashboard

I have not joined this table into AllApps. I would add `income_predictors` to the same Power BI model and relate it to the study table on `edw_offr_nb`.

The page I want is two rates.

First, what share of the application population has verified income. That is applications with `verified_ind = 1`, divided by AllApps applications. The denominator has to be the study population. If I divide only inside the income table, I am measuring the income sample, not all applications.

Second, of the applications with verified income, what share is overstated and what share is understated. Overstated is `income_pctoverstated` greater than zero. Understated is `income_pctoverstated` less than zero. Both rates use verified applications as the denominator, because the percent is blank when income was not verified.

### What I would say before anyone uses the rate

The income table is not the same population as AllApps.

- AllApps is 1 January 2021 through 31 October 2026, USA and Canada.
- The income table starts 1 January 2019, USA only.
- The income table also requires income period monthly, weekly, or yearly, age present, stated monthly income from 1,000 through 55,000, a matching score row, and non-commercial use.

An AllApps application that fails those rules is missing from the income table. Missing is not the same as unverified. If I count a missing match as unverified, the verified rate is too low.

AllApps is one row per offer and keeps the primary applicant. The income query joins applicant to decision on applicant number only, and the final join is offer to offer, so one offer can have more than one income row. Before the dashboard relationship, I need one income row per offer. Otherwise application counts and the vintage rates go up.

I would leave employer name off the report.

The income page is not on the dashboard yet. The study filters, including branch name and vehicle model, will apply to that page only after the relationship is on offer number and the income side is one row per offer.
