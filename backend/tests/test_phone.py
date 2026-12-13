import pytest

from app.core.phone import normalize_phone, phone_variants


@pytest.mark.parametrize(
    "raw",
    ["03001234567", "3001234567", "+923001234567", "923001234567", "+92 300 1234567"],
)
def test_normalize_phone_to_canonical(raw):
    assert normalize_phone(raw) == "+923001234567"


def test_phone_variants_include_legacy_forms():
    assert phone_variants("03001234567") == [
        "+923001234567",
        "03001234567",
        "3001234567",
    ]
