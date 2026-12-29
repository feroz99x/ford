# TargetVarStudy_Sample_AllApps — what each CTE does

Source query: `sql/TargetVarStudy_Sample_AllApps.sql`  
Column-level map: `sql/TargetVarStudy_Sample_AllApps_source_to_target.md`

This note is the engineering read of the query. It states what the SQL does. It does not invent a Ford data dictionary. Where a column name only *suggests* a meaning, that is marked as a question for the model owner or the EDW steward.

The script is one BigQuery statement:

1. `DROP TABLE IF EXISTS` the target.
2. `CREATE TABLE ... AS` with the CTE chain below.
3. A final `SELECT` that left-joins performance onto the offer spine and writes `ford-b116c2d6cd9b4cadec4482b8.kshiel10_test.TargetVarStudy_Sample_AllApps`.

Every run replaces the table. `SAMPLE` and `SAMPLE_POP0` call `RAND()`, so two runs on the same source data do not produce the same rows.

## What the table is for

The name says this is a **target-variable study sample of all applications**. The shape matches that:

- One intended row per application (`edw_offr_nb`).
- Application-time attributes (offer, decision, bureau score, score-engine inputs).
- Outcome attributes joined later (booked account, delinquency, charge-off, repo, payoff).
- A sample flag that splits history into DEV, HLD, OOT, and TNTR.

In credit-model samples those four labels usually mean development, holdout, out-of-time, and too-new-to-rate. Confirm that with the person who wrote the cutoffs. The SQL only assigns the strings. It does not document them.

## Grain, in one paragraph

`offer_decision` is the spine. It keeps an offer only when three things exist for the same `edw_offr_nb`: a current offering that survived the offer filters, a current USA decision that survived the decision filters, and at least one current applicant row so the co-buyer flag can be built. Score inputs, the booked loan, subsidy, delinquency, financial history, and loan disposition are left joins. A declined application stays on the table with those columns null.

That grain holds only while `PurchasedAccounts` returns one row per offer. The CTE numbers the newest purchase (`p_rn`) and never filters to `p_rn = 1`. Two booked loans on one offer become two output rows, and every offer column is repeated.

## How the CTEs depend on each other

```
params
  ├── LatestOffering
  ├── LatestDecision
  ├── cbatts
  ├── firstdqs
  └── (date constant also hardcoded inside finhist)

LatestOffering ──┐
LatestDecision ──┼── offer_decision
CoBuyerIndicator ┘
                      │
                      ├── left join cbatts            on edw_offr_nb
                      ├── left join PurchasedAccounts on edw_offr_nb
                      │         ├── left join auto loan / retail / vehicle
                      │         ├── left join SubvenedData   on edw_acct_nb
                      │         ├── left join firstdqs       on edw_acct_nb
                      │         ├── left join finhist        on edw_acct_nb
                      │         └── left join dispos         on edw_acct_nb
                      └── final month-count columns
```

Inner joins decide who is in the population. Left joins add facts and must tolerate a miss.

---

## 1. `params`

**Job.** One-row date window used by the other CTEs.

| Column | Value |
| --- | --- |
| start_date | 2021-01-01 |
| end_date | 2026-10-31 |

**What it does.** Nothing is filtered inside this CTE. Later CTEs `CROSS JOIN` it and compare their own dates to these two columns.

**What it does not control.** `finhist` ignores `params` and uses a hardcoded `eff_dt >= '2021-01-01'` with no end date. `SAMPLE` / `SAMPLE_POP0` use their own hardcoded cut dates (2024-07-01, 2025-05-01, 2025-11-01). Changing `params` moves the population window and does not move the sample bands or the financial-history start.

---

## 2. `LatestOffering`

**Job.** The application header: who asked, for what vehicle and product, and whether a purchase date was later stamped on the offer.

**Sources.**

- `zedph1rv.zedv220_offering` (`f`) — offer header.
- `zedph1rv.zedv221_offering_term` (`t`) — term row (VIN, APR, payment, product, wholesale).

**Grain in.** Many versions per `edw_offr_nb` (sequence numbers, and on the term table also `offr_term_sqnc_nb`).  
**Grain out.** One row per `edw_offr_nb`, and only if the winning header and the winning term share the same offer date, offer sequence, and branch.

### Filters on the header, applied before the row number

A header version is eligible when all of these are true:

- `expir_dt` is null (current SCD2 version; expired history is ignored).
- `co_bus_cd < 3`.
- `del_cd`, after trim and upper, is not `Y`.
- `rewrt_trnsf_cd`, after trim and upper, is not `F`.

The date window, the IB branch, and source codes 3 / 261 / 264 are **not** applied before the row number.

### Which header wins

```sql
ROW_NUMBER() OVER (PARTITION BY edw_offr_nb ORDER BY offr_sqnc_nb DESC) = 1
```

Highest `offr_sqnc_nb` wins. There is no tie-break. Two rows with the same sequence make `f_rn = 1` unstable.

### Which term wins, and how it is joined

```sql
ROW_NUMBER() OVER (
  PARTITION BY edw_offr_nb
  ORDER BY offr_sqnc_nb DESC, offr_term_sqnc_nb DESC
) = 1
```

The term winner is the latest term **on the offer as a whole**, not "the latest term on the winning header." The join then requires:

- same `edw_offr_nb`
- same `offr_dt`
- same `offr_sqnc_nb`
- same `orig_branch_cd`
- `t_rn = 1`

If the globally latest term sits on an older sequence than the winning header, the keys do not match and the **whole offer is dropped**. An offer with no current term row is dropped the same way. This CTE is an inner join.

### Filters applied after the winner is chosen

The surviving header must also have:

- `orig_branch_cd <> 'IB'`
- `offr_src_cd` not in (3, 261, 264)
- `offr_dt` inside `params`

Because the date and branch filters run **after** "keep the latest sequence," an offer whose newest sequence is outside the window, or is branch IB, or is source 3/261/264, disappears even when an older sequence would have qualified. The study keeps the latest version or nothing. It does not fall back to the latest in-window version.

### Columns this CTE creates

| Output | Rule |
| --- | --- |
| `VINTAGE_OFFER` | Offer date as `YYYYMM`. |
| `SAMPLE` | `>= 2025-05-01` → TNTR. `>= 2024-07-01` → OOT. Older → `RAND() < 0.75` → DEV, else HLD. |
| `SAMPLE_POP0` | `>= 2025-11-01` → TNTR. `>= 2025-05-01` → OOT. Older → a **second, independent** `RAND()` with the same 75/25 DEV/HLD split. |
| `purchased` | 0 when `purc_dt` is null, else 1. |
| `VINTAGE_PURCHASE` | Purchase date as `YYYYMM`. Null purchase date stays null. |
| `offer_fin_am` | `orig_fin_am`, renamed. |
| `offer_vin` | `TRIM(vin_serial_nb)`. |
| `offer_product_type` | `prod_cd` 1 Retail, 2 Lease, 5 TRAC, else Other. |
| `offer_source_category` | Internet when `OFFR_SRC_CD` is 191–220 or in (256, 257, 259, 262, 265, 266). Else Non-Internet. |

`OFFR_SRC_CD` in that last CASE is unqualified. If both the header and the term have that column, BigQuery rejects the query as ambiguous. If only one table has it, that table is used.

The rest of the CTE's columns are copied or renamed. See the mapping file for the full list.

---

## 3. `LatestDecision`

**Job.** The credit decision that will be paired to the offer, plus attributes of the primary applicant.

**Sources.**

- `zedph1rv.zedv224_decision` (`d`).
- `zedph1rv.zedv222_applcnt` (`a`), restricted to primary applicants.

**Grain out.** One row per `edw_offr_nb`, and only when the winning decision's date, sequence, and branch also match the winning primary-applicant version.

### Which decision wins

Eligible decision versions:

- `expir_dt` is null
- `co_bus_cd < 3`
- `del_cd` is not `Y`
- `decis_cd` is not `P` (Pending is removed here, so the later `credit_decision = 'Pending'` branch is unreachable)
- `offr_dt` is inside `params`

Then:

```sql
ROW_NUMBER() OVER (
  PARTITION BY edw_offr_nb
  ORDER BY offr_sqnc_nb DESC, decis_sqnc_nb DESC
) = 1
```

This is **not** the same rule as the offering. The offering picks the latest sequence across all dates, then throws the offer away if that row is outside the window. The decision picks the latest sequence **inside** the window, among non-pending rows.

After the winner is chosen, the outer `WHERE` repeats the date filter and also requires `orig_branch_cd <> 'IB'` and `cntry_cd = 'USA'`. The country test is on the applicant, not the decision.

### Which applicant is attached

Eligible applicants:

- `expir_dt` is null
- `applcnt_cd = 'PR'` after trim and upper (primary only)

Winner: highest `offr_sqnc_nb` per offer. No date filter on the applicant. The join then demands that this winning applicant row share the decision's `edw_offr_nb`, `offr_dt`, `offr_sqnc_nb`, and `orig_branch_cd`.

Practical effect: the latest primary-applicant version must line up with the latest in-window decision. If the applicant's highest sequence is 6 and the latest in-window decision is sequence 4, the keys miss and the offer never reaches `offer_decision`.

### Derived fields worth knowing exactly

**`credit_decision`.** `A` Approve, `C` Condition, `R` Reject, `P` Pending, anything else null. Pending is already filtered out.

**`decis_newused_ind`.** Code `N` becomes New. Every other value, including null, becomes Used.

**`decis_vehage`.** `EXTRACT(YEAR FROM offr_dt) - veh_mdl_yr`, then clipped to the closed range 0 through 12. A model year after the offer year becomes 0. An age above 12 becomes 12. A null model year stays null.

**`decis_vagegrp`.** On that clipped age: null → the string `NULL`, `<=1` → `0-1 yr`, `<=3` → `2-3 yr`, `<=6` → `4-6 yr`, `<=9` → `7-9 yr`, else `10+ yr`. Because of the clip, "else" means 10, 11, or 12.

**`fico`.** Raw `cb_score_nb`, including values under 300 and nulls.

**`ficosegment`.** Null or `< 300` → `No Hit`. Then `< 620` → `300-619`, `< 660` → `620-659`, `< 720` → `660-719`, else `720+`. A score of exactly 300 lands in `300-619`. A score of exactly 720 lands in `720+`.

**`FICOscore`.** `cb_score_nb` when it is `>= 300`, else null. A null score fails `>= 300` and becomes null.

**`NoHit`.** 1 when `cb_score_nb < 300`, else 0. A null score does **not** satisfy `< 300`, so `NoHit` is 0 while `ficosegment` is `No Hit`. Those two columns disagree on missing scores.

**`decis_termgrp`.** Snaps `cntrct_mo_term_nb` onto a standard term:

| Months on the decision | Group |
| --- | --- |
| `<= 25` | 24 |
| `<= 37` | 36 |
| `<= 49` | 48 |
| `<= 61` | 60 |
| `<= 67` | 66 |
| `<= 73` | 72 |
| `<= 76` | 75 |
| `<= 87` | 84 |
| anything else, including null | 96 |

A null term fails every `<=` test and falls through to 96. A term of 0, or a negative term, becomes 24.

**`cons_cmrcl_ind`.** Applicant type 1 → Consumer. Types 2, 3, 4, 5 → Commercial. Any other code, including null → `N/A`.

**`applicant_age`.** `applcnt_age_nb` kept when it is from 18 through 99 inclusive. Under 18 or over 99 becomes null. A null age stays null, because the comparisons are unknown and the `ELSE` returns the original value.

**Names that point at the applicant while saying "offer".** `offer_pop` is `a.pop_applcnt_pc`. `offer_tier` is `a.rsvp_level_nb`. `decis_pop` and `decis_tier` are the same two fields from the decision row. The query stores both and does not reconcile them.

---

## 4. `CoBuyerIndicator`

**Job.** One flag per offer: did any current applicant row carry a co-buyer code?

**Source.** `zedv222_applcnt`, all roles, not only `PR`.

**Filter.** `expir_dt` is null. No country filter, no date filter, no branch filter, no delete-flag filter.

**Logic.**

```sql
MAX(CASE WHEN applcnt_cd = 'CO' THEN 1 ELSE 0 END) = 1 → 'Joint'
else → 'Individual'
```

Grouped by `edw_offr_nb` only.

**Consequence.** Joint is "a co-buyer exists on some current version of this offer," not "the winning decision sequence was a joint application." A co-buyer on an old sequence still flips the flag if that row has not expired. An offer whose only current rows are primary applicants is Individual.

This CTE is later inner-joined. An offer with no current applicant rows at all would be dropped. `LatestDecision` already required a current `PR` row, so this inner join should not remove offers that survived `LatestDecision`, unless that `PR` row is invisible to this scan for a reason the two filters do not share. There is no `del_cd` test here. There is one on the decision, not on the applicant.

---

## 5. `cbatts`

**Job.** Attach the score-engine inputs used at origination: bureau scores, income, payment, advance, vehicle age, and three log features.

**Sources.**

- `zgrp03rv.zgrv455_orignt_scr_input1` (`atts1`) — the measures.
- `zgrp03rv.zgrv456_orignt_scr_input2` (`atts2`) — `log_pmt_to_inc_tatt_pc`, `log_net_advnc_tatt_pc`, `log_advnc_pc`.

**Join.** Inner join on `edw_offr_nb` only. An input1 row with no input2 row is dropped. Input2 is not filtered by date, country, sequence, or effective date. Any historical input2 row for that offer can attach.

**Filters, on input1 only.**

- `eff_dt` inside `params`
- `cntry_cd = 'USA'`

**Which row wins.**

```sql
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY edw_offr_nb
  ORDER BY
    IF(score_crtr_sqnc_nb = 0, 9999, score_crtr_sqnc_nb) DESC,
    quot_sqnc_nb ASC,
    eff_dt DESC
) = 1
```

Read the sort as a priority list:

1. Highest `score_crtr_sqnc_nb`, except **0 is rewritten to 9999** so a zero sequence beats every normal sequence.
2. Among those, the **lowest** `quot_sqnc_nb`.
3. Among those, the latest `eff_dt`.

The `ORDER BY` at the bottom of the CTE only sorts the CTE result. It does not change which row wins.

**Fan-out before the qualify.** Because input2 is joined only on offer number, one input1 row can multiply by the number of input2 rows. The window orders by input1 columns only, so two input2 rows on the winning input1 row are a tie. BigQuery keeps one of them. The log columns can change between runs when that tie exists.

**`vagegrp`.** Same labels as `decis_vagegrp`, applied to `veh_age_nb` after clipping that number to 0–12. This age comes from the score input. `decis_vehage` is computed from model year on the decision. They can disagree.

The final query left-joins this CTE. An offer with no qualifying score row stays in the study with these columns null.

---

## 6. `PurchasedAccounts`

**Job.** If the offer was booked, bring back the loan, its contractual term and APR, the retail advance, and the vehicle new/used flag.

**Grain intended.** One loan per offer, the one with the latest `purc_dt`.  
**Grain actually produced.** Every current loan row that passes the filters. `p_rn` is computed and never referenced again.

### Loan rows that qualify (`zedv227_pre_auto_loan`)

- `acct_stat_cd >= 9`
- `expir_dt` is null
- `co_bus_cd < 3`
- `del_cd` is not `Y`
- `rewrt_trnsf_cd` is not `F`

No filter on `purc_dt`. A loan purchased outside 2021–2026 still attaches when the offer itself is in the study. There is also no requirement that `p.purc_dt` equal `LatestOffering.purc_dt`. The offer can say "purchased" from the offering stamp while this CTE still fails to match, or the reverse: this CTE can match a loan while you compare its attributes to a different purchase date on the offer.

### Three left joins, each "current row," each weakly ordered

| Alias | Table | Key | Columns taken | Winner rule |
| --- | --- | --- | --- | --- |
| `al` | `zedph1rd.zedt214_auto_loan` | `edw_acct_nb` | `orig_mo_term_nb`, `cntrct_apr_pc` | `expir_dt` is null, then `ORDER BY expir_dt DESC NULLS FIRST`, keep rn 1 |
| `rt` | `zedv228_pre_retail_acct` | `cust_acct_nb` | `advnc_pc` as `disc_advpct`, `orig_fin_am` as `disc_amtfin` | same pattern, plus `co_bus_cd < 3` |
| `v` | `zedv017_pre_vehicle` | `cust_acct_nb` | `new_used_cd` | same pattern |

All three winner rules filter to `expir_dt IS NULL` and then sort by `expir_dt`. Every surviving row has the same expiration value (null), so the sort does not choose among them. When two current rows share the key, the one that is kept is arbitrary.

`rt` and `v` match on **customer account number**, not `edw_acct_nb`. Two loans that share `cust_acct_nb` receive the same retail and vehicle attributes. A customer account with two current vehicle rows supplies an arbitrary `new_used_cd`.

### Derived fields that lie when the left join misses

These expressions run in the SELECT, so a missed left join still produces a label:

- `newused_ind`: `N` → New, **else Used**. A missing vehicle (`new_used_cd` null) becomes Used.
- `termgrp`: the same snap as `decis_termgrp`. A missing `orig_mo_term_nb` becomes **96**.
- `product_type`: from the loan's own `prod_cd`, which is always present when the loan row exists. 1 Retail, 2 Lease, 5 TRAC, else Other.
- `cancel_ind`: Yes when `acct_stat_cd = 24`, otherwise No.

`product_type` describes the booked product. `offer_product_type` describes the offered product. They are different columns from different tables.

This whole CTE is left-joined in the final query on `edw_offr_nb`. No match means the application was not booked under these rules (or the loan failed a filter). Those output columns are null. The bogus `Used` and `96` labels appear only when a loan row matched and the vehicle or auto-loan lookup did not.

---

## 7. `SubvenedData`

**Job.** One subsidy flag per booked account.

**Source.** `zedv268_pre_acct_subvntn`. Filter: `expir_dt` is null. Grouped by `edw_acct_nb`.

**Rule.** For each subsidy row, status `Y` or `R` (trim, upper) becomes the string `Yes`. Every other status becomes `No`. `MAX` of those strings is the flag.

`Yes` sorts after `No`, so one `Y` or `R` row is enough to make the account `Yes`. An account whose current rows are all other statuses is `No`. An account with no current subsidy row is absent from this CTE. The final left join then leaves `subvened_flag` null. Null and `No` mean different things: "no subsidy record" versus "records exist and none are Y or R."

The spelling in the SQL is `Subvened` / `subvened_flag`. The business word is subvention (a manufacturer-supported rate or residual). Confirm which statuses count before treating `R` as subsidized. `R` is included by the code. The code does not say what `R` means.

---

## 8. `firstdqs`

**Job.** Per account, the contract date used as time zero, and the first time the account reached 31, 61, and 91 days past due.

**Source.** `ford-b116c2d6cd9b4cadec4482b8.rahul_test.zgrv500_coll_scoring_base_na`. This is a different project from the EDW views, and a `*_test` dataset. Treat it as a built extract, not as a system of record, until someone shows you the job that loads it.

**Filters.**

- `substr(akey, 1, 5) = '48063'`
- `cntrct_dt` inside `params`

There is no filter on `bus_cycl_dt`. Once a contract date is in the window, every cycle row for that account in this extract can contribute a delinquency date, including cycles after 2026-10-31, if those cycles are in the table.

**Aggregates, by `edw_acct_nb`.**

| Output | Rule |
| --- | --- |
| `contract_date` | `MAX(cntrct_dt)` |
| `first31dq_date` | `MIN(bus_cycl_dt)` where `pastdue_grp_nb >= 31` |
| `first61dq_date` | same for `>= 61` |
| `first91dq_date` | same for `>= 91` |

`>= 61` also satisfies `>= 31`. The first-31 date is therefore on or before the first-61 date when both exist, provided `bus_cycl_dt` increases as the account gets worse. A data error can break that.

`MAX(cntrct_dt)` is dangerous if `edw_acct_nb` ever has more than one contract date in this extract. Time zero becomes the later contract, and the delinquency dates might belong to an earlier one.

An account that never reaches a bucket keeps that `first*dq_date` null. That null later means "not observed," which mixes "never went delinquent" with "not enough months have passed" and "the collections extract has no row." The sample flag is the query's attempt to separate the too-new population. The null itself does not.

---

## 9. `finhist`

**Job.** Collapse the financial-history ledger to one row per account: first charge-off, charge-off dollars, first zero-balance date, smallest positive principal, and the high-water marks of payment totals.

**Source.** `zedv244_financial_history`.  
**Filter.** `eff_dt >= '2021-01-01'`. No end date. No `expir_dt` test. No delete flag. No company-code test. The start date is a literal, not `params.start_date`.

**Aggregates, by `edw_acct_nb`.**

| Output | Rule | Read it as |
| --- | --- | --- |
| `chgoff_date` | `MIN(eff_dt)` where `chg_off_mtd_am > 0` | First month a positive charge-off amount was posted |
| `sum_chgoff_mtd` | `SUM` of `chg_off_mtd_am` where that amount is `> 0`, else 0 | Sum of positive monthly charge-off amounts. Negative amounts are excluded, not netted |
| `inact_date` | `MIN(eff_dt)` where `prncp_os_am = 0` | First history row with principal exactly zero |
| `min_nonzero_balance` | `MIN(prncp_os_am)` where `prncp_os_am > 0` | Smallest positive principal in the kept history |
| `payments_made_amt` | `MAX(tot_pmt_made_am)` | High-water mark of that column |
| `payments_made_count` | `MAX(tot_pmt_made_ct)` | High-water mark of that column |
| `int_pmnts_made_amt` | `MAX(fcint_rcve_tot_am)` | High-water mark of interest received |

The comment above `min_nonzero_balance` says the plan is to use it as EAD (exposure at default), and that for non-defaults it is the balance paid off on the last payment. The SQL itself only computes the minimum positive principal since 2021-01-01. Those are the same number only under a strong assumption: after default, principal never prints a smaller positive residual, and before payoff the smallest positive principal is the last payment's balance. Ask the author before using this column as EAD. A post-charge-off residual of a few dollars would become the "exposure."

`inact_date` is the first zero, not "the account is still closed." A later row can show principal again. The CTE does not check that.

`MAX` of `tot_pmt_made_am` is the lifetime payments only if that source column is a running total that never resets and never decreases. If it is a monthly amount, this output is the largest single month.

---

## 10. `dispos`

**Job.** The current disposition snapshot: payoff, termination, close, repo, bankruptcy, and the loss amounts stored on that snapshot.

**Source.** `zedv243_loan_charac`.  
**Filter.** `EXPIR_DT IS NULL`.  
**Winner.**

```sql
QUALIFY ROW_NUMBER() OVER (PARTITION BY edw_acct_nb ORDER BY eff_dt DESC) = 1
```

Latest effective date among current rows. No tie-break if two current rows share `eff_dt`.

**Columns.** Copied, except `PYOFF_DT` is renamed to `payoff_date`. Nothing is recoded. `repo_dt`, `bnkrp_dt`, `pyoff_am`, `cr_loss_am`, `repo_prncp_bal_am`, `repo_auct_am`, `est_loss_am`, and the status codes are whatever sits on that latest current row. If a repo was later reversed and the latest row clears `repo_dt`, this CTE shows no repo.

No date window. A disposition dated before the study, or after `params.end_date`, is still attached.

---

## 11. `offer_decision`

**Job.** Build the population spine and the `approved` flag.

**Joins.** All inner:

- `LatestOffering`
- `LatestDecision` on `edw_offr_nb` only
- `CoBuyerIndicator` on `edw_offr_nb` only

**Extra filter.** `decis.cntry_cd = 'USA'`, which `LatestDecision` already required.

The offering and the decision are **not** required to share `offr_sqnc_nb`, `offr_dt`, or `orig_branch_cd`. Each CTE already picked its own winner. The spine can show offering sequence 5 next to decision sequence 3 when sequence 5's decision was pending, out of window, or failed the applicant-key match and an older decision won instead.

**`approved`.**

```sql
credit_decision = 'Approve' OR purchased = 1 → 1
else → 0
```

So:

| Decision | purchased | approved |
| --- | --- | --- |
| Approve | 0 or 1 | 1 |
| Condition | 1 | 1 |
| Condition | 0 | 0 |
| Reject | 1 | 1 |
| Reject | 0 | 0 |
| null decision label | 1 | 1 |
| null decision label | 0 | 0 |

`purchased` comes from the offering's `purc_dt`, not from a successful `PurchasedAccounts` match. An offer can be `approved = 1` and `purchased = 1` and still have a null `edw_acct_nb`.

**The qualify.**

```sql
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY edw_offr_nb
  ORDER BY purchased, decis_cd
) = 1
```

`LatestOffering`, `LatestDecision`, and `CoBuyerIndicator` are each already one row per offer if their own dedupe worked. This window then does nothing. If a duplicate leaks through, `ORDER BY purchased, decis_cd` is ascending, so it keeps the **lower** `purchased` value first (0 before 1) and then the alphabetically earlier decision code (`A` before `C` before `R`). The comment in the SQL says a unique tie-break still needs to be added. There is no third sort key.

---

## 12. Final SELECT

This is not a named CTE. It is the statement that materializes the table.

```text
offer_decision                         inner spine
  left join cbatts            on edw_offr_nb
  left join PurchasedAccounts on edw_offr_nb
  left join SubvenedData      on edw_acct_nb
  left join firstdqs          on edw_acct_nb
  left join finhist           on edw_acct_nb
  left join dispos            on edw_acct_nb
```

`od.*` keeps every spine column, including `edw_offr_nb`. Each later `.* EXCEPT (key)` adds that CTE's columns and drops the join key so it is not selected twice.

**Month counts, computed only in this SELECT.** `DATE_DIFF(end, start, MONTH)` counts calendar month boundaries, not 30-day periods. An event in the same calendar month as `contract_date` is 0. An event on the 31st looking back to the 1st of the next month can be 1. A null date on either side makes the result null.

| Output | End date | Start date |
| --- | --- | --- |
| `months_to_first31dq` | `first31dq_date` | `contract_date` |
| `months_to_first61dq` | `first61dq_date` | `contract_date` |
| `months_to_first91dq` | `first91dq_date` | `contract_date` |
| `MonthsToRepo` | `repo_dt` | `contract_date` |
| `effective_term` | `cntrct_close_dt` | `contract_date` |
| `MonthsToPayoff` | `payoff_date` | `contract_date` |

Time zero is `firstdqs.contract_date`, not `purc_dt` and not the contractual term start on `zedt214`. If the collections extract has no row for the account, every one of these month counts is null even when `dispos` has a repo date or a payoff date. The repo and payoff dates themselves still appear, because `dispos` is joined on its own.

`effective_term` is "months from the collections contract date to the close date on the latest disposition row." It is not `orig_mo_term_nb` and it is not `decis_term`. An open account has a null close date and a null `effective_term`.

`ORDER BY od.edw_offr_nb` sorts the written table. It does not dedupe.

---

## Population: who survives

An application is in the target only when every inner-join condition holds.

| Gate | CTE | Failure drops the offer |
| --- | --- | --- |
| Current, not deleted, not rewrite `F`, company code under 3 | LatestOffering header | Yes |
| Latest sequence, then that row is in-window, not IB, source not in (3, 261, 264) | LatestOffering | Yes |
| A current term row whose keys equal that winning header | LatestOffering | Yes |
| A current, non-pending, in-window, non-IB decision | LatestDecision | Yes |
| A current primary applicant on those same decision keys, country USA | LatestDecision | Yes |
| At least one current applicant row so the co-buyer aggregate exists | CoBuyerIndicator | Yes, in principle |
| Score input, booked loan, subsidy, DQ, history, disposition | final left joins | No. Columns stay null |

---

## Review findings a second engineer should not skip

1. **`p_rn` is unused.** Booked loans can multiply the offer.
2. **`RAND()` assigns DEV versus HLD.** The table is not reproducible. A model rerun changes the holdout.
3. **Offering "latest" ignores the window; decision "latest" respects it.** The two sides of the spine can be different sequences.
4. **Term and applicant winners are global per offer, then inner-joined back onto one version's keys.** A mismatched version drops the offer with no audit count.
5. **`NoHit` and `ficosegment` disagree when the bureau score is null.**
6. **Null term becomes term group 96. Missing vehicle becomes Used.**
7. **`approved` is true for booked rejects and booked conditioned apps.** It is an outcome definition, not "the decision code was A."
8. **`min_nonzero_balance` is a minimum positive principal.** The comment calls it EAD. The SQL does not implement a default-date balance.
9. **Performance time zero is the collections extract**, dataset `rahul_test`, key prefix `48063`, and `DATE_DIFF` in calendar months.
10. **`finhist` has no end date and no SCD filter.** It can include history the other CTEs would have called expired or out of window.
11. **`cbatts` can pick an arbitrary input2 row** when several log rows share the winning input1 key.

---

## Column meanings: what is known, and what is only a name

This repository contains the SQL and the mapping. It does not contain a data dictionary, a code book, or a model spec. The groups below are the columns whose **business meaning is not fixed by the SQL**. The transform is fixed. The definition is not.

For each one, the question is the thing to ask. Until it is answered, do not write the guessed meaning into a feature catalog.

### Identifiers and versioning

| Column | What the SQL establishes | Ask |
| --- | --- | --- |
| `edw_offr_nb` | Join key across offer, term, decision, applicant, score inputs, and the loan. Treated as the application id. | Is it immutable for the life of the application? Can one customer event create two offer numbers? |
| `offr_sqnc_nb` | Version number. Higher wins. | Does a higher sequence always mean "later in time"? Can two systems write the same sequence? |
| `offr_term_sqnc_nb` | Second version number on the term. | Is this a structure change (term, money) or a restatement of the same structure? |
| `decis_sqnc_nb` | Decision version inside an offer sequence. Higher wins after offer sequence. | Can a lower decision sequence be the one that was communicated to the dealer? |
| `edw_applcnt_nb` | Id of the primary-applicant row that matched the winning decision. | Is this a person id or a role-row id? Does it survive a change of sequence? |
| `edw_acct_nb` | Booked-account surrogate. Performance joins use it. | Is it unique per contract? Is it reused after a rewrite? |
| `cust_acct_nb` | Second account number. Retail and vehicle join on it, not on `edw_acct_nb`. | When do these two numbers differ? Which one do servicing and collections use? |
| `akey` | Only the first five characters are tested, and they must equal `48063`. | What is the full key layout? Is `48063` a legal entity, a portfolio, or a file source? |
| `expir_dt` | Null means "keep." A non-null value means "ignore," everywhere it is filtered. | Is null "current row" in a conformed SCD2, or "open-ended effective record"? What timezone is the date? |
| `eff_dt` | Score-input selection and the disposition sort. Financial history uses it as the ledger date. | Is it the business effective date or the load date? |

### Codes the query treats as magic numbers

| Column | Behavior in this query | Ask |
| --- | --- | --- |
| `co_bus_cd` | Values 3 and above are excluded on offer, decision, loan, and retail. | What are codes 0, 1, 2, and 3+? Which legal entities remain? |
| `orig_branch_cd` | `IB` is excluded. The winning value is kept as `orig_branch_cd` and `porigbr`. | What does IB stand for, and which US channels remain? Is branch a dealer-region code or a booking office? |
| `offr_src_cd` | 3, 261, and 264 are excluded. 191–220 and (256, 257, 259, 262, 265, 266) become Internet. | Where is the source-code catalog? Why are 261 and 264 excluded while 256, 257, 259, 262, 265, and 266 are Internet? |
| `del_cd` | `Y` means the version is dropped. | Are there other delete values (`D`, `X`) that this query keeps by accident? |
| `rewrt_trnsf_cd` | `F` is dropped on the offer and on the loan. | What do `F` and the other codes mean? Is `F` the "from" side of a rewrite, so dropping it avoids double-counting the old contract? |
| `decis_cd` | `A` / `C` / `R` are labeled. `P` is removed before the label. | Is Condition a communicated counteroffer? Are there other live codes (`W` withdraw, `T` turn-down) falling into the null label? |
| `applcnt_cd` | `PR` is the primary used for attributes. `CO` flips Joint. | Full role list? Is there a guarantor code that should also mean Joint? |
| `applcnt_type_cd` | 1 Consumer. 2–5 Commercial. Else `N/A`. | What is each of 2, 3, 4, and 5? Is a sole prop intentionally commercial? |
| `prod_cd` | 1 Retail, 2 Lease, 5 TRAC, else Other. Decoded twice, from term and from loan. | Is 5 always TRAC? Which codes are falling into Other in this window? |
| `new_used_cd` | `N` → New. Anything else, including null on the decision and on a missed vehicle join, → Used. | Certified pre-owned, demo, and fleet: which code do they carry? |
| `acct_stat_cd` | Loan must be `>= 9`. Status 24 → `cancel_ind = Yes`. | Status catalog. Is 9 "booked," and is 24 "cancelled flat"? Are charge-off and repo statuses above 9 and therefore included? |
| `sbvntn_stat_cd` | `Y` or `R` → subvened Yes. | What is `R`? Rate subvention, residual subvention, or a reversal? |
| `fin_label_cd` | Copied. Never used in a rule. | Code book. Is this the pricing program / campaign label? |
| `eca_aprv_in` | Copied. Never used in a rule. | Domain (Y/N, 1/0) and definition. Electronic credit application approved, or something else? |
| `cntry_cd` | Must be `USA` on the applicant and on score input1. | Are US territories coded USA? Is there a second country field on the offer that can disagree? |
| `pastdue_grp_nb` | Compared to 31, 61, 91. | Is the number "days past due," or a bucket id that happens to use those thresholds? Can it skip from 0 to 91? |
| `repo_stat_cd`, `repo_type_cd`, `acct_type_cd`, `recvr_mthd_cd`, `chgoff_stat_cd` | Copied from the latest disposition row. | Code books. Which combination is the official default definition? |
| `score_crtr_sqnc_nb` | 0 is forced to sort above every other value. | Why is 0 the preferred score? Is 0 "final scored structure" and the positive numbers quotes that were not chosen? |
| `quot_sqnc_nb` | Lowest value wins after the score sequence. | Does 1 mean the first quote or the preferred quote? |

### Measures the model will treat as features or targets

| Column | What the SQL actually stores | Ask before you use it |
| --- | --- | --- |
| `offer_fin_am` | `orig_fin_am` from the winning offer header. | Amount requested, amount approved, or amount on the selected structure? |
| `decis_amtfin` | `decis_am` from the winning decision. | Is this the amount the decision approved, which can differ from the request? |
| `disc_amtfin` | `orig_fin_am` from the current retail account. | Is "disc" discount-adjusted amount financed? Same units as `decis_amtfin`? |
| `offr_apr_pc` | APR on the winning offer term. | Contract APR, buy rate, or customer rate? Percent already (6.9) or ratio (0.069)? |
| `cntrct_apr_pc` | APR on the current auto-loan row. | Same question, on the booked contract. Why can it differ from `offr_apr_pc`? |
| `pmt_am`, `decis_monthly_payment`, `veh_mo_pmt_am` | Payment from the term, the decision, and the score input. Three columns. | Which one is the payment the customer was quoted? Do they include tax, add-ons, or a balloon? |
| `fico`, `FICOscore`, `fico_scr_nb`, `cbyr_fico_scr_nb` | Decision bureau score, the same score nulled below 300, score-engine score, co-buyer score. | Which bureau and which scorecard? Why keep both the decision score and the score-engine score? |
| `offer_pop`, `decis_pop` | `pop_applcnt_pc` from applicant and from decision. | What does `pop` stand for? A percent of what, on a 0–1 scale or 0–100? |
| `offer_tier`, `decis_tier` | `rsvp_level_nb` from applicant and from decision. | Is RSVP a risk tier, a pricing tier, or a custom grade? Higher number better or worse? |
| `advnc_pc`, `disc_advpct`, `log_advnc_pc`, `log_net_advnc_tatt_pc` | Advance from score input, advance from retail, and two logs from score input2. | Advance over what (wholesale, invoice, amount financed)? Is the log natural log, and was it computed with a floor for zeros? |
| `pmt_to_inc_pc`, `log_pmt_to_inc_tatt_pc`, `grs_mo_inc_am` | PTI, a log PTI, gross monthly income, all from the score inputs. | Whose income on a joint app? Gross as stated, or verified? What is the `tatt` suffix? |
| `cop_in`, `cmmrcl_usage_in` | Copied from score input1. | Indicators of what, and what are the legal values? |
| `tot_dpmt_am`, `cash_dpmt_am` | Down payment on the score input, cash down on the loan. | Does total down include trade equity, rebate, and cash? |
| `mfr_rbt1_am`, `mfr_rbt_am`, `dlr_rbt_am` | Rebate on the score input, manufacturer rebate on the loan, dealer rebate on the loan. | Why does the score input have "rbt1"? Are there rebates 2 and 3 that this study ignores? |
| `offer_whsl_am`, `whsl_nb_am`, `trdin_whsl_nb_am`, `net_trdin_am` | Wholesale on the term, wholesale on the loan, trade wholesale, net trade. | Invoice, book, or dealer cost? Is net trade after payoff of the prior lien? |
| `veh_price_am` | Vehicle price on the score input. | Selling price, MSRP, or capitalized cost? |
| `applicant_age` | Applicant age, nulled outside 18–99. | Age at application or age at booking? From DOB or from a stated field? |
| `SAMPLE`, `SAMPLE_POP0` | Date bands plus a 75/25 random split. Two different TNTR/OOT cutovers. | Who set 2024-07-01, 2025-05-01, and 2025-11-01? What does population 0 change? Is the random split supposed to be stratified and seeded? |
| `approved` | 1 if decision is Approve or `purchased = 1`. | Is the study target "decisioned approve," "booked," or this OR? Booked rejects are 1. |
| `purchased` | Offering `purc_dt` is not null. | Is `purc_dt` funding, contract, or dealer-reported sale? It can disagree with `PurchasedAccounts`. |
| `subvened_flag` | Yes / No / null as defined in that CTE. | Should the model split subvened rate from subvened residual? |
| `contract_date` | Max contract date on the collections extract for the account. | Should time zero be funding date, contract date from `zedt214`, or this extract? |
| `first31dq_date`, `first61dq_date`, `first91dq_date` | First cycle date at or beyond that past-due threshold. | Is the performance definition first time 90 DPD within 12 or 24 months on book? This query has no performance window, only "ever, in the extract." |
| `months_to_first31dq` and the 61/91 twins | Calendar months from `contract_date` to that first date. | Do you want month-on-book as a 30-day count instead? How should open, current accounts be censored? |
| `chgoff_date`, `sum_chgoff_mtd` | First positive monthly charge-off, and the sum of positive monthly amounts. | Gross charge-off or net of recoveries? Can the monthly amount double-count a reversal that was stored as a new positive? |
| `inact_date` | First date principal outstanding is 0. | Payoff, charge-off, or a zero that was later reversed? |
| `min_nonzero_balance` | Minimum positive principal since 2021-01-01. | Confirm or reject the EAD comment. For a default, which date's balance is the official exposure? |
| `payments_made_amt`, `payments_made_count`, `int_pmnts_made_amt` | Max of the source "total" columns. | Are the sources running totals? From funding, or from the start of the history file? |
| `payoff_date`, `pyoff_am` | From the latest loan-characteristic row. | Payoff in full only, or also refinances and rewrites? |
| `MonthsToPayoff`, `MonthsToRepo`, `effective_term` | Calendar months from collections contract date to payoff, repo, or close. | Which close date is contractual end, and which is early termination? |
| `cr_loss_am`, `est_loss_am`, `repo_prncp_bal_am`, `repo_auct_am` | Amounts on the latest disposition row. | Point-in-time or life-to-date? Estimated loss versus realized loss. Are recoveries already subtracted? |
| `fcorig_pmtschdl_am` | Copied from the loan. | Original scheduled payment. Same definition as `veh_mo_pmt_am`? |
| `cancel_ind` | Yes only for account status 24. | Flat cancel versus later unwind. Should cancels be removed from the booked population entirely? |

### Same idea, several columns

When you ask about a measure, ask which copy is the system of record. This query keeps the copies side by side and never reconciles them.

| Idea | Columns | They come from |
| --- | --- | --- |
| New versus used | `offer_new_used_cd`, `decis_new_used_cd`, `decis_newused_ind`, `new_used_cd`, `newused_ind` | Term, decision, vehicle |
| Product | `offer_prod_cd`, `offer_product_type`, `prod_cd`, `product_type` | Term, loan |
| Term | `decis_term`, `decis_termgrp`, `cntrct_mo_term_nb`, `orig_mo_term_nb`, `termgrp`, `effective_term` | Decision, score input, auto loan, disposition math |
| Amount financed | `offer_fin_am`, `decis_amtfin`, `disc_amtfin` | Offer, decision, retail |
| APR | `offr_apr_pc`, `cntrct_apr_pc` | Term, auto loan |
| Monthly payment | `pmt_am`, `decis_monthly_payment`, `veh_mo_pmt_am`, `fcorig_pmtschdl_am` | Term, decision, score input, loan |
| FICO | `fico`, `FICOscore`, `ficosegment`, `NoHit`, `fico_scr_nb`, `cbyr_fico_scr_nb` | Decision, score input |
| Vehicle age | `veh_mdl_yr`, `decis_vehage`, `decis_vagegrp`, `veh_age_nb`, `vagegrp` | Decision calculation, score input |
| Wholesale / trade | `offer_whsl_am`, `whsl_nb_am`, `trdin_whsl_nb_am`, `net_trdin_am` | Term, loan |
| Population / tier | `offer_pop`, `decis_pop`, `offer_tier`, `decis_tier` | Applicant versus decision |
| Did they buy | `purc_dt`, `purchased`, `VINTAGE_PURCHASE`, presence of `edw_acct_nb` | Offering stamp versus loan table |
| Sample membership | `SAMPLE`, `SAMPLE_POP0` | Two different date rules and two random draws |

---

## Questions to take into the review

These are the questions worth asking as the person who has to run, explain, and defend this dataset. They are ordered the way a build review usually goes: population first, then keys, then the target, then the features.

### Population and sample design

1. Who is the population in business language: every US application decisioned in the window, every funded contract, or every application that reached a score engine?
2. Why are company codes `>= 3`, branch `IB`, and source codes 3, 261, and 264 out? What volume do those filters remove, and is any of that volume in the model's production population?
3. Pending decisions are removed. Are withdrawn and incomplete applications removed the same way, or are they sitting in `decis_cd` values that become a null `credit_decision`?
4. The offer keeps the latest sequence and then applies the date filter. The decision applies the date filter and then keeps the latest sequence. Was that difference intentional? What should happen when the latest offer version is outside the window and an older version is inside it?
5. An offer dies when the winning term or the winning primary applicant does not share the winning version keys. Is version-mismatch a data-quality drop we should count, or a correct "incomplete application" drop?
6. What do TNTR, OOT, DEV, and HLD mean on this study, and who chose 2024-07-01, 2025-05-01, and 2025-11-01?
7. What is population 0, and why does `SAMPLE_POP0` move both cutovers later?
8. The DEV/HLD split is an unseeded `RAND()`, drawn independently for the two sample columns, and it is not stratified. What seed, what stratification (product, term, new/used, FICO), and what split ratio were specified?
9. Should a rerun of this table reproduce last month's DEV flag for an old offer? Today it will not.

### Keys, SCD, and cardinality

10. For each source table, what is the true primary key of a current row? The query assumes several different ones.
11. Is `expir_dt IS NULL` a sufficient "current" predicate on every one of these tables, or do some also require a max `eff_dt` among current rows? `dispos` does both. The auto-loan, retail, and vehicle lookups sort by `expir_dt` after already filtering it to null, so they do not.
12. Can `edw_acct_nb` or `cust_acct_nb` be reused after a rewrite, a flat cancel, or a rebook? `finhist` and `firstdqs` would then mix two contracts.
13. Why do retail and vehicle match on `cust_acct_nb` while term, APR, history, delinquency, and disposition match on `edw_acct_nb`?
14. `p_rn` never filters the loan. Is the business rule "latest purchase date per offer," and should a tie on `purc_dt` break on `edw_acct_nb`?
15. `CoBuyerIndicator` looks across every current applicant version. Should Joint be judged only on the sequence that won in `LatestDecision`?
16. Score input2 is joined only on offer number. What is the real key of input2, and which of its rows belongs to the winning input1 sequence?

### Target definition

This is the section that decides whether the table can support a model. Ask these before debating feature transforms.

17. What is the dependent variable: booked versus not, approved versus not, default versus not, or loss given default? The table builds ingredients for all four and does not name one target column.
18. Is `approved` supposed to mean "decision code A," or "approved or eventually booked"? The SQL implements the second one. Conditioned deals that book are positive. Rejects that book are positive.
19. What is the default event: first 90 DPD, charge-off, repo, bankruptcy, or a specific `chgoff_stat_cd` / `repo_stat_cd` combination?
20. What is the performance window: 12 months on book, 24 months, or ever-as-of-the-extract? The SQL implements "ever, if the collections extract contains the cycle." There is no cap relative to `contract_date`.
21. How should accounts that are too new to have reached 90 DPD be labeled? Null `first91dq_date` currently mixes "still current" and "not enough time" and "missing from `rahul_test`."
22. Is `contract_date` from the collections extract the agreed time zero? What is the reconciliation to `purc_dt` and to the contract date on the loan system?
23. For EAD, which balance on which date? `min_nonzero_balance` is the smallest positive principal in history since 2021-01-01. Confirm that the comment about EAD is still the spec.
24. Are charge-off dollars gross or net? `sum_chgoff_mtd` sums only positive monthly amounts and ignores sign-reversed rows.
25. Are flat cancels (status 24) in the booked denominator, out of the population, or a separate target?
26. Is subvention a segment, a feature, or a reason to exclude the account from a rate model?

### Feature timing and leakage

27. Which columns are known at the decision, and which are known only after booking or after performance? `purchased`, `approved`, the entire loan block, and every performance column are post-decision. Using them as features leaks the outcome.
28. The score-input row is chosen with `eff_dt` inside the study window and a special case for sequence 0. Is that row guaranteed to be the structure that was decisioned, or can it be a later rescore?
29. `finhist` starts at 2021-01-01 and has no end date. If this table is rebuilt monthly for a monitoring sample, outcomes will change as new history arrives. Is that the intent for OOT and TNTR, and should DEV be frozen?
30. `DATE_DIFF(..., MONTH)` is a calendar-month count. Does the model spec want completed months on book, or floor of days divided by 30?

### Money, scores, and code books to request

31. Send the code books for `offr_src_cd`, `decis_cd`, `applcnt_type_cd`, `prod_cd`, `acct_stat_cd`, `co_bus_cd`, `orig_branch_cd`, `rewrt_trnsf_cd`, `sbvntn_stat_cd`, `fin_label_cd`, `pastdue_grp_nb`, and the disposition status codes.
32. For every percent column (`offr_apr_pc`, `cntrct_apr_pc`, `advnc_pc`, `pop_applcnt_pc`, `pmt_to_inc_pc`), is the unit a percent (7.5) or a rate (0.075)?
33. What do `pop_applcnt_pc` and `rsvp_level_nb` mean, and why does the query keep both the applicant copy and the decision copy?
34. What do `cop_in`, `eca_aprv_in`, and `cmmrcl_usage_in` mean, and what values are legal?
35. Which FICO is the champion score: `cb_score_nb` on the decision, or `fico_scr_nb` on the score input? What is a score of 0 versus null versus 9000-style no-hit sentinels? The SQL treats `< 300` as no-hit and does not special-case other sentinels.
36. On a joint application, whose income, whose FICO, and whose age landed on the primary row? `cbyr_fico_scr_nb` suggests the co-buyer score lives only on the score input.

### Reconciliations to run once the query compiles

Ask for these counts before anyone models on the table. Each one is a data test, not a style comment.

37. Offers in `LatestOffering` that fail the inner join to `LatestDecision`, split by reason: no decision, pending only, country not USA, applicant version mismatch, branch IB.
38. Offers dropped because the winning term's sequence does not equal the winning header's sequence.
39. Offers where `offr_sqnc_nb` (offer) differs from `poffrseq` (decision).
40. Offers where `purchased = 1` and `edw_acct_nb` is null, and the reverse.
41. Offers where `offer_product_type` differs from `product_type`, and where `decis_newused_ind` differs from `newused_ind`.
42. Offers where `fico` and `fico_scr_nb` differ by more than a tolerance you agree (including null versus valued).
43. Offers where `ficosegment = 'No Hit'` and `NoHit = 0`. That set should be exactly the null bureau scores, if the CASE expressions stay as they are.
44. Booked rows where `termgrp = 96` and `orig_mo_term_nb` is null, versus `termgrp = 96` and the term is genuinely long.
45. Booked rows where `newused_ind = 'Used'` and `new_used_cd` is null.
46. Accounts where `first31dq_date` is after `first91dq_date`, or where `chgoff_date` is before `contract_date`.
47. Duplicate `edw_offr_nb` in the final table. Any count above zero is the unused `p_rn` bug or another fan-out.
48. Distinct `SAMPLE` rates by `VINTAGE_OFFER` month, over two builds of the table, to show the random split moving.

### Profiling queries

These are the shortest way to fill the code books from the data itself. Point each one at the source table, not at the study output, so excluded codes show up too.

```sql
-- Replace table and column. Run one code column at a time.
SELECT offr_src_cd, COUNT(*) AS n
FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv220_offering`
WHERE expir_dt IS NULL
GROUP BY 1
ORDER BY n DESC;
```

```sql
-- Sentinel hunt on the bureau score that becomes fico / NoHit / ficosegment.
SELECT
  COUNTIF(cb_score_nb IS NULL) AS null_score,
  COUNTIF(cb_score_nb < 300) AS under_300,
  COUNTIF(cb_score_nb BETWEEN 300 AND 900) AS ordinary_range,
  APPROX_QUANTILES(cb_score_nb, 10) AS deciles
FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv224_decision`
WHERE expir_dt IS NULL
  AND offr_dt BETWEEN DATE '2021-01-01' AND DATE '2026-10-31';
```

Do the same `GROUP BY` for `decis_cd`, `acct_stat_cd`, `prod_cd`, `applcnt_type_cd`, `co_bus_cd`, `sbvntn_stat_cd`, `rewrt_trnsf_cd`, and `pastdue_grp_nb`. Take the distinct list to the steward. The SQL in this study only tells you which values were kept, not what they mean.
