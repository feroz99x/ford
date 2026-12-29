# TargetVarStudy_Sample_AllApps — source to target

Target table: `ford-b116c2d6cd9b4cadec4482b8.kshiel10_test.TargetVarStudy_Sample_AllApps`

Built by: `sql/TargetVarStudy_Sample_AllApps.sql`

The query drops that table and creates it again. Each row is meant to be **one offer** (`edw_offr_nb`): the latest offer, the latest credit decision, and whatever happened after the loan was booked. Offer dates run from **2021-01-01 through 2026-10-31**.

## In plain words

1. **The ask** (`LatestOffering`) — newest offer plus newest offer term. Date, amount, VIN, product, and whether they bought.
2. **The answer** (`LatestDecision`) — newest decision that is not Pending, plus the primary applicant. Approve / Condition / Reject, FICO, term, age.
3. **A second signer** (`CoBuyerIndicator`) — Joint if any co-applicant exists, otherwise Individual.
4. **Glue** (`offer_decision`) — those three must all match or the offer is dropped. `approved` is 1 when the decision is Approve or when the offer was purchased.
5. **Score sticker** (`cbatts`) — income, payment, advance. Blank if no score row. The offer stays.
6. **Booked loan** (`PurchasedAccounts`) — account, rebates, term, APR, vehicle. Blank if they never booked.
7. **What happened later** — subsidy, first 31/61/91 day delinquency, charge-off and payments, payoff / repo / bankruptcy, and month counts from the contract date.

## How the pieces join

| Step | Join | What it adds | How it picks one row |
| --- | --- | --- | --- |
| LatestOffering | Inner | The ask | Newest `offr_sqnc_nb`, then newest term sequence |
| LatestDecision | Inner | The credit decision and primary applicant | Newest offer sequence, then newest decision sequence. Applicant code `PR` only |
| CoBuyerIndicator | Inner | Joint or Individual | Any current co-applicant (`applcnt_cd = CO`) on the offer |
| offer_decision | Inner glue | `approved` | One row per offer, ordered by `purchased` then `decis_cd` |
| cbatts | Left | Score-engine fields | USA, date in window. Score sequence 0 is treated as 9999 and wins, then lowest quote sequence, then latest date |
| PurchasedAccounts | Left | Booked loan, term, APR, retail advance, vehicle | Intended: newest purchase date. The filter that keeps only that row is missing |
| SubvenedData | Left, via account | Factory rate help | Any current subsidy status of `Y` or `R` |
| firstdqs | Left, via account | Contract date and first 31/61/91 delinquency | Collections rows whose `akey` starts with `48063` |
| finhist | Left, via account | Charge-off, balance, payments, interest | History on or after 2021-01-01, aggregated by account |
| dispos | Left, via account | Payoff, repo, bankruptcy, loss | Current loan characteristics, latest effective date |

## Who is allowed in

| Rule | Where | Effect |
| --- | --- | --- |
| Offer and decision dates from 2021-01-01 through 2026-10-31 | params | Dates outside the window are left out |
| `expir_dt` is null | offer, term, decision, applicant, loan, retail, vehicle, subsidy, characteristics | Expired versions are ignored |
| `del_cd` is not `Y` | offer, term, decision, loan | Deleted rows are ignored |
| `rewrt_trnsf_cd` is not `F` | offer, loan | Rewrite / transfer code F is ignored |
| `co_bus_cd` under 3 | offer, decision, loan, retail | Business codes 3 and up are ignored |
| `orig_branch_cd` is not `IB` | offer, decision | IB branch is ignored |
| `offr_src_cd` not in (3, 261, 264) | offer | Those three sources are ignored |
| `decis_cd` is not `P` | decision | Pending decisions are ignored |
| `applcnt_cd = PR` | applicant join | Decision attributes come from the primary applicant |
| `cntry_cd = USA` | applicant and score input | Non-US applications are ignored |
| `acct_stat_cd` is 9 or higher | booked loan | Earlier statuses do not count as purchased accounts |
| `akey` starts with `48063` | collections | Delinquency dates come only from that key family |
| Score-input effective date inside the window | cbatts | Score attributes outside the window stay blank |

## Shared recipes

**Term snap** (`decis_termgrp` and `termgrp`): 25 or less becomes 24, 37 or less becomes 36, 49 or less becomes 48, 61 or less becomes 60, 67 or less becomes 66, 73 or less becomes 72, 76 or less becomes 75, 87 or less becomes 84, and every remaining value, including a blank, becomes 96.

**Vehicle-age buckets** (`decis_vagegrp` and `vagegrp`): clip age to 0 through 12, then label it `NULL`, `0-1 yr`, `2-3 yr`, `4-6 yr`, `7-9 yr`, or `10+ yr`.

**Product decode** (`offer_product_type` and `product_type`): 1 = Retail, 2 = Lease, 5 = TRAC, anything else = Other. They come from different tables, so the two labels can disagree.

**Sample labels** (`SAMPLE` and `SAMPLE_POP0`): TNTR and OOT are fixed by offer date. Older rows are a fresh `RAND()` split, about 75% DEV and 25% HLD. The two columns flip the coin separately, so a rerun changes the labels.

## Things that change the result

- `PurchasedAccounts` computes `p_rn` (newest purchase per offer) and never filters to `p_rn = 1`. One offer with two booked loans can become two output rows.
- A blank credit score is `No Hit` in `ficosegment` and `0` in `NoHit`, because a blank score does not pass the "under 300" test.
- A missing subsidy match leaves `subvened_flag` blank. A matched account with no `Y` or `R` status is `No`.
- `approved` is 1 when the decision is Approve, and also when `purchased` is 1. A booked reject is therefore 1.

## Source tables

| Short name | Full table | Role |
| --- | --- | --- |
| zedv220_offering | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv220_offering` | Offer header |
| zedv221_offering_term | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv221_offering_term` | Offer term (VIN, APR, payment, product) |
| zedv224_decision | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv224_decision` | Credit decision |
| zedv222_applcnt | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv222_applcnt` | Primary applicant and co-buyer |
| zgrv455_orignt_scr_input1 | `ford-79452ee0d901173f33b139b6.zgrp03rv.zgrv455_orignt_scr_input1` | Score inputs |
| zgrv456_orignt_scr_input2 | `ford-79452ee0d901173f33b139b6.zgrp03rv.zgrv456_orignt_scr_input2` | Score input logs |
| zedv227_pre_auto_loan | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv227_pre_auto_loan` | Booked loan |
| zedt214_auto_loan | `ford-79452ee0d901173f33b139b6.zedph1rd.zedt214_auto_loan` | Booked term and APR |
| zedv228_pre_retail_acct | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv228_pre_retail_acct` | Retail advance and amount financed |
| zedv017_pre_vehicle | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv017_pre_vehicle` | Booked new/used |
| zedv268_pre_acct_subvntn | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv268_pre_acct_subvntn` | Subvention flag |
| zgrv500_coll_scoring_base_na | `ford-b116c2d6cd9b4cadec4482b8.rahul_test.zgrv500_coll_scoring_base_na` | Contract date and delinquency |
| zedv244_financial_history | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv244_financial_history` | Charge-off, balance, payments |
| zedv243_loan_charac | `ford-79452ee0d901173f33b139b6.zedph1rv.zedv243_loan_charac` | Payoff, repo, bankruptcy, loss |

## Column mapping — Offering (21)

| # | Target column | Source table | Source column | Transformation |
| --- | --- | --- | --- | --- |
| 1 | edw_offr_nb | zedv220_offering | edw_offr_nb | Copy. Offer id. This is the grain of the table. |
| 2 | offr_dt | zedv220_offering | offr_dt | Copy. Must sit between 2021-01-01 and 2026-10-31. |
| 3 | VINTAGE_OFFER | zedv220_offering | offr_dt | `FORMAT_DATE('%Y%m', offr_dt)`. Example: 2024-07-15 becomes 202407. |
| 4 | SAMPLE | zedv220_offering | offr_dt | On/after 2025-05-01 = TNTR. On/after 2024-07-01 = OOT. Older rows: `RAND() < 0.75` = DEV, else HLD. Changes every run. |
| 5 | SAMPLE_POP0 | zedv220_offering | offr_dt | On/after 2025-11-01 = TNTR. On/after 2025-05-01 = OOT. Older rows get their own `RAND()` into DEV (75%) or HLD (25%). |
| 6 | eca_aprv_in | zedv220_offering | eca_aprv_in | Copy. |
| 7 | offr_sqnc_nb | zedv220_offering | offr_sqnc_nb | Copy of the winning sequence. Highest `offr_sqnc_nb` per offer is kept. |
| 8 | orig_branch_cd | zedv220_offering | orig_branch_cd | Copy. Branch IB is dropped before this column is kept. |
| 9 | offer_fin_am | zedv220_offering | orig_fin_am | Rename. Amount financed on the offer. |
| 10 | offr_src_cd | zedv220_offering | offr_src_cd | Copy. Source codes 3, 261, and 264 never arrive here. |
| 11 | offer_new_used_cd | zedv221_offering_term | new_used_cd | Rename. New/used code from the latest offer term. |
| 12 | purc_dt | zedv220_offering | purc_dt | Copy. Blank means the offer was not bought. |
| 13 | purchased | zedv220_offering | purc_dt | 0 when `purc_dt` is null, 1 when a purchase date exists. |
| 14 | VINTAGE_PURCHASE | zedv220_offering | purc_dt | `FORMAT_DATE('%Y%m', purc_dt)`. Blank purchase date stays blank. |
| 15 | offr_apr_pc | zedv221_offering_term | offr_apr_pc | Copy. APR on the latest offer term. |
| 16 | offer_vin | zedv221_offering_term | vin_serial_nb | `TRIM`. Spaces removed from the VIN. |
| 17 | offer_whsl_am | zedv221_offering_term | whsl_nb_am | Rename. Wholesale amount on the offer term. |
| 18 | pmt_am | zedv221_offering_term | veh_mo_pmt_am | Rename. Monthly payment on the offer term. |
| 19 | offer_prod_cd | zedv221_offering_term | prod_cd | Rename. Product code on the offer term. |
| 20 | offer_product_type | zedv221_offering_term | prod_cd | 1 = Retail, 2 = Lease, 5 = TRAC, else Other. |
| 21 | offer_source_category | zedv220_offering | OFFR_SRC_CD | Internet when the code is 191–220 or in (256, 257, 259, 262, 265, 266). Every other code is Non-Internet. The SQL names this column with no table alias. |

## Column mapping — Decision and applicant (32)

| # | Target column | Source table | Source column | Transformation |
| --- | --- | --- | --- | --- |
| 22 | poffrdt | zedv224_decision | offr_dt | Rename. Offer date on the decision row. |
| 23 | porigbr | zedv224_decision | orig_branch_cd | Rename. IB is already excluded. |
| 24 | poffrseq | zedv224_decision | offr_sqnc_nb | Rename. Offer sequence on the winning decision. |
| 25 | decis_sqnc_nb | zedv224_decision | decis_sqnc_nb | Copy. Highest decision sequence is kept. |
| 26 | pcobuscd | zedv224_decision | co_bus_cd | Rename. Codes 3 and higher were dropped. |
| 27 | fin_label_cd | zedv224_decision | fin_label_cd | Copy. |
| 28 | decis_cd | zedv224_decision | decis_cd | Copy. Pending (`P`) is filtered out first. |
| 29 | credit_decision | zedv224_decision | decis_cd | A = Approve, C = Condition, R = Reject, P = Pending, else null. Pending should not appear. |
| 30 | decis_new_used_cd | zedv224_decision | new_used_cd | Rename. |
| 31 | decis_newused_ind | zedv224_decision | new_used_cd | `N` becomes New. Every other value, including blank, becomes Used. |
| 32 | veh_mdl_yr | zedv224_decision | veh_mdl_yr | Copy. |
| 33 | decis_vehage | zedv224_decision | veh_mdl_yr, offr_dt | Offer year minus model year, then clipped to 0 through 12. |
| 34 | decis_vagegrp | zedv224_decision | decis_vehage | Null = `NULL`, 0–1 = `0-1 yr`, 2–3 = `2-3 yr`, 4–6 = `4-6 yr`, 7–9 = `7-9 yr`, 10–12 = `10+ yr`. |
| 35 | fico | zedv224_decision | cb_score_nb | Rename. Raw bureau score, including scores under 300 and blanks. |
| 36 | ficosegment | zedv224_decision | cb_score_nb | Blank or under 300 = No Hit, then 300–619, 620–659, 660–719, 720+. |
| 37 | FICOscore | zedv224_decision | cb_score_nb | Score kept only when it is 300 or higher. Otherwise null. |
| 38 | NoHit | zedv224_decision | cb_score_nb | 1 when the score is under 300. A blank score becomes 0. |
| 39 | decis_term | zedv224_decision | cntrct_mo_term_nb | Rename. Contract term in months. |
| 40 | decis_termgrp | zedv224_decision | cntrct_mo_term_nb | Term snap: 24, 36, 48, 60, 66, 72, 75, 84, or 96. A blank term becomes 96. |
| 41 | decis_monthly_payment | zedv224_decision | veh_mo_pmt_am | Rename. |
| 42 | offer_pop | zedv222_applcnt | pop_applcnt_pc | Rename. Population percent from the primary applicant. |
| 43 | offer_tier | zedv222_applcnt | rsvp_level_nb | Rename. Tier from the primary applicant. |
| 44 | decis_pop | zedv224_decision | pop_applcnt_pc | Rename. Population percent on the decision. |
| 45 | decis_tier | zedv224_decision | rsvp_level_nb | Rename. Tier on the decision. |
| 46 | decis_amtfin | zedv224_decision | decis_am | Rename. Decision amount financed. |
| 47 | edw_applcnt_nb | zedv222_applcnt | edw_applcnt_nb | Copy. Primary applicant id. |
| 48 | applcnt_type_cd | zedv222_applcnt | applcnt_type_cd | Copy. |
| 49 | cons_cmrcl_ind | zedv222_applcnt | applcnt_type_cd | 1 = Consumer. 2, 3, 4, or 5 = Commercial. Any other code = N/A. |
| 50 | applicant_age | zedv222_applcnt | applcnt_age_nb | Kept when the age is 18 through 99. Under 18 or over 99 becomes null. |
| 51 | cntry_cd | zedv222_applcnt | cntry_cd | Copy. Only USA survives the filter. |
| 52 | approved | derived | credit_decision, purchased | 1 when `credit_decision` is Approve or when `purchased` is 1. A booked reject is 1. Condition with no purchase is 0. |
| 53 | app_joint_indiv | zedv222_applcnt | applcnt_cd | Joint when any current applicant on the offer has `applcnt_cd = CO`. Otherwise Individual. |

## Column mapping — Score inputs (17)

One winning row per offer from `zgrv455`, inner-joined to `zgrv456` on `edw_offr_nb`. Left-joined to the offer, so a missing score row leaves these columns blank.

| # | Target column | Source table | Source column | Transformation |
| --- | --- | --- | --- | --- |
| 54 | fico_scr_nb | zgrv455_orignt_scr_input1 | fico_scr_nb | Copy. |
| 55 | cbyr_fico_scr_nb | zgrv455_orignt_scr_input1 | cbyr_fico_scr_nb | Copy. Co-buyer FICO. |
| 56 | cntrct_mo_term_nb | zgrv455_orignt_scr_input1 | cntrct_mo_term_nb | Copy. Term used by the score engine. |
| 57 | advnc_pc | zgrv455_orignt_scr_input1 | advnc_pc | Copy. Advance percent. |
| 58 | pmt_to_inc_pc | zgrv455_orignt_scr_input1 | pmt_to_inc_pc | Copy. Payment-to-income percent. |
| 59 | grs_mo_inc_am | zgrv455_orignt_scr_input1 | grs_mo_inc_am | Copy. Gross monthly income. |
| 60 | veh_mo_pmt_am | zgrv455_orignt_scr_input1 | veh_mo_pmt_am | Copy. Separate from `pmt_am` and `decis_monthly_payment`. |
| 61 | cop_in | zgrv455_orignt_scr_input1 | cop_in | Copy. |
| 62 | veh_age_nb | zgrv455_orignt_scr_input1 | veh_age_nb | Copy. |
| 63 | tot_dpmt_am | zgrv455_orignt_scr_input1 | tot_dpmt_am | Copy. Total down payment. |
| 64 | veh_price_am | zgrv455_orignt_scr_input1 | veh_price_am | Copy. |
| 65 | mfr_rbt1_am | zgrv455_orignt_scr_input1 | mfr_rbt1_am | Copy. Manufacturer rebate on the score input. |
| 66 | vagegrp | zgrv455_orignt_scr_input1 | veh_age_nb | Same age buckets as `decis_vagegrp`, after clipping to 0–12. |
| 67 | cmmrcl_usage_in | zgrv455_orignt_scr_input1 | cmmrcl_usage_in | Copy. |
| 68 | log_pmt_to_inc_tatt_pc | zgrv456_orignt_scr_input2 | log_pmt_to_inc_tatt_pc | Copy. |
| 69 | log_net_advnc_tatt_pc | zgrv456_orignt_scr_input2 | log_net_advnc_tatt_pc | Copy. |
| 70 | log_advnc_pc | zgrv456_orignt_scr_input2 | log_advnc_pc | Copy. |

## Column mapping — Booked loan (21)

Left-joined on `edw_offr_nb`. Blank when the offer never booked. Later performance tables join through `edw_acct_nb`.

| # | Target column | Source table | Source column | Transformation |
| --- | --- | --- | --- | --- |
| 71 | edw_acct_nb | zedv227_pre_auto_loan | edw_acct_nb | Copy. Account id. Drives every later performance join. |
| 72 | cust_acct_nb | zedv227_pre_auto_loan | cust_acct_nb | Copy. Used to find retail and vehicle rows. |
| 73 | cash_dpmt_am | zedv227_pre_auto_loan | cash_dpmt_am | Copy. |
| 74 | prod_cd | zedv227_pre_auto_loan | prod_cd | Copy. Separate from `offer_prod_cd`. |
| 75 | product_type | zedv227_pre_auto_loan | prod_cd | 1 = Retail, 2 = Lease, 5 = TRAC, else Other. |
| 76 | acct_stat_cd | zedv227_pre_auto_loan | acct_stat_cd | Copy. Only statuses 9 and above are allowed in. |
| 77 | fcorig_pmtschdl_am | zedv227_pre_auto_loan | fcorig_pmtschdl_am | Copy. Original payment schedule amount. |
| 78 | trdin_whsl_nb_am | zedv227_pre_auto_loan | trdin_whsl_nb_am | Copy. Trade-in wholesale. |
| 79 | net_trdin_am | zedv227_pre_auto_loan | net_trdin_am | Copy. Net trade-in. |
| 80 | whsl_nb_am | zedv227_pre_auto_loan | whsl_nb_am | Copy. Separate from `offer_whsl_am`. |
| 81 | dlr_rbt_am | zedv227_pre_auto_loan | dlr_rbt_am | Copy. Dealer rebate. |
| 82 | mfr_rbt_am | zedv227_pre_auto_loan | mfr_rbt_am | Copy. Manufacturer rebate on the booked loan. |
| 83 | cancel_ind | zedv227_pre_auto_loan | acct_stat_cd | Yes when status is 24. Every other status is No. |
| 84 | orig_mo_term_nb | zedt214_auto_loan | orig_mo_term_nb | Copy from the current auto-loan row (`expir_dt` is null), matched on `edw_acct_nb`. |
| 85 | termgrp | zedt214_auto_loan | orig_mo_term_nb | Same term snap as `decis_termgrp`. A blank term becomes 96. |
| 86 | cntrct_apr_pc | zedt214_auto_loan | cntrct_apr_pc | Copy. Contract APR. |
| 87 | disc_advpct | zedv228_pre_retail_acct | advnc_pc | Rename. Current retail account, matched on `cust_acct_nb`. `co_bus_cd` must be under 3. |
| 88 | disc_amtfin | zedv228_pre_retail_acct | orig_fin_am | Rename. Original amount financed on the retail account. |
| 89 | new_used_cd | zedv017_pre_vehicle | new_used_cd | Copy from the current vehicle row, matched on `cust_acct_nb`. |
| 90 | newused_ind | zedv017_pre_vehicle | new_used_cd | `N` becomes New. Every other value, including blank, becomes Used. |
| 91 | subvened_flag | zedv268_pre_acct_subvntn | sbvntn_stat_cd | Yes when any current subsidy row is `Y` or `R`. No subsidy rows leaves the column null. |

## Column mapping — Performance (32)

| # | Target column | Source table | Source column | Transformation |
| --- | --- | --- | --- | --- |
| 92 | contract_date | zgrv500_coll_scoring_base_na | cntrct_dt | `MAX(cntrct_dt)` per account. `akey` must start with 48063 and the contract date must be inside the study window. |
| 93 | first31dq_date | zgrv500_coll_scoring_base_na | bus_cycl_dt | Earliest business-cycle date where `pastdue_grp_nb` is 31 or more. |
| 94 | first61dq_date | zgrv500_coll_scoring_base_na | bus_cycl_dt | Earliest date where `pastdue_grp_nb` is 61 or more. |
| 95 | first91dq_date | zgrv500_coll_scoring_base_na | bus_cycl_dt | Earliest date where `pastdue_grp_nb` is 91 or more. |
| 96 | months_to_first31dq | derived | first31dq_date, contract_date | `DATE_DIFF` in months from contract date to first 31-day date. |
| 97 | months_to_first61dq | derived | first61dq_date, contract_date | `DATE_DIFF` in months from contract date to first 61-day date. |
| 98 | months_to_first91dq | derived | first91dq_date, contract_date | `DATE_DIFF` in months from contract date to first 91-day date. |
| 99 | chgoff_date | zedv244_financial_history | eff_dt, chg_off_mtd_am | Earliest `eff_dt` where monthly charge-off amount is greater than 0. History starts at 2021-01-01 and has no end date. |
| 100 | sum_chgoff_mtd | zedv244_financial_history | chg_off_mtd_am | Sum of monthly charge-off amounts above 0. |
| 101 | inact_date | zedv244_financial_history | eff_dt, prncp_os_am | Earliest `eff_dt` where principal outstanding is 0. |
| 102 | min_nonzero_balance | zedv244_financial_history | prncp_os_am | Smallest principal outstanding that is still above 0. SQL comment: exposure at default; on non-defaults it is the balance cleared by the last payment. |
| 103 | payments_made_amt | zedv244_financial_history | tot_pmt_made_am | `MAX` of the running total of payments made. |
| 104 | payments_made_count | zedv244_financial_history | tot_pmt_made_ct | `MAX` of the running count of payments made. |
| 105 | int_pmnts_made_amt | zedv244_financial_history | fcint_rcve_tot_am | `MAX` of total finance-charge interest received. |
| 106 | payoff_date | zedv243_loan_charac | PYOFF_DT | Rename. Latest current loan-characteristic row. |
| 107 | TRMNT_dt | zedv243_loan_charac | TRMNT_dt | Copy. Termination date. |
| 108 | cntrct_close_dt | zedv243_loan_charac | cntrct_close_dt | Copy. Contract close date. |
| 109 | repo_dt | zedv243_loan_charac | repo_dt | Copy. Repossession date. |
| 110 | bnkrp_dt | zedv243_loan_charac | bnkrp_dt | Copy. Bankruptcy date. |
| 111 | pyoff_am | zedv243_loan_charac | pyoff_am | Copy. Payoff amount. |
| 112 | cr_loss_am | zedv243_loan_charac | cr_loss_am | Copy. Credit loss amount. |
| 113 | repo_prncp_bal_am | zedv243_loan_charac | repo_prncp_bal_am | Copy. Principal balance at repo. |
| 114 | repo_auct_am | zedv243_loan_charac | repo_auct_am | Copy. Repo auction amount. |
| 115 | est_loss_am | zedv243_loan_charac | est_loss_am | Copy. Estimated loss. |
| 116 | repo_stat_cd | zedv243_loan_charac | repo_stat_cd | Copy. |
| 117 | repo_type_cd | zedv243_loan_charac | repo_type_cd | Copy. |
| 118 | acct_type_cd | zedv243_loan_charac | acct_type_cd | Copy. |
| 119 | recvr_mthd_cd | zedv243_loan_charac | recvr_mthd_cd | Copy. Recovery method. |
| 120 | chgoff_stat_cd | zedv243_loan_charac | chgoff_stat_cd | Copy. Charge-off status. |
| 121 | MonthsToRepo | derived | repo_dt, contract_date | `DATE_DIFF` in months from contract date to repo date. |
| 122 | effective_term | derived | cntrct_close_dt, contract_date | `DATE_DIFF` in months from contract date to contract close date. |
| 123 | MonthsToPayoff | derived | payoff_date, contract_date | `DATE_DIFF` in months from contract date to payoff date. |
