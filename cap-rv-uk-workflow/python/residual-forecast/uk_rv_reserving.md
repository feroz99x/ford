# UK TCM Residual Value Reserving — Alteryx → Python / GCP Migration

> **Discovery & Design Summary**
> Ford Credit Europe (UK) · TCM (Ford Options) Residual Value Reserve
> Status: **Draft v1.0** · Sources: 2 discovery calls (16 Jul & 14 Aug 2026), UK RV Return‑Loss Correlation Model doc (Draft v2), sample input/output spreadsheets, on‑screen screenshots.

---

The UK team runs a **quarterly** Residual Value (RV) reserve for the TCM portfolio. The engine is an ageing, hard‑to‑maintain **Alteryx flow** (owned by John Fox) that values every open contract against **CAP** trade‑guide data and emits an **Analysed Accounts** file. That file feeds large, crash‑prone **Excel** workbooks (owned by Steve Harris) that apply return rates + management overlays to produce the reserve, which is signed off through a **Finance → CRO/CFO → ICAAP** chain.

**Goal:** retire Alteryx and the Excel workbooks and re‑platform to **Python on Google Cloud** — *Airflow/Astronomer · Cloud Storage · BigQuery · Cloud Audit Logs · IAM service accounts* (+ dbt, Secret Manager, Looker, optional Cloud Run).

---

## Key facts & gotchas

| # | Fact | Why it matters for migration |
|---|------|------------------------------|
| 1 | Reserve is **quarterly**, but the flow is run **monthly** for Marketing (hand‑back early view) | Schedule two cadences: monthly *analysed‑accounts* run, quarterly *full reserve* run |
| 2 | Flow is run **4×** per cycle: LPS‑PV, LPS‑CV, Alpha‑PV, Alpha‑CV | Collapse to **one parameterised run** with a `system × basis` dimension |
| 3 | **PV → CAP Clean**, **CV → CAP Average** (only real logic difference) | Basis is a parameter, not a separate pipeline |
| 4 | Auction performance **96.3% PV / 99.3% CV**; flat **£221** refurb/vehicle | Store as versioned config table |
| 5 | Two portfolio files needed: outstanding list lacks **CAP ID** + trusted spec → enriched from receivables extract on **account number** | A single merged, CAP‑ID‑complete feed removes this |
| 6 | Alpha account numbers carry `A…/1` → must strip prefix/zeros/suffix; text‑vs‑number breaks the flow | Deterministic, unit‑tested cleaning transform |
| 7 | **Obsolete but still wired in:** GDMS "Outstanding Maturities" input + "Residual Report" output | **Do not** re‑implement in Python |
| 8 | **~4–5%** of contracts are unvalued (bad/dummy CAP IDs, extreme mileage) | Agree a loss‑extrapolation rule before cutover |
| 9 | CAP history is **not** in the GCP warehouse for UK (unlike ESOS markets) | Prioritise the existing CAP‑ingestion ticket |

---

## Current Process Flow (As‑Is)

```mermaid
flowchart TB
    %% ---------- SOURCES ----------
    subgraph SRC["1 · Source Inputs"]
        direction LR
        A1["TCM Outstanding Accounts<br/>4 feeds: LPS-PV, LPS-CV,<br/>Alpha-PV, Alpha-CV · GCS bucket"]
        A2["LPS / Alpha Extract<br/>full spec: CAP ID, fuel,<br/>body, account number"]
        A3["CAP Guide files<br/>New Gold Book (CPRRVN)<br/>Used Gold Book (CPRRVU)<br/>Black Book / Current (CPR val)"]
        A4["Forecast Parameters<br/>Auction Perf 96.3% / 99.3%<br/>Refurb £221"]
        A5["Outstanding Maturities (GDMS)<br/>OBSOLETE — still wired in"]
    end

    %% ---------- ALTERYX ENGINE ----------
    subgraph ENG["2 · Alteryx Engine (John)"]
        direction LR
        B1["Manual prep:<br/>repoint paths · strip A…/1 ·<br/>force numeric · paste to template ·<br/>set benchmark date = last day prior month"]
        B2["Match to extract<br/>on ACCOUNT NUMBER →<br/>enrich CAP ID, spec, maturity,<br/>mileage, term"]
        B3["Compute MONTHS-TO-MATURITY<br/>(floored at 0) &<br/>projected mileage at maturity"]
        B4["VALUATION BRANCH (3 rules)<br/>≥12m &amp; current plate → New GB<br/>≥12m &amp; older plate → Used GB<br/>&lt;12m → interp. Used-GB-12m ↔ Black Book"]
    end

    %% ---------- OUTPUT ----------
    subgraph OUT["3 · Analysed Accounts (Raw Data)"]
        direction LR
        C1["ANALYSED ACCOUNTS FILE (per account)<br/>CAP value · Forecast@Perf · Refurb ·<br/>Equity/P&amp;L · RAG (G/A/R)<br/>~95-96% of portfolio valued"]
        C2["Residual Report<br/>OBSOLETE — generated but ignored"]
        C3["Run ×4<br/>CV variant uses CAP Average"]
    end

    A1 --> B1
    A2 --> B1
    A3 --> B4
    A4 --> B2
    A5 -.obsolete.-> B4
    B1 --> B2 --> B3 --> B4
    B4 --> C1
    B4 -.obsolete.-> C2
    C1 --> C3

    classDef src fill:#dce7f5,stroke:#00274d,color:#00274d;
    classDef eng fill:#c9dcf2,stroke:#00274d,color:#00274d;
    classDef out fill:#d6ecd6,stroke:#1e6b34,color:#00274d;
    classDef gov fill:#f6e3c8,stroke:#9a5b00,color:#00274d;
    classDef dead fill:#eeeeee,stroke:#5f6368,color:#5f6368,stroke-dasharray:4 3;
    class A1,A2,A3,A4 src;
    class B1,B2,B3,B4 eng;
    class C1,C3 out;
    class A5,C2 dead;
```

---

## Proposed Process Flow (To‑Be · GCP)

```mermaid
flowchart TB
    subgraph S["Sources"]
        direction LR
        S1["Receivables<br/>LPS batch + Alpha"]
        S2["TCM outstanding<br/>accounts (4 feeds)"]
        S3["CAP guide files<br/>New/Used GB, Black Book"]
        S4["Forecast params &<br/>return-rate tables (Git)"]
        S5["AutoVista / RVST<br/>(future NAT/CAP ID)"]
        S6["Historic returns &<br/>auction losses"]
    end

    subgraph ORCH["Orchestration · Cloud Composer / Astronomer (Airflow)"]
        direction LR
        O1["DAG ingest_receivables_cap<br/>sensor → extract → load"]
        O2["DAG run_rv_reserve<br/>valuation + reserve"]
        O4["DAG publish_outputs<br/>export view → Excel/Looker/pack"]
    end

    subgraph GCS["Cloud Storage · raw / landing"]
        direction LR
        G1["gs://…/raw (immutable)<br/>object versioning +<br/>eTag/item_id idempotency"]
        G2["Custom metadata:<br/>sharepoint_item_id, etag,<br/>source_modified_at, run_id"]
        G3["Archive / cold tier<br/>prior generations"]
    end

    subgraph BQ["BigQuery Warehouse (transforms in dbt / Python)"]
        direction LR
        Q1["RAW / EXTERNAL<br/>schema-on-read"]
        Q2["STAGING<br/>type-cast · clean ·<br/>de-dup · validate"]
        Q3["CURATED / MASTER<br/>portfolio ⋈ CAP ·<br/>valuation engine"]
        Q4["REPORTING / MARTS<br/>analysed_accounts ·<br/>reserve_by_model"]
    end

    subgraph SERVE["Consume / Serve"]
        direction LR
        V1["Excel export view<br/>what-if / scenario"]
        V2["Looker dashboards<br/>trend monitoring"]
        V3["Approval pack (GBP/USD)<br/>→ ICAAP"]
        V4["Cloud Run / Streamlit<br/>self-service (optional)"]
    end

    subgraph GOV["Cross-cutting · Security & Governance"]
        direction LR
        X1["IAM service accounts<br/>least-privilege"]
        X2["Cloud Audit Logs<br/>GCS + BigQuery"]
        X3["Secret Manager"]
        X4["Lineage: Git + BQ snapshots<br/>+ GCS generations"]
    end

    S1 & S2 & S3 & S4 & S5 & S6 --> O1
    O1 --> G1 --> Q1
    G1 --- G2
    G1 --- G3
    Q1 --> Q2 --> Q3 --> Q4
    O2 -.runs.-> Q3
    Q4 --> O4 --> V1 & V2 & V3 & V4
    GOV -. secures .- BQ

    classDef s fill:#dce7f5,stroke:#00274d,color:#00274d;
    classDef o fill:#d7e9ff,stroke:#1a5fb4,color:#00274d;
    classDef g fill:#fde3c4,stroke:#9a5b00,color:#00274d;
    classDef q fill:#cfe8d4,stroke:#1e6b34,color:#00274d;
    classDef v fill:#e5d4f0,stroke:#7b3fa0,color:#00274d;
    classDef x fill:#f2d1d1,stroke:#c0392b,color:#00274d;
    class S1,S2,S3,S4,S5,S6 s;
    class O1,O2,O3,O4 o;
    class G1,G2,G3 g;
    class Q1,Q2,Q3,Q4 q;
    class V1,V2,V3,V4 v;
    class X1,X2,X3,X4 x;
```

---

## Key Calculations (per step)

### Step 1 — Timing & mileage

```text
months_to_maturity = MAX(0, months_between(benchmark_date, maturity_date))
# benchmark_date = last day of the month before the run (e.g. 31 May for a June run)

projected_mileage  = annual_mileage × elapsed_or_term_months
# used to interpolate between CAP mileage bands (20k / 40k / 60k …)
```

### Step 2 — CAP valuation (branch selection)

| Branch | Condition | Source | Method |
|--------|-----------|--------|--------|
| **A** | `months ≥ 12` **AND** current plate (reg > Mar 2026) | New Gold Book (CPRRVN) | forecast value, interpolated across mileage bands |
| **B** | `months ≥ 12` **AND** older plate | Used Gold Book (CPRRVU) | as A, but also match the correct plate line |
| **C** | `months < 12` | Used‑GB 12‑month + Black Book (CPR val) | straight‑line interpolation weighted by months left |

```text
# Branch C (contracts maturing within 12 months)
value = straight_line( UsedGB_12m , BlackBook_current ; weight = months_left / 12 )
#   6 months left → midpoint ;   3 months left → closer to current value

# Valuation basis
PV → CAP Clean        CV → CAP Average
```

### Step 3 — Equity & RAG status

```text
forecast_at_performance = CAP_value × auction_performance      # 96.3% PV / 99.3% CV
                          (− £221 flat refurb / auction cost)

equity (P&L)            = forecast_at_performance − OFP_balloon
```

```text
RAG status:
    equity ≥ 0            → G  (Green  — in equity)
    −£1,000 ≤ equity < 0  → A  (Amber  — mild negative)
    equity < −£1,000      → R  (Red    — heavy negative)
```

> **Example:** OFP £4,000 vs forecast £7,024 → **+£3,024 equity → G**.

### Step 4 — Reserve · current approved method (averages)

```text
group           = maturity_year × vehicle_model
group_reserve   = volume × return_rate × avg_negative_equity   # gains ignored
total_reserve   = Σ group_reserve  ( + management overlays )
```

> **Example (Pumas, Q1):** avg neg equity ≈ −£1,800; apply 12‑month Puma return rate to Puma volume → expected returns × −£1,800 ≈ **£1.5m**. Repeat per model and sum (≈76k vehicles).

### Step 5 — Reserve · challenger (correlation curve)

```text
# Logit fit (GDIA, SAS) — R² ≈ 0.82
ln( return_rate / (1 − return_rate) ) = β0 + β1·support_pct + vehicle_est + month_est
#   support_pct = RV drop / loss per unit as % of OFP
#   vehicle_est = portfolio-weighted per-model effect ;  month_est = avg monthly effect

StressRV = MIN( ( ln(RR/(1−RR)) − month_est − vehicle_est − β0 ) / β1 , 1 )

# Contract-level reserve
reserve = Σ  P(handback | equity) × MAX(0, −equity)
inventory (already returned) → term_rate = 100%
```

---

## Component mapping (Alteryx/Excel → GCP)

| Current step | Target (GCP) |
|--------------|--------------|
| Manual download from GCS/fileshare | Airflow DAG + GCS/SharePoint sensors → raw bucket |
| Manual path re‑pointing / template paste | Config‑driven ingestion; schema mapping in code |
| Account‑number cleaning (`A…/1`, force numeric) | Deterministic, unit‑tested staging transform |
| Match on account number → CAP ID enrichment | BigQuery JOIN in curated layer |
| Months‑to‑maturity, mileage projection | BigQuery SQL / Python UDF |
| 3‑branch CAP valuation (New/Used GB, Black Book) | Python valuation module (PV=Clean / CV=Average as param) |
| Equity, RAG, £221, performance % | Parameterised transform + versioned config table |
| Analysed Accounts output | BigQuery reporting table + Excel export view |
| 4 separate runs | **Single** parameterised DAG run |
| Manual inventory 100% tagging | Automated from LA/Alpha inventory feed |
| Approval page (GBP/USD) & sign‑off | Generated approval pack; governance unchanged |

---

## GCP services

| Service | Role |
|---------|------|
| **Cloud Composer / Astronomer (Airflow)** | Orchestrates ingest, valuation, reserve, publish DAGs; sensors, retries, alerting |
| **Cloud Storage (GCS)** | Immutable raw/landing zone; object versioning + custom metadata; cold‑tier archive |
| **BigQuery** | raw → staging → curated → reporting; valuation & reserve logic in SQL; export views |
| **dbt / Dataform** | Version‑controlled transforms, tests, docs; gates layer promotion |
| **Cloud Audit Logs** | Admin + data‑access logs on GCS & BigQuery (regulated‑input auditability) |
| **IAM service accounts** | Least‑privilege per DAG/dataset; Workload Identity; no human keys |
| **Secret Manager** | Credentials / connection strings with rotation |
| **Looker / Cloud Run (optional)** | Dashboards; self‑service "press‑play" what‑if app |

---

## Idempotency, lineage & data quality

- Detect new/changed files via **SharePoint `item_id` + `eTag`**; skip unchanged.
- Stamp each GCS object with `sharepoint_item_id, sharepoint_etag, source_modified_at, airflow_run_id` (+ GCP `generation/timeCreated/size`).
- Idempotency key on load: **`(source_gcs_url, gcs_generation)`** → re‑runs never double‑count.
- Point‑in‑time reproducibility = object versioning + BigQuery snapshots + Git‑controlled code (needed for ICAAP).
- Codify the checks that currently break the flow: account‑number format/type, header presence/order, stray chars, mandatory CAP ID, mileage within CAP matrix bounds.
- Explicitly track the unvalued **~4–5%** and implement loss extrapolation to 100%.
- Reconcile new vs legacy reserve during parallel run; **fail the DAG** on tolerance breach.

---

## Phased migration

| Phase | Focus | Outcome |
|-------|-------|---------|
| **0 — Deep‑dive** | Walk Alteryx internals with John (branch conditions, interpolation, 4 runs, CAP layouts) | Locked functional spec; obsolete branches excluded |
| **1 — Ingestion** | LPS/Alpha/CAP/params → GCS raw → BigQuery raw (metadata + idempotency) | No more manual downloads / pasting |
| **2 — Valuation** | Months‑to‑maturity, 3‑branch valuation, equity & RAG in Python/SQL; single run | Analysed Accounts reproduced |
| **3 — Reserve** | Port averages method; wire correlation/XGBoost; automate inventory 100% | `reserve_by_model` + challenger in one pipeline |
| **4 — Serve** | Excel export view, Looker, GBP/USD approval pack, optional Cloud Run | Business keeps what‑if; compute off desktop |
| **5 — Parallel run & cutover** | Run beside Alteryx ≥1–2 quarters (Q3/Q4), reconcile, retire Alteryx | Validated cutover |

---

## Open items for the John Fox deep‑dive

1. Exact branch conditions & interpolation maths (band weighting, plate cut‑off).
2. Precise mileage‑projection formula (annual vs elapsed vs remaining).
3. Full CAP file layouts (CPRRVN / CPRRVU / CPR val) and band indexing.
4. Where LPS/Alpha extracts physically land; can Alpha deliver one merged, CAP‑ID‑complete feed?
5. Agreed rule for the ~4–5% unvalued contracts.

---