"""Shared pytest setup for the CAP RV UK test suite.

WHY THIS FILE EXISTS
--------------------
Several modules under ``plugins/`` and ``include/`` import heavy third-party
libraries at the top of the file (Airflow, the Google Cloud SDKs, MSAL) and a
couple of them even read an Airflow Variable *at import time*:

    credentials = json.loads(Variable.get("astro-cap-rv-uk-workflow"))

Those libraries are present inside the CI coverage image, but NOT in a plain
local dev environment — so ``import`` would fail before a single test runs.

To let the pure-logic helper functions be unit-tested anywhere, we register
lightweight stand-in ("stub") modules in ``sys.modules`` **only when the real
library cannot be imported**. In the CI image the real libraries win and these
stubs are never installed (except MSAL, which is cap-specific and not baked
into the shared image). The tests only exercise pure functions and mock any
client calls, so the stubs are never actually run.

This file is imported by pytest automatically before test collection, so the
stubs are in place before any ``plugins`` / ``include`` module is imported.
"""
import json
import sys
import types

# Returned by the fake Variable.get so module-level `json.loads(Variable.get(...))`
# succeeds locally. In the CI image the REAL Variable (set by the coverage task)
# is used instead, so this value is local-only.
_FAKE_CREDENTIALS = json.dumps({
    "entra_id_client_id": "test-client-id",
    "entra_id_client_credential": "test-client-credential",
    "entra_id_authority": "https://login.microsoftonline.com/test-tenant",
    "entra_id_scope": "test-scope/.default",
    "cap_subscriber_id": "test-subscriber",
    "cap_password": "test-password",
    "datapower_url": "https://mgwtest.ford.com/8050/datadownload/datadownload_webservice.asmx",
    "bucket": "test-bucket",
    "project_id": "test-project",
    "staging_dataset": "uk_cap_valuations_staging",
    "main_dataset": "uk_cap_valuations",
    "smtp_host": "test-smtp-host",
    "smtp_port": "25",
    "email_from": "test-from@ford.com",
    "smtp_email_password": "test-password",
    "email_to": "test-to@ford.com",
})


def _module(name):
    """Create (or fetch) a module object registered under ``name``."""
    mod = sys.modules.get(name)
    if mod is None:
        mod = types.ModuleType(name)
        sys.modules[name] = mod
    return mod


# ─── Airflow (SDK, exceptions, Google provider hook) ──────────────────────────
try:  # Real Airflow is present in the CI image — use it as-is.
    import airflow.sdk  # noqa: F401
except Exception:  # Local dev: register a minimal Airflow stand-in.
    airflow = _module("airflow")

    sdk = _module("airflow.sdk")

    class Variable:
        """Minimal stand-in. Tests patch .get()/.set() where behaviour matters."""

        _store = {}

        @staticmethod
        def get(key, default=None):
            return _FAKE_CREDENTIALS

        @classmethod
        def set(cls, key, value):
            cls._store[key] = value

    def get_current_context():
        return {}

    sdk.Variable = Variable
    sdk.get_current_context = get_current_context
    airflow.sdk = sdk

    sdk_exc = _module("airflow.sdk.exceptions")

    class AirflowFailException(Exception):
        pass

    class AirflowTaskTimeout(Exception):
        pass

    sdk_exc.AirflowFailException = AirflowFailException
    sdk_exc.AirflowTaskTimeout = AirflowTaskTimeout

    # airflow.providers.google.cloud.hooks.bigquery.BigQueryHook
    _module("airflow.providers")
    _module("airflow.providers.google")
    _module("airflow.providers.google.cloud")
    _module("airflow.providers.google.cloud.hooks")
    bq_hook_mod = _module("airflow.providers.google.cloud.hooks.bigquery")

    class BigQueryHook:  # pragma: no cover - never executed in unit tests
        def __init__(self, *args, **kwargs):
            pass

        def get_client(self, *args, **kwargs):
            return None

    bq_hook_mod.BigQueryHook = BigQueryHook


# ─── Google Cloud SDKs (storage, bigquery) ────────────────────────────────────
try:  # Present in the CI image (pulled in by the vertex-ai/google requirements).
    from google.cloud import storage as _storage  # noqa: F401
    from google.cloud import bigquery as _bigquery  # noqa: F401
except Exception:  # Local dev: minimal stubs — only the import names are needed.
    google = _module("google")
    gcloud = _module("google.cloud")

    storage_mod = _module("google.cloud.storage")

    class Client:  # pragma: no cover - never executed in unit tests
        def __init__(self, *args, **kwargs):
            pass

    storage_mod.Client = Client

    bigquery_mod = _module("google.cloud.bigquery")
    # Attributes referenced only inside functions the unit tests do not call.
    bigquery_mod.LoadJobConfig = object
    bigquery_mod.QueryJobConfig = object
    bigquery_mod.SchemaField = object
    bigquery_mod.ScalarQueryParameter = object
    bigquery_mod.SourceFormat = types.SimpleNamespace(CSV="CSV")
    bigquery_mod.WriteDisposition = types.SimpleNamespace(WRITE_TRUNCATE="WRITE_TRUNCATE")

    google.cloud = gcloud
    gcloud.storage = storage_mod
    gcloud.bigquery = bigquery_mod


# ─── MSAL (cap-specific — not in the shared CI image) ─────────────────────────
try:
    import msal  # noqa: F401
except Exception:
    msal_mod = _module("msal")

    class ConfidentialClientApplication:  # pragma: no cover
        def __init__(self, *args, **kwargs):
            pass

    class MsalError(Exception):
        pass

    msal_mod.ConfidentialClientApplication = ConfidentialClientApplication
    msal_mod.MsalError = MsalError


# ─── requests (usually present; stub as a safety net) ─────────────────────────
try:
    import requests  # noqa: F401
except Exception:
    requests_mod = _module("requests")

    class RequestException(Exception):
        pass

    class Session:  # pragma: no cover
        pass

    requests_mod.RequestException = RequestException
    requests_mod.Session = Session


# ─── Force Variable.get to return fake credentials during tests ───────────────
# Airflow 3.x resolves Variables through the Task SDK execution context (an API
# server / supervisor), which is NOT available under pytest — so a real
# Variable.get() raises VARIABLE_NOT_FOUND even after `airflow variables set`.
# Several modules read the secret Variable at IMPORT time
# (`credentials = json.loads(Variable.get("astro-cap-rv-uk-workflow"))`), so we
# override Variable.get on whichever airflow.sdk is loaded (real in CI, stub
# locally) to hand back our fake credentials. Tests needing specific values
# patch Variable.get themselves; patch/restore still works on top of this.
import airflow.sdk as _airflow_sdk  # noqa: E402


def _fake_variable_get(*args, **kwargs):
    return _FAKE_CREDENTIALS


_airflow_sdk.Variable.get = staticmethod(_fake_variable_get)


# ─── Neutralise the `finally: time.sleep(5)` in the operators ─────────────────
# Every orchestration entrypoint ends with a 5s sleep so Fluent Bit can flush
# logs before the pod exits. That would make the test suite crawl, so this
# autouse fixture replaces time.sleep with a no-op for the duration of each test.
import time as _time  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_real_sleep(monkeypatch):
    monkeypatch.setattr(_time, "sleep", lambda *args, **kwargs: None)
