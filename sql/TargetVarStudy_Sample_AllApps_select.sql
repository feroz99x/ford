-- Writes the dashboard table in ml-cap-rv-uk-i-d-400.targetvar_pbi.
-- Prod project ford-79452ee0d901173f33b139b6 is read-only here. Do not create this table there.
-- Do not write this table into zedph1rv, zedph1rd, or zgrp03rv.
-- If this location does not match the existing targetvar_pbi dataset, change US to that dataset's location.
--
-- The old kshiel10_test target is not used:
-- DROP TABLE IF EXISTS
--   `ford-b116c2d6cd9b4cadec4482b8.kshiel10_test.TargetVarStudy_Sample_AllApps`;
-- CREATE TABLE `ford-b116c2d6cd9b4cadec4482b8.kshiel10_test.TargetVarStudy_Sample_AllApps` AS

CREATE SCHEMA IF NOT EXISTS `ml-cap-rv-uk-i-d-400.targetvar_pbi`
OPTIONS (
  location = 'US',
  description = 'Power BI table for the target variable study sample'
);

CREATE OR REPLACE TABLE `ml-cap-rv-uk-i-d-400.targetvar_pbi.TargetVarStudy_Sample_AllApps` AS
WITH
  params AS (
    SELECT
      DATE '2021-01-01' AS start_date,
      DATE '2026-10-31' AS end_date,
      DATE '2021-01-01' AS broad_start_date,
      DATE '2026-10-31' AS broad_end_date
    ),
 
  LatestOffering AS (
    SELECT
      f.edw_offr_nb,
      f.offr_dt,
        FORMAT_DATE('%Y%m', f.offr_dt) AS VINTAGE_OFFER,
        CASE WHEN f.offr_dt >= DATE '2025-05-01' THEN 'TNTR'
             WHEN f.offr_dt >= DATE '2024-07-01' THEN 'OOT'
             WHEN RAND() < 0.75 THEN 'DEV'
             ELSE 'HLD'
        END AS SAMPLE,
        CASE WHEN f.offr_dt >= DATE '2025-11-01' THEN 'TNTR'
             WHEN f.offr_dt >= DATE '2025-05-01' THEN 'OOT'
             WHEN RAND() < 0.75 THEN 'DEV'
             ELSE 'HLD'
        END AS SAMPLE_POP0,
      f.eca_aprv_in,
      f.offr_sqnc_nb,
      f.orig_branch_cd,
      f.orig_fin_am as offer_fin_am,
      f.offr_src_cd,
      t.new_used_cd AS offer_new_used_cd,
      f.purc_dt,
	       CAST(CASE WHEN f.purc_dt IS NULL THEN 0 ELSE 1 END AS FLOAT64) AS purchased,
        FORMAT_DATE('%Y%m', f.purc_dt) AS VINTAGE_PURCHASE,
      t.offr_apr_pc,
      TRIM(t.vin_serial_nb) AS offer_vin,
	     t.whsl_nb_am as offer_whsl_am,
	     CASE
	       WHEN t.whsl_nb_am > 0
	        AND f.orig_fin_am > 0
	       THEN f.orig_fin_am / t.whsl_nb_am
	       ELSE NULL
	     END AS offer_LTV,
      t.veh_mo_pmt_am AS pmt_am,
	     t.prod_cd as offer_prod_cd,
	     t.cpo_in,
      CASE
        WHEN t.prod_cd = 1 THEN 'Retail'
        WHEN t.prod_cd = 2 THEN 'Lease'
        WHEN t.prod_cd = 5 THEN 'TRAC'
        ELSE 'Other'
      END AS offer_product_type,
      CASE
        WHEN
          ((191 <= OFFR_SRC_CD AND OFFR_SRC_CD <= 220)
            OR OFFR_SRC_CD IN (257, 256, 259, 262, 265, 266))
          THEN 'Internet'
        ELSE 'Non-Internet'
      END AS offer_source_category
    FROM
      (
        SELECT
          f.*,
          ROW_NUMBER()
            OVER (PARTITION BY f.edw_offr_nb ORDER BY f.offr_sqnc_nb DESC)
            AS f_rn
        FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv220_offering` AS f
        WHERE
          f.expir_dt IS NULL
          AND f.co_bus_cd < 3
          AND UPPER(RTRIM(f.del_cd)) != 'Y'
          AND UPPER(RTRIM(f.rewrt_trnsf_cd)) != 'F'
      ) f
    INNER JOIN
      (
        SELECT
          t.*,
          ROW_NUMBER()
            OVER (
              PARTITION BY t.edw_offr_nb
              ORDER BY t.offr_sqnc_nb DESC, t.offr_term_sqnc_nb DESC
            ) AS t_rn
        FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv221_offering_term` AS t
        WHERE t.expir_dt IS NULL AND UPPER(RTRIM(t.del_cd)) != 'Y'
      ) t
      ON
        f.edw_offr_nb = t.edw_offr_nb
        AND f.offr_dt = t.offr_dt
        AND f.offr_sqnc_nb = t.offr_sqnc_nb
        AND f.orig_branch_cd = t.orig_branch_cd
        AND t.t_rn = 1
    CROSS JOIN params
    WHERE f.f_rn = 1 and f.orig_branch_cd != 'IB' and
          f.offr_src_cd not in (3,261,264) and
          f.offr_dt>=params.start_date and f.offr_dt<=params.end_date
  ),
 
  LatestDecision AS (
    SELECT
      d.edw_offr_nb,
      d.offr_dt as poffrdt,
	     d.orig_branch_cd AS porigbr,
	     CASE UPPER(RTRIM(d.orig_branch_cd))
	       WHEN 'DD' THEN 'Dallas'
	       WHEN 'DR' THEN 'Houston'
	       WHEN 'EK' THEN 'Kansas City'
	       WHEN 'CE' THEN 'Memphis'
	       WHEN 'CF' THEN 'Atlanta'
	       WHEN 'CH' THEN 'Charlotte'
	       WHEN 'CC' THEN 'Orlando'
	       WHEN 'JT' THEN 'Washington DC'
	       WHEN 'JK' THEN 'Boston'
	       WHEN 'JQ' THEN 'New York'
	       WHEN 'BA' THEN 'Philadelphia'
	       WHEN 'BP' THEN 'Pittsburgh'
	       WHEN 'AC' THEN 'Chicago'
	       WHEN 'AE' THEN 'Detroit'
	       WHEN 'AD' THEN 'Cincinnati'
	       WHEN 'EA' THEN 'Twin Cities'
	       WHEN 'EQ' THEN 'Denver'
	       WHEN 'NA' THEN 'Los Angeles'
	       WHEN 'FP' THEN 'Phoenix'
	       WHEN 'FK' THEN 'San Francisco'
	       WHEN 'FS' THEN 'Seattle'
	       ELSE d.orig_branch_cd
	     END AS branch_nm,
      d.offr_sqnc_nb AS poffrseq,
      d.decis_sqnc_nb,
      d.co_bus_cd AS pcobuscd,
      d.fin_label_cd,
      d.decis_cd,
        CASE WHEN d.decis_cd = 'A' THEN 'Approve'
             WHEN d.decis_cd = 'C' THEN 'Condition'
             WHEN d.decis_cd = 'R' THEN 'Reject'
             WHEN d.decis_cd = 'P' THEN 'Pending'
             ELSE NULL
        END AS credit_decision,
 
      d.new_used_cd AS decis_new_used_cd,
        CASE WHEN d.new_used_cd IN ('N') THEN 'New' ELSE 'Used' END AS decis_newused_ind,
      d.veh_mdl_yr,
        LEAST(12, GREATEST(0, EXTRACT(YEAR FROM d.offr_dt) - d.veh_mdl_yr)) AS decis_vehage,
        case when LEAST(12, GREATEST(0, EXTRACT(YEAR FROM d.offr_dt) - d.veh_mdl_yr)) IS NULL then 'NULL'
             when LEAST(12, GREATEST(0, EXTRACT(YEAR FROM d.offr_dt) - d.veh_mdl_yr))<=1 then '0-1 yr'
             when LEAST(12, GREATEST(0, EXTRACT(YEAR FROM d.offr_dt) - d.veh_mdl_yr))<=3 then '2-3 yr'
             when LEAST(12, GREATEST(0, EXTRACT(YEAR FROM d.offr_dt) - d.veh_mdl_yr))<=6 then '4-6 yr'
             when LEAST(12, GREATEST(0, EXTRACT(YEAR FROM d.offr_dt) - d.veh_mdl_yr))<=9 then '7-9 yr'
             else '10+ yr'
        END as decis_vagegrp,
 
      d.cb_score_nb AS fico,
        case when d.cb_score_nb<300 or d.cb_score_nb IS NULL then 'No Hit'
            when d.cb_score_nb<620 then '300-619'
            when d.cb_score_nb<660 then '620-659'
            when d.cb_score_nb<720 then '660-719'
            else '720+' end as ficosegment,
        CASE WHEN d.cb_score_nb >= 300 THEN cb_score_nb ELSE NULL END AS FICOscore,
        CASE WHEN d.cb_score_nb < 300 THEN 1 ELSE 0 END AS NoHit,
 
      d.cntrct_mo_term_nb AS decis_term,
        case when d.cntrct_mo_term_nb <= 25 then 24
        when d.cntrct_mo_term_nb <= 37 then 36
        when d.cntrct_mo_term_nb <= 49 then 48
        when d.cntrct_mo_term_nb <= 61 then 60
        when d.cntrct_mo_term_nb <= 67 then 66
        when d.cntrct_mo_term_nb <= 73 then 72
        when d.cntrct_mo_term_nb <= 76 then 75
        when d.cntrct_mo_term_nb <= 87 then 84
        else 96 end as decis_termgrp,
      d.veh_mo_pmt_am AS decis_monthly_payment,
      a.pop_applcnt_pc AS offer_pop,
        a.rsvp_level_nb AS offer_tier,
      d.pop_applcnt_pc AS decis_pop,
        d.rsvp_level_nb AS decis_tier,
      d.decis_am AS decis_amtfin,
 
      a.edw_applcnt_nb,
      a.applcnt_type_cd,
        CASE WHEN a.applcnt_type_cd = 1 THEN 'Consumer'
             WHEN a.applcnt_type_cd IN (2, 3, 4, 5) THEN 'Commercial'
             ELSE 'N/A'
        END AS cons_cmrcl_ind,
      CASE WHEN a.applcnt_age_nb < 18 OR a.applcnt_age_nb > 99 THEN NULL
           ELSE a.applcnt_age_nb
      END AS applicant_age,
      a.cntry_cd
 
    FROM
      (
        SELECT
          d.*,
          ROW_NUMBER()
            OVER (
              PARTITION BY d.edw_offr_nb
              ORDER BY d.offr_sqnc_nb DESC, d.decis_sqnc_nb DESC
            ) AS d_rn
        FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv224_decision` AS d
        CROSS JOIN params
        WHERE
          d.expir_dt IS NULL
          AND d.co_bus_cd < 3
          AND UPPER(RTRIM(d.del_cd)) != 'Y'
          AND UPPER(RTRIM(d.decis_cd)) != 'P'
          AND d.offr_dt >= params.start_date
          AND d.offr_dt <= params.end_date
      ) d
    INNER JOIN
      (
        SELECT
          a.*,
          ROW_NUMBER()
            OVER (PARTITION BY a.edw_offr_nb ORDER BY a.offr_sqnc_nb DESC)
            AS a_rn
        FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv222_applcnt` AS a
        WHERE a.expir_dt IS NULL AND UPPER(RTRIM(a.applcnt_cd)) = 'PR'
      ) a
      ON
        d.edw_offr_nb = a.edw_offr_nb
        AND d.offr_dt = a.offr_dt
        AND d.offr_sqnc_nb = a.offr_sqnc_nb
        AND d.orig_branch_cd = a.orig_branch_cd
        AND a.a_rn = 1
    CROSS JOIN params
	   WHERE d.d_rn = 1 and a.cntry_cd IN ('USA', 'CAN') and
          d.orig_branch_cd != 'IB' and
          d.offr_dt>=params.start_date and d.offr_dt<=params.end_date
  ),
 
  CoBuyerIndicator AS (
    SELECT
      a.edw_offr_nb,
      CASE
        WHEN
          MAX(CASE WHEN UPPER(RTRIM(a.applcnt_cd)) = 'CO' THEN 1 ELSE 0 END) = 1
          THEN 'Joint'
        ELSE 'Individual'
        END AS app_joint_indiv
    FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv222_applcnt` a
    WHERE a.expir_dt IS NULL
    GROUP BY a.edw_offr_nb
  ),
 
  cbatts as (
    SELECT atts1.edw_offr_nb,
      atts1.fico_scr_nb,
      atts1.cbyr_fico_scr_nb,
      atts1.cntrct_mo_term_nb,
      atts1.advnc_pc,
      atts1.pmt_to_inc_pc,
        atts1.grs_mo_inc_am,
        atts1.veh_mo_pmt_am,
      atts1.cop_in,
      atts1.veh_age_nb,
      atts1.tot_dpmt_am,
      atts1.veh_price_am,
      atts1.mfr_rbt1_am,
        case when LEAST(12, GREATEST(0, atts1.veh_age_nb)) IS NULL then 'NULL'
             when LEAST(12, GREATEST(0, atts1.veh_age_nb))<=1 then '0-1 yr'
             when LEAST(12, GREATEST(0, atts1.veh_age_nb))<=3 then '2-3 yr'
             when LEAST(12, GREATEST(0, atts1.veh_age_nb))<=6 then '4-6 yr'
             when LEAST(12, GREATEST(0, atts1.veh_age_nb))<=9 then '7-9 yr'
             else '10+ yr'
        END as vagegrp,
      atts1.cmmrcl_usage_in,
      atts2.log_pmt_to_inc_tatt_pc,
      atts2.log_net_advnc_tatt_pc,
      atts2.log_advnc_pc
  FROM `ford-79452ee0d901173f33b139b6.zgrp03rv.zgrv455_orignt_scr_input1` as atts1
    INNER JOIN `ford-79452ee0d901173f33b139b6.zgrp03rv.zgrv456_orignt_scr_input2` as atts2
    ON atts1.edw_offr_nb = atts2.edw_offr_nb
  CROSS JOIN params
  WHERE atts1.eff_dt>=params.start_date and atts1.eff_dt<=params.end_date
	     and atts1.cntry_cd IN ('USA', 'CAN')
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY atts1.edw_offr_nb
    ORDER BY
      IF(atts1.score_crtr_sqnc_nb = 0, 9999, atts1.score_crtr_sqnc_nb) DESC,
      atts1.quot_sqnc_nb ASC,
      atts1.eff_dt DESC
    ) = 1
  ORDER BY atts1.edw_offr_nb
  ),

  ftb_proxy_data AS (
    SELECT
      edw_offr_nb, pmt_to_inc_pc, veh_mo_pmt_am, grs_inc_am, unpd_bal_aquis_cost_am, advnc_pc, whsl_nb_am,
      CASE
        WHEN auto_too_new_ct = 0 AND auto_stsfd_ct = 0 AND auto_delnq_ge30da_ct = 0 AND auto_drgtry_ct = 0 THEN 'Y'
        ELSE 'N'
      END AS ftb_proxy
    FROM `ford-79452ee0d901173f33b139b6.zgrp03rv.zgrv455_orignt_scr_input1`
    CROSS JOIN params
    WHERE expir_dt IS NULL AND offr_dt BETWEEN params.broad_start_date AND params.broad_end_date
    QUALIFY ROW_NUMBER() OVER (PARTITION BY edw_offr_nb ORDER BY CASE WHEN score_crtr_sqnc_nb = 0 THEN 9999 ELSE score_crtr_sqnc_nb END DESC) = 1
  ),

  PurchasedAccounts AS (
    SELECT
      p.edw_offr_nb,
      p.edw_acct_nb,
      p.cust_acct_nb,
      p.cash_dpmt_am,
      p.prod_cd,
        CASE
          WHEN p.prod_cd = 1 THEN 'Retail'
          WHEN p.prod_cd = 2 THEN 'Lease'
          WHEN p.prod_cd = 5 THEN 'TRAC'
          ELSE 'Other'
        END AS product_type,
      p.acct_stat_cd,
      p.fcorig_pmtschdl_am,      
      p.trdin_whsl_nb_am,
      p.net_trdin_am,
      p.whsl_nb_am,
      p.dlr_rbt_am,
      p.mfr_rbt_am,
      CASE WHEN p.acct_stat_cd = 24 THEN 'Yes' ELSE 'No' END AS cancel_ind,
      al.orig_mo_term_nb,
        case when al.orig_mo_term_nb <= 25 then 24
        when al.orig_mo_term_nb <= 37 then 36
        when al.orig_mo_term_nb <= 49 then 48
        when al.orig_mo_term_nb <= 61 then 60
        when al.orig_mo_term_nb <= 67 then 66
        when al.orig_mo_term_nb <= 73 then 72
        when al.orig_mo_term_nb <= 76 then 75
        when al.orig_mo_term_nb <= 87 then 84
        else 96 end as termgrp,
      al.cntrct_apr_pc,
      rt.disc_advpct,
      rt.disc_amtfin,
      v.new_used_cd,
      CASE WHEN v.new_used_cd='N' then 'New' ELSE 'Used' END as newused_ind,
	     v.FCVEH_MDL_CD,
	     v.FCVEH_MDL_ABBR_DS,
	     v.FCVEH_MAKE_ABBR_DS,
	     CASE
	       WHEN UPPER(RTRIM(v.FCVEH_MDL_ABBR_DS)) IN ('FUSION', 'FOCUS') THEN 'Fusion/Focus'
	       WHEN UPPER(RTRIM(v.FCVEH_MDL_ABBR_DS)) IN ('MAVRCK', 'MAVERC', 'MAVERI') THEN 'MAVERICK'
	       WHEN UPPER(RTRIM(v.FCVEH_MDL_ABBR_DS)) IN ('MUSTAN', 'MUSTG') THEN 'MUSTANG'
	       WHEN UPPER(RTRIM(v.FCVEH_MDL_ABBR_DS)) IN ('NAUT', 'NAUTIL') THEN 'NAUTILUS'
	       WHEN UPPER(RTRIM(v.FCVEH_MDL_ABBR_DS)) IN ('NAVIGA', 'NAVIG') THEN 'NAVIGATOR'
	       WHEN UPPER(RTRIM(v.FCVEH_MDL_ABBR_DS)) IN ('RANGR', 'RANGER') THEN 'RANGER'
	       WHEN UPPER(RTRIM(v.FCVEH_MDL_ABBR_DS)) IN ('T150', 'T250', 'T350', 'T350HD', 'TRAN C') THEN 'Txxx/TRAN C'
	       ELSE v.FCVEH_MDL_ABBR_DS
	     END AS vehicle_model,
    FROM
      (
        SELECT
          p.*,
          ROW_NUMBER()
            OVER (PARTITION BY p.edw_offr_nb ORDER BY p.purc_dt DESC) AS p_rn
        FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv227_pre_auto_loan` AS p
        WHERE
          p.acct_stat_cd >= 9
          AND p.expir_dt IS NULL
          AND p.co_bus_cd < 3
          AND UPPER(RTRIM(p.del_cd)) != 'Y'
          AND UPPER(RTRIM(p.rewrt_trnsf_cd)) != 'F'
      ) p
    LEFT JOIN
      (
        SELECT
          edw_acct_nb,
          orig_mo_term_nb,
          cntrct_apr_pc,
          ROW_NUMBER()
            OVER (PARTITION BY edw_acct_nb ORDER BY expir_dt DESC NULLS FIRST)
            AS al_rn
        FROM `ford-79452ee0d901173f33b139b6.zedph1rd.zedt214_auto_loan`
        WHERE expir_dt IS NULL
      ) al
      ON p.edw_acct_nb = al.edw_acct_nb AND al.al_rn = 1
    LEFT JOIN
      (
        SELECT
          cust_acct_nb,
          advnc_pc AS disc_advpct,
          orig_fin_am AS disc_amtfin,
          ROW_NUMBER()
            OVER (PARTITION BY cust_acct_nb ORDER BY expir_dt DESC NULLS FIRST)
            AS rt_rn
        FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv228_pre_retail_acct`
        WHERE expir_dt IS NULL AND co_bus_cd < 3
      ) rt
      ON p.cust_acct_nb = rt.cust_acct_nb AND rt.rt_rn = 1
    LEFT JOIN
      (
        SELECT
	         cust_acct_nb,
	         new_used_cd,
	         FCVEH_MDL_CD,
	         FCVEH_MDL_ABBR_DS,
	         FCVEH_MAKE_ABBR_DS,
	         ROW_NUMBER()
	           OVER (PARTITION BY cust_acct_nb ORDER BY expir_dt DESC NULLS FIRST)
	           AS v_rn
	       FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv017_pre_vehicle`
	       WHERE expir_dt IS NULL
	     ) v
	     ON p.cust_acct_nb = v.cust_acct_nb AND v.v_rn = 1
  ),
 
  SubvenedData AS (
    SELECT
      s.edw_acct_nb,
      MAX(
        CASE
          WHEN UPPER(RTRIM(s.sbvntn_stat_cd)) IN ('Y', 'R') THEN 'Yes'
          ELSE 'No'
          END) AS subvened_flag
    FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv268_pre_acct_subvntn` AS s
    WHERE s.expir_dt IS NULL
    GROUP BY s.edw_acct_nb
  ),
 
  firstdqs AS (
  SELECT
    dqs.edw_acct_nb,
    MAX(dqs.cntrct_dt) AS contract_date,
    MIN(CASE WHEN dqs.pastdue_grp_nb >= 31 THEN dqs.bus_cycl_dt END) AS first31dq_date,
    MIN(CASE WHEN dqs.pastdue_grp_nb >= 61 THEN dqs.bus_cycl_dt END) AS first61dq_date,
    MIN(CASE WHEN dqs.pastdue_grp_nb >= 91 THEN dqs.bus_cycl_dt END) AS first91dq_date
  FROM `ford-f37698d86dd9a2ef9fd3aaee.zgrpu3rv.zgrv500_coll_scoring_base_na` AS dqs
  CROSS JOIN params
  WHERE substr(dqs.akey, 1, 5) = '48063'
    AND dqs.cntrct_dt >= params.start_date
    AND dqs.cntrct_dt <= params.end_date
  GROUP BY dqs.edw_acct_nb
),

  gap_293 AS (
    SELECT cust_acct_nb, SUM(acctchg_orig_am) AS prem_gap
    FROM (
      SELECT
        cust_acct_nb, acctchg_cd, acctchg_orig_am, eff_dt,
        COALESCE(
          MAX(CASE WHEN expir_dt IS NULL THEN eff_dt END) OVER (PARTITION BY cust_acct_nb),
          MAX(eff_dt) OVER (PARTITION BY cust_acct_nb)
        ) AS target_eff_dt,
        ROW_NUMBER() OVER (
          PARTITION BY cust_acct_nb, eff_dt, CAST(acctchg_orig_am AS NUMERIC)
          ORDER BY CASE WHEN expir_dt IS NULL THEN 0 ELSE 1 END,
                   CASE WHEN acctchg_cd = 73 THEN 2 ELSE 1 END
        ) AS rn
      FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv293_acct_charge_addon`
      WHERE acctchg_cd IN (73, 74) AND acctchg_orig_am > 0
    )
    WHERE eff_dt = target_eff_dt AND rn = 1
    GROUP BY cust_acct_nb
  ),

  gap_209 AS (
    SELECT cust_acct_nb, SUM(loan_chg_orig_am) AS prem_gap_lc
    FROM (
      SELECT
        cust_acct_nb, loan_chg_cd, loan_chg_orig_am, eff_dt,
        COALESCE(
          MAX(CASE WHEN expir_dt IS NULL THEN eff_dt END) OVER (PARTITION BY cust_acct_nb),
          MAX(eff_dt) OVER (PARTITION BY cust_acct_nb)
        ) AS target_eff_dt,
        ROW_NUMBER() OVER (
          PARTITION BY cust_acct_nb, eff_dt, CAST(loan_chg_orig_am AS NUMERIC)
          ORDER BY CASE WHEN expir_dt IS NULL THEN 0 ELSE 1 END,
                   CASE WHEN loan_chg_cd = 73 THEN 2 ELSE 1 END
        ) AS rn
      FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv209_loan_charge`
      WHERE loan_chg_cd IN (73, 74) AND loan_chg_orig_am > 0
    )
    WHERE eff_dt = target_eff_dt AND rn = 1
    GROUP BY cust_acct_nb
  ),

  gap_prem AS (
    SELECT
      COALESCE(a.cust_acct_nb, b.cust_acct_nb) AS cust_acct_nb,
      SAFE_CAST(COALESCE(NULLIF(a.prem_gap, 0), NULLIF(b.prem_gap_lc, 0)) AS FLOAT64) AS prem_gap
    FROM gap_293 AS a
    FULL OUTER JOIN gap_209 AS b
      USING (cust_acct_nb)
  ),

finhist AS (
    SELECT
      edw_acct_nb, min(case when chg_off_mtd_am>0 then eff_dt else null end) as chgoff_date,
      sum(case when chg_off_mtd_am>0 then chg_off_mtd_am else 0 end) as sum_chgoff_mtd,
      min(case when prncp_os_am=0 then eff_dt else null end) as inact_date,
      min(case when prncp_os_am>0 then prncp_os_am else null end) as min_nonzero_balance,
        -- The plan is to use this field as the EAD for defaults.  
        -- For non-defaults it is the balance paid off on the last payment.
      max(tot_pmt_made_am) as payments_made_amt,
      max(tot_pmt_made_ct) as payments_made_count,
      max(fcint_rcve_tot_am) as int_pmnts_made_amt
    FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv244_financial_history`
    WHERE eff_dt >= '2021-01-01'
    GROUP BY edw_acct_nb
  ),
 
  dispos AS (
    SELECT edw_acct_nb,
          PYOFF_DT AS payoff_date, TRMNT_dt, cntrct_close_dt, repo_dt, bnkrp_dt,
          pyoff_am, cr_loss_am, repo_prncp_bal_am, repo_auct_am, est_loss_am,
          repo_stat_cd, repo_type_cd, acct_type_cd, recvr_mthd_cd,
          chgoff_stat_cd
    FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv243_loan_charac`
    WHERE EXPIR_DT IS NULL
    QUALIFY ROW_NUMBER() OVER(PARTITION BY edw_acct_nb ORDER BY eff_dt DESC) = 1
  ),
 
  offer_decision AS (
    SELECT
      offer.*,
      decis.* EXCEPT (edw_offr_nb),
	     CAST(CASE
	       WHEN decis.credit_decision = 'Approve' OR offer.purchased = 1 THEN 1
	       ELSE 0
	     END AS FLOAT64) AS approved,
      cob.* EXCEPT (edw_offr_nb)
    FROM LatestOffering AS offer
    INNER JOIN LatestDecision AS decis
      ON offer.edw_offr_nb = decis.edw_offr_nb
    INNER JOIN CobuyerIndicator AS cob
      ON offer.edw_offr_nb = cob.edw_offr_nb
	   WHERE decis.cntry_cd IN ('USA', 'CAN')
    QUALIFY ROW_NUMBER() OVER (
      PARTITION BY offer.edw_offr_nb
      ORDER BY offer.purchased, decis.decis_cd
      -- Add a unique tie-breaker that reflects your intended selection.
    ) = 1
  ),

  income_primary AS (
    SELECT
      a.edw_offr_nb,
      a.GRS_INC_AM AS income_grs_inc_am,
      a.GRS_MO_INC_VRFY_AM AS grs_mo_inc_vrfy_am,
      CASE
        WHEN a.INC_PERD_CD = 'M' THEN a.GRS_INC_AM
        WHEN a.INC_PERD_CD = 'Y' THEN a.GRS_INC_AM / 12
        WHEN a.INC_PERD_CD = 'W' THEN a.GRS_INC_AM * 52 / 12
        ELSE NULL
      END AS income_target,
      CASE WHEN a.GRS_MO_INC_VRFY_AM > 0 THEN 1 ELSE 0 END AS verified_ind
    FROM `ford-79452ee0d901173f33b139b6.zedph1rv.zedv222_applcnt` AS a
    CROSS JOIN params
    WHERE a.expir_dt IS NULL
      AND UPPER(RTRIM(a.applcnt_cd)) = 'PR'
      AND a.cntry_cd IN ('USA', 'CAN')
      AND a.offr_dt >= params.start_date
      AND a.offr_dt <= params.end_date
    QUALIFY ROW_NUMBER() OVER (PARTITION BY a.edw_offr_nb ORDER BY a.offr_sqnc_nb DESC) = 1
  )
 
--- Begin main query
SELECT
  od.*,
  cbatts.* EXCEPT (edw_offr_nb),
  ftb.ftb_proxy,
  purch.* EXCEPT (edw_offr_nb),
  subv.* EXCEPT (edw_acct_nb),
  dq.* EXCEPT (edw_acct_nb),
  DATE_DIFF(dq.first31dq_date, dq.contract_date, MONTH) AS months_to_first31dq,
  DATE_DIFF(dq.first61dq_date, dq.contract_date, MONTH) AS months_to_first61dq,
  DATE_DIFF(dq.first91dq_date, dq.contract_date, MONTH) AS months_to_first91dq,
  fin.* EXCEPT (edw_acct_nb),
  dispo.* EXCEPT (edw_acct_nb),
  DATE_DIFF(dispo.repo_dt, dq.contract_date, MONTH) AS MonthsToRepo,
  DATE_DIFF(dispo.cntrct_close_dt, dq.contract_date, MONTH) AS effective_term,
  DATE_DIFF(dispo.payoff_date, dq.contract_date, MONTH) AS MonthsToPayoff,
  gap.prem_gap,
  inc.income_grs_inc_am,
  inc.grs_mo_inc_vrfy_am,
  inc.income_target,
  inc.verified_ind,
  CASE
    WHEN inc.grs_mo_inc_vrfy_am > 0 THEN inc.income_target / inc.grs_mo_inc_vrfy_am - 1
    ELSE NULL
  END AS income_pctoverstated,
  CASE
    WHEN inc.grs_mo_inc_vrfy_am <= 0 OR inc.income_target <= 0 THEN NULL
    WHEN inc.income_target / inc.grs_mo_inc_vrfy_am > 1.25 THEN 1
    ELSE 0
  END AS overstated_25pct,
  CASE
    WHEN inc.grs_mo_inc_vrfy_am <= 0 OR inc.income_target <= 0 THEN NULL
    WHEN inc.income_target / inc.grs_mo_inc_vrfy_am > 1.50 THEN 1
    ELSE 0
  END AS overstated_50pct,
  CASE
    WHEN inc.grs_mo_inc_vrfy_am <= 0 OR inc.income_target <= 0 THEN NULL
    WHEN inc.income_target / inc.grs_mo_inc_vrfy_am < 0.75 THEN 1
    ELSE 0
  END AS understated_25pct,
  CASE
    WHEN inc.grs_mo_inc_vrfy_am <= 0 OR inc.income_target <= 0 THEN NULL
    WHEN inc.income_target / inc.grs_mo_inc_vrfy_am < 0.50 THEN 1
    ELSE 0
  END AS understated_50pct,
  CASE
    WHEN od.pmt_am > 0
     AND od.offer_fin_am > 0
     AND od.decis_term > 0
     AND (od.decis_term * od.pmt_am - od.offer_fin_am) > 0
    THEN EXP(
      0.59804
      + -0.32828 * LOG((od.decis_term * od.pmt_am) / od.offer_fin_am)
      + 0.021347 * LOG(od.decis_term)
      + 1.00286 * LOG(((od.decis_term * od.pmt_am - od.offer_fin_am) / od.offer_fin_am) / (od.decis_term / 12))
    )
    ELSE NULL
  END AS estimated_apr,
  CASE
    WHEN od.pmt_am > 0
     AND od.offer_fin_am > 0
     AND od.decis_term > 0
     AND (od.decis_term * od.pmt_am - od.offer_fin_am) > 0
     AND EXP(
      0.59804
      + -0.32828 * LOG((od.decis_term * od.pmt_am) / od.offer_fin_am)
      + 0.021347 * LOG(od.decis_term)
      + 1.00286 * LOG(((od.decis_term * od.pmt_am - od.offer_fin_am) / od.offer_fin_am) / (od.decis_term / 12))
    ) >= 0.0
     AND EXP(
      0.59804
      + -0.32828 * LOG((od.decis_term * od.pmt_am) / od.offer_fin_am)
      + 0.021347 * LOG(od.decis_term)
      + 1.00286 * LOG(((od.decis_term * od.pmt_am - od.offer_fin_am) / od.offer_fin_am) / (od.decis_term / 12))
    ) < 0.35
    THEN EXP(
      0.59804
      + -0.32828 * LOG((od.decis_term * od.pmt_am) / od.offer_fin_am)
      + 0.021347 * LOG(od.decis_term)
      + 1.00286 * LOG(((od.decis_term * od.pmt_am - od.offer_fin_am) / od.offer_fin_am) / (od.decis_term / 12))
    ) * 100
    ELSE NULL
  END AS apr_estimate_final
FROM offer_decision AS od
LEFT JOIN cbatts
  ON od.edw_offr_nb = cbatts.edw_offr_nb
LEFT JOIN ftb_proxy_data AS ftb
  ON od.edw_offr_nb = ftb.edw_offr_nb
LEFT JOIN PurchasedAccounts AS purch
  ON od.edw_offr_nb = purch.edw_offr_nb
LEFT JOIN SubvenedData AS subv
  ON purch.edw_acct_nb = subv.edw_acct_nb
LEFT JOIN firstdqs AS dq
  ON purch.edw_acct_nb = dq.edw_acct_nb
LEFT JOIN finhist AS fin
  ON purch.edw_acct_nb = fin.edw_acct_nb
LEFT JOIN dispos AS dispo
  ON purch.edw_acct_nb = dispo.edw_acct_nb
LEFT JOIN gap_prem AS gap
  ON purch.cust_acct_nb = gap.cust_acct_nb
LEFT JOIN income_primary AS inc
  ON od.edw_offr_nb = inc.edw_offr_nb
ORDER BY od.edw_offr_nb;
