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
