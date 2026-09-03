# Residual Forecast v03 JUNE 2026 PVs ALFA - Workflow Documentation

## 1) Workflow overview
- Workflow file: `C:\Users\MALAMKHA\vs_code_projects\cap-rv-uk-workflow\python\alteryx_flows\Residual Forecast v03 JUNE 2026 PVs ALFA.yxwz`
- Total tools/nodes (recursive): **285**
- Total connections: **312**

### Tool type counts
| Tool Type | Count |
|---|---:|
| AlteryxSelect | 53 |
| Formula | 38 |
| Filter | 33 |
| Join | 26 |
| Summarize | 17 |
| DbFileInput | 11 |
| Union | 11 |
| Transpose | 10 |
| ToolContainer | 9 |
| DynamicRename | 9 |
| AppendFields | 8 |
| TextBox | 7 |
| Action | 6 |
| TextToColumns | 6 |
| (none) | 4 |
| RecordID | 4 |
| FileBrowse | 3 |
| MultiRowFormula | 3 |
| Arrange | 3 |
| DateTime | 3 |
| DynamicInput | 3 |
| DbFileOutput | 2 |
| TextInput | 2 |
| CrossTab | 2 |
| Sort | 2 |
| Unique | 2 |
| AutoField | 2 |
| Tab | 1 |
| Tree | 1 |
| Directory | 1 |
| GenerateRows | 1 |
| BrowseV2 | 1 |
| BlockUntilDone | 1 |

## 2) Inputs expected
- DbFileInput tools: **11**
- Unique physical input files (from DbFileInput): **8**
- Directory-driven file sources: **1**
- DynamicInput tools: **3**
- FileBrowse prompts (runtime-selectable files): **3**

### 2.1 DbFileInput tools (exact workbook/sheet-query)
| ToolID | File / Sheet |
|---:|---|
| 349 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`` |
| 436 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Lookups$`` |
| 455 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`` |
| 459 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`` |
| 474 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Diesel Report$`` |
| 476 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Petrol Report$`` |
| 478 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Combined$`` |
| 483 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`` |
| 498 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`` |
| 501 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`` |
| 504 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`` |

### 2.2 Unique physical input files
- `W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx`
- `W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx`
- `W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx`
- `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx`
- `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx`
- `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx`
- `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx`
- `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx`

### 2.3 Directory + Dynamic Input path
- Directory Tool 509: `W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv`
- DynamicInput ToolIDs: 466, 467, 468

### 2.4 Runtime prompts that update file inputs
| Prompt ToolID | Prompt text | Connected action(s) | Updated tool(s) |
|---:|---|---|---|
| 453 | Select LPS Report | 454 | 455 |
| 457 | Select MIS Report | 458 | 459 |
| 480 | Select Options Maturity File (Combined Sheet) | 475, 477, 479 | 474, 476, 478 |

## 3) How input files are joined together
The table below lists every Join tool, its keys, Left/Right source tools, and upstream file origins.

| Join ToolID | Join keys | Left source | Right source | Upstream file sources feeding this join |
|---:|---|---|---|---|
| 10 | L: PROPOSAL<br>R: Edited Account Number (LA) | 11 (AutoField) | 8 (AlteryxSelect) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$` |
| 17 | L: CAPID<br>R: CAPID | 16 (Summarize) | 506 (AlteryxSelect) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 18 | L: CAPID<br>R: CAPID | 16 (Summarize) | 503 (AlteryxSelect) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[467] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 19 | L: CAPID<br>R: CAPID | 16 (Summarize) | 500 (AlteryxSelect) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 55 | L: CAPID, REGYear, Plate, Term<br>R: CAPID, RegYear, Plate, Term | 338 ((none)) | 339 ((none)) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 56 | L: CAPID, remaining6monthsroundup, RegYear, Plate, testtotalallowed<br>R: CAPID, Term, RegYear, Plate, ConMiles | 57 (AlteryxSelect) | 60 (Union) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 62 | L: CAPID, remaining6monthsrounddown, RegYear, Plate, testtotalallowed<br>R: CAPID, Term, RegYear, Plate, ConMiles | 56 (Join) | 60 (Union) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 73 | L: CAPID<br>R: CAPID | 108 (Unique) | 72 (Summarize) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 93 | L: Mnth, CAPID, RegYear, Plate, Term, ConMiles<br>R: Mnth, CAPID, RegYear, Plate, Term, ConMiles | 79 (CrossTab) | 82 (CrossTab) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 94 | L: Mnth, CAPID, RegYear, Plate, Term<br>R: Mnth, CAPID, REGYear, Plate, Term | 83 (Filter) | 58 (Formula) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 95 | L: Mnth, CAPID, RegYear, Plate, Term<br>R: Mnth, CAPID, REGYear, Plate, Term | 84 (Filter) | 58 (Formula) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 98 | L: Mnth, CAPID, RegYear, Plate, Term, ConMiles<br>R: Mnth, CAPID, RegYear, Plate, Term, ConMiles | 83 (Filter) | 87 (Summarize) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 99 | L: Mnth, CAPID, RegYear, Plate, Term, ConMiles<br>R: Mnth, CAPID, RegYear, Plate, Term, ConMiles | 84 (Filter) | 96 (Summarize) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 141 | L: Name<br>R: Name | 140 (MultiRowFormula) | 138 (Transpose) | [478] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Combined$` |
| 148 | L: RecordID<br>R: RowCount | 136 (Filter) | 146 (GenerateRows) | [478] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Combined$` |
| 153 | L: Year<br>R: maturity_date | 155 (Formula) | 156 (Formula) | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[478] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Combined$` |
| 359 | L: Mnth, MatMnth<br>R: Mnth, MatMnth | 358 (Summarize) | 357 (Summarize) | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 362 | L: Edited Account Number (LA)<br>R: Edited Account Number (LA) | 9 (AutoField) | 361 (AlteryxSelect) | [455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$` |
| 378 | L: Mnth, MatMnth<br>R: Mnth, MatMnth | 376 (Union) | 377 (AlteryxSelect) | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 405 | L: Name<br>R: Name | 406 (MultiRowFormula) | 388 (Transpose) | [474] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Diesel Report$` |
| 417 | L: Name<br>R: Name | 418 (MultiRowFormula) | 419 (Transpose) | [476] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Petrol Report$` |
| 437 | L: MODEL<br>R: ModelInput | 439 ((none)) | 440 ((none)) | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[436] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Lookups$`<br>[455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[474] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Diesel Report$`<br>[476] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Petrol Report$`<br>[478] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Combined$`<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 443 | L: Min_MatMnth<br>R: MatMnth | 442 (Summarize) | 377 (AlteryxSelect) | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 444 | L: Mnth<br>R: Mnth | 378 (Join) | 443 (Join) | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 446 | L: MatMnth<br>R: MatMnth | 441 (Summarize) | 432 (AlteryxSelect) | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[478] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Combined$`<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 448 | L: Mnth, MatMnth<br>R: Mnth, MatMnth | 447 (Formula) | 434 (Formula) | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[478] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Combined$`<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |

## 4) Other dataset combinations (Union / Append)
### 4.1 Union tools
| Union ToolID | Number of incoming streams | Incoming ToolIDs |
|---:|---:|---|
| 49 | 3 | 111, 29, 40 |
| 60 | 3 | 89, 90, 92 |
| 78 | 2 | 80, 81 |
| 103 | 2 | 102, 106 |
| 367 | 3 | 52, 56, 62 |
| 376 | 2 | 373, 375 |
| 384 | 2 | 380, 385 |
| 387 | 2 | 386, 411 |
| 433 | 3 | 431, 432, 450 |
| 438 | 1 | 437 |
| 445 | 2 | 378, 444 |

### 4.2 AppendFields tools
| Append ToolID | Source input ToolID(s) | Target input ToolID(s) |
|---:|---|---|
| 29 | 28 | 23 |
| 36 | 37 | 38 |
| 48 | 47 | 42 |
| 51 | 28 | 318 |
| 151 | 351 | 152 |
| 353 | 352 | 384 |
| 355 | 354 | 62 |
| 374 | 372 | 368 |

## 5) Major process sections (Tool Containers)
| Container ToolID | Caption | Immediate child tool count | Key child types |
|---:|---|---:|---|
| 100 | Build Mileage including UnderOver Mileage | 27 | Filter(5), AlteryxSelect(5), Join(5), Summarize(4), Formula(3), CrossTab(2) |
| 107 | Container 125 | 6 | Summarize(2), AlteryxSelect(2), Union(1), Unique(1) |
| 292 | Join LPS and MIS Data - Current Forecast | 20 | DbFileInput(3), DynamicRename(2), AlteryxSelect(2), AutoField(2), TextBox(2), Action(2) |
| 293 | Current CAP Data - Limited to Active CAPID  | 65 | AlteryxSelect(14), Formula(14), Filter(6), TextToColumns(6), Join(3), Arrange(3) |
| 295 | Expected Maturity Data | 25 | Filter(6), AlteryxSelect(4), Join(3), Formula(3), Transpose(2), DynamicRename(2) |
| 297 | Calculate Values from Current CAP Files | 20 | Join(4), AlteryxSelect(4), AppendFields(2), Formula(2), ToolContainer(2), (none)(2) |
| 363 | MIS Accounts not analysed | 2 | AlteryxSelect(1), Join(1) |
| 366 | LPS Accounts not analysed | 1 | Union(1) |
| 426 | Container 109 | 37 | Filter(10), AlteryxSelect(8), Transpose(6), Formula(4), DynamicRename(2), Join(2) |

## 6) Outputs produced
| Output ToolID | Output destination | Immediate upstream ToolID(s) | Upstream file sources |
|---:|---|---|---|
| 348 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Outputs\Residual Report.xlsx\|\|\|DataReport` | 451 | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[436] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Lookups$`<br>[455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[474] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Diesel Report$`<br>[476] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Petrol Report$`<br>[478] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2025 (Discard 2045)\June\GDMS Request 6913- UK Options Maturity Rpt.xlsx\|\|\|`Combined$`<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |
| 482 | `W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Outputs\Analysed Accounts.xlsx\|\|\|Accounts` | 481 | [349] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\Forecast Parameters.xlsx\|\|\|`Sheet1$`<br>[455] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\Alfa Extract FORMATTED June 26.xlsx\|\|\|`Alfa_Sales_000000000000 (2)$`<br>[459] W:\RRM\Reports 1 (GIS MISC)\Forecasting (GIS 02.04 20 years) Do not delete due to suspension order 15000789\2026 (Delete 2046)\June 26\Input Files\TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx\|\|\|`sheet1$`<br>[466] DYNAMIC INPUT<br>[467] DYNAMIC INPUT<br>[468] DYNAMIC INPUT<br>[483] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\LPS Header.xlsx\|\|\|`Sheet1$`<br>[498] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRVAL ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[501] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVN ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[504] W:\RRM\Reports 1 (GIS MISC)\Forecasting 2 (GIS 02.04 20 years)\Alteryx Process\CPRRVU ASCII File Names.xlsx\|\|\|`Sheet1$`<br>[509] DIRECTORY: W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv |

## 7) Detailed step inventory (connected tools only)
This section lists all tools that participate in at least one connection, so you can follow each step and hand-off.
| ToolID | Tool Type | Annotation / key logic | In-degree | Out-degree |
|---:|---|---|---:|---:|
| 5 | Filter | [RecordID] >= 2 | 1 | 1 |
| 6 | DynamicRename | - | 1 | 1 |
| 8 | AlteryxSelect | - | 1 | 1 |
| 9 | AutoField | - | 1 | 2 |
| 10 | Join | - | 2 | 2 |
| 11 | AutoField | - | 1 | 1 |
| 16 | Summarize | Get List of CAPIDs Active | 1 | 3 |
| 17 | Join | - | 2 | 1 |
| 18 | Join | - | 2 | 1 |
| 19 | Join | - | 2 | 1 |
| 20 | Arrange | Organise repititions into seperate rows. Appending the term into column Heading | 1 | 1 |
| 21 | Transpose | Transpose into a single row each term and mileage for each vehicle. (i.e. one row per value) | 1 | 1 |
| 22 | Filter | [Value] > 0 | 1 | 1 |
| 23 | AlteryxSelect | - | 1 | 1 |
| 24 | Filter | Left([CAPCODE1], 6)= "CPRRVU" | 1 | 1 |
| 25 | Formula | interrfes = [CAPID]<br><br>interffs2 = Substring([CAPCODE2]+[interrfes],2,10) | 1 | 1 |
| 26 | AlteryxSelect | - | 1 | 1 |
| 27 | DateTime | Convert interffs2 From:<br>dd/MM/yyyy | 1 | 0 |
| 28 | Formula | Mnth = DateTimeTrim(DateTimeAdd([DateTime_Out],0,"months"),"lastofmonth") | 1 | 2 |
| 29 | AppendFields | - | 2 | 1 |
| 30 | Arrange | Organise repititions into seperate rows. Appending the term into column Heading | 1 | 1 |
| 31 | Transpose | Transpose into a single row each term and mileage for each vehicle. (i.e. one row per value) | 1 | 1 |
| 32 | Filter | Left([CAPCODE1], 6)= "CPRRVN" | 1 | 1 |
| 33 | Formula | interrfes = [CAPID]<br><br>interffs2 = Substring([CAPCODE2]+[interrfes],2,10) | 1 | 1 |
| 34 | AlteryxSelect | - | 1 | 1 |
| 35 | DateTime | Convert interffs2 From:<br>dd/MM/yyyy | 1 | 0 |
| 36 | AppendFields | - | 2 | 1 |
| 37 | Formula | Mnth = DateTimeTrim(DateTimeAdd([DateTime_Out],0,"months"),"lastofmonth") | 1 | 1 |
| 38 | Filter | [Value] > 0 | 1 | 1 |
| 39 | Formula | termno=tonumber([Name])<br>REGYear=tonumber(DateTimeFormat([Mnth],'%Y'))<br>Plate=tonumber(DateTimeFormat([Mnth],'%Y'))-2000<br>+<br>IF tonumbe... | 1 | 1 |
| 40 | AlteryxSelect | - | 1 | 1 |
| 41 | Arrange | - | 1 | 1 |
| 42 | AlteryxSelect | - | 1 | 1 |
| 43 | Filter | Left([CAPCode1], 6)= "CPRVAL" | 1 | 1 |
| 44 | Formula | interrfes=[CAPID]<br>interffs2=Substring([CAPCODE2]+[interrfes],2,10) | 1 | 1 |
| 45 | AlteryxSelect | - | 1 | 1 |
| 46 | DateTime | Convert interffs2 From:<br>dd/MM/yyyy | 1 | 0 |
| 47 | Formula | Mnth = DateTimeTrim(DateTimeAdd([DateTime_Out],0,"months"),"lastofmonth") | 1 | 1 |
| 48 | AppendFields | - | 2 | 1 |
| 49 | Union | - | 3 | 1 |
| 50 | AlteryxSelect | - | 1 | 1 |
| 51 | AppendFields | - | 2 | 1 |
| 52 | Filter | tonumber([ANNUALMILES]) < 100000 | 1 | 3 |
| 54 | BrowseV2 | - | 1 | 0 |
| 55 | Join | - | 2 | 1 |
| 56 | Join | - | 2 | 2 |
| 57 | AlteryxSelect | - | 1 | 1 |
| 58 | Formula | CAPMiles = [Mileage]*1000<br><br>HorL = IF [CAPMiles]>=[conMiles] THEN 'H' ELSE 'L' EN... | 1 | 3 |
| 59 | AlteryxSelect | - | 1 | 1 |
| 60 | Union | - | 3 | 2 |
| 62 | Join | - | 2 | 2 |
| 64 | Formula | ForecastValue = if [remaining6monthsroundup]=[MonthstoMaturity] THEN [Right_Valu... | 1 | 1 |
| 71 | Formula | CurrentAgeMnths = DateTimeDiff([Mnth],[REGDATE],"months")<br>MonthstoMaturity = ton... | 1 | 4 |
| 72 | Summarize | - | 1 | 1 |
| 73 | Join | ALL CAP DATA | 2 | 1 |
| 74 | AlteryxSelect | - | 1 | 1 |
| 75 | Filter | [HorL] = "H" | 1 | 2 |
| 76 | Summarize | - | 1 | 1 |
| 77 | Summarize | - | 1 | 1 |
| 78 | Union | - | 2 | 2 |
| 79 | CrossTab | - | 1 | 1 |
| 80 | AlteryxSelect | - | 1 | 1 |
| 81 | AlteryxSelect | - | 1 | 1 |
| 82 | CrossTab | - | 1 | 1 |
| 83 | Filter | !IsNull([HCAPVAL]) | 1 | 3 |
| 84 | Filter | !IsNull([LCAPVAL]) | 1 | 3 |
| 85 | Formula | Value = round(([conMiles]-[LcapMil])*(([HcapVal]-[LcapVal])/([HcapMil]-[LcapMil]... | 1 | 1 |
| 86 | Filter | [CAPMiles]<[LcapMil] | 1 | 1 |
| 87 | Summarize | - | 1 | 1 |
| 88 | Formula | Value=round([hcapval]-([HcapMil]-[ConMiles])*([HcapVal]-[Firs... | 1 | 1 |
| 89 | AlteryxSelect | - | 1 | 1 |
| 90 | AlteryxSelect | - | 1 | 1 |
| 91 | Formula | Value=round([LcapVal]-([LcapMil]-[ConMiles])*([LcapVal]-[Last... | 1 | 1 |
| 92 | AlteryxSelect | - | 1 | 1 |
| 93 | Join | - | 2 | 1 |
| 94 | Join | - | 2 | 1 |
| 95 | Join | - | 2 | 1 |
| 96 | Summarize | - | 1 | 1 |
| 97 | Filter | [CAPMiles]>[HcapMil] | 1 | 1 |
| 98 | Join | - | 2 | 1 |
| 99 | Join | - | 2 | 1 |
| 101 | Summarize | - | 1 | 1 |
| 102 | AlteryxSelect | - | 1 | 1 |
| 103 | Union | - | 2 | 1 |
| 104 | Unique | Unique: CAPID, RegYear, Plate, Miles, Term | 1 | 1 |
| 105 | Summarize | - | 1 | 1 |
| 106 | AlteryxSelect | - | 1 | 1 |
| 108 | Unique | Unique: Mnth, CAPID, REGYear, Plate, Term, Mileage, ListPrice | 1 | 1 |
| 111 | Formula | Term=0 | 1 | 1 |
| 133 | RecordID | - | 1 | 3 |
| 134 | Filter | [RecordID] = 2 | 1 | 1 |
| 135 | Filter | [RecordID] = 3 | 1 | 1 |
| 136 | Filter | [RecordID] >= 5 | 1 | 3 |
| 137 | Transpose | - | 1 | 1 |
| 138 | Transpose | - | 1 | 1 |
| 139 | AlteryxSelect | - | 1 | 1 |
| 140 | MultiRowFormula | If isnull([Value]) then [Row-1:Value] else [Value]  endif | 1 | 1 |
| 141 | Join | - | 2 | 1 |
| 142 | Formula | fieldName=if [Name] = "F1" THEN "maturity_date" else [Value]+... | 1 | 1 |
| 143 | AlteryxSelect | - | 1 | 1 |
| 144 | DynamicRename | - | 2 | 1 |
| 145 | Filter | [F2] = "<=24" | 1 | 1 |
| 146 | GenerateRows | - | 1 | 1 |
| 147 | AlteryxSelect | - | 1 | 1 |
| 148 | Join | - | 2 | 1 |
| 149 | DynamicRename | - | 1 | 1 |
| 151 | AppendFields | - | 2 | 1 |
| 152 | Filter | !IsNull([maturity_date]) | 1 | 1 |
| 153 | Join | - | 2 | 1 |
| 154 | AlteryxSelect | - | 1 | 1 |
| 155 | Formula | Year = tonumber(substring([maturity_date],0,4)) | 1 | 1 |
| 156 | Formula | ExpMatperc = ([<=24]*[<=24Exp]+[25-36]*[25-36Exp]+[37-48]*[37-48Exp])/[Total] | 1 | 1 |
| 157 | Filter | !IsNull([Total]) | 1 | 1 |
| 158 | Formula | Base Expected Maturities = [Total]*[ExpMatperc]<br>eomatmonth = datetimetrim([matur... | 1 | 1 |
| 161 | Sort | CAPMiles - Ascending | 1 | 1 |
| 162 | Sort | CAPMiles - Ascending | 1 | 1 |
| 270 | AlteryxSelect | - | 1 | 1 |
| 290 | Formula | ForecastValue = if [remaining6monthsroundup]=[MonthstoMaturity] THEN [Right_Valu... | 1 | 3 |
| 318 | BlockUntilDone | - | 1 | 2 |
| 338 | (none) | - | 1 | 1 |
| 339 | (none) | - | 1 | 1 |
| 348 | DbFileOutput | Residual Report.xlsx<br>Query=DataReport | 1 | 0 |
| 349 | DbFileInput | Forecast Parameters.xlsx<br>Query=`Sheet1$` | 0 | 3 |
| 351 | AlteryxSelect | - | 1 | 1 |
| 352 | AlteryxSelect | - | 1 | 1 |
| 353 | AppendFields | - | 2 | 1 |
| 354 | AlteryxSelect | - | 1 | 1 |
| 355 | AppendFields | - | 2 | 1 |
| 356 | AlteryxSelect | - | 1 | 3 |
| 357 | Summarize | - | 1 | 1 |
| 358 | Summarize | - | 1 | 1 |
| 359 | Join | - | 2 | 1 |
| 360 | Formula | Av Loss per contract = [Sum_AfterCharges]/[Right_Count]<br>Distribution = [Right_Co... | 1 | 1 |
| 361 | AlteryxSelect | - | 1 | 1 |
| 362 | Join | - | 2 | 1 |
| 367 | Union | - | 3 | 1 |
| 368 | Summarize | - | 1 | 1 |
| 369 | Formula | MatMnth = datetimetrim([Maturity Date - Current],"lastofmonth") | 1 | 1 |
| 370 | Summarize | - | 1 | 1 |
| 371 | Formula | MatMnth = datetimetrim([MATURITYDATE],"lastofmonth")<br>MatYear = left([MatMnth],4)... | 1 | 1 |
| 372 | Summarize | - | 1 | 1 |
| 373 | AlteryxSelect | - | 1 | 1 |
| 374 | AppendFields | - | 2 | 1 |
| 375 | AlteryxSelect | - | 1 | 1 |
| 376 | Union | - | 2 | 1 |
| 377 | AlteryxSelect | - | 1 | 3 |
| 378 | Join | - | 2 | 2 |
| 379 | Formula | Extrapolcount = [Count]*[Distribution]<br>ExtrapLoss = [Count]*[Loss Distribution]<br>... | 1 | 1 |
| 380 | AlteryxSelect | - | 1 | 1 |
| 381 | AlteryxSelect | - | 1 | 1 |
| 383 | Formula | MatYear = left([MatMnth],4)<br>Type = "Analysed" | 1 | 1 |
| 384 | Union | - | 2 | 2 |
| 385 | Summarize | - | 1 | 1 |
| 386 | Formula | maturity_date = DateTimeTrim([maturity_date],'lastofmonth')<br>NewUsed = IF left([N... | 1 | 1 |
| 387 | Union | - | 2 | 1 |
| 388 | Transpose | - | 1 | 1 |
| 389 | Transpose | - | 1 | 1 |
| 390 | Transpose | - | 1 | 1 |
| 391 | Filter | [maturity_date] IN ("Term Options Maturity Report - Diesel sp... | 1 | 1 |
| 392 | Filter | [maturity_date] IN ("Term Options Maturity Report - Petrol sp... | 1 | 1 |
| 393 | AlteryxSelect | - | 1 | 1 |
| 394 | DynamicRename | - | 2 | 1 |
| 395 | AlteryxSelect | - | 1 | 1 |
| 397 | AlteryxSelect | - | 1 | 1 |
| 398 | AlteryxSelect | - | 1 | 1 |
| 399 | AlteryxSelect | - | 1 | 1 |
| 400 | AlteryxSelect | - | 1 | 1 |
| 401 | AlteryxSelect | - | 1 | 1 |
| 402 | DynamicRename | - | 2 | 1 |
| 403 | Filter | [RecordID] >= 5 | 1 | 1 |
| 404 | Formula | fieldName = if [Name] = "F1" THEN "maturity_date" else [Value]+[Right_Value] end... | 1 | 1 |
| 405 | Join | - | 2 | 1 |
| 406 | MultiRowFormula | If isnull([Value]) then [Row-1:Value] else [Value]  endif | 1 | 1 |
| 407 | Filter | [RecordID] = 3 | 1 | 1 |
| 408 | Transpose | - | 1 | 1 |
| 409 | Filter | [RecordID] = 2 | 1 | 1 |
| 410 | RecordID | - | 1 | 3 |
| 411 | Formula | maturity_date = DateTimeTrim([maturity_date],'lastofmonth')<br>NewUsed = IF left([N... | 1 | 1 |
| 412 | Filter | !IsNull([maturity_date]) | 1 | 1 |
| 413 | Transpose | - | 1 | 1 |
| 414 | AlteryxSelect | - | 1 | 1 |
| 415 | Filter | [RecordID] >= 5 | 1 | 1 |
| 416 | Formula | fieldName = if [Name] = "F1" THEN "maturity_date" else [Value]+[Right_Value] end... | 1 | 1 |
| 417 | Join | - | 2 | 1 |
| 418 | MultiRowFormula | If isnull([Value]) then [Row-1:Value] else [Value]  endif | 1 | 1 |
| 419 | Transpose | - | 1 | 1 |
| 420 | Filter | [RecordID] = 3 | 1 | 1 |
| 421 | Filter | [RecordID] = 2 | 1 | 1 |
| 422 | RecordID | - | 1 | 3 |
| 425 | Filter | !IsNull([maturity_date]) | 1 | 1 |
| 429 | Summarize | - | 1 | 1 |
| 430 | Filter | [NewUsed] != "T" | 1 | 1 |
| 431 | AlteryxSelect | - | 1 | 1 |
| 432 | AlteryxSelect | - | 1 | 2 |
| 433 | Union | - | 3 | 1 |
| 434 | Formula | Handback Count = if [Status] = "A"<br>Then<br>[Amber HB Rate]*[Count]<br>elseif<br>[Status] ... | 1 | 1 |
| 436 | DbFileInput | Forecast Parameters.xlsx<br>Query=`Lookups$` | 0 | 1 |
| 437 | Join | - | 2 | 2 |
| 438 | Union | - | 2 | 1 |
| 439 | (none) | - | 1 | 1 |
| 440 | (none) | - | 1 | 1 |
| 441 | Summarize | - | 1 | 1 |
| 442 | Summarize | - | 1 | 1 |
| 443 | Join | - | 2 | 1 |
| 444 | Join | - | 2 | 1 |
| 445 | Union | - | 2 | 1 |
| 446 | Join | - | 2 | 1 |
| 447 | Formula | Early Sett perc = if <br>[outstanding accounts] < [Base Expected Maturities] Then 1... | 1 | 1 |
| 448 | Join | - | 2 | 1 |
| 449 | Formula | adj HBCount ES = [Handback Count]*[Early Sett perc]<br>adj Loss amt ES = [Handback ... | 1 | 1 |
| 450 | AlteryxSelect | - | 1 | 1 |
| 451 | AlteryxSelect | - | 1 | 1 |
| 453 | FileBrowse | Select LPS Report | 0 | 1 |
| 454 | Action | Update Input Data Tool | 1 | 1 |
| 455 | DbFileInput | Alfa Extract FORMATTED June 26.xlsx<br>Query=`Alfa_Sales_000000000000 (2)... | 1 | 1 |
| 457 | FileBrowse | Select MIS Report | 0 | 1 |
| 458 | Action | Update Input Data Tool | 1 | 1 |
| 459 | DbFileInput | TCM Information for Residual Risk Forecasting - Car_ALFA June 26.xlsx<br>Query=`sheet1$` | 1 | 1 |
| 460 | RecordID | - | 1 | 1 |
| 461 | Tree | Select the CAP Files | 0 | 1 |
| 462 | Action | Update Value | 1 | 1 |
| 463 | TextInput | - | 1 | 0 |
| 464 | TextToColumns | - | 1 | 3 |
| 465 | Filter | Contains([Field1],"CPRRVU") | 1 | 1 |
| 466 | DynamicInput | - | 1 | 1 |
| 467 | DynamicInput | - | 1 | 1 |
| 468 | DynamicInput | - | 1 | 1 |
| 469 | Filter | Contains([Field1],"CPRVAL") | 1 | 1 |
| 470 | Filter | Contains([Field1],"CPRRVN") | 1 | 1 |
| 471 | AlteryxSelect | - | 1 | 1 |
| 472 | AlteryxSelect | - | 1 | 1 |
| 473 | AlteryxSelect | - | 1 | 1 |
| 474 | DbFileInput | GDMS Request 6913- UK Options Maturity Rpt.xlsx<br>Query=`Diesel Report$` | 1 | 1 |
| 475 | Action | Update Value | 1 | 1 |
| 476 | DbFileInput | GDMS Request 6913- UK Options Maturity Rpt.xlsx<br>Query=`Petrol Report$` | 1 | 1 |
| 477 | Action | Update Value | 1 | 1 |
| 478 | DbFileInput | GDMS Request 6913- UK Options Maturity Rpt.xlsx<br>Query=`Combined$` | 1 | 1 |
| 479 | Action | Update Value | 1 | 1 |
| 480 | FileBrowse | Select Options Maturity File (Combined Sheet) | 0 | 3 |
| 481 | AlteryxSelect | - | 1 | 1 |
| 482 | DbFileOutput | Analysed Accounts.xlsx<br>Query=Accounts | 1 | 0 |
| 483 | DbFileInput | LPS Header.xlsx<br>Query=`Sheet1$` | 0 | 1 |
| 484 | Formula | Name = trim([Name]) | 1 | 1 |
| 485 | DynamicRename | - | 2 | 1 |
| 486 | Formula | Field_1 = left([Field_1],10)+","+substring([Field_1],10,8)<br>Field_3 = left([Field... | 1 | 1 |
| 487 | TextToColumns | - | 1 | 1 |
| 488 | TextToColumns | - | 1 | 1 |
| 489 | Formula | F4 = Null()<br>Field_37 = Null() | 1 | 1 |
| 490 | Formula | Field_1 = left([Field_1],10)+","+substring([Field_1],10,8) | 1 | 1 |
| 491 | TextToColumns | - | 1 | 1 |
| 493 | Formula | Field_4 = Null()<br>Field_37 = Null() | 1 | 1 |
| 494 | Formula | Field_1 = left([Field_1],10)+","+substring([Field_1],10,8)<br>Field_3 = left([Field... | 1 | 1 |
| 495 | TextToColumns | - | 1 | 1 |
| 496 | TextToColumns | - | 1 | 1 |
| 497 | Formula | F4 = Null()<br>Field_37 = Null() | 1 | 1 |
| 498 | DbFileInput | CPRVAL ASCII File Names.xlsx<br>Query=`Sheet1$` | 0 | 1 |
| 499 | DynamicRename | - | 2 | 1 |
| 500 | AlteryxSelect | - | 1 | 2 |
| 501 | DbFileInput | CPRRVN ASCII File Names.xlsx<br>Query=`Sheet1$` | 0 | 1 |
| 502 | DynamicRename | - | 2 | 1 |
| 503 | AlteryxSelect | - | 1 | 2 |
| 504 | DbFileInput | CPRRVU ASCII File Names.xlsx<br>Query=`Sheet1$` | 0 | 1 |
| 505 | DynamicRename | - | 2 | 1 |
| 506 | AlteryxSelect | - | 1 | 2 |
| 509 | Directory | dir W:\RRM\CAP (GIS MISC)\CAP Files (GIS 14.02 R+10 years)\2026 (Delete AFR 2037)\6 June\*.csv | 0 | 1 |
| 510 | Filter | !Contains([FileName],"etada") and  <br>!Contains([FileName],"schema") and<br>!Contains... | 1 | 1 |
| 511 | AlteryxSelect | - | 1 | 1 |
| 513 | TextInput | - | 0 | 3 |

## 8) Verification notes
- Node and connection counts were generated directly from the workflow XML.
- Join keys and Left/Right wiring were extracted from each Join tool configuration.
- Upstream source mapping was traced recursively from joins/outputs back to DbFileInput, Directory, and DynamicInput tools.