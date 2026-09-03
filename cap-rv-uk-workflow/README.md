# CAP RV UK Workflow

Airflow DAG for ingesting CAP HPI vehicle valuation and description data into GCP (GCS + BigQuery).

## Overview

This pipeline downloads monthly/daily bulk data files from the CAP HPI SOAP API, validates their schema integrity, and uploads them to Google Cloud Storage. It runs on Astronomer Airflow with Kubernetes pod execution.

## Architecture

- [High-level architecture](docs/architecture.md) — major systems, data stores, and integrations.
- [Monthly ingestion sequence](docs/monthly-ingestion-sequence.md) — one ingestion run from the CAP publication check through BigQuery publication and final notification.

## DAG: `cap_data_ingestion_dag`

**Trigger:** Manual (schedule=None, to be configured)

**Products ingested (8):**

| Product ID | Code   | Name                        |
|-----------|--------|-----------------------------|
| 1198      | CDEVAL | Car Codes & Descriptions    |
| 1200      | LDEVAL | LCV Codes & Descriptions    |
| 1202      | LPRVAL | Red Book LCV                |
| 1204      | CPRRVN | Car New Gold Book           |
| 1206      | LPRRVN | LCV New Monitor             |
| 1242      | CPRRVU | Car Used Gold Book Platinum+|
| 1324      | CPRVAL | Black Book                  |
| 1359      | LPRRVU | LCV Used Monitor            |

**Task flow:**

```
cap_to_gcs [x8 mapped]  →  all_products_validated (gate, all_success)
                         →  cleanup_gcs_on_failure (cleanup, one_failed)
```

- **cap_to_gcs**: Downloads, extracts, validates, and uploads one product per mapped task instance.
- **all_products_validated**: Gate task — only proceeds if all 8 products pass. Future downstream tasks chain off this.
- **cleanup_gcs_on_failure**: Runs only when at least one product fails. Deletes all GCS files for the run date to ensure no partial data remains.

## Data Integrity Checks

Before uploading to GCS, each product's schema is validated against a static YAML baseline (`include/schemas/`):

1. **Schema validation** — field names, types, and order must match the baseline exactly. Non-retryable on failure.
2. **Row count validation** — actual CSV row count must match `Total Records` from the metadata file. Retryable on failure.

## Project Structure

```
astro/
├── dags/
│   └── cap_data_ingestion.py       # DAG definition
├── plugins/
│   └── cap_to_gcs_operator.py      # Core logic (download, validate, upload, cleanup)
├── include/
│   ├── callbacks.py                 # on_failure_callback (logging + alerting)
│   ├── constants.py                 # Error codes
│   ├── exceptions.py                # Custom exception hierarchy
│   ├── resource_specs.py            # K8s pod resource specs
│   └── schemas/                     # Static YAML schema baselines (8 files)
├── Dockerfile                       # Astronomer runtime image
└── requirements.txt                 # Python dependencies
```

## Error Handling

| Error Code | Exception                    | Retryable | Description                          |
|-----------|------------------------------|-----------|--------------------------------------|
| 1000      | AuthTokenAcquireException    | Yes       | Entra ID token acquisition failed    |
| 2000      | SoapRequestException         | Yes       | SOAP HTTP error or timeout           |
| 3000      | XMLParseException            | Yes       | Malformed XML response               |
| 3001      | ZipWriteException            | Yes       | Failed to write ZIP to disk          |
| 3002      | ZipExtractException          | Yes       | Failed to extract ZIP                |
| 4000      | InputValidationException     | Yes       | Invalid input / path traversal       |
| 5000      | SchemaValidationException    | **No**    | Schema mismatch vs baseline          |
| 5001      | RowCountValidationException  | Yes       | Row count mismatch vs metadata       |

## Authentication

- **CAP HPI API**: Entra ID client credentials → Bearer token, sent to DataPower proxy (`mgwdev.ford.com:8050`)
- **CAP credentials**: `SubscriberID` + `Password` in SOAP envelope body
- **All secrets**: Stored in GCP Secret Manager, surfaced via Airflow Variables

## Infrastructure

- **Runtime**: Astronomer Airflow (astro-runtime 3.2-5, Python 3.13)
- **Execution**: Kubernetes executor, 1 pod per mapped task
- **Proxy**: `internet.ford.com:83` for outbound from MSAL auth
- **Gateway**: DataPower at `mgwdev.ford.com:8050` for CAP API calls
- **Pod resources**: 1 CPU, 1Gi RAM, 1Gi ephemeral storage per download task

## CI/CD

Tekton pipelines in `.tekton/`:
- `ci_dev.yaml` — build + lint + test
- `cd_dev.yaml` — deploy to dev environment
