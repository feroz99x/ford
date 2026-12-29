-- Writes income_predictors in ml-cap-rv-uk-i-d-400.targetvar_pbi, same project and dataset as the target variable study.
-- Prod project ford-79452ee0d901173f33b139b6 is read-only here.
-- income_pred1 and income_pred2 are CTEs in this query. They are not written as tables.

CREATE SCHEMA IF NOT EXISTS `ml-cap-rv-uk-i-d-400.targetvar_pbi`
OPTIONS (
  location = 'US',
  description = 'Power BI table for the target variable study sample'
);

CREATE OR REPLACE TABLE `ml-cap-rv-uk-i-d-400.targetvar_pbi.income_predictors` AS
WITH income_pred1 AS (
  SELECT
    a.EDW_APPLCNT_NB, a.EDW_OFFR_NB, a.EFF_DT, a.EXPIR_DT, a.INC_PERD_CD, a.RENT_MTGE_PMT_AM,
    a.CNTRY_CD, a.OFAC_STAT_CD, a.emplr_nm, a.emplr_phn_nb, a.APPLCNT_AGE_NB, a.APPLCNT_CD, a.RELAT_CD,
    a.DPNDNT_NB, a.RSDNC_CD, a.RSDNC_MO_NB, a.RSDNC_MO_PREV_NB, a.EDUCT_CD, a.GRS_INC_AM, a.GRS_MO_INC_VRFY_AM,
    a.OTH_INC_AM, a.CO_BUS_CD, a.ORIG_BRANCH_CD, a.OFFR_DT, a.OFFR_SQNC_NB, a.BANK_ACCT_CD, a.almny_mo_pmt_am,
    LPAD(a.ZIP_CD, 5, '0') AS ZIP5, a.pce_cd,
    CASE WHEN a.GRS_MO_INC_VRFY_AM > 0 THEN 1 ELSE 0 END AS income_verified,
    CASE
      WHEN a.INC_PERD_CD = 'M' THEN a.GRS_INC_AM
      WHEN a.INC_PERD_CD = 'Y' THEN a.GRS_INC_AM / 12
      WHEN a.INC_PERD_CD = 'W' THEN a.GRS_INC_AM * 52 / 12
      ELSE NULL
    END AS income_target,
    CASE WHEN a.APPLCNT_CD = 'CO' THEN 1 ELSE 0 END AS coborrower,
    decis.cntrct_mo_term_nb, decis.EST_FIN_AM, decis.DECIS_CD, decis.POP_APPLCNT_PC,
    decis.veh_mo_pmt_am, decis.NEW_USED_CD,
    CASE
      WHEN decis.cntrct_mo_term_nb > 0 AND decis.cntrct_mo_term_nb < 30 THEN 24
      WHEN decis.cntrct_mo_term_nb >= 30 AND decis.cntrct_mo_term_nb < 42 THEN 36
      WHEN decis.cntrct_mo_term_nb >= 42 AND decis.cntrct_mo_term_nb < 54 THEN 48
      WHEN decis.cntrct_mo_term_nb >= 54 AND decis.cntrct_mo_term_nb < 66 THEN 60
      WHEN decis.cntrct_mo_term_nb >= 66 AND decis.cntrct_mo_term_nb < 78 THEN 72
      ELSE 84
    END AS termgrp
  FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv222_applcnt` AS a
  INNER JOIN `ford-79452ee0d901173f33b139b6.zedph1rv.zedv224_decision` AS decis
    ON a.edw_applcnt_nb = decis.edw_applcnt_nb
  WHERE a.expir_dt IS NULL
    AND decis.expir_dt IS NULL
    AND a.CNTRY_CD IN ('USA', 'CAN')
    AND a.offr_dt >= DATE '2021-01-01'
    AND a.offr_dt <= DATE '2026-10-31'
    AND a.INC_PERD_CD IN ('M', 'W', 'Y')
    AND a.applcnt_age_nb IS NOT NULL
),

income_pred2 AS (
  SELECT
    a.edw_offr_nb, a.APPLCNT1_CD, a.pop_score_nb, a.advnc_pc, a.pmt_to_inc_pc,
    a.fico_scr_nb, a.AUTO_TOO_NEW_CT, a.AUTO_DRGTRY_CT, a.auto_dlnqge30da_12mo_ct, a.cash_dpmt_am,
    a.cash_dpmt_sls_prce_pc, a.cash_dpmt_whsl_pc, a.whsl_nb_am, a.fin_whsl_pc,

    CASE
      WHEN a.pmt_to_inc_pc >= 0 AND a.pmt_to_inc_pc < 4 THEN '00-04'
      WHEN a.pmt_to_inc_pc >= 4 AND a.pmt_to_inc_pc < 8 THEN '04-08'
      WHEN a.pmt_to_inc_pc >= 8 AND a.pmt_to_inc_pc < 12 THEN '08-12'
      WHEN a.pmt_to_inc_pc >= 13 AND a.pmt_to_inc_pc < 16 THEN '13-16'
      ELSE '16+'
    END AS ptigrp,

    CASE
      WHEN a.fin_whsl_pc > 0 AND a.fin_whsl_pc < 80 THEN '000-079'
      WHEN a.fin_whsl_pc >= 80 AND a.fin_whsl_pc < 100 THEN '080-099'
      WHEN a.fin_whsl_pc >= 100 AND a.fin_whsl_pc < 113 THEN '100-112'
      WHEN a.fin_whsl_pc >= 113 AND a.fin_whsl_pc < 125 THEN '113-124'
      WHEN a.fin_whsl_pc >= 125 AND a.fin_whsl_pc < 140 THEN '125-139'
      WHEN a.fin_whsl_pc >= 140 AND a.fin_whsl_pc < 160 THEN '140-159'
      ELSE '160+'
    END AS LTVgrp,

    a.AUTO_STSFD_CT, a.AUTO_DELNQ_GE30DA_CT, a.AUTO_DELNQ_GE60DA_CT, a.AUTO_DELNQ_GE90DA_CT, a.REV_TOO_NEW_CT,
    a.OTH_TOO_NEW_CT, a.INQ_6MO_EXCLAUTO_7DA_CT, a.BNKRP_12MO_CT, a.BNKRP_GE13MO_CT, a.BNKRP_PBR_CT,
    a.GRNSH_6MO_CT, a.GRNSH_7_12MO_CT, a.GRNSH_GE13MO_CT, a.COLL_OVR200_GE13MO_CT, a.COLL_OVR200_6MO_CT,
    a.COLL_OVR200_7_12MO_CT, a.REV_DELNQ_GE30_DA_CT, a.OTH_DELNQ_GE30_DA_CT, a.TOTTRDLNDLNQGE30D6MO_CT, a.TAX_LIEN_MISC_CT,
    a.FIN_INQ_CT, a.CBYR_FIN_INQ_CT, a.TOT_INQ_6MO_CT, a.MJR_DRGT_TRDLN_CT, a.BNKRPFCLSRGRNSHLIEN_CT,
    a.CB_SCORE1_NB, a.AVG_TRADE_AGEMO_NB, a.REV_BTL_GE75_CT, a.REV_AVAIL_PC, a.CBYR_REV_AVAIL_PC,
    a.TOT_REV_ACCT_BAL_AM, a.TRDLN_CT, a.TOT_TRDLN_TOO_NEW_CT, a.ST_ABBR1_CD, a.auto_dlnqge30da_6mo_ct,
    a.lstupdt_dt, a.MO_ON_FILE_NB, a.OLD_TRDLN_AGE_NB, a.CBYR_OLD_TRDLN_AGE_NB, a.CBYR_OPEN_JDGMNT_CT,
    a.GRNSH_CD, a.NET_WRTH_AM, a.REV_BAL_CR_PC, a.REV_STSFD_CT, a.auto_dlnq_ge90da_ct,
    a.OTH_STSFD_CT, a.TOT_ACTV_TRADE_CT, a.TOT_CR_AVAIL_PC, a.TOT_SATSFC_TRDLN_CT, a.CBYR_REV_TOO_NEW_CT,
    b.TOT_CR_AM, b.TOT_MODEBT_AM, b.TOT_TRDLN_DEBT_AM, b.TOT_TRDLN_BAL_12MO_AM, b.REV_UTLZ_AM,
    b.MAX_AUTO_TRDLN_PMT_NB, b.CB_TRDLN_OS_BAL_AM, b.debt_cpcty_nb, b.cbyr_tot_offr_inq_ct,
    c.TOT_OPEN_MTGE_PMT_AM, c.TOT_OPN_AUTO_MAX_PMT_PC, c.CR_UTLZTN_CURR_AM, c.STDNT_CR_RATIO_PC, c.REV_CR_PYOFF_MO_CT,

    CASE
      WHEN a.pop_score_nb < 64.5 THEN 5
      WHEN a.pop_score_nb < 79.5 THEN 4
      WHEN a.pop_score_nb < 84.5 THEN 3
      WHEN a.pop_score_nb < 91.5 THEN 2
      WHEN a.pop_score_nb < 97.5 THEN 1
      WHEN a.pop_score_nb >= 97.5 THEN 0
    END AS tier,

    CASE
      WHEN a.fico_scr_nb < 350 THEN '000-349'
      WHEN a.fico_scr_nb >= 350 AND a.fico_scr_nb < 540 THEN '350-539'
      WHEN a.fico_scr_nb >= 540 AND a.fico_scr_nb < 580 THEN '540-579'
      WHEN a.fico_scr_nb >= 580 AND a.fico_scr_nb < 600 THEN '580-599'
      WHEN a.fico_scr_nb >= 600 AND a.fico_scr_nb < 620 THEN '600-619'
      WHEN a.fico_scr_nb >= 620 AND a.fico_scr_nb < 640 THEN '620-639'
      WHEN a.fico_scr_nb >= 640 AND a.fico_scr_nb < 660 THEN '640-659'
      WHEN a.fico_scr_nb >= 660 AND a.fico_scr_nb < 680 THEN '660-679'
      WHEN a.fico_scr_nb >= 680 AND a.fico_scr_nb < 700 THEN '680-699'
      WHEN a.fico_scr_nb >= 700 AND a.fico_scr_nb < 720 THEN '700-719'
      WHEN a.fico_scr_nb >= 720 AND a.fico_scr_nb < 760 THEN '720-759'
      WHEN a.fico_scr_nb >= 760 AND a.fico_scr_nb < 800 THEN '760-799'
      ELSE '800+'
    END AS ficogrp,

    CASE
      WHEN a.fico_scr_nb < 620 THEN '000-619'
      WHEN a.fico_scr_nb >= 620 AND a.fico_scr_nb < 719 THEN '620-719'
      ELSE '720+'
    END AS ficosegment

  FROM `ford-79452ee0d901173f33b139b6.zgrp03rv.zgrv455_orignt_scr_input1` AS a
  INNER JOIN `ford-79452ee0d901173f33b139b6.zgrp03rv.zgrv457_orignt_kbs_score1` AS b
    ON a.EDW_OFFR_NB = b.EDW_OFFR_NB
  INNER JOIN `ford-79452ee0d901173f33b139b6.zgrp03rv.zgrv458_orignt_kbs_score2` AS c
    ON a.EDW_OFFR_NB = c.EDW_OFFR_NB
  WHERE a.cntry_cd IN ('USA', 'CAN')
    AND a.cmmrcl_usage_in != 'Y'
    AND a.offr_dt >= DATE '2021-01-01'
    AND a.offr_dt <= DATE '2026-10-31'
    AND a.expir_dt IS NULL
    AND b.expir_dt IS NULL
    AND c.expir_dt IS NULL
)

SELECT
  a.EDW_APPLCNT_NB, a.EFF_DT, a.EXPIR_DT, a.INC_PERD_CD, a.ZIP5,
  a.CNTRY_CD, a.OFAC_STAT_CD, a.emplr_nm, a.APPLCNT_AGE_NB, a.APPLCNT_CD,
  a.DPNDNT_NB, a.RSDNC_CD, a.RSDNC_MO_NB, a.RSDNC_MO_PREV_NB, a.EDUCT_CD,
  a.GRS_INC_AM, a.GRS_MO_INC_VRFY_AM, a.OTH_INC_AM, a.CO_BUS_CD, a.ORIG_BRANCH_CD,
  a.OFFR_DT, a.OFFR_SQNC_NB, a.BANK_ACCT_CD, a.almny_mo_pmt_am, a.RENT_MTGE_PMT_AM,
  a.termgrp, a.income_target, a.coborrower, a.cntrct_mo_term_nb, a.EST_FIN_AM,
  a.DECIS_CD, a.POP_APPLCNT_PC, a.veh_mo_pmt_am, a.NEW_USED_CD, a.RELAT_CD,
  b.*,
  CASE WHEN b.fico_scr_nb IS NULL THEN 1 ELSE 0 END AS nobureau,
  CASE WHEN a.grs_mo_inc_vrfy_am > 0 THEN 1 ELSE 0 END AS verified_ind,
  a.income_target - a.grs_mo_inc_vrfy_am AS income_amtoverstated,
  CASE
    WHEN a.grs_mo_inc_vrfy_am > 0 THEN a.income_target / a.grs_mo_inc_vrfy_am - 1
    ELSE NULL
  END AS income_pctoverstated,
  CASE
    WHEN a.grs_mo_inc_vrfy_am <= 0 OR a.income_target <= 0 THEN NULL
    WHEN a.income_target / a.grs_mo_inc_vrfy_am > 1.25 THEN 1
    ELSE 0
  END AS overstated_25pct,
  CASE
    WHEN a.grs_mo_inc_vrfy_am <= 0 OR a.income_target <= 0 THEN NULL
    WHEN a.income_target / a.grs_mo_inc_vrfy_am > 1.50 THEN 1
    ELSE 0
  END AS overstated_50pct,
  CASE
    WHEN a.grs_mo_inc_vrfy_am <= 0 OR a.income_target <= 0 THEN NULL
    WHEN a.income_target / a.grs_mo_inc_vrfy_am < 0.75 THEN 1
    ELSE 0
  END AS understated_25pct,
  CASE
    WHEN a.grs_mo_inc_vrfy_am <= 0 OR a.income_target <= 0 THEN NULL
    WHEN a.income_target / a.grs_mo_inc_vrfy_am < 0.50 THEN 1
    ELSE 0
  END AS understated_50pct,
  CASE
    WHEN a.grs_mo_inc_vrfy_am <= 0 THEN NULL
    WHEN a.grs_mo_inc_vrfy_am > 0 AND a.grs_mo_inc_vrfy_am < 1000 THEN 1
    ELSE 0
  END AS verified_lt_1000,
  CASE
    WHEN a.grs_mo_inc_vrfy_am <= 0 THEN NULL
    WHEN a.veh_mo_pmt_am >= a.grs_mo_inc_vrfy_am AND a.grs_mo_inc_vrfy_am > 0 THEN 1
    ELSE 0
  END AS verified_le_pmt
FROM income_pred1 AS a, income_pred2 AS b
WHERE a.edw_offr_nb = b.edw_offr_nb
  AND a.income_target >= 1000
  AND a.income_target <= 55000;
