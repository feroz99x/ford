import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SAMPLE_FILES_DIR = ROOT.parent.parent / "sample_files"


@pytest.fixture
def sample_dir():
    if not SAMPLE_FILES_DIR.is_dir():
        pytest.skip(f"sample_files not found at {SAMPLE_FILES_DIR}")
    return SAMPLE_FILES_DIR
