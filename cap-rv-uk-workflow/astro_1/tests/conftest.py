import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SAMPLE_FILES_DIR = ROOT.parent.parent / "sample_files"
LOCAL_OUTPUT_DIR = ROOT / "tests" / "output"
DEFAULT_FORECAST_MONTH = "2026-06"


@pytest.fixture(scope="session")
def resources_dir():
    """Small dummy inputs under tests/residualforecast/resources/inputs."""
    from tests.residualforecast.resources.fixtures import build_all, inputs_dir

    build_all()
    path = inputs_dir()
    if not path.is_dir():
        pytest.skip(f"test resources not built at {path}")
    return path


@pytest.fixture
def expected_dir():
    from tests.residualforecast.resources.fixtures import build_all, expected_dir as _expected

    build_all()
    return _expected()


@pytest.fixture
def sample_dir():
    """Legacy full sample_files — use only for manual e2e runs."""
    if not SAMPLE_FILES_DIR.is_dir():
        pytest.skip(f"sample_files not found at {SAMPLE_FILES_DIR}")
    return SAMPLE_FILES_DIR


@pytest.fixture
def local_output_dir(tmp_path):
    """Per-test output folder (fast; does not write to tests/output)."""
    return tmp_path / "output"


@pytest.fixture
def forecast_month():
    return DEFAULT_FORECAST_MONTH
