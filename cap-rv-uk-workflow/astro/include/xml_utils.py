"""Hardened, dependency-free XML parsing shared by the operators.

CAP SOAP responses are parsed here through a single stdlib parser guarded
against XXE and entity-expansion ("billion laughs") attacks (CWE-611 / CWE-776):
any DTD/entity declaration is rejected up front, and Python's ElementTree parser
does not resolve external entities. Centralised so the hardening lives in one
place (no third-party XML dependency, keeping the license scanner clean).
"""
import xml.etree.ElementTree as ElementTree

from include import exceptions as ce


def parse_xml(content, context="XML response"):
    """Parse XML bytes safely and return the root element.

    Rejects any ``<!DOCTYPE`` / ``<!ENTITY`` declaration before parsing — this
    removes the entity-expansion (billion-laughs) and XXE vectors, since those
    require a DTD/entity to be defined. XML keywords are case-sensitive (always
    uppercase), so the plain byte search is exact. Raises ``XMLParseException``
    on a rejected declaration or malformed input; ``context`` identifies the
    source in the error message.
    """
    if b"<!DOCTYPE" in content or b"<!ENTITY" in content:
        raise ce.XMLParseException(f"DTD/entity declarations not allowed in {context}")
    try:
        return ElementTree.fromstring(content)
    except ElementTree.ParseError as e:
        raise ce.XMLParseException(f"Malformed {context}: {e}")

