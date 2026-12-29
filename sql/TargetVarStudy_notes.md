# Target variable study notes

These notes cover the study table, the income table, and the dashboard filters. They do not add a Ford code-book meaning beyond what the SQL does.

## Tables

| Table | Role |
| --- | --- |
| `ml-cap-rv-uk-i-d-400.targetvar_pbi.TargetVarStudy_Sample_AllApps` | One row per application. The Power BI report reads this table. |
| `ml-cap-rv-uk-i-d-400.targetvar_pbi.income_predictors` | Income verification and stated-versus-verified income. Not joined into the study table. |

Prod project `ford-79452ee0d901173f33b139b6` is read-only. Both tables are written in `ml-cap-rv-uk-i-d-400.targetvar_pbi`.

The study window is 1 January 2021 through 31 October 2026. Country is USA or Canada.

## Vehicle model

The booked vehicle comes from `ford-79452ee0d901173f33b139b6.zedph1rv.zedv017_pre_vehicle`, one current row per `cust_acct_nb`.

`FCVEH_MDL_ABBR_DS` is the raw vehicle model. `vehicle_model` groups these abbreviations:

| Raw `FCVEH_MDL_ABBR_DS` | `vehicle_model` |
| --- | --- |
| `FUSION`, `FOCUS` | `Fusion/Focus` |
| `MAVRCK`, `MAVERC`, `MAVERI` | `MAVERICK` |
| `MUSTAN`, `MUSTG` | `MUSTANG` |
| `NAUT`, `NAUTIL` | `NAUTILUS` |
| `NAVIGA`, `NAVIG` | `NAVIGATOR` |
| `RANGR`, `RANGER` | `RANGER` |
| `T150`, `T250`, `T350`, `T350HD`, `TRAN C` | `Txxx/TRAN C` |

Any other abbreviation stays as it is on `FCVEH_MDL_ABBR_DS`. Applications that were not purchased have no booked vehicle, so `vehicle_model` is null for them.

## Branch name

`branch_nm` is mapped from the decision branch `porigbr`. Region is not on the table.

| `porigbr` | `branch_nm` |
| --- | --- |
| `DD` | Dallas |
| `DR` | Houston |
| `EK` | Kansas City |
| `CE` | Memphis |
| `CF` | Atlanta |
| `CH` | Charlotte |
| `CC` | Orlando |
| `JT` | Washington DC |
| `JK` | Boston |
| `JQ` | New York |
| `BA` | Philadelphia |
| `BP` | Pittsburgh |
| `AC` | Chicago |
| `AE` | Detroit |
| `AD` | Cincinnati |
| `EA` | Twin Cities |
| `EQ` | Denver |
| `NA` | Los Angeles |
| `FP` | Phoenix |
| `FK` | San Francisco |
| `FS` | Seattle |

`2A`, `2B`, and `2L` were given only a Canada region, and region is ignored for now. Those codes, and any other unmapped code, keep the branch code in `branch_nm`.

## Income table and the dashboard

`income_predictors` can support a page for verified income and for income overstated or understated. It is not joined into AllApps.

Fields already on the income table:

- `verified_ind` is 1 when verified monthly income is greater than zero.
- `income_pctoverstated` is stated monthly income divided by verified monthly income, minus 1. Positive is overstated. Negative is understated. It is null when verified income is missing or zero.
- `overstated_25pct` and `overstated_50pct` flag stated income more than 25 percent or 50 percent above verified income. There is no 5 percent flag.

The income table is not the same population as AllApps. It starts 1 January 2019, USA only, and also requires income period monthly, weekly, or yearly, age present, stated monthly income from 1,000 through 55,000, a matching score row, and non-commercial use. An AllApps application that fails those rules is missing from the income table. Missing is not the same as unverified.

AllApps is one row per offer and keeps the primary applicant. `income_predictors` can have more than one row for the same offer. A dashboard join on `edw_offr_nb` needs one income row per offer, or application counts go up.

Rates for that page:

- Verified-income rate = applications with `verified_ind = 1` divided by AllApps applications.
- Overstated rate = verified applications with stated income above verified income, divided by verified applications.
- Understated rate = verified applications with stated income below verified income, divided by verified applications.

Leave employer name off the report.

## Dashboard filters

On Vintage Rates, Rates by Segment, and Early DQ:

- Sample is removed from the filter rail.
- Vehicle Model is added, using `vehicle_model`.
- Branch uses `branch_nm` instead of the branch code.

Rebuild `TargetVarStudy_Sample_AllApps` and refresh the report before these filters have values.
