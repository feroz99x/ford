"""Unit tests for include.xml_utils.

Confirm safe parsing of well-formed XML and rejection of DTD/entity
declarations (XXE / billion-laughs, CWE-611 / CWE-776) and malformed input.
"""
import pytest

from include import exceptions as ce
from include import xml_utils


def test_parse_xml_returns_root_element_for_valid_document():
    root = xml_utils.parse_xml(b"<root><child>value</child></root>")
    assert root.tag == "root"
    assert root.find("child").text == "value"


def test_parse_xml_rejects_doctype_declaration():
    payload = b'<?xml version="1.0"?><!DOCTYPE foo><root/>'
    with pytest.raises(ce.XMLParseException):
        xml_utils.parse_xml(payload)


def test_parse_xml_rejects_entity_declaration():
    payload = b'<!ENTITY xxe "boom"><root/>'
    with pytest.raises(ce.XMLParseException):
        xml_utils.parse_xml(payload)


def test_parse_xml_raises_on_malformed_input():
    with pytest.raises(ce.XMLParseException):
        xml_utils.parse_xml(b"<root><unclosed></root>")


def test_parse_xml_error_message_includes_context():
    with pytest.raises(ce.XMLParseException) as exc_info:
        xml_utils.parse_xml(b"<bad", context="SOAP body")
    assert "SOAP body" in str(exc_info.value)
