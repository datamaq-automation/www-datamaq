"""tests/unit/test_contact_info_validation.py"""

import pytest

from src.domain.leads.value_objects import ContactInfo


def test_email_invalido_lanza_value_error() -> None:
    with pytest.raises(ValueError):
        ContactInfo(name="x", email="no-es-un-email")


def test_email_valido_no_lanza() -> None:
    info = ContactInfo(name="x", email="lead@datamaq.com.ar")
    assert info.email == "lead@datamaq.com.ar"


def test_email_none_no_lanza() -> None:
    info = ContactInfo(name="x", email=None)
    assert info.email is None
