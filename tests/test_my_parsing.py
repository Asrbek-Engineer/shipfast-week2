import pytest
from shipfast.parsing import parse_weight
from shipfast.parsing import normalize_phone

def test_phone_9_digits():
    assert normalize_phone("90-123-45-67") == "+998901234567"

def test_phone_12_digits():
    assert normalize_phone("+998 90 123 45 67") == "+998901234567"

def test_phone_old_format_8():
    assert normalize_phone("8 90 123-45-67") == "+998901234567"

def test_phone_na():
    assert normalize_phone("n/a") is None

def test_phone_wrong_length():
    assert normalize_phone("12345") is None


def test_weight_plain():
    assert parse_weight("1.5") == 1.5

def test_weight_comma():
    assert parse_weight("1,5") == 1.5

def test_weight_kg_with_space():
    assert parse_weight("2.25 kg") == 2.25

def test_weight_grams():
    assert parse_weight("1500g") == 1.5

def test_weight_upper_kg():
    assert parse_weight("0.7KG") == 0.7

def test_weight_empty():
    assert parse_weight("   ") is None

def test_weight_invalid():
    with pytest.raises(ValueError):
        parse_weight("abc")

def test_weight_bad_unit():
    with pytest.raises(ValueError):
        parse_weight("5 lb")
