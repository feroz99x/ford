"""GCS bucket and path resolution for residual forecast.

Environment-specific bucket names come from the Airflow Variable
``residual_forecast_config`` (JSON in GCP Secret Manager per deployment).
Dev defaults are used when the Variable is missing (local tests / first deploy).
"""

import json

from include.residualforecast import input_config as cfg

# Dev defaults — overridden in prod via residual_forecast_config Variable.
_DEFAULT_INPUT_BUCKET = "prj-ml-cap-rv-uk-d-tg-rv-fr-inv-input"
_DEFAULT_OUTPUT_BUCKET = "prj-ml-cap-rv-uk-d-tg-rv-fr-inv-output"
_DEFAULT_CAP_BUCKET = "prj-ml-cap-rv-uk-d-dev-ml-cap-rv-uk"
_DEFAULT_ALFA_EXTRACT_BUCKET = "1360-alfa-sales"
_DEFAULT_TCM_BUCKET = "1213-tcm-info-pv-cv"
_DEFAULT_GCP_PROJECT = "ml-cap-rv-uk-i-d-400"

VARIABLE_NAME = "residual_forecast_config"


def _dev_defaults():
    return {
        "input_bucket": _DEFAULT_INPUT_BUCKET,
        "output_bucket": _DEFAULT_OUTPUT_BUCKET,
        "cap_bucket": _DEFAULT_CAP_BUCKET,
        "alfa_extract_bucket": _DEFAULT_ALFA_EXTRACT_BUCKET,
        "tcm_bucket": _DEFAULT_TCM_BUCKET,
        "gcp_project": _DEFAULT_GCP_PROJECT,
    }


def resolve_env_config():
    """Load bucket/project from Airflow Variable, falling back to dev defaults."""
    config = _dev_defaults()
    try:
        from airflow.sdk import Variable

        raw = Variable.get(VARIABLE_NAME, default=None)
    except Exception:
        raw = None

    if raw:
        try:
            data = json.loads(raw) if isinstance(raw, str) else dict(raw)
            for key in config:
                if key in data and data[key]:
                    config[key] = data[key]
        except (TypeError, ValueError):
            pass

    return config


def build_paths(forecast_month, segment, env=None):
    """Build GCS prefixes for a forecast month and segment (alfa | lps)."""
    env = env or resolve_env_config()
    month = forecast_month.strip().rstrip("/")
    seg = segment.strip().lower().rstrip("/")

    return {
        "input_bucket": env["input_bucket"],
        "output_bucket": env["output_bucket"],
        "cap_bucket": env["cap_bucket"],
        "alfa_extract_bucket": env["alfa_extract_bucket"],
        "tcm_bucket": env["tcm_bucket"],
        "gcp_project": env["gcp_project"],
        "static_prefix": cfg.static_prefix(),
        "input_prefix": cfg.inputs_prefix(month, seg),
        "output_prefix": cfg.outputs_prefix(month, seg),
        "combined_output_prefix": cfg.combined_outputs_prefix(month),
        "forecast_month": month,
        "segment": seg,
    }
