"""Residual Forecast — input-file manifest and GCS location config.

Scope (current phase): the **ALFA** segment only, for both vehicle types
**PV** (passenger) and **CV** (commercial). Derived directly from the two
Alteryx workflows:

  * ``Residual Forecast v03 JUNE 2026 PVs ALFA.yxwz``   (PV)
  * ``Residual Forecast v04 June 2026 CV ALFA.yxwz``    (CV)

Everything here is plain data + pure functions (no pandas / GCS imports) so it
can be unit-tested anywhere. The GCS reading itself lives in ``gcs_reader.py``.

──────────────────────────────────────────────────────────────────────────────
NOTE ON FILE AVAILABILITY
──────────────────────────────────────────────────────────────────────────────
Of the 9 distinct Excel inputs the two ALFA workflows originally expected, 8 are
present in the ``python/sample_files`` sample set. The 9th — the GDMS Options
Maturity Report — was confirmed **OBSOLETE** by the business (email, 2026-09):
the whole early-settlement-adjustment branch of the workflow that consumed it
is no longer required. It is marked ``status=OBSOLETE`` below rather than
``AVAILABLE``/``NEEDS_SOURCING`` so:
  (a) the Step-1 read/validate task does not request it or fail because of it,
  (b) ``required_files()`` never returns it for either vehicle type, and
  (c) the fact that it was intentionally dropped (not merely "not gotten to
      yet") stays visible in code, not just in a doc someone might not read.

See docs/residual-forecast/alteryx-to-airflow-migration-research.md §5a/§7#8
and docs/residual-forecast/input-files.md §2 for the full traced mechanism and
the pending downstream decision this creates (see PENDING DECISION below).

──────────────────────────────────────────────────────────────────────────────
PENDING DECISION — Handback Count / Handback Amount, now unadjusted
──────────────────────────────────────────────────────────────────────────────
The GDMS-derived ``Early Sett perc`` fed directly into the FINAL report fields:
    adj HBCount ES  = Handback Count  * Early Sett perc
    adj Loss amt ES = Handback amount * Early Sett perc
With that branch obsolete, this codebase's interim assumption is that the
final report should use ``Handback Count`` / ``Handback amount`` DIRECTLY
(i.e. as if ``Early Sett perc`` were always 1 — which is in fact the Alteryx
formula's own fallback branch when ``outstanding accounts < Base Expected
Maturities``). This is a pragmatic default chosen because the business email
confirming GDMS is obsolete did not specify what should replace the
adjustment, not a confirmed final answer — **flagged for SME sign-off before
this is treated as production-final** (see open question #8 in the research
doc).

NOTE — the extract file is SHARED by PV and CV, not split per vehicle type:
tracing the workflow XML confirmed ToolID 455 ("Select LPS Report") points at
the identical file path in both the PV and CV .yxwz files, and the sample data
itself contains a mix of passenger (Puma, Kuga, Focus, Capri, Mustang) and
commercial (Transit Custom, Ranger, Tourneo Custom) models in the same sheet.
The PV/CV split is done by the JOIN against each workflow's own TCM file (see
"tcm_pv" / "tcm_cv" below) — only Extract rows whose account number matches a
row in that TCM file survive into that segment's analysis. An earlier version
of this manifest incorrectly modelled a separate "extract_cv" file; that has
been retracted — there is only ever ONE extract file, used by both segments.

The raw CAP valuation CSVs (CPRVAL / CPRRVN / CPRRVU for PV; LPRVAL + the open
CPRRVN/CPRRVU-vs-LPRRVN/LPRRVU question for CV) are intentionally NOT listed as
Excel inputs here — that data is already landed in BigQuery by the existing
``cap_data_ingestion_dag`` and will be read from there in a later step. The
``*ASCII File Names.xlsx`` files below are only the column-name definitions for
those CSVs (see docs/residual-forecast/alteryx-to-airflow-migration-research.md §3 and
docs/residual-forecast/input-files.md).
"""

# ─── Vehicle types ────────────────────────────────────────────────────────────
PV = "PV"  # passenger vehicles
CV = "CV"  # commercial vehicles
VEHICLE_TYPES = (PV, CV)

# ─── File availability status ─────────────────────────────────────────────────
AVAILABLE = "AVAILABLE"            # a sample of this file exists / expected in GCS
NEEDS_SOURCING = "NEEDS_SOURCING"  # not in the sample set — must be provided
OBSOLETE = "OBSOLETE"              # confirmed by the business as no longer required;
                                    # excluded from required_files() for every vehicle type

# ─── GCS location defaults ────────────────────────────────────────────────────
# Sample bucket + project provided for the dev environment. These are defaults;
# the operator lets an Airflow Variable ("residual_forecast_config" JSON with
# keys "bucket" / "project_id") override them without a code change.
DEFAULT_GCS_BUCKET = "prj-ml-cap-rv-uk-d-dev-ml-cap-rv-uk"
DEFAULT_GCP_PROJECT = "ml-cap-rv-uk-i-d-400"

# Input files are expected under a run-date "folder" (object-name prefix) in the
# bucket, e.g. gs://<bucket>/2026-07-01/<file>.xlsx  (matches the sample bucket
# layout). The prefix is passed in per-run (DAG param / logical date), not baked
# in here.
DEFAULT_RUN_DATE_PREFIX = "2026-07-01"

# Sentinel used in a sheet spec's header-row value when the sheet has no header
# row we can rely on yet (e.g. the un-sampled GDMS report) — the reader then just
# captures the raw shape instead of naming columns.
HEADER_UNKNOWN = None

# ─── Input-file manifest ──────────────────────────────────────────────────────
# Each entry:
#   key            : stable logical id used across the pipeline / in XCom
#   description    : human-readable role
#   filename_glob  : case-insensitive glob matched against the blob's basename
#                    (patterns tolerate the monthly "June 26" style suffixes)
#   used_by        : which vehicle types require this file
#   sheets         : {sheet_name_or_index: header_row_index_or_None}
#                    - a string key selects that named worksheet
#                    - an int key selects by position (0 = first sheet), used
#                      where the sheet name is unstable (e.g. "Alfa_Sales_...(2)")
#   status         : AVAILABLE | NEEDS_SOURCING | OBSOLETE
INPUT_FILES = {
    # ── shared reference inputs (both PV and CV) ──────────────────────────────
    "forecast_parameters": {
        "description": "Forecast rates (expense %, auction, handback rates) + model-name lookup table",
        "filename_glob": "Forecast Parameters.xlsx",
        "used_by": (PV, CV),
        "sheets": {"Sheet1": 0, "Lookups": 0},
        "status": AVAILABLE,
    },
    # CONFIRMED OBSOLETE by the business (email, 2026-09): "the part of the flow
    # that uses the GDMS Request 6913 - UK Options Maturity Rpt.xlsx report is
    # now obsolete and no longer required." Kept in the manifest (rather than
    # deleted outright) so the history/reasoning stays visible in code, but
    # status=OBSOLETE means required_files() never returns it — the Step-1
    # read task will neither request nor wait on this file for either PV or CV.
    "gdms_options_maturity": {
        "description": "[OBSOLETE — do not port] GDMS UK Options Maturity report — the "
                        "'Combined' sheet supplied the ORIGINALLY-SCHEDULED maturity "
                        "population per month (by age-at-maturity bucket: <=24 / 25-36 / "
                        "37-48 months), used to detect early settlements by comparison "
                        "against our own live 'outstanding accounts' count. This whole "
                        "early-settlement-adjustment branch (Join ToolID 446/448, Formula "
                        "447/449 producing 'Early Sett perc', 'adj HBCount ES', 'adj Loss "
                        "amt ES') is confirmed obsolete and should NOT be ported to Python. "
                        "See docs/residual-forecast/input-files.md §2 and "
                        "docs/residual-forecast/alteryx-to-airflow-migration-research.md §5a.",
        "filename_glob": "GDMS Request*Maturity Rpt.xlsx",
        "used_by": (),  # no longer required by ANY vehicle type
        "sheets": {
            "Diesel Report": HEADER_UNKNOWN,
            "Petrol Report": HEADER_UNKNOWN,
            "Combined": HEADER_UNKNOWN,
        },
        "status": OBSOLETE,
    },
    "lps_header": {
        "description": "Clean column-name list applied positionally to the extract file",
        "filename_glob": "LPS Header.xlsx",
        "used_by": (PV, CV),
        "sheets": {"Sheet1": 0},
        "status": AVAILABLE,
    },
    "cprval_ascii_names": {
        "description": "Column-name definitions for the CAP valuation CSV (CPRVAL / Black Book)",
        "filename_glob": "CPRVAL ASCII File Names.xlsx",
        "used_by": (PV, CV),
        "sheets": {"Sheet1": 0},
        "status": AVAILABLE,
    },
    "cprrvn_ascii_names": {
        "description": "Column-name definitions for the CAP New Gold Book CSV (CPRRVN)",
        "filename_glob": "CPRRVN ASCII File Names.xlsx",
        "used_by": (PV, CV),
        "sheets": {"Sheet1": 0},
        "status": AVAILABLE,
    },
    "cprrvu_ascii_names": {
        "description": "Column-name definitions for the CAP Used Gold Book CSV (CPRRVU)",
        "filename_glob": "CPRRVU ASCII File Names.xlsx",
        "used_by": (PV, CV),
        "sheets": {"Sheet1": 0},
        "status": AVAILABLE,
    },
    # ── shared extract (SINGLE file — contains BOTH PV and CV vehicles) ───────
    # CONFIRMED by tracing the workflow XML: ToolID 455 ("Select LPS Report") in
    # BOTH the PV and CV .yxwz files points at the identical file path, and the
    # sample data itself contains a mix of passenger models (Puma, Kuga, Focus,
    # Capri, Mustang) and commercial models (Transit Custom, Ranger, Tourneo
    # Custom) in the same sheet. The PV/CV split happens later, via the JOIN
    # against each workflow's own vehicle-type-specific TCM file (see "tcm_pv" /
    # "tcm_cv" below): only Extract rows whose PROPOSAL matches an account number
    # present in that TCM file survive into the analysis — the join itself acts
    # as the segment filter. There is NO separate CV-only extract file.
    "extract": {
        "description": "Combined ALFA vehicle/contract extract ('LPS Report' input) — "
                        "contains BOTH PV and CV vehicles; segment split happens via the "
                        "join against the vehicle-type-specific TCM file, not by filename",
        "filename_glob": "Alfa Extract*.xlsx",
        "used_by": (PV, CV),
        "sheets": {0: 0},  # first sheet; sheet name ("Alfa_Sales_...(2)") is unstable
        "status": AVAILABLE,
    },
    # ── PV-only inputs ────────────────────────────────────────────────────────
    "tcm_pv": {
        "description": "ALFA PV MIS/TCM residual-risk file (Car_ALFA) — also acts as the "
                        "PV segment filter when joined against the shared 'extract' file",
        "filename_glob": "TCM Information for Residual Risk Forecasting - Car_ALFA*.xlsx",
        "used_by": (PV,),
        "sheets": {"sheet1": 1},  # row 0 is a report title; real header is row 1
        "status": AVAILABLE,
    },
    # ── CV-only inputs ────────────────────────────────────────────────────────
    "tcm_cv": {
        "description": "ALFA CV MIS/TCM residual-risk file (CV_ALFA) — also acts as the "
                        "CV segment filter when joined against the shared 'extract' file",
        "filename_glob": "TCM Information for Residual Risk Forecasting - CV_ALFA*.xlsx",
        "used_by": (CV,),
        "sheets": {"sheet1": 1},
        "status": AVAILABLE,
    },
}


def required_files(vehicle_types):
    """Return the manifest entries required for the given vehicle type(s).

    Args:
        vehicle_types: iterable of vehicle-type codes (e.g. ["PV"], ["PV","CV"]).

    Returns:
        dict {key: spec} of the files needed for those vehicle types, preserving
        the manifest's declaration order.

    Raises:
        ValueError: if any requested vehicle type is not recognised.
    """
    requested = list(vehicle_types)
    unknown = [vt for vt in requested if vt not in VEHICLE_TYPES]
    if unknown:
        raise ValueError(
            f"Unknown vehicle type(s) {unknown}; valid options are {list(VEHICLE_TYPES)}"
        )
    wanted = set(requested)
    return {
        key: spec
        for key, spec in INPUT_FILES.items()
        # OBSOLETE entries are excluded explicitly (not just via an empty
        # used_by tuple) so the intent is obvious even if a future edit
        # accidentally repopulates used_by on an obsolete entry.
        if spec["status"] != OBSOLETE and wanted.intersection(spec["used_by"])
    }
