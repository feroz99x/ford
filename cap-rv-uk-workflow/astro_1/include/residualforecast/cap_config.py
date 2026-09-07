"""CAP product IDs and valuation book mapping (mirrors astro/include/constants.py)."""

from __future__ import annotations

from include.residualforecast import input_config as cfg

# product_id -> CAP CSV code prefix
PRODUCT_CODE = {
    "1324": "CPRVAL",
    "1204": "CPRRVN",
    "1242": "CPRRVU",
    "1202": "LPRVAL",
    "1206": "LPRRVN",
    "1359": "LPRRVU",
}

VALUATION_BOOKS = {
    cfg.PV: {
        "black": "1324",
        "new_gold": "1204",
        "used_gold": "1242",
    },
    cfg.CV: {
        "black": "1202",
        "new_gold": "1206",
        "used_gold": "1359",
    },
}

# PV -> Clean, CV -> Average (Alteryx valuation grade)
BLACK_BOOK_GRADE = {
    cfg.PV: "Clean",
    cfg.CV: "Average",
}

TERM_MONTHS = list(range(6, 90, 6))
