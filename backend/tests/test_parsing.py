import pytest

from app.utils.formatting import format_date_fr, format_number_fr
from app.utils.parsing import parse_date, parse_number


@pytest.mark.parametrize("text,expected", [
    ("1 250,50", 1250.5), ("1\u00a0250,50", 1250.5), ("1.250,50", 1250.5),
    ("1,250.50", 1250.5), ("(1 000)", -1000.0), ("12,5 €", 12.5),
    ("1250", 1250.0), ("-3,5", -3.5), ("1 000 000", 1000000.0), ("1.234.567", 1234567.0),
    ("3.305E7", 33050000.0), ("2.20566566E7", 22056656.6), ("1,5e3", 1500.0),
    (42, 42.0), (3.5, 3.5),
])
def test_parse_number_ok(text, expected):
    assert parse_number(text) == pytest.approx(expected)


@pytest.mark.parametrize("bad", ["abc", "", "1.2.3", "12-05", "N/A", True, "1,2,3x"])
def test_parse_number_invalid(bad):
    with pytest.raises(ValueError):
        parse_number(bad)


def test_parse_date_french_and_iso():
    assert parse_date("20/12/2026").strftime("%Y-%m-%d") == "2026-12-20"
    assert parse_date("2026-12-20").strftime("%d/%m/%Y") == "20/12/2026"
    assert parse_date("05/03/2026").month == 3          # JJ/MM, pas MM/JJ


def test_parse_date_invalid():
    for bad in ("31/02/2026", "demain", "13/13/2026"):
        with pytest.raises(ValueError):
            parse_date(bad)


def test_format_fr():
    assert format_number_fr(1250.5) == "1 250,50"
    assert format_number_fr(1234567.891, 0) == "1 234 568"
    assert format_number_fr(None) == ""
    assert format_date_fr("2026-12-20") == "20/12/2026"


def test_normalize_key_keeps_non_latin_letters():
    from app.utils.parsing import normalize_key
    assert normalize_key("القرض") != normalize_key("أذريون")
    assert normalize_key("Dépôt  Setif") == normalize_key("depot setif")
    assert normalize_key("d algerie") == normalize_key("d'algerie")


def test_rounding_is_half_up_like_excel():
    assert format_number_fr(2250.5, 0) == "2 251"
    assert format_number_fr(0.125, 2) == "0,13"
    assert format_number_fr(-2.5, 0) == "-3"
    assert format_number_fr(1.005, 2) == "1,01"       # Decimal(repr) : 1.005 -> 1,01
    assert format_number_fr(0, 2) == "0,00"


def test_non_date_text_is_rejected_quickly_and_correctly():
    for text in ("Depot principale", "AZ-08-111", "12", "1.5", "Dépôt 1/2"):
        with pytest.raises(ValueError):
            parse_date(text)
    assert parse_date("5/3/2026").day == 5 and parse_date("5/3/2026").month == 3   # jours/mois sur 1 chiffre
