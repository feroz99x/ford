from tests.residualforecast.local_reader import _match_file


def test_match_file_glob(tmp_path):
    (tmp_path / "Alfa Extract FORMATTED June 26.xlsx").write_bytes(b"x")
    found = _match_file(tmp_path, "Alfa Extract*.xlsx")
    assert found == "Alfa Extract FORMATTED June 26.xlsx"


def test_match_file_missing(tmp_path):
    assert _match_file(tmp_path, "missing.xlsx") is None
