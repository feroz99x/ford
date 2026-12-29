# AutoVista Price Monitoring — Italy

### Design Document

> A plain-language overview of what this automated job does, why it matters to the business, and how it is set up across our Development and Production environments.

| | |
|---|---|
| **Project** | 61226 — CAP RV IT Workflow |
| **What it is** | Automated monthly check on AutoVista vehicle valuations for Italy |
| **Platform** | Astronomer (Airflow) on Google Cloud |
| **Code repository** | [ford-credit/61226-tg-rv-it-workflow](https://github.com/ford-credit/61226-tg-rv-it-workflow) |
| **Runs** | Monthly, on the **23rd** of every month at 09:00 (Europe/Rome) |
| **Status** | Design / implementation under review |
| **Last updated** | 2026-10-18 |

---

## 1. The Big Picture

### Why we need this

Every month, AutoVista publishes fresh vehicle valuations for Italy. These valuations drive important business decisions, but the dataset is far too large to check by hand. When a vehicle's value moves sharply from one month to the next, we need to catch it — not discover it weeks later.

**This job is an automated monthly watchdog.** It compares this month's AutoVista valuations against last month's, highlights only the vehicles that moved beyond an agreed limit, and emails the results to the business.

Monitoring is limited to Ford vehicles in both Current Master and Forecast Master using `UPPER(vehiclemakeintlnameplate) = 'FORD'`. This filter is applied before publication selection and comparison, and also to precheck publication counts. CSV results and email statistics therefore cover Ford only; a required publication with no Ford rows fails the precheck.

```mermaid
flowchart LR
    A[AutoVista<br/>publishes new<br/>Italy valuations] --> B[Our job compares<br/>this month vs<br/>last month]
    B --> C[Flags only the<br/>vehicles that moved<br/>beyond the limit]
    C --> D[Writes report<br/>to Cloud Storage]
    C --> E[Emails a summary<br/>to the business]

    style A fill:#1565c0,stroke:#0d47a1,stroke-width:2px,color:#ffffff
    style B fill:#e65100,stroke:#bf360c,stroke-width:2px,color:#ffffff
    style C fill:#e65100,stroke:#bf360c,stroke-width:2px,color:#ffffff
    style D fill:#2e7d32,stroke:#1b5e20,stroke-width:2px,color:#ffffff
    style E fill:#2e7d32,stroke:#1b5e20,stroke-width:2px,color:#ffffff
```

### What the business gets, every month

| Deliverable | What it contains |
|---|---|
| **Two report files** | One per AutoVista dataset, listing every vehicle whose value moved beyond the limit |
| **One summary email** | Whether the run succeeded, how many large movements were found, and where the reports are. If anything failed, it says exactly what and why |

> **In short:** no more manual checking. The business is told, every month, which vehicle valuations changed materially — automatically and reliably.

---

## 2. What This Covers

| Area | Detail |
|---|---|
| **Market** | Italy |
| **Datasets** | Two AutoVista datasets: **Current Master** and **Forecast Master** |
| **Table prefix** | Italy's source tables are identified by the table prefix **1195** |
| **Source tables** | `ml-cap-rv-uk-i-d-400.autovista.1195_current_master` and `ml-cap-rv-uk-i-d-400.autovista.1195_forecast_master` |
| **Vehicles** | Ford only |
| **Measures** | **Residual Value** and **List Price** |
| **Action** | This job *reports* material movements — it never alters the valuations themselves |

---

## 3. How We Decide What Counts as a "Big Movement"

This is the heart of the job. The business does not want to see *every* small price wobble — only the movements large enough to matter. We do this in three simple steps.

### Step 1 — Compare like with like

A single "vehicle scenario" is not just a car model — it is a specific combination of conditions. We identify each scenario using **four fields together**:

```mermaid
flowchart LR
    N["National Code<br/>(the vehicle)"] --- A["Age"]
    A --- M["Mileage"]
    M --- AM["Annual Mileage"]
    N --> KEY[["= One unique<br/>vehicle scenario"]]
    A --> KEY
    M --> KEY
    AM --> KEY

    style KEY fill:#4527a0,stroke:#311b92,stroke-width:2px,color:#ffffff
    style N fill:#0277bd,stroke:#01579b,stroke-width:2px,color:#ffffff
    style A fill:#0277bd,stroke:#01579b,stroke-width:2px,color:#ffffff
    style M fill:#0277bd,stroke:#01579b,stroke-width:2px,color:#ffffff
    style AM fill:#0277bd,stroke:#01579b,stroke-width:2px,color:#ffffff
```

We only compare a scenario against the **exact same scenario** in the previous month. This guarantees we are measuring a genuine price change — not an accidental mismatch between different vehicles or conditions.

Which month a record belongs to is determined by its **publication-date column** — and each dataset uses a different one:

| Dataset | Publication-date column | "This month" vs "last month" means… |
|---|---|---|
| **Current Master** | `checkdate` | The two most recent `checkdate` months |
| **Forecast Master** | `issuedate` | The two most recent `issuedate` months |

### Step 2 — Measure the change

For each matched scenario, a query (written in SQL) calculates the percentage change between the two months for two measures:

$$\text{Change \%} = \frac{\text{This month's value} - \text{Last month's value}}{\text{Last month's value}} \times 100$$

The two measures are read from these columns:

| Measure | Source column |
|---|---|
| **Residual Value** | `residualtotaltradeprice` |
| **List Price** | `residualnewprice` |

### Step 3 — Keep only the movements that cross the threshold

| Measure | What it is | Current Master flagged when the change is… | Forecast Master flagged when the change is… |
|---|---|---|---|
| **Residual Value** | The vehicle's resale/trade value | **2.5% or more** | **2.5% or more** |
| **List Price** | The vehicle's new/list price | **2% or more** | **2% or more** |

Everything below these limits is ignored. Only the exceptions make it into the report.

> **Current vs Forecast are kept completely separate.** The *Current Master* dataset (today's market value) is only ever compared against its own previous month, and the *Forecast Master* dataset (future forecast value) against its own — never against each other, because they describe different things.

> _Thresholds of 2% and 2.5% are pending final customer confirmation._

---

## 4. The Monthly Run, Step by Step

The job runs as a short, orderly sequence. Each step is self-contained, so if something goes wrong we know exactly where — and the business is always notified either way.

```mermaid
flowchart TD
    subgraph CHECK["1 — Health check the data"]
        VC[1a — Check Current Master<br/>has the right months]
        VF[1b — Check Forecast Master<br/>has the right months]
    end
    subgraph COMPARE["2 — Compare & report"]
        MC[2a — Compare Current Master<br/>→ write report]
        MF[2b — Compare Forecast Master<br/>→ write report]
    end
    SAFE[3 — Safety cleanup<br/>remove partial results]
    MAIL[4 — Email the summary]

    VC --> MC & MF
    VF --> MC & MF
    MC --> SAFE
    MF --> SAFE
    SAFE --> MAIL

    style CHECK fill:#bbdefb,stroke:#1565c0,stroke-width:2px,color:#0d1b2a
    style COMPARE fill:#ffe0b2,stroke:#e65100,stroke-width:2px,color:#0d1b2a
    style VC fill:#1565c0,stroke:#0d47a1,stroke-width:2px,color:#ffffff
    style VF fill:#1565c0,stroke:#0d47a1,stroke-width:2px,color:#ffffff
    style MC fill:#e65100,stroke:#bf360c,stroke-width:2px,color:#ffffff
    style MF fill:#e65100,stroke:#bf360c,stroke-width:2px,color:#ffffff
    style SAFE fill:#ad1457,stroke:#880e4f,stroke-width:2px,color:#ffffff
    style MAIL fill:#2e7d32,stroke:#1b5e20,stroke-width:2px,color:#ffffff
```

| Step | What happens | Why it matters |
|---|---|---|
| **1. Health check** | Confirms both datasets exist and have rows for the last day of the run month and the last day of the month before (e.g. 31 Oct and 30 Sep for an Oct 23 run), using `checkdate` for Current Master and `issuedate` for Forecast Master | Stops the job running on missing or stale data |
| **2. Compare & report** | Runs the comparison and writes one report per dataset | Only runs if **both** health checks pass |
| **3. Safety cleanup** | Removes both reports **only when one dataset succeeded and the other failed** | The business never sees a half-finished result |
| **4. Email** | Sends a success or failure summary | Everyone is informed, every single run |

> **A key safety rule:** both datasets succeed together, or neither is published. A report that is only half complete is misleading, so the job always produces **both files or none**.

> **Dev environment:** when the secret's `env` is `dev`, the health check looks for fixed publication dates (`DEV_VALIDATION_DATES` in `config.py`) instead of the run-month dates, because the dev tables may not hold recent data. The comparison itself always uses the two most recent publications found in the table.

**When exactly does the safety cleanup run?** Only in the mixed outcome — never otherwise:

| Outcome of the two datasets | Safety cleanup | Result |
|---|---|---|
| ✅ Both succeeded | Does **nothing** | Both reports are kept and published |
| ⚠️ One succeeded, one failed | **Runs** — deletes the one report that was written | No partial result is left behind |
| ❌ Both failed (or health check failed) | Does **nothing** | No reports were written in the first place |

---

## 5. What the Reports and Emails Look Like

### The report files

Each report lists **one row per flagged vehicle**, in plain, readable columns, so each entry is understandable without a separate lookup. A report is always written, **even when there are zero movements**, so there is a complete audit trail every month.

Every report contains the following columns:

| Column | What it tells you |
|---|---|
| `country` | Always Italy |
| `source` | Which dataset the row came from — Current Master or Forecast Master |
| `metric` | Which measure moved — Residual Value or List Price |
| `vehicle_type` | Car or LCV classification |
| `national_code` | The vehicle identifier |
| `benchmark` | A readable label of the scenario, e.g. `36m_30000_10000pa` |
| `annual_miles` | Annual mileage of the scenario |
| `residual_age_months` | Vehicle age, in months |
| `residual_mileage` | Mileage of the scenario |
| `previous_issue_date` | The earlier month being compared |
| `current_issue_date` | The latest month being compared |
| `previous_value` | The value last month |
| `current_value` | The value this month |
| `pct_change` | The percentage change (signed) |
| `threshold_pct` | The limit this row crossed (2% for List Price, 2.5% for Residual Value) |
| `make`, `model`, `derivative`, `powertrain`, `segment` | Descriptive details so each vehicle is clear at a glance |

### The summary email

Workflow and SMTP settings use the same Airflow Variable, `tg-rv-it`, backed by the Google Secret Manager secret `airflow-variables-tg-rv-it` (separate from the Italy RV settings pipeline's `tg-rv-it-rv-setting`). Its JSON fields are `project_id`, `region`, `env`, `output_bucket`, `smtp_host`, `smtp_port`, `email_from`, `smtp_email_password`, and `email_to`. Recipients come from `email_to` (a comma-separated string or a list); if none are configured the email is logged but not delivered. Store SMTP credentials only in the secret, never in source code.

One email is sent on **every** run, success or failure.

**✅ On success**, the email contains:

- A **reports summary** — one row per dataset (Current and Forecast) showing the current and previous publication dates, their source row counts, and a direct link to each report.
- A **threshold statistics** breakdown — per dataset and per measure (Residual Value, List Price): the threshold applied, how many scenarios crossed it, how many were increases vs decreases, and the largest increase and largest decrease (with the national code of the vehicle involved).
  Price rises and drops are labelled as record counts. Emails use black text on white backgrounds. "None flagged" means no change in that direction met the threshold; a note explains scenario counts and vehicle national codes.

**⚠️ On failure**, the email contains:

- A **step-and-reason table** stating exactly which step failed and why, in plain language (e.g. *"Current Master: no data found for September 2026"*).
- A note of **any partial files that were removed** by the safety cleanup.

---

## 6. Development vs Production

The job runs in two separate, clearly isolated environments. **Development (Dev)** is where we build and test safely; **Production (Prod)** is the live environment the business relies on. They never share data or storage.

| | 🟡 Development (Dev) | 🟢 Production (Prod) |
|---|---|---|
| **Purpose** | Build, test, and validate changes safely | Live monthly runs for the business |
| **Output storage bucket** | `prj-ml-cap-rv-uk-d-tg-rv-it-rv-settings-output` | `prj-ml-cap-rv-uk-p-tg-rv-it-rv-settings-output` |
| **Environment marker** | `-d-` in the bucket name signals **Dev** | `-p-` in the bucket name signals **Prod** |
| **Who sees the output** | The delivery team | The business distribution list |
| **Status** | Target for the first deployment | Promoted once Dev is signed off |

> The Dev bucket is the default used by the code. The Prod bucket name follows the `-p-` naming convention and is to be confirmed. In each environment the bucket actually used comes from `output_bucket` in the `tg-rv-it` secret.

> The only thing that changes between environments is the **configuration** (which bucket and project to use) — the logic stays identical. This is controlled by a secure environment setting, so the same tested code runs in both places.

---

## 7. Where the Reports Are Stored

Reports are saved to Google Cloud Storage, neatly organised so each month sits alongside the previous ones. The same folder layout is used in both environments — only the top-level bucket name differs.

**Development**
```text
prj-ml-cap-rv-uk-d-tg-rv-it-rv-settings-output/   ← Dev bucket (-d-)
└── italy_autovista_monitoring/
    ├── current/
    │   └── autovista_current_price_changes_<run date>.csv
    └── forecast/
        └── autovista_forecast_price_changes_<run date>.csv
```

**Production**
```text
prj-ml-cap-rv-uk-p-tg-rv-it-rv-settings-output/   ← Prod bucket (-p-)
└── italy_autovista_monitoring/
    ├── current/
    │   └── autovista_current_price_changes_<run date>.csv
    └── forecast/
        └── autovista_forecast_price_changes_<run date>.csv
```

- **No new buckets are created** — we reuse Italy's existing output buckets.
- The run date is part of each file name, so reports never overwrite each other and the full history is preserved.

---

## 8. Schedule & Reliability

| | |
|---|---|
| 📅 **When it runs** | Monthly, on the **23rd** of every month at 09:00 (Europe/Rome) |
| 🔁 **Automatic retries** | Built in for transient issues |
| ⏱️ **Time limits** | Each step has a safe limit so a stuck run cannot hang indefinitely |
| 📧 **Always notifies** | An email is sent on every run — success or failure |

The schedule assumes the latest AutoVista publication has landed before the 23rd. If it has not, the health check fails gracefully and a failure email is sent — the job never produces a misleading report.

---

### Related Documents

- [autovista_business_problem_and_schema.md](autovista_business_problem_and_schema.md) — the business problem, fields, and thresholds in detail.
- [autovista_combination_key_analysis.md](autovista_combination_key_analysis.md) — why the four-field comparison key is the correct way to match scenarios.
