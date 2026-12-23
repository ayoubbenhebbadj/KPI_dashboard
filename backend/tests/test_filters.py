import pytest

from app.core.errors import FilterError
from app.schemas.specs import FilterSpec
from app.services.filter_service import apply_filters, column_domain


def F(**kw):
    return FilterSpec(**kw)


def test_no_filters_returns_all(df):
    assert len(apply_filters(df, None)) == len(df)
    assert len(apply_filters(df, [])) == len(df)


def test_values_filter_and_empty_is_inactive(df):
    assert apply_filters(df, [F(column="Région", kind="values", values=["Alger"])])["Produit"].tolist() == ["A", "B"]
    assert len(apply_filters(df, [F(column="Région", kind="values", values=[])])) == len(df)


def test_missing_excluded_unless_requested(df):
    f = F(column="Région", kind="values", values=["Alger"], include_missing=True)
    assert len(apply_filters(df, [f])) == 3
    assert len(apply_filters(df, [F(column="Région", kind="values", values=["Alger"])])) == 2


def test_filters_combine_with_and(df):
    out = apply_filters(df, [F(column="Région", kind="values", values=["Alger", "Oran"]),
                             F(column="Produit", kind="values", values=["A"])])
    assert out["Quantité"].tolist() == [10.0, 30.0]


def test_range_is_inclusive_and_excludes_nan(df):
    out = apply_filters(df, [F(column="Quantité", kind="range", min=10, max=30)])
    assert out["Quantité"].tolist() == [10.0, 20.0, 30.0]
    assert len(apply_filters(df, [F(column="Quantité", kind="range", min=40)])) == 1
    assert len(apply_filters(df, [F(column="Quantité", kind="range", min=40, include_missing=True)])) == 2


def test_date_range_includes_whole_end_day(df):
    f = F(column="Date", kind="date_range", start="2026-01-01", end="2026-01-31")
    assert len(apply_filters(df, [f])) == 2             # 31/01 à 18:30 inclus


def test_text_search_ignores_case_and_accents(df):
    d = df.assign(Région=["Béjaïa", "ALGER", "oran", "x", "y", None])
    assert len(apply_filters(d, [F(column="Région", kind="text", text="bejaia")])) == 1
    assert len(apply_filters(d, [F(column="Région", kind="text", text="  ")])) == len(d)


def test_numeric_values_filter_accepts_text_input(df):
    assert len(apply_filters(df, [F(column="Prix", kind="values", values=["2,0"])])) == 1


def test_errors_are_french_and_specific(df):
    with pytest.raises(FilterError, match="introuvable"):
        apply_filters(df, [F(column="Nope", kind="values", values=["x"])])
    with pytest.raises(FilterError, match="plage numérique"):
        apply_filters(df, [F(column="Région", kind="range", min=1)])
    with pytest.raises(FilterError, match="dates"):
        apply_filters(df, [F(column="Quantité", kind="date_range", start="2026-01-01")])
    with pytest.raises(FilterError):
        apply_filters(df, [F(column="Prix", kind="values", values=["abc"])])


def test_input_dataframe_is_never_modified(df):
    before = df.copy()
    apply_filters(df, [F(column="Région", kind="values", values=["Oran"])])
    assert df.equals(before)


def test_invalid_bounds_rejected():
    with pytest.raises(ValueError):
        FilterSpec(column="x", kind="range", min=5, max=1)


def test_domain(df):
    d = column_domain(df, "Région")
    assert {v["value"]: v["count"] for v in d["values"]} == {"Alger": 2, "Oran": 2, "Blida": 1}
    assert d["n_missing"] == 1
    assert column_domain(df, "Région", search="ora")["values"][0]["value"] == "Oran"
    assert column_domain(df, "Date")["max"] == "2026-04-01"
