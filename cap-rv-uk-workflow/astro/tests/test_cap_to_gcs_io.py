"""I/O helper tests for plugins.cap_to_gcs_operator (zip write + extract).

These exercise the disk-touching helpers using a real temp directory (via the
`TMP_BASE_DIR` override) and a real in-memory ZIP, so no GCS/network is needed.
"""
import base64
import io
import os
import zipfile
from unittest.mock import MagicMock, patch

import pytest

from include import exceptions as ce
from plugins import cap_to_gcs_operator as c


def _zip_bytes():
    """Build a small, valid ZIP containing one CAP-style CSV."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("CPRVAL.Jun.csv", "a,b,c\n")
    return buf.getvalue()


def _soap_response_with_zip(name="20260601-BlackBook-CSV.zip"):
    """Wrap a base64-encoded ZIP in the SOAP File/Chunk XML the parser expects."""
    b64 = base64.b64encode(_zip_bytes()).decode()
    xml = (
        f'<Response xmlns="{c.NAMESPACE_FILE}">'
        f"<File><Name>{name}</Name><Chunk>{b64}</Chunk></File>"
        f"</Response>"
    )
    resp = MagicMock()
    resp.content = xml.encode("utf-8")
    resp.text = xml
    return resp


# ─── write_parsed_zip_file_to_local ───────────────────────────────────────────

def test_write_parsed_zip_writes_file_and_returns_capdate(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "TMP_BASE_DIR", str(tmp_path))
    zip_path, cap_date = c.write_parsed_zip_file_to_local(_soap_response_with_zip(), "1324")
    assert cap_date == "2026-06-01"
    assert os.path.exists(zip_path)
    # The bytes written back must be a valid ZIP.
    assert zipfile.is_zipfile(zip_path)


def test_write_parsed_zip_raises_when_no_file_element(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "TMP_BASE_DIR", str(tmp_path))
    resp = MagicMock()
    resp.content = f'<Response xmlns="{c.NAMESPACE_FILE}"></Response>'.encode()
    resp.text = ""
    with pytest.raises(ce.XMLParseException):
        c.write_parsed_zip_file_to_local(resp, "1324")


def test_write_parsed_zip_raises_when_no_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "TMP_BASE_DIR", str(tmp_path))
    resp = MagicMock()
    resp.content = (
        f'<Response xmlns="{c.NAMESPACE_FILE}">'
        f"<File><Name>20260601-x.zip</Name></File></Response>"
    ).encode()
    resp.text = ""
    with pytest.raises(ce.XMLParseException):
        c.write_parsed_zip_file_to_local(resp, "1324")


# ─── extract_zip_file ─────────────────────────────────────────────────────────

def test_extract_zip_file_extracts_contents(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "TMP_BASE_DIR", str(tmp_path))
    zip_path = c._get_zip_path("1324", "2026-06-01")
    with open(zip_path, "wb") as f:
        f.write(_zip_bytes())

    extracted_dir = c.extract_zip_file("1324", "2026-06-01")
    assert os.path.exists(os.path.join(extracted_dir, "CPRVAL.Jun.csv"))


def test_extract_zip_file_raises_on_bad_zip(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "TMP_BASE_DIR", str(tmp_path))
    zip_path = c._get_zip_path("1324", "2026-06-01")
    with open(zip_path, "wb") as f:
        f.write(b"not a zip")
    with pytest.raises(ce.ZipExtractException):
        c.extract_zip_file("1324", "2026-06-01")


def test_write_parsed_zip_wraps_disk_write_error(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "TMP_BASE_DIR", str(tmp_path))
    # A failure writing the ZIP to disk must surface as ZipWriteException.
    with patch.object(c, "_safe_open", side_effect=OSError("disk full")):
        with pytest.raises(ce.ZipWriteException):
            c.write_parsed_zip_file_to_local(_soap_response_with_zip(), "1324")


# ─── get_files_to_upload error branches ───────────────────────────────────────

def test_get_files_to_upload_returns_empty_when_nothing_matches(tmp_path):
    (tmp_path / "OTHER.Jun.csv").write_text("x", encoding="utf-8")
    # 1324 -> CPRVAL; nothing here starts with CPRVAL, so no matches (warning path).
    assert c.get_files_to_upload(str(tmp_path), "1324") == []


def test_get_files_to_upload_wraps_listdir_oserror():
    with patch.object(c, "_safe_listdir", side_effect=OSError("io error")):
        with pytest.raises(ce.FileFilterException):
            c.get_files_to_upload("/some/dir", "1324")
